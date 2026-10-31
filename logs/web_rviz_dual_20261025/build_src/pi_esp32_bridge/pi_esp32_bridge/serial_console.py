"""Standalone USB-serial test program; ROS 2 is intentionally not required."""

import argparse
import itertools
import sys
import time

import serial
from serial import SerialException

from .protocol import (
    LineFramer,
    ProtocolError,
    decode_frame,
    encode_frame,
    parse_telemetry,
)


def print_frame(frame):
    if frame.frame_type == 'TEL':
        telemetry = parse_telemetry(frame)
        print(
            f'TEL enc=({telemetry.encoder_left},{telemetry.encoder_right}) '
            f'rpm=({telemetry.rpm_left:.1f},{telemetry.rpm_right:.1f}) '
            f'us_mm=({telemetry.ultrasonic_left_mm:.0f},'
            f'{telemetry.ultrasonic_center_mm:.0f},'
            f'{telemetry.ultrasonic_right_mm:.0f}) '
            f'safety={int(telemetry.safety_stop)} '
            f'cmd_age_ms={telemetry.command_age_ms}'
        )
    else:
        suffix = ','.join(frame.fields)
        print(f'{frame.frame_type} seq={frame.sequence} {suffix}'.rstrip())


def receive_available(port, framer):
    waiting = port.in_waiting
    if waiting <= 0:
        return []
    frames = []
    try:
        lines = framer.feed(port.read(waiting))
    except ProtocolError as error:
        print(f'RX framing error: {error}', file=sys.stderr)
        return frames
    for line in lines:
        if line[:1] != bytes((36,)):
            continue
        try:
            frames.append(decode_frame(line))
        except ProtocolError as error:
            print(f'RX protocol error: {error}', file=sys.stderr)
    return frames


def send(port, frame_type, sequence, *fields):
    packet = encode_frame(frame_type, sequence, fields)
    port.write(packet)
    port.flush()


def run_ping(port, framer, sequence):
    deadline = time.monotonic() + 2.0
    next_send = 0.0
    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_send:
            # USB-UART control-line transitions can reset an ESP32, so retry
            # during the short boot window instead of treating one lost frame
            # as a protocol failure.
            send(port, 'PING', sequence)
            next_send = now + 0.25
        for frame in receive_available(port, framer):
            print_frame(frame)
            if frame.frame_type == 'ACK' and frame.sequence == sequence:
                return 0
        time.sleep(0.01)
    print('No matching ACK within 2 seconds', file=sys.stderr)
    return 1


def run_monitor(port, framer):
    while True:
        for frame in receive_available(port, framer):
            print_frame(frame)
        time.sleep(0.01)


def run_drive(port, framer, sequence_counter, linear, angular, duration, rate,
              mapping_pwm):
    period = 1.0 / rate
    deadline = time.monotonic() + duration
    next_send = 0.0
    try:
        while time.monotonic() < deadline:
            now = time.monotonic()
            if now >= next_send:
                send(
                    port, 'CMD', next(sequence_counter), linear, angular,
                    mapping_pwm,
                )
                next_send = now + period
            for frame in receive_available(port, framer):
                print_frame(frame)
            time.sleep(0.005)
    finally:
        # Repeat the stop so one dropped USB packet cannot leave motion active.
        for _ in range(3):
            send(
                port, 'CMD', next(sequence_counter), 0.0, 0.0,
                mapping_pwm,
            )
            time.sleep(0.03)
    return 0


def make_parser():
    parser = argparse.ArgumentParser(
        description='Test the ESP32 robot protocol over USB Serial'
    )
    parser.add_argument('--port', default='/dev/ttyUSB0')
    parser.add_argument('--baud', type=int, default=115200)
    subparsers = parser.add_subparsers(dest='action', required=True)
    subparsers.add_parser('ping')
    subparsers.add_parser('monitor')
    drive = subparsers.add_parser('drive')
    drive.add_argument('--linear', type=float, required=True, help='m/s')
    drive.add_argument('--angular', type=float, default=0.0, help='rad/s')
    drive.add_argument('--duration', type=float, default=1.0, help='seconds')
    drive.add_argument('--rate', type=float, default=10.0, help='commands/second')
    drive.add_argument(
        '--mapping-pwm', type=int, default=120,
        help='mapping PWM ceiling (110..140)',
    )
    return parser


def main(argv=None):
    args = make_parser().parse_args(argv)
    if getattr(args, 'duration', 1.0) <= 0 or getattr(args, 'rate', 10.0) <= 0:
        raise SystemExit('--duration and --rate must be greater than zero')
    if not 110 <= getattr(args, 'mapping_pwm', 120) <= 140:
        raise SystemExit('--mapping-pwm must be between 110 and 140')
    framer = LineFramer()
    sequence_counter = itertools.count(1)
    try:
        with serial.Serial(
            args.port, args.baud, timeout=0, write_timeout=0.2
        ) as port:
            # Opening many ESP32 USB-UART boards resets the MCU.
            time.sleep(1.5)
            port.reset_input_buffer()
            if args.action == 'ping':
                return run_ping(port, framer, next(sequence_counter))
            if args.action == 'monitor':
                return run_monitor(port, framer)
            return run_drive(
                port, framer, sequence_counter, args.linear, args.angular,
                args.duration, args.rate, args.mapping_pwm,
            )
    except KeyboardInterrupt:
        return 130
    except (SerialException, OSError) as error:
        print(f'Serial error on {args.port}: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
