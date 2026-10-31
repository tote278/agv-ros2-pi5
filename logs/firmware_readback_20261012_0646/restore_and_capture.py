"""Approved application reset + passive UART capture; NEVER sends serial bytes."""
import argparse
import dataclasses
import datetime
import json
import subprocess
import sys
import termios
import time
from pathlib import Path

sys.path.insert(0, '/home/nhomtote/robot_ws/src/pi_esp32_bridge')
from pi_esp32_bridge.protocol import decode_frame, parse_telemetry, ProtocolError
import serial

PORT = '/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--motor-power-isolated', action='store_true', required=True)
    parser.add_argument('--reset-approved', action='store_true', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Refuse to overwrite evidence')
    if subprocess.run(['fuser', str(Path(PORT).resolve())], capture_output=True).returncode == 0:
        raise SystemExit('ABORT: serial has owner')
    telemetry, hellos, counts = [], [], {}
    ser = serial.Serial(port=None, baudrate=115200, timeout=0.05, exclusive=True)
    ser.dtr = False
    ser.rts = False
    ser.port = PORT
    with args.output.open('x', encoding='utf-8') as log:
        ser.open()
        try:
            # Keep control lines released when closing; do not leave EN asserted.
            attrs = termios.tcgetattr(ser.fileno())
            attrs[2] &= ~termios.HUPCL
            termios.tcsetattr(ser.fileno(), termios.TCSANOW, attrs)
            ser.reset_input_buffer()
            started = time.monotonic()
            # esptool HardReset sequence: DTR=False (IO0 high), RTS pulses EN.
            ser.rts = True
            time.sleep(0.1)
            ser.rts = False
            buffer = bytearray()
            while time.monotonic() - started < 18:
                chunk = ser.read(256)
                buffer.extend(chunk)
                while b'\n' in buffer:
                    line, _, buffer = buffer.partition(b'\n')
                    line = bytes(line)
                    record = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                  elapsed=time.monotonic() - started,
                                  raw=line.decode('ascii', 'replace'))
                    try:
                        frame = decode_frame(line)
                        record['frame'] = dataclasses.asdict(frame)
                        counts[frame.frame_type] = counts.get(frame.frame_type, 0) + 1
                        if frame.frame_type == 'HELLO':
                            hellos.append(dataclasses.asdict(frame))
                        elif frame.frame_type == 'TEL':
                            sample = dataclasses.asdict(parse_telemetry(frame))
                            record['telemetry'] = sample
                            telemetry.append(sample)
                    except ProtocolError as err:
                        record['unparsed'] = str(err)
                    log.write(json.dumps(record) + '\n')
                    log.flush()
                if len(buffer) > 512:
                    log.write(json.dumps(dict(elapsed=time.monotonic() - started,
                                              oversized_bytes=len(buffer))) + '\n')
                    log.flush()
                    buffer.clear()
        finally:
            ser.dtr = False
            ser.rts = False
            ser.close()
    summary = dict(duration_sec=18, counts=counts, hello=hellos,
                   telemetry_count=len(telemetry), serial_bytes_written=0)
    for key in ('ultrasonic_left_mm', 'ultrasonic_center_mm', 'ultrasonic_right_mm',
                'rpm_left', 'rpm_right', 'pwm_left', 'pwm_right', 'safety_stop'):
        summary[key] = sorted(set(t[key] for t in telemetry), key=str)
    if telemetry:
        summary['uptime_start_end_ms'] = [telemetry[0]['uptime_ms'], telemetry[-1]['uptime_ms']]
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
