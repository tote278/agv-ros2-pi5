#!/usr/bin/env python3
"""Offline multi-ray target evidence, including circular LaserScan clusters."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import warnings

import numpy as np


def circular_groups(mask):
    if mask.all():
        return [np.arange(len(mask))]
    start = int(np.flatnonzero(~mask)[0])
    indices = (np.arange(len(mask)) + start) % len(mask)
    selected = indices[mask[indices]]
    split = np.flatnonzero(np.diff(np.flatnonzero(mask[indices])) > 1) + 1
    return [g for g in np.split(selected, split) if len(g)]


def read(path):
    rows = defaultdict(list)
    for line in (path / 'samples.jsonl').open():
        row = json.loads(line)
        if row['topic'] in ('/scan', '/scan_filtered'):
            rows[row['topic']].append(row['message'])
    return rows


def median_scan(messages):
    array = np.asarray([v['ranges'] for v in messages])
    finite = np.isfinite(array)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.nanmedian(np.where(finite, array, np.nan), axis=0)
        mad = np.nanmedian(np.where(finite, np.abs(array-med), np.nan), axis=0)
    first = messages[0]
    angles = first['angle_min'] + np.arange(len(med))*first['angle_increment']
    return angles, med, mad, finite.mean(axis=0)


def analyze(target, baseline=None):
    out = {'target_snapshot': str(target), 'baseline_snapshot': str(baseline) if baseline else None,
           'target_identity_confirmed': False,
           'warning': 'Clusters alone do not label a physical object; remove-target control required when scene differs.'}
    old = read(baseline) if baseline else {}
    for topic, messages in read(target).items():
        angles, med, mad, valid = median_scan(messages)
        sectors = {}
        for center in (0, 90, -90, 180):
            distance = (angles-math.radians(center)+math.pi) % (2*math.pi)-math.pi
            values = med[(np.abs(distance) < math.radians(10)) & np.isfinite(med)]
            sectors[str(center)] = {'rays': len(values), 'median_m': float(np.median(values)),
                'p10_m': float(np.percentile(values, 10)), 'p90_m': float(np.percentile(values, 90))}
        clusters = []
        # Near-object candidates only. This mask is a diagnostic, not a ROS filter.
        for indices in circular_groups(np.isfinite(med) & (med > .15) & (med < .45) & (valid > .8)):
            if len(indices) < 5:
                continue
            bearing = math.atan2(np.sin(angles[indices]).mean(), np.cos(angles[indices]).mean())
            offset = (angles[indices]-bearing+math.pi) % (2*math.pi)-math.pi
            clusters.append({'rays': len(indices), 'center_deg': math.degrees(bearing),
                'span_deg': math.degrees(offset.max()-offset.min()),
                'median_range_m': float(np.median(med[indices])),
                'min_range_m': float(med[indices].min()), 'max_range_m': float(med[indices].max()),
                'median_temporal_mad_m': float(np.median(mad[indices]))})
        result = {'scans': len(messages), 'frame': messages[0]['header']['frame_id'],
                  'sectors_plus_minus_10deg': sectors, 'near_clusters': clusters}
        if topic in old:
            previous_angles, previous, _, _ = median_scan(old[topic])
            if len(previous) == len(med) and np.allclose(previous_angles, angles):
                comparable = np.isfinite(previous) & np.isfinite(med)
                result['baseline_shared_finite_rays'] = int(comparable.sum())
                result['baseline_fraction_unchanged_within_5cm'] = float((np.abs(previous[comparable]-med[comparable]) < .05).mean())
        out[topic] = result
    return out


def compare_control(present, removed):
    on, off = read(present), read(removed)
    result = {'present': str(present), 'removed': str(removed), 'read_only': True}
    for topic in ('/scan', '/scan_filtered'):
        angles, before, _, _ = median_scan(on[topic])
        after_angles, after, _, _ = median_scan(off[topic])
        assert np.allclose(angles, after_angles), 'scan angular grid changed'
        comparable = np.isfinite(before) & np.isfinite(after)
        rear = np.abs((angles-math.pi+math.pi) % (2*math.pi)-math.pi) < math.radians(25)
        candidate = rear & comparable & (before < .45) & (before > .15)
        disappeared = candidate & ((after-before) > .3)
        background = comparable & ~rear
        sectors = {}
        for deg in (0, 90, -90, 180):
            mask = np.abs((angles-math.radians(deg)+math.pi) % (2*math.pi)-math.pi) < math.radians(10)
            sectors[str(deg)] = {'present_m': float(np.nanmedian(before[mask])),
                'removed_m': float(np.nanmedian(after[mask]))}
        point_angles = angles[candidate]+math.pi
        result[topic] = {'candidate_rays': int(candidate.sum()),
            'disappeared_rays': int(disappeared.sum()),
            'background_rays': int(background.sum()),
            'background_unchanged_within_5cm_fraction': float((np.abs(before[background]-after[background]) < .05).mean()),
            'sector_medians': sectors,
            'candidate_body_forward_m_with_yaw_pi': float(np.median(before[candidate]*np.cos(point_angles))),
            'candidate_body_left_m_with_yaw_pi': float(np.median(before[candidate]*np.sin(point_angles)))}
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('target', nargs='?', type=Path)
    p.add_argument('--baseline', type=Path)
    p.add_argument('--removed', type=Path, help='explicit remove-object control paired with target')
    p.add_argument('--self-test', action='store_true')
    args = p.parse_args()
    if args.self_test:
        mask = np.array([True, True, False, False, True])
        assert [set(g) for g in circular_groups(mask)] == [{0, 1, 4}]
        print('Circular ±180-degree cluster test PASS')
    elif args.target and args.removed:
        print(json.dumps(compare_control(args.target, args.removed), indent=2))
    elif args.target:
        print(json.dumps(analyze(args.target, args.baseline), indent=2))
    else:
        p.error('target snapshot required')
