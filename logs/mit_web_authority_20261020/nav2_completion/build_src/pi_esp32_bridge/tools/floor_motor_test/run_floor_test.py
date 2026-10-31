#!/usr/bin/env python3
"""Publish one latched floor-test command and record its ROS odometry delta."""

import argparse
import json
import math
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import Bool, Float32


MODE_CODES = {
    'right_only_3000': 20.0,
    'left_only_3000': 21.0,
    'both_3000': 22.0,
    'encoder_500': 0.5,
    'encoder_1000': 1.0,
    'encoder_1500': 1.5,
    'pulse': 0.0,
    'distance': 5.0,
    'one_meter': 10.0,
}
COMMAND_SECONDS = {
    'right_only_3000': 3.15,
    'left_only_3000': 3.15,
    'both_3000': 3.15,
    'encoder_500': 0.65,
    'encoder_1000': 1.15,
    'encoder_1500': 1.65,
    'pulse': 0.95,
    'distance': 5.15,
    'one_meter': 13.15,
}


def yaw_from_quaternion(q):
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


def wrapped_delta(current, previous):
    return math.atan2(math.sin(current - previous), math.cos(current - previous))


class FloorTestRecorder(Node):
    def __init__(self):
        super().__init__('floor_test_recorder')
        self.publisher = self.create_publisher(Twist, '/cmd_vel', 10)
        self.odom = None
        self.safety = None
        self.left_rpm = 0.0
        self.right_rpm = 0.0
        self.path_distance = 0.0
        self.previous_path_xy = None
        self.create_subscription(Odometry, '/odom', self.odom_callback, 20)
        self.create_subscription(Bool, '/esp32_safety', self.safety_callback, 20)
        self.create_subscription(
            Float32, '/wheel_rpm_left', self.left_rpm_callback, 20
        )
        self.create_subscription(
            Float32, '/wheel_rpm_right', self.right_rpm_callback, 20
        )

    def odom_callback(self, msg):
        x = msg.pose.pose.position.x
        y = msg.pose.pose.position.y
        if self.previous_path_xy is not None:
            self.path_distance += math.hypot(
                x - self.previous_path_xy[0], y - self.previous_path_xy[1]
            )
        self.previous_path_xy = (x, y)
        self.odom = msg

    def safety_callback(self, msg):
        self.safety = bool(msg.data)

    def left_rpm_callback(self, msg):
        self.left_rpm = float(msg.data)

    def right_rpm_callback(self, msg):
        self.right_rpm = float(msg.data)

    def publish_command(self, linear, angular):
        msg = Twist()
        msg.linear.x = linear
        msg.angular.z = angular
        self.publisher.publish(msg)

    def spin_for(self, seconds, linear, angular, rate_hz=20.0):
        deadline = time.monotonic() + seconds
        period = 1.0 / rate_hz
        next_publish = 0.0
        rpm_samples = []
        while time.monotonic() < deadline:
            now = time.monotonic()
            if now >= next_publish:
                self.publish_command(linear, angular)
                next_publish = now + period
                rpm_samples.append((self.left_rpm, self.right_rpm))
            rclpy.spin_once(self, timeout_sec=min(0.01, max(0.0, deadline - now)))
        return rpm_samples


def pose_dict(msg):
    return {
        'x': msg.pose.pose.position.x,
        'y': msg.pose.pose.position.y,
        'yaw': yaw_from_quaternion(msg.pose.pose.orientation),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pwm', type=int, required=True, choices=(110,))
    parser.add_argument('--mode', required=True, choices=tuple(MODE_CODES))
    args = parser.parse_args()

    rclpy.init()
    node = FloorTestRecorder()
    try:
        wait_deadline = time.monotonic() + 3.0
        while node.odom is None and time.monotonic() < wait_deadline:
            rclpy.spin_once(node, timeout_sec=0.05)
        if node.odom is None:
            raise RuntimeError('No /odom sample received within 3 seconds')

        # Explicit zero first re-arms only a previously completed test. It can
        # never start motion.
        node.spin_for(0.30, 0.0, 0.0)
        start = pose_dict(node.odom)
        start_path = node.path_distance
        started_at = time.monotonic()
        rpm_samples = node.spin_for(
            COMMAND_SECONDS[args.mode],
            args.pwm / 1000.0,
            MODE_CODES[args.mode],
        )
        # Repeated zero commands provide an immediate stop and re-arm the
        # firmware only after its coast-settle result has been emitted.
        cooldown = 2.20 if args.mode.endswith('_3000') else 1.20
        node.spin_for(cooldown, 0.0, 0.0)
        elapsed = time.monotonic() - started_at
        final = pose_dict(node.odom)
        nonzero_left = [abs(left) for left, _ in rpm_samples if abs(left) > 0.01]
        nonzero_right = [abs(right) for _, right in rpm_samples if abs(right) > 0.01]
        result = {
            'mode': args.mode,
            'pwm': args.pwm,
            'command_elapsed_s': elapsed,
            'start': start,
            'final': final,
            'delta': {
                'x': final['x'] - start['x'],
                'y': final['y'] - start['y'],
                'yaw': wrapped_delta(final['yaw'], start['yaw']),
                'odom_path_distance': node.path_distance - start_path,
            },
            'mean_abs_sampled_rpm': {
                'left': sum(nonzero_left) / len(nonzero_left) if nonzero_left else 0.0,
                'right': sum(nonzero_right) / len(nonzero_right) if nonzero_right else 0.0,
            },
            'final_safety_stop': node.safety,
        }
        print(json.dumps(result, indent=2, sort_keys=True))
    finally:
        for _ in range(5):
            node.publish_command(0.0, 0.0)
            rclpy.spin_once(node, timeout_sec=0.03)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
