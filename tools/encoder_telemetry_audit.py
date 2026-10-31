#!/usr/bin/env python3
"""Analyze bounded, regular recorded files only. No ROS, serial or robot action.

Warnings omit absolute counts, sequence and uptime; they cannot prove rollover,
reset, transport integrity, wheel movement or an electrical root cause. Raw R1
captures are checked with the production codec. XOR validity is not a CRC or
proof that sensor edges represent physical movement.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/pi_esp32_bridge'))
from pi_esp32_bridge.protocol import ProtocolError, decode_frame, parse_telemetry

PAIR = r'\(delta_left=(-?\d+),\s*delta_right=(-?\d+)\)'
WARNING = re.compile(
    r'\[WARN\]\s*\[([\d.]+)\]\s*\[cmd_vel_usb\]:\s*'
    r'Encoder counter dis\s*continuity detected\s*' + PAIR)


def analyze_warning_text(text):
    records = [(float(t), int(left), int(right))
               for t, left, right in WARNING.findall(text)]
    lefts = [r[1] for r in records]
    return {
        'timestamped_warnings': len(records),
        'untimestamped_delta_pairs': len(re.findall(PAIR, text)) - len(records),
        'first_utc': datetime.fromtimestamp(records[0][0], timezone.utc).isoformat()
        if records else None,
        'last_utc': datetime.fromtimestamp(records[-1][0], timezone.utc).isoformat()
        if records else None,
        'duration_sec': records[-1][0]-records[0][0] if records else None,
        'left_min_delta': min(lefts, default=None),
        'left_max_delta': max(lefts, default=None),
        'left_positive_warnings': sum(v > 0 for v in lefts),
        'left_negative_warnings': sum(v < 0 for v in lefts),
        'right_delta_histogram': dict(Counter(str(r[2]) for r in records)),
        'timestamp_decreasing_pairs': sum(b[0] < a[0]
                                        for a, b in zip(records, records[1:])),
        'raw_counter_samples_available': False,
        'counter_rollover_or_reset': 'NOT_DETERMINABLE_FROM_WARNINGS',
        'root_cause': 'UNRESOLVED',
    }


def analyze_capture(lines, max_tick_jump=100):
    result = dict(telemetry_samples=0, invalid_r1_frames=0, invalid_json_lines=0,
                  same_epoch_pairs=0, uptime_resets=0, uptime_rollovers=0,
                  uptime_repeats=0, sequence_discontinuous_pairs=0,
                  counter_rollover_pairs=0, nonzero_left_pairs=0,
                  nonzero_right_pairs=0, over_threshold_pairs=0,
                  errors=[], examples=[], root_cause='UNRESOLVED')
    previous = None
    lefts, rights, kinds = [], [], Counter()
    pwm_zero, safety_stop, no_command = True, True, True
    for number, line in enumerate(lines, 1):
        if number > 1_000_000:
            raise ValueError('capture exceeds 1,000,000 lines')
        try:
            record = json.loads(line)
        except (ValueError, TypeError):
            result['invalid_json_lines'] += 1
            if len(result['errors']) < 20:
                result['errors'].append(f'line {number}: invalid JSON')
            continue
        raw = record.get('raw', '') if isinstance(record, dict) else ''
        if not isinstance(raw, str) or not raw.startswith('$R1,'):
            continue
        try:
            frame = decode_frame(raw)
            if frame.frame_type != 'TEL':
                kinds[frame.frame_type] += 1
                continue
            sample = parse_telemetry(frame)
        except ProtocolError as error:
            result['invalid_r1_frames'] += 1
            if len(result['errors']) < 20:
                result['errors'].append(f'line {number}: {error}')
            continue
        kinds['TEL'] += 1
        result['telemetry_samples'] += 1
        pwm_zero &= sample.pwm_left == sample.pwm_right == 0
        safety_stop &= sample.safety_stop
        no_command &= sample.command_age_ms == 0xffffffff
        if previous is None:
            result.update(first_utc=record.get('utc'),
                          uptime_first=sample.uptime_ms,
                          left_start=sample.encoder_left,
                          right_start=sample.encoder_right)
        else:
            result['sequence_discontinuous_pairs'] += (
                (sample.sequence-previous.sequence) % 65536 != 1)
            backwards = sample.uptime_ms < previous.uptime_ms
            rollover = (backwards and previous.uptime_ms > 0xf0000000
                        and sample.uptime_ms < 0x0fffffff)
            result['uptime_rollovers'] += rollover
            result['uptime_resets'] += backwards and not rollover
            result['uptime_repeats'] += sample.uptime_ms == previous.uptime_ms
            if not backwards or rollover:
                result['same_epoch_pairs'] += 1
                raw_left = sample.encoder_left-previous.encoder_left
                raw_right = sample.encoder_right-previous.encoder_right
                dl = (raw_left + 2**31) % 2**32 - 2**31
                dr = (raw_right + 2**31) % 2**32 - 2**31
                lefts.append(dl)
                rights.append(dr)
                result['counter_rollover_pairs'] += dl != raw_left or dr != raw_right
                result['nonzero_left_pairs'] += dl != 0
                result['nonzero_right_pairs'] += dr != 0
                over = max(abs(dl), abs(dr)) > max_tick_jump
                result['over_threshold_pairs'] += over
                if (dl or dr) and len(result['examples']) < 20:
                    result['examples'].append(dict(
                        line=number, utc=record.get('utc'), uptime_ms=sample.uptime_ms,
                        sequence=sample.sequence, left=sample.encoder_left,
                        right=sample.encoder_right, delta_left=dl, delta_right=dr,
                        above_threshold=over))
        result.update(last_utc=record.get('utc'), uptime_last=sample.uptime_ms,
                      left_end=sample.encoder_left, right_end=sample.encoder_right)
        previous = sample
    present = result['telemetry_samples'] > 0
    result.update(valid_frame_types=dict(kinds), max_tick_jump=max_tick_jump,
                  left_min_delta=min(lefts, default=None),
                  left_max_delta=max(lefts, default=None),
                  right_min_delta=min(rights, default=None),
                  right_max_delta=max(rights, default=None),
                  pwm_always_zero=pwm_zero if present else None,
                  safety_always_stop=safety_stop if present else None,
                  command_never_received=no_command if present else None,
                  integrity_limit='XOR checksum cannot exclude compensating byte errors; '
                                  'counter changes do not prove wheel motion')
    return result


def read_recorded(path):
    """Reject devices/FIFOs; never open a serial endpoint even if passed by error."""
    path = Path(path)
    details = path.stat()
    if not stat.S_ISREG(details.st_mode) or details.st_size > 64*1024*1024:
        raise ValueError(f'expected regular recorded file <=64MiB: {path}')
    raw = path.read_bytes()
    return raw.decode('utf-8'), {'path': str(path), 'bytes': len(raw),
                               'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bridge-log')
    parser.add_argument('--capture', action='append', default=[])
    parser.add_argument('--max-tick-jump', type=int, default=100)
    args = parser.parse_args()
    if args.max_tick_jump <= 0 or not (args.bridge_log or args.capture):
        parser.error('supply recorded input and a positive tick threshold')
    output = {'provenance': 'OFFLINE_RECORDED_ANALYSIS',
              'robot_actions': 0, 'serial_opened': False, 'captures': []}
    if args.bridge_log:
        content, meta = read_recorded(args.bridge_log)
        output['bridge_warnings'] = {**meta, **analyze_warning_text(content)}
    for path in args.capture:
        content, meta = read_recorded(path)
        output['captures'].append({**meta, **analyze_capture(
            content.splitlines(), args.max_tick_jump)})
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
