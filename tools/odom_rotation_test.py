#!/usr/bin/env python3
"""Measure encoder-odometry closure during a user-driven near-360-degree turn."""

import math
import threading
import time

import rclpy
from nav_msgs.msg import Odometry
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data


def yaw_from_quaternion(q):
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


def wrapped_delta(current, previous):
    return math.atan2(math.sin(current - previous), math.cos(current - previous))


class RotationObserver(Node):
    def __init__(self):
        super().__init__('odom_rotation_test')
        self.lock = threading.Lock()
        self.latest = None
        self.active = False
        self.initial = None
        self.previous_yaw = None
        self.accumulated = 0.0
        self.samples = 0
        self.subscription = self.create_subscription(
            Odometry, '/odom', self.callback, qos_profile_sensor_data
        )

    def callback(self, msg):
        yaw = yaw_from_quaternion(msg.pose.pose.orientation)
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec / 1e9
        with self.lock:
            self.latest = (yaw, stamp)
            if self.active:
                if self.previous_yaw is not None:
                    self.accumulated += wrapped_delta(yaw, self.previous_yaw)
                self.previous_yaw = yaw
                self.samples += 1

    def begin(self):
        with self.lock:
            if self.latest is None:
                raise RuntimeError('no /odom sample')
            self.initial = self.latest
            self.previous_yaw = self.latest[0]
            self.accumulated = 0.0
            self.samples = 0
            self.active = True

    def finish(self):
        with self.lock:
            self.active = False
            return self.initial, self.latest, self.accumulated, self.samples


def main():
    print('ODOM ROTATION TEST — OBSERVER ONLY')
    print('This tool never publishes /cmd_vel and never moves the robot.')
    print('The USER must rotate the robot manually and stop it before finishing.')
    rclpy.init()
    node = RotationObserver()
    executor = SingleThreadedExecutor()
    executor.add_node(node)
    thread = threading.Thread(target=executor.spin, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            with node.lock:
                if node.latest is not None:
                    break
            time.sleep(0.05)
        else:
            print('ERROR: no /odom sample received within 10 seconds')
            return 2

        input('Robot must be stopped. Press Enter to mark INITIAL yaw... ')
        node.begin()
        print('Recording. USER: rotate close to one full turn, then stop.')
        input('After the robot is fully stopped, press Enter to mark FINAL yaw... ')
        initial, final, accumulated, samples = node.finish()
        if final is None or initial is None:
            print('ERROR: missing odometry endpoints')
            return 2

        initial_yaw, initial_stamp = initial
        final_yaw, final_stamp = final
        closure = wrapped_delta(final_yaw, initial_yaw)
        direction = 1.0 if accumulated >= 0.0 else -1.0
        target = direction * 2.0 * math.pi
        accumulated_error = accumulated - target
        print('\nROTATION RESULT')
        print(f'samples={samples}')
        print(f'duration_s={final_stamp - initial_stamp:.3f}')
        print(f'initial_yaw_rad={initial_yaw:.6f} deg={math.degrees(initial_yaw):.3f}')
        print(f'final_yaw_rad={final_yaw:.6f} deg={math.degrees(final_yaw):.3f}')
        print(f'estimated_accumulated_rotation_rad={accumulated:.6f} deg={math.degrees(accumulated):.3f}')
        print(f'closure_error_rad={closure:.6f} deg={math.degrees(closure):.3f}')
        print(f'error_vs_one_full_turn_rad={accumulated_error:.6f} deg={math.degrees(accumulated_error):.3f}')
        print('drift_deg equals closure error after a physically complete 360-degree turn.')
        return 0
    except (EOFError, KeyboardInterrupt):
        print('\nCancelled; no command was sent.')
        return 130
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown()
        thread.join(timeout=1.0)


if __name__ == '__main__':
    raise SystemExit(main())
