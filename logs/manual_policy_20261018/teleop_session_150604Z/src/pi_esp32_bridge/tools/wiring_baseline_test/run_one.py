#!/usr/bin/env python3
import argparse
import sys
import time

import serial


def fields(line):
    parsed = {}
    for item in line.split(',')[1:]:
        if '=' in item:
            key, value = item.split('=', 1)
            parsed[key] = value
    return parsed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', default='/dev/ttyUSB0')
    parser.add_argument('--mode', choices=('LEFT', 'RIGHT', 'BOTH'), required=True)
    parser.add_argument('--pwm', type=int, choices=(110, 120, 130, 140), required=True)
    args = parser.parse_args()

    command = {'LEFT': 'L', 'RIGHT': 'R', 'BOTH': 'B'}[args.mode]
    expected_seconds = 3.0 if args.mode == 'BOTH' else 2.0
    samples = []
    bad_bytes = 0

    with serial.Serial(args.port, 115200, timeout=0.25, write_timeout=0.25) as port:
        time.sleep(1.3)
        port.reset_input_buffer()
        port.write(b'STOP\n')
        port.flush()
        time.sleep(0.2)
        port.write(f'RUN,{command},{args.pwm}\n'.encode('ascii'))
        port.flush()
        deadline = time.monotonic() + expected_seconds + 4.0
        result = None
        while time.monotonic() < deadline:
            raw = port.readline()
            if not raw:
                continue
            try:
                line = raw.decode('ascii').strip('\x00\r\n')
            except UnicodeDecodeError:
                bad_bytes += len(raw)
                continue
            if line.startswith('SAMPLE,'):
                samples.append(fields(line))
                print(line, flush=True)
            elif line.startswith(('START,', 'RESULT,', 'ERROR,', 'READY,')):
                print(line, flush=True)
            if line.startswith('RESULT,'):
                result = fields(line)
                break
        port.write(b'STOP\n')
        port.flush()

    if result is None:
        print('HOST_FAIL,no RESULT; STOP sent', flush=True)
        return 2

    selected = ('left',) if args.mode == 'LEFT' else ('right',)
    if args.mode == 'BOTH':
        selected = ('left', 'right')
    continuous = {}
    for wheel in selected:
        gaps = 0
        previous = None
        for sample in samples:
            pair = (int(sample[f'{wheel}_A']), int(sample[f'{wheel}_B']))
            if previous is not None and pair == previous:
                gaps += 1
            previous = pair
        continuous[wheel] = gaps == 0

    left_a, left_b = int(result['left_A']), int(result['left_B'])
    right_a, right_b = int(result['right_A']), int(result['right_B'])
    mismatch_left = abs(left_a - left_b) / max(left_a, left_b, 1) * 100.0
    mismatch_right = abs(right_a - right_b) / max(right_a, right_b, 1) * 100.0
    print(
        f'HOST_ANALYSIS,serial_bad_bytes={bad_bytes},'
        f'left_mismatch_pct={mismatch_left:.3f},'
        f'right_mismatch_pct={mismatch_right:.3f},'
        f'continuous={continuous},MOTORS_STOPPED=1',
        flush=True,
    )

    moved = True
    if args.mode in ('LEFT', 'BOTH'):
        moved &= int(result['left']) > 50 and left_a > 50 and left_b > 50
    if args.mode in ('RIGHT', 'BOTH'):
        moved &= int(result['right']) < -50 and right_a > 50 and right_b > 50
    return 0 if moved and bad_bytes == 0 else 3


if __name__ == '__main__':
    sys.exit(main())
