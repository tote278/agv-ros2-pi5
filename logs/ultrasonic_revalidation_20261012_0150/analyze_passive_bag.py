#!/usr/bin/env python3
"""Offline MCAP analysis only: no rclpy.init, serial access or publishers."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import statistics

from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message
import rosbag2_py


def analyze(path):
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(path), storage_id='mcap'),
                rosbag2_py.ConverterOptions('', ''))
    types = {t.name: get_message(t.type) for t in reader.get_all_topics_and_types()}
    arrival = defaultdict(list)
    stamps = defaultdict(list)
    scalar = defaultdict(list)
    warnings = []
    commands = []
    while reader.has_next():
        topic, payload, stamp = reader.read_next()
        msg = deserialize_message(payload, types[topic])
        arrival[topic].append(stamp / 1e9)
        if hasattr(msg, 'header'):
            stamps[topic].append(msg.header.stamp.sec + msg.header.stamp.nanosec / 1e9)
        if hasattr(msg, 'data'):
            scalar[topic].append(msg.data)
        if topic == '/cmd_vel':
            commands.append([getattr(vector, key) for vector in (msg.linear, msg.angular)
                             for key in ('x', 'y', 'z')])
        if topic == '/rosout' and msg.level >= 30:
            warnings.append({'record_utc_sec': stamp / 1e9, 'node': msg.name,
                             'message': msg.msg})
    result = {'offline_only': True, 'bag': str(path), 'topics': {},
              'cmd_vel_observed_samples': len(commands),
              'cmd_vel_nonzero_samples': sum(any(v != 0 for v in c) for c in commands),
              'warnings': warnings}
    for topic, times in arrival.items():
        span = times[-1] - times[0]
        item = {'samples': len(times), 'first_record_utc_sec': times[0],
                'last_record_utc_sec': times[-1], 'observation_sec': span,
                'receive_hz': (len(times) - 1) / span if span > 0 else None}
        values = scalar.get(topic)
        if values:
            item.update(min=min(values), max=max(values),
                        unique_values=sorted(set(values)),
                        finite_samples=sum(math.isfinite(v) for v in values))
            if topic.startswith('/ultrasonic_'):
                item.update(raw_unit='mm', sentinel_minus_one=sum(v == -1 for v in values),
                            positive_samples=sum(math.isfinite(v) and v > 0 for v in values))
        header = stamps.get(topic)
        if header and len(header) > 1:
            dt = [b - a for a, b in zip(header, header[1:])]
            item.update(header_hz=(len(header) - 1) / (header[-1] - header[0])
                        if header[-1] > header[0] else None,
                        nonincreasing_stamps=sum(d <= 0 for d in dt),
                        max_header_interval_sec=max(dt),
                        median_receive_age_sec=statistics.median(t - s for t, s in zip(times, header)))
        result['topics'][topic] = item
    result['sonar_fault_source'] = (
        'ACCEPTED_TEL_SENTINELS_UPSTREAM_OF_ROS_WEB; exact ESP cause UNKNOWN'
        if all(result['topics'].get('/ultrasonic_' + c, {}).get('unique_values') == [-1.0]
               for c in ('left', 'center', 'right')) else 'UNVERIFIED')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bag', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.bag)
    with args.output.open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
    print(json.dumps({'samples': {t: s['samples'] for t, s in result['topics'].items()},
                      'cmd_vel_nonzero_samples': result['cmd_vel_nonzero_samples'],
                      'sonar_fault_source': result['sonar_fault_source']}, ensure_ascii=False))
