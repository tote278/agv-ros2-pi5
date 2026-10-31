#!/usr/bin/env python3
"""Observe an Odometry topic and print timing, motion and covariance quality."""

import argparse
from collections import Counter
import math
import statistics
import time

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data


def yaw_from_quaternion(q):
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


def wrapped_delta(current, previous):
    return math.atan2(math.sin(current - previous), math.cos(current - previous))


def summary(values):
    if not values:
        return "n/a"
    std = statistics.pstdev(values) if len(values) > 1 else 0.0
    return (
        f"min={min(values):.6f} mean={statistics.mean(values):.6f} "
        f"max={max(values):.6f} std={std:.6f}"
    )


class OdomCollector(Node):
    def __init__(self, topic):
        super().__init__('odom_quality_report')
        self.samples = []
        self.subscription = self.create_subscription(
            Odometry, topic, self.callback, qos_profile_sensor_data
        )

    def callback(self, msg):
        receive_ns = self.get_clock().now().nanoseconds
        stamp_ns = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec
        self.samples.append({
            'receive_ns': receive_ns,
            'stamp_ns': stamp_ns,
            'frame': msg.header.frame_id,
            'child': msg.child_frame_id,
            'x': msg.pose.pose.position.x,
            'y': msg.pose.pose.position.y,
            'yaw': yaw_from_quaternion(msg.pose.pose.orientation),
            'vx': msg.twist.twist.linear.x,
            'wz': msg.twist.twist.angular.z,
            'pose_cov': list(msg.pose.covariance),
            'twist_cov': list(msg.twist.covariance),
        })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--topic', default='/odom')
    parser.add_argument('--duration', type=float, default=10.0)
    args = parser.parse_args()
    if args.duration <= 0.0:
        parser.error('--duration must be positive')

    rclpy.init()
    node = OdomCollector(args.topic)
    deadline = time.monotonic() + args.duration
    try:
        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
    finally:
        samples = node.samples
        node.destroy_node()
        rclpy.shutdown()

    print(f"ODOM QUALITY REPORT: {args.topic}")
    print(f"observation_seconds={args.duration:.3f}")
    print(f"samples={len(samples)}")
    if len(samples) < 2:
        print('ERROR: fewer than two samples received')
        return 2

    stamp_dt = [
        (b['stamp_ns'] - a['stamp_ns']) / 1e9
        for a, b in zip(samples, samples[1:])
    ]
    receive_dt = [
        (b['receive_ns'] - a['receive_ns']) / 1e9
        for a, b in zip(samples, samples[1:])
    ]
    positive_stamp_dt = [value for value in stamp_dt if value > 0.0]
    stamp_span = (samples[-1]['stamp_ns'] - samples[0]['stamp_ns']) / 1e9
    receive_span = (samples[-1]['receive_ns'] - samples[0]['receive_ns']) / 1e9
    header_rate = (len(samples) - 1) / stamp_span if stamp_span > 0.0 else 0.0
    receive_rate = (len(samples) - 1) / receive_span if receive_span > 0.0 else 0.0
    timing_error_ms = [
        1000.0 * (receive - stamp)
        for receive, stamp in zip(receive_dt, stamp_dt)
    ]
    age_ms = [
        (sample['receive_ns'] - sample['stamp_ns']) / 1e6
        for sample in samples
    ]

    pose_steps = [
        math.hypot(b['x'] - a['x'], b['y'] - a['y'])
        for a, b in zip(samples, samples[1:])
    ]
    yaw_steps = [
        wrapped_delta(b['yaw'], a['yaw'])
        for a, b in zip(samples, samples[1:])
    ]

    print(f"frames={dict(Counter(s['frame'] for s in samples))}")
    print(f"child_frames={dict(Counter(s['child'] for s in samples))}")
    print(f"header_rate_hz={header_rate:.3f}")
    print(f"receive_rate_hz={receive_rate:.3f}")
    print(f"header_dt_s: {summary(positive_stamp_dt)}")
    print(f"receive_dt_s: {summary(receive_dt)}")
    print(f"timestamp_jitter_receive_minus_header_ms: {summary(timing_error_ms)}")
    print(f"message_age_ms: {summary(age_ms)}")
    print(f"zero_stamp_count={sum(s['stamp_ns'] == 0 for s in samples)}")
    print(f"future_stamp_count={sum(age < -50.0 for age in age_ms)}")
    print(f"stale_stamp_count_over_500ms={sum(age > 500.0 for age in age_ms)}")
    print(f"nonpositive_header_dt_count={sum(value <= 0.0 for value in stamp_dt)}")
    print(f"vx_mps: {summary([s['vx'] for s in samples])}")
    print(f"wz_radps: {summary([s['wz'] for s in samples])}")
    print(f"pose_step_m: {summary(pose_steps)}")
    print(f"max_abs_yaw_step_rad={max(abs(value) for value in yaw_steps):.6f}")
    print(f"yaw_discontinuity_over_pi_count={sum(abs(value) > math.pi for value in yaw_steps)}")

    pose_diag = [samples[0]['pose_cov'][index] for index in (0, 7, 14, 21, 28, 35)]
    twist_diag = [samples[0]['twist_cov'][index] for index in (0, 7, 14, 21, 28, 35)]
    pose_changed = any(s['pose_cov'] != samples[0]['pose_cov'] for s in samples[1:])
    twist_changed = any(s['twist_cov'] != samples[0]['twist_cov'] for s in samples[1:])
    print(f"pose_covariance_diagonal={pose_diag}")
    print(f"twist_covariance_diagonal={twist_diag}")
    print(f"pose_covariance_changed_during_report={pose_changed}")
    print(f"twist_covariance_changed_during_report={twist_changed}")
    print(f"pose_covariance_zero_diagonal_count={sum(value == 0.0 for value in pose_diag)}")
    print(f"twist_covariance_zero_diagonal_count={sum(value == 0.0 for value in twist_diag)}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
