#!/usr/bin/env python3
"""Analyze wheel, filtered odometry, and integrated gyro from a rosbag2 test."""
import argparse
import math
from pathlib import Path
import re

import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message


def stamp(message):
    return message.header.stamp.sec + message.header.stamp.nanosec * 1e-9


def yaw_from_quaternion(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def wrapped_delta(current, previous):
    return math.atan2(math.sin(current - previous), math.cos(current - previous))


def odom_result(messages):
    if len(messages) < 2:
        return None
    first, last = messages[0], messages[-1]
    x0, y0 = first.pose.pose.position.x, first.pose.pose.position.y
    x1, y1 = last.pose.pose.position.x, last.pose.pose.position.y
    yaws = [yaw_from_quaternion(message.pose.pose.orientation) for message in messages]
    accumulated_yaw = sum(wrapped_delta(b, a) for a, b in zip(yaws, yaws[1:]))
    path = sum(math.hypot(
        b.pose.pose.position.x - a.pose.pose.position.x,
        b.pose.pose.position.y - a.pose.pose.position.y)
        for a, b in zip(messages, messages[1:]))
    return {
        'count': len(messages), 'start_x': x0, 'start_y': y0,
        'start_yaw': yaws[0], 'end_x': x1, 'end_y': y1,
        'end_yaw': yaws[-1], 'dx': x1 - x0, 'dy': y1 - y0,
        'distance': math.hypot(x1 - x0, y1 - y0),
        'path_length': path, 'delta_yaw': accumulated_yaw,
        'duration': stamp(last) - stamp(first),
    }


def integrate_gyro(messages):
    if len(messages) < 2:
        return None
    total = 0.0
    accepted = 0
    for first, second in zip(messages, messages[1:]):
        dt = stamp(second) - stamp(first)
        if dt <= 0.0:
            continue
        total += 0.5 * (first.angular_velocity.z + second.angular_velocity.z) * dt
        accepted += 1
    return {
        'count': len(messages), 'intervals': accepted, 'yaw': total,
        'duration': stamp(messages[-1]) - stamp(messages[0]),
    }


def radians_degrees(value):
    return f'{value:.8f} rad ({math.degrees(value):.4f} deg)'


def infer_test_name(path, explicit):
    if explicit:
        return explicit
    match = re.match(r'^\d{8}_\d{6}_(.+?)(?:_\d{2})?$', path.name)
    return match.group(1) if match else path.name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bag', type=Path)
    parser.add_argument('--test-name')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    bag = args.bag.resolve()
    if not (bag / 'metadata.yaml').is_file():
        parser.error(f'not a rosbag2 directory: {bag}')

    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(bag), storage_id=''),
                rosbag2_py.ConverterOptions('', ''))
    topic_types = {item.name: item.type for item in reader.get_all_topics_and_types()}
    required = {'/odom', '/odometry/filtered', '/imu/data_raw'}
    missing = required - topic_types.keys()
    if missing:
        raise SystemExit(f'Missing required bag topics: {sorted(missing)}')
    message_types = {name: get_message(type_name)
                     for name, type_name in topic_types.items()}
    samples = {name: [] for name in required}
    while reader.has_next():
        topic, serialized, _ = reader.read_next()
        if topic in samples:
            samples[topic].append(deserialize_message(serialized,
                                                       message_types[topic]))

    wheel = odom_result(samples['/odom'])
    filtered = odom_result(samples['/odometry/filtered'])
    gyro = integrate_gyro(samples['/imu/data_raw'])
    if not wheel or not filtered or not gyro:
        raise SystemExit('Insufficient messages for analysis')
    test_name = infer_test_name(bag, args.test_name)
    lines = [
        f'MOTION TEST: {test_name}',
        f'BAG: {bag}',
        'ROBOT MOVEMENT SOURCE: USER MANUAL TELEOP',
        '',
    ]
    for label, result in [('WHEEL /odom', wheel),
                          ('FILTERED /odometry/filtered', filtered)]:
        lines.extend([
            label,
            f"  samples={result['count']} duration={result['duration']:.6f} s",
            f"  start x={result['start_x']:.6f} y={result['start_y']:.6f} "
            f"yaw={radians_degrees(result['start_yaw'])}",
            f"  end   x={result['end_x']:.6f} y={result['end_y']:.6f} "
            f"yaw={radians_degrees(result['end_yaw'])}",
            f"  delta x={result['dx']:.6f} y={result['dy']:.6f}",
            f"  displacement={result['distance']:.6f} m "
            f"path_length={result['path_length']:.6f} m",
            f"  accumulated_yaw={radians_degrees(result['delta_yaw'])}",
            '',
        ])
    lines.extend([
        'IMU /imu/data_raw',
        f"  samples={gyro['count']} intervals={gyro['intervals']} "
        f"duration={gyro['duration']:.6f} s",
        f"  integrated_gyro_z_yaw={radians_degrees(gyro['yaw'])}",
        '',
        f"wheel_yaw={radians_degrees(wheel['delta_yaw'])}",
        f"filtered_yaw={radians_degrees(filtered['delta_yaw'])}",
        f"integrated_gyro_yaw={radians_degrees(gyro['yaw'])}",
    ])
    nominal_degrees = {'turn_90': 90.0, 'turn_180': 180.0,
                       'turn_360': 360.0}.get(test_name)
    if nominal_degrees is not None:
        nominal = math.radians(nominal_degrees)
        lines.extend([
            '',
            'MANUAL TURN NOMINAL REFERENCE — NOT GROUND TRUTH',
            f'nominal={nominal:.8f} rad ({nominal_degrees:.1f} deg)',
            f"wheel magnitude error={math.degrees(abs(wheel['delta_yaw'])-nominal):.4f} deg",
            f"filtered magnitude error={math.degrees(abs(filtered['delta_yaw'])-nominal):.4f} deg",
            f"gyro magnitude error={math.degrees(abs(gyro['yaw'])-nominal):.4f} deg",
        ])
    output = args.output.resolve() if args.output else bag / 'analysis.txt'
    if output.exists():
        raise SystemExit(f'REFUSING TO OVERWRITE: {output}')
    text = '\n'.join(lines) + '\n'
    output.write_text(text, encoding='utf-8')
    print(text, end='')
    print(f'ANALYSIS={output}')


if __name__ == '__main__':
    main()
