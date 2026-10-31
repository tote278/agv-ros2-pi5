#!/usr/bin/env python3
"""Summarize saved read-only samples; no ROS runtime or publishers required."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import statistics


def summarize(path):
    topics = defaultdict(list)
    for line in path.open():
        row = json.loads(line)
        topics[row['topic']].append(row)
    out = {'passive_only': True, 'topic_timestamps': {}}
    for topic in ('/odom', '/odometry/filtered', '/scan', '/scan_filtered', '/imu/data_raw'):
        rows = topics[topic]
        stamps = [r['message']['header']['stamp']['sec'] + r['message']['header']['stamp']['nanosec']/1e9 for r in rows]
        delays = [r['utc_ns']/1e9-s for r, s in zip(rows, stamps)]
        intervals = [b-a for a, b in zip(stamps, stamps[1:])]
        out['topic_timestamps'][topic] = {'samples': len(rows), 'nonincreasing': sum(v <= 0 for v in intervals),
            'interval_min_s': min(intervals), 'interval_max_s': max(intervals),
            'receive_age_median_s': statistics.median(delays), 'receive_age_min_s': min(delays), 'receive_age_max_s': max(delays)}
    transforms = defaultdict(list)
    for row in topics['/tf']:
        for t in row['message']['transforms']:
            q, pos = t['transform']['rotation'], t['transform']['translation']
            h = math.atan2(2*(q['w']*q['z']+q['x']*q['y']), 1-2*(q['y']**2+q['z']**2))
            transforms[t['header']['frame_id']+'->'+t['child_frame_id']].append((pos['x'], pos['y'], h))
    for pair, values in transforms.items():
        out[pair] = {'samples': len(values), 'x_span_m': max(v[0] for v in values)-min(v[0] for v in values),
            'y_span_m': max(v[1] for v in values)-min(v[1] for v in values),
            'yaw_span_deg': math.degrees(max(v[2] for v in values)-min(v[2] for v in values))}
    filtered = topics['/odometry/filtered']
    out['filtered_pose_variance_x_y_yaw_first'] = [filtered[0]['message']['pose']['covariance'][i] for i in (0, 7, 35)]
    out['filtered_pose_variance_x_y_yaw_last'] = [filtered[-1]['message']['pose']['covariance'][i] for i in (0, 7, 35)]
    out['command_nonzero_samples'] = sum(abs(r['message']['linear']['x']) > 0 or abs(r['message']['angular']['z']) > 0 for r in topics['/cmd_vel'])
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('samples', type=Path)
    args = p.parse_args()
    print(json.dumps(summarize(args.samples), indent=2))
