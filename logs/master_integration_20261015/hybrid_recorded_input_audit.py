"""Bounded offline counterfactual audit; never imports upstream model/ROS code.

This evidence script reproduces only AAreal_tb4.py's numerical scan preparation.
It does not implement/approve an adapter, infer objects, or validate a policy.
Run with the existing ai_research venv; input MCAP is opened read-only.
"""
import hashlib
import json
import math
from pathlib import Path
import signal
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ai_research.data import StandaloneMcap

BAG = ROOT / 'logs/motion_tests/20261009_173059_forward_rviz_current/20261009_173059_forward_rviz_current_0.mcap'
OUT = Path(__file__).with_name('hybrid_recorded_input_audit.json')
CAP = 2000


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()


def upstream_counterfactual(raw, angle_min, angle_max):
    """Numerical comparison only, copied constants/operations with source citation."""
    cleaned = np.where(np.isfinite(raw), raw, 12.)
    cleaned = np.where(cleaned < .16, 12., cleaned)
    cleaned = np.clip(cleaned, 0., 12.)
    angles = np.linspace(angle_min, angle_max, len(cleaned))
    angles = (angles - angle_min) - math.pi / 2
    if angle_max < angle_min:
        angles, cleaned = angles[::-1], cleaned[::-1]
    targets = -math.pi + np.arange(216) * (2 * math.pi / 215)
    return np.interp(targets, angles, cleaned, period=2 * math.pi)


def support_counts(raw, angle_min, increment, range_min, range_max, bins=216):
    """Any/all valid-return occupancy, no interpolation or missing-is-free fill."""
    angles = angle_min + np.arange(len(raw)) * increment
    index = np.floor(((angles + math.pi) % (2 * math.pi)) / (2 * math.pi) * bins).astype(int) % bins
    valid = np.isfinite(raw) & (raw >= range_min) & (raw <= range_max) & (raw > 0)
    count = np.bincount(index, minlength=bins)
    valid_count = np.bincount(index[valid], minlength=bins)
    return count, valid_count, valid


def handchecked_validation():
    # A physically valid 10 cm return is erased by the upstream <16 cm filter.
    raw = np.array([.1, np.inf, 2., 3.], np.float32)
    assert np.allclose(upstream_counterfactual(np.full(720, .1, np.float32), -math.pi, math.pi), 12.)
    count, good, valid = support_counts(raw, -math.pi, math.pi / 2, .05, 16., bins=4)
    assert count.tolist() == [1, 1, 1, 1]
    assert good.tolist() == [1, 0, 1, 1] and valid.tolist() == [True, False, True, True]
    assert np.allclose(upstream_counterfactual(np.full(720, 2., np.float32), -math.pi, math.pi), 2.)
    assert np.allclose(upstream_counterfactual(np.full(720, np.nan, np.float32), -math.pi, math.pi), 12.)
    return {'status': 'PASS', 'checks': 4, 'provenance': 'SYNTHETIC_TEST_ONLY',
            'purpose': 'Handchecked audit arithmetic, not learned model validation'}


def main():
    def timeout(*_):
        raise TimeoutError('OFFLINE_AUDIT_WALL_CAP_30_SECONDS')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(30)
    started = time.monotonic()
    validation = handchecked_validation()
    bag_sha_before = digest(BAG)
    details = []
    with StandaloneMcap(BAG) as reader:
        connections = [c for c in reader.connections if c.topic == '/scan' and c.msgtype == 'sensor_msgs/msg/LaserScan']
        if not connections:
            raise ValueError('NO_RAW_SCAN_CHANNEL')
        indexed = sum(c.msgcount for c in connections)
        for connection, log_ns, data in reader.messages(connections):
            if len(details) == CAP:
                break
            msg = reader.deserialize(data, connection.msgtype)
            raw = np.asarray(msg.ranges, np.float32)
            if not 1 <= len(raw) <= 8192:
                raise ValueError('UNBOUNDED_SCAN')
            count, good, valid = support_counts(raw, msg.angle_min, msg.angle_increment, msg.range_min, msg.range_max)
            downstream = upstream_counterfactual(raw, msg.angle_min, msg.angle_max)
            close = valid & (raw < .16)
            details.append({'stamp_ns': int(msg.header.stamp.sec) * 10**9 + int(msg.header.stamp.nanosec),
                'log_ns': int(log_ns), 'frame': msg.header.frame_id, 'beams': len(raw),
                'angle_min_rad': float(msg.angle_min), 'angle_max_rad': float(msg.angle_max),
                'angle_increment_rad': float(msg.angle_increment),
                'valid_beams': int(valid.sum()), 'nonfinite_beams': int((~np.isfinite(raw)).sum()),
                'valid_returns_below_16cm_erased_by_upstream': int(close.sum()),
                'bins216_with_any_valid_return': int((good > 0).sum()),
                'bins216_with_only_valid_returns': int(((count > 0) & (good == count)).sum()),
                'bins216_with_no_valid_return': int((good == 0).sum()),
                'raw_min_valid_m': float(raw[valid].min()) if valid.any() else None,
                'counterfactual_upstream_min_m': float(downstream.min()),
                'counterfactual_all_outputs_finite': bool(np.isfinite(downstream).all())})
    bag_sha_after = digest(BAG)
    assert bag_sha_before == bag_sha_after
    stamps = np.array([d['stamp_ns'] for d in details], np.int64)
    gaps = np.diff(stamps) / 1e9
    positive = gaps[gaps > 0]
    if not len(positive):
        raise ValueError('NO_DISTINCT_RECORDED_SCAN_TIMESTAMPS')
    # Audit threshold only, not a claim that upstream's timer-driven history uses it.
    history_windows = sum(bool(np.all((gaps[i:i+2] > 0) & (gaps[i:i+2] <= .15))) for i in range(max(0, len(gaps)-1)))
    report = {'provenance': 'OFFLINE_RECORDED', 'status': 'PROVEN_OFFLINE_INPUT_AUDIT',
        'bag': str(BAG.relative_to(ROOT)), 'bag_sha256_before': bag_sha_before, 'bag_sha256_after': bag_sha_after,
        'source_commit': 'b37fde6805c4718c9ebc241d8ca930085179c6f3',
        'source_url': 'https://github.com/otr-ebla/LegNav-Sim/blob/b37fde6805c4718c9ebc241d8ca930085179c6f3/legnav/deployment/AAreal_tb4.py',
        'source_sha256': digest(Path(__file__).with_name('hybrid_legnav_deploy.txt')),
        'indexed_raw_scans': indexed, 'scans_read': len(details), 'scan_cap': CAP, 'truncated_by_scan_cap': len(details) < indexed,
        'raw_valid_return_count': sum(d['valid_beams'] for d in details),
        'raw_nonfinite_return_count': sum(d['nonfinite_beams'] for d in details),
        'valid_returns_below_16cm_erased_by_upstream': sum(d['valid_returns_below_16cm_erased_by_upstream'] for d in details),
        'scans_with_valid_returns_below_16cm_erased_by_upstream': sum(d['valid_returns_below_16cm_erased_by_upstream'] > 0 for d in details),
        'scans_with_missing_bins216': sum(d['bins216_with_no_valid_return'] > 0 for d in details),
        'scans_without_missing_bins216': sum(d['bins216_with_no_valid_return'] == 0 for d in details),
        'scans_with_every_bin216_only_valid_returns': sum(d['bins216_with_only_valid_returns'] == 216 for d in details),
        'scan_header_gap_sec': {'p50': float(np.percentile(positive, 50)), 'p95': float(np.percentile(positive, 95)),
                               'p99': float(np.percentile(positive, 99)), 'max': float(positive.max()),
                               'nonpositive_count': int((gaps <= 0).sum()), 'over_150ms_count': int((gaps > .15).sum())},
        'three_distinct_scan_windows_with_gaps_at_most_150ms': history_windows,
        'history_150ms_is_audit_threshold_not_trained_contract': True,
        'recorded_laser_to_base_yaw_rad': 0., 'recorded_yaw_provenance': 'Prior Phase2 recorded TF extraction; not current robot TF',
        'upstream_assumed_yaw_rad_for_first_recorded_scan': float(-details[0]['angle_min_rad'] - math.pi/2),
        'ground_truth': False, 'models_used': 0, 'accepted_artifacts': 0, 'robot_commands': 0,
        'model_compatibility': 'BLOCKED', 'navigation_quality': 'NOT_TESTED', 'motion_permission': False,
        'synthetic_arithmetic_validation': validation, 'per_scan': details,
        'limits': ['Counterfactual preprocessing only; no upstream imports or policy inference',
                   'Missing returns have no collision/free-space ground truth',
                   '216-bin any-valid support is descriptive, not approved interpolation or model input',
                   'History uses distinct raw scan stamps; upstream actually repeats latest scan on its control timer',
                   'Recorded yaw0 belongs to historical bag, not current physical mounting'],
        'elapsed_sec': time.monotonic() - started}
    OUT.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'per_scan'}, indent=2, allow_nan=False))
    signal.alarm(0)


if __name__ == '__main__':
    main()
