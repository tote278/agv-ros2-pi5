#!/usr/bin/env python3
"""Collect passive IMU statistics. This program never publishes motion commands."""
import argparse
import csv
from datetime import datetime, timezone
import math
from pathlib import Path
import re
import statistics
import time

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu


class Collector(Node):
    def __init__(self, duration):
        super().__init__('imu_stationary_report')
        self.duration = duration
        self.started = time.monotonic()
        self.receive_times = []
        self.stamps = []
        self.gyro = [[], [], []]
        self.accel = [[], [], []]
        self.accel_norm = []
        self.ages = []
        self.rows = []
        self.create_subscription(Imu, '/imu/data_raw', self.accept, 50)

    def accept(self, msg):
        now = self.get_clock().now().nanoseconds / 1e9
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec / 1e9
        received = time.monotonic()
        gyro = (msg.angular_velocity.x, msg.angular_velocity.y,
                msg.angular_velocity.z)
        accel = (msg.linear_acceleration.x, msg.linear_acceleration.y,
                 msg.linear_acceleration.z)
        norm = math.sqrt(sum(value * value for value in accel))
        age = now - stamp
        self.receive_times.append(received)
        self.stamps.append(stamp)
        for axis in range(3):
            self.gyro[axis].append(gyro[axis])
            self.accel[axis].append(accel[axis])
        self.accel_norm.append(norm)
        self.ages.append(age)
        self.rows.append((received - self.started, stamp, age,
                          *gyro, *accel, norm))

    @property
    def done(self):
        return time.monotonic() - self.started >= self.duration


def describe(label, values, unit):
    if not values:
        return f'{label}: NO DATA'
    mean = statistics.fmean(values)
    std = statistics.stdev(values) if len(values) > 1 else 0.0
    return (f'{label}: mean={mean:.8f} {unit}, std={std:.8f} {unit}, '
            f'peak-to-peak={max(values)-min(values):.8f} {unit}')


def unique_output_paths(output_dir, label):
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_label = re.sub(r'[^a-zA-Z0-9_-]+', '_', label).strip('_') or 'stationary'
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
    stem = f'imu_stationary_{safe_label}_{timestamp}'
    for suffix in ['', *[f'_{value:02d}' for value in range(1, 100)]]:
        csv_path = output_dir / f'{stem}{suffix}.csv'
        txt_path = output_dir / f'{stem}{suffix}.txt'
        if not csv_path.exists() and not txt_path.exists():
            return csv_path, txt_path
    raise RuntimeError('could not allocate a unique log filename')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=float, default=60.0)
    parser.add_argument('--label', default='stationary')
    parser.add_argument('--output-dir', type=Path, default=(
        Path(__file__).resolve().parents[3] / 'logs' / 'imu_tests'))
    args = parser.parse_args()
    if args.duration < 5:
        parser.error('--duration must be at least 5 seconds')

    print('PASSIVE IMU TEST - ROBOT MUST REMAIN STATIONARY')
    print(f'label={args.label} duration={args.duration:.1f}s topic=/imu/data_raw')
    rclpy.init()
    node = Collector(args.duration)
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.2)
    finally:
        node.destroy_node()
        rclpy.shutdown()

    count = len(node.gyro[2])
    elapsed = (node.receive_times[-1] - node.receive_times[0]) if count > 1 else 0.0
    intervals = [b - a for a, b in zip(node.stamps, node.stamps[1:]) if b > a]
    receive_intervals = [b - a for a, b in zip(
        node.receive_times, node.receive_times[1:]) if b > a]
    rate = (count - 1) / elapsed if elapsed > 0 else 0.0
    lines = [
        'PASSIVE IMU TEST - ROBOT REMAINED STATIONARY',
        f'label={args.label}',
        f'duration_requested={args.duration:.3f} s',
        f'samples={count}',
        f'effective_rate={rate:.6f} Hz',
    ]
    for axis, values in zip('xyz', node.gyro):
        lines.append(describe(f'gyro_{axis}', values, 'rad/s'))
    for axis, values in zip('xyz', node.accel):
        lines.append(describe(f'accel_{axis}', values, 'm/s^2'))
    lines.append(describe('accel_norm', node.accel_norm, 'm/s^2'))
    if intervals:
        lines.append(
            f'message_interval: mean={statistics.fmean(intervals):.8f} s, '
            f'std={statistics.stdev(intervals) if len(intervals)>1 else 0.0:.8f} s, '
            f'min={min(intervals):.8f} s, max={max(intervals):.8f} s')
    if receive_intervals:
        lines.append(
            f'receive_interval: mean={statistics.fmean(receive_intervals):.8f} s, '
            f'std={statistics.stdev(receive_intervals) if len(receive_intervals)>1 else 0.0:.8f} s, '
            f'min={min(receive_intervals):.8f} s, max={max(receive_intervals):.8f} s')
    if node.ages:
        lines.append(f'message_age: mean={statistics.fmean(node.ages):.8f} s, '
                     f'max={max(node.ages):.8f} s')
    lines.append('heading_std: N/A (orientation intentionally unavailable)')

    csv_path, txt_path = unique_output_paths(args.output_dir, args.label)
    with csv_path.open('x', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(('receive_elapsed_s', 'header_stamp_s', 'message_age_s',
                         'gyro_x_rad_s', 'gyro_y_rad_s', 'gyro_z_rad_s',
                         'accel_x_m_s2', 'accel_y_m_s2', 'accel_z_m_s2',
                         'accel_norm_m_s2'))
        writer.writerows(node.rows)
    with txt_path.open('x', encoding='utf-8', errors='strict') as handle:
        handle.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print(f'CSV={csv_path}')
    print(f'SUMMARY={txt_path}')
    if count < args.duration * 10:
        raise SystemExit('FAIL: insufficient IMU samples')


if __name__ == '__main__':
    main()
