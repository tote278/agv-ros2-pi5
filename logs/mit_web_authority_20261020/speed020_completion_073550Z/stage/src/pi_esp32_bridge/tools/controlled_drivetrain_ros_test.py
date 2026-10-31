#!/usr/bin/env python3
"""Short, fail-fast real-floor drivetrain validation through ROS cmd_vel."""

import math
import sys
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import Int32


def yaw_from_odom(msg):
    q = msg.pose.pose.orientation
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


def angle_delta(current, previous):
    return math.atan2(math.sin(current - previous), math.cos(current - previous))


class ControlledTest(Node):
    def __init__(self):
        super().__init__('controlled_drivetrain_ros_test')
        self.left = None
        self.right = None
        self.odom = None
        self.odom_times = []
        self.impossible_jump = False
        self.previous_left = None
        self.previous_right = None
        self.publisher = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Int32, '/encoder_left_raw', self.on_left, 10)
        self.create_subscription(Int32, '/encoder_right_raw', self.on_right, 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, 10)

    def on_left(self, msg):
        if self.previous_left is not None and abs(msg.data - self.previous_left) > 1000:
            self.impossible_jump = True
        self.previous_left = msg.data
        self.left = msg.data

    def on_right(self, msg):
        if self.previous_right is not None and abs(msg.data - self.previous_right) > 1000:
            self.impossible_jump = True
        self.previous_right = msg.data
        self.right = msg.data

    def on_odom(self, msg):
        self.odom = msg
        self.odom_times.append(time.monotonic())

    def spin_for(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=min(0.02, deadline - time.monotonic()))

    def publish(self, linear, angular):
        msg = Twist()
        msg.linear.x = linear
        msg.angular.z = angular
        self.publisher.publish(msg)

    def stop(self):
        for _ in range(10):
            self.publish(0.0, 0.0)
            self.spin_for(0.05)

    def snapshot(self):
        if self.left is None or self.right is None or self.odom is None:
            raise RuntimeError('missing encoder or odometry data')
        p = self.odom.pose.pose.position
        return (self.left, self.right, p.x, p.y, yaw_from_odom(self.odom))

    def run_step(self, name, linear, angular, duration, expected):
        self.stop()
        self.spin_for(0.4)
        start = self.snapshot()
        started = time.monotonic()
        while time.monotonic() - started < duration:
            self.publish(linear, angular)
            self.spin_for(0.05)
        self.stop()
        self.spin_for(0.4)
        coast = self.snapshot()
        self.spin_for(0.4)
        end = self.snapshot()

        dl = end[0] - start[0]
        dr = end[1] - start[1]
        dx = end[2] - start[2]
        dy = end[3] - start[3]
        dyaw = angle_delta(end[4], start[4])
        settle_dl = end[0] - coast[0]
        settle_dr = end[1] - coast[1]
        stopped = abs(settle_dl) <= 3 and abs(settle_dr) <= 3

        if expected == 'forward':
            sign_ok = dl > 0 and dr < 0 and dx > 0
        elif expected == 'reverse':
            sign_ok = dl < 0 and dr > 0 and dx < 0
        elif expected == 'left':
            sign_ok = dl < 0 and dr < 0 and dyaw > 0
        else:
            sign_ok = dl > 0 and dr > 0 and dyaw < 0

        passed = sign_ok and stopped and not self.impossible_jump
        print(
            'STEP,'
            f'name={name},duration_s={duration:.3f},'
            f'start_left={start[0]},start_right={start[1]},'
            f'end_left={end[0]},end_right={end[1]},'
            f'delta_left={dl},delta_right={dr},'
            f'dx={dx:.6f},dy={dy:.6f},dyaw_rad={dyaw:.6f},'
            f'dyaw_deg={math.degrees(dyaw):.3f},'
            f'settle_delta_left={settle_dl},settle_delta_right={settle_dr},'
            f'sign_ok={int(sign_ok)},stopped={int(stopped)},'
            f'impossible_jump={int(self.impossible_jump)},pass={int(passed)}',
            flush=True,
        )
        return passed


def main():
    rclpy.init()
    node = ControlledTest()
    steps = (
        ('FORWARD', 0.06, 0.0, 0.35, 'forward'),
        ('REVERSE', -0.06, 0.0, 0.35, 'reverse'),
        ('ROTATE_LEFT', 0.0, 0.30, 0.35, 'left'),
        ('ROTATE_RIGHT', 0.0, -0.30, 0.35, 'right'),
    )
    ok = True
    try:
        node.spin_for(1.0)
        for step in steps:
            if not node.run_step(*step):
                ok = False
                break
            node.spin_for(0.8)
        if len(node.odom_times) >= 2:
            elapsed = node.odom_times[-1] - node.odom_times[0]
            rate = (len(node.odom_times) - 1) / elapsed if elapsed > 0 else 0.0
        else:
            rate = 0.0
        print(f'SUMMARY,pass={int(ok)},odom_rate_hz={rate:.3f}', flush=True)
    finally:
        node.stop()
        node.destroy_node()
        rclpy.shutdown()
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())
