#!/usr/bin/env python3
"""Passive runtime checks for the experimental EKF-owned mapping mode."""

import argparse
from collections import defaultdict
import math
import sys
import time

from command_topology import CommandMonitor
import rclpy
from geometry_msgs.msg import PolygonStamped
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from rclpy.time import Time
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import Bool, Float32, Int32
from tf2_ros import Buffer, TransformException, TransformListener
from tf2_msgs.msg import TFMessage
from visualization_msgs.msg import MarkerArray


TOPICS = {
    '/odom': (Odometry, 15.0, 25.0),
    '/scan': (LaserScan, 7.0, 13.0),
    '/scan_filtered': (LaserScan, 7.0, 13.0),
    '/imu/data_raw': (Imu, 15.0, 25.0),
    '/odometry/filtered': (Odometry, 15.0, 25.0),
    '/map': (OccupancyGrid, 0.20, 1.20),
    '/agv_heading_markers': (MarkerArray, 3.0, 7.0),
}


def full_node_name(endpoint):
    namespace = endpoint.node_namespace.rstrip('/')
    return f'{namespace}/{endpoint.node_name}' if namespace else f'/{endpoint.node_name}'


class PreflightNode(Node):
    def __init__(self):
        super().__init__('agv_mapping_preflight')
        self.command_monitor = CommandMonitor(self)
        self.arrivals = defaultdict(list)
        self.stamps = defaultdict(list)
        self.rpm_samples = {'left': [], 'right': []}
        self.encoder_samples = {'left': [], 'right': []}
        self.safety_stop = None
        self.heading_ok = False
        self.chassis_ok = False
        self.chassis_detail = 'no message'
        self.dynamic_tf_pairs = set()
        self.static_tf_pairs = set()

        sensor_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )
        regular_qos = QoSProfile(depth=20)
        map_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        tf_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )
        for topic, (message_type, _minimum, _maximum) in TOPICS.items():
            if topic == '/map':
                qos = map_qos
            elif topic in ('/scan', '/scan_filtered', '/imu/data_raw'):
                qos = sensor_qos
            else:
                qos = regular_qos
            self.create_subscription(
                message_type,
                topic,
                lambda message, name=topic: self.record(name, message),
                qos,
            )
        self.create_subscription(
            Float32, '/wheel_rpm_left',
            lambda message: self.set_rpm('left', message), regular_qos
        )
        self.create_subscription(
            Float32, '/wheel_rpm_right',
            lambda message: self.set_rpm('right', message), regular_qos
        )
        self.create_subscription(
            Bool, '/esp32_safety', self.set_safety, regular_qos
        )
        self.create_subscription(
            Int32, '/encoder_left_raw',
            lambda message: self.set_encoder('left', message), regular_qos
        )
        self.create_subscription(
            Int32, '/encoder_right_raw',
            lambda message: self.set_encoder('right', message), regular_qos
        )
        self.create_subscription(
            PolygonStamped, '/chassis_outline', self.check_chassis, regular_qos
        )
        self.create_subscription(
            TFMessage, '/tf',
            lambda message: self.record_tf(message, False), tf_qos
        )
        self.create_subscription(
            TFMessage, '/tf_static',
            lambda message: self.record_tf(message, True), map_qos
        )
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

    def record(self, topic, message):
        self.arrivals[topic].append(time.monotonic())
        header = getattr(message, 'header', None)
        if header is not None:
            stamp = header.stamp.sec + header.stamp.nanosec * 1e-9
            self.stamps[topic].append(stamp)
        if topic == '/agv_heading_markers':
            ids = {marker.id for marker in message.markers}
            self.heading_ok = (
                {0, 1, 3}.issubset(ids)
                and bool(message.markers)
                and all(marker.header.frame_id == 'map' for marker in message.markers)
            )

    def set_rpm(self, side, message):
        self.rpm_samples[side].append(float(message.data))

    def set_safety(self, message):
        self.safety_stop = bool(message.data)

    def set_encoder(self, side, message):
        self.encoder_samples[side].append(int(message.data))

    def check_chassis(self, message):
        expected = [
            (0.07, 0.13), (0.07, -0.13),
            (-0.07, -0.13), (-0.07, 0.13),
        ]
        actual = [(point.x, point.y) for point in message.polygon.points]
        self.chassis_ok = (
            message.header.frame_id == 'base_link'
            and len(actual) == 4
            and all(
                math.isclose(ax, ex, abs_tol=1e-4)
                and math.isclose(ay, ey, abs_tol=1e-4)
                for (ax, ay), (ex, ey) in zip(actual, expected)
            )
        )
        self.chassis_detail = (
            f'frame={message.header.frame_id}, points={actual}'
        )

    def record_tf(self, message, is_static):
        destination = self.static_tf_pairs if is_static else self.dynamic_tf_pairs
        for transform in message.transforms:
            parent = transform.header.frame_id.lstrip('/')
            child = transform.child_frame_id.lstrip('/')
            destination.add((parent, child))


class Results:
    def __init__(self):
        self.failures = []

    def passed(self, text):
        print(f'[PASS] {text}')

    def info(self, text):
        print(f'[INFO] {text}')

    def fail(self, text):
        self.failures.append(text)
        print(f'[FAIL] {text}')


def message_rate(arrivals):
    if len(arrivals) < 2 or arrivals[-1] <= arrivals[0]:
        return 0.0
    return (len(arrivals) - 1) / (arrivals[-1] - arrivals[0])


def check_rates_and_stamps(node, results):
    ros_now = node.get_clock().now().nanoseconds * 1e-9
    for topic, (_message_type, minimum, maximum) in TOPICS.items():
        arrivals = node.arrivals[topic]
        rate = message_rate(arrivals)
        if minimum <= rate <= maximum:
            results.passed(
                f'{topic}: {rate:.3f} Hz ({len(arrivals)} samples)'
            )
        else:
            results.fail(
                f'{topic}: {rate:.3f} Hz outside {minimum:.2f}..{maximum:.2f}'
            )

        if topic == '/agv_heading_markers':
            continue
        stamps = node.stamps[topic]
        if not stamps or any(stamp <= 0.0 for stamp in stamps):
            results.fail(f'{topic}: missing or zero header timestamp')
            continue
        backwards = sum(
            current <= previous
            for previous, current in zip(stamps, stamps[1:])
        )
        latest_age = ros_now - stamps[-1]
        if backwards:
            results.fail(f'{topic}: {backwards} non-increasing timestamps')
        elif latest_age < -0.25:
            results.fail(f'{topic}: timestamp is {-latest_age:.3f} s in future')
        elif latest_age > (5.0 if topic == '/map' else 1.0):
            results.fail(f'{topic}: latest timestamp is stale by {latest_age:.3f} s')
        else:
            results.passed(
                f'{topic}: timestamps increasing, latest age {latest_age:.3f} s'
            )


def check_graph(node, results):
    names = {f'/{name}' for name in node.get_node_names()}
    if '/slam_toolbox' in names:
        results.passed('slam_toolbox node exists')
    else:
        results.fail('slam_toolbox node missing')
    forbidden = {
        '/amcl', '/map_server', '/planner_server', '/controller_server',
        '/bt_navigator', '/behavior_server',
    }
    active_forbidden = sorted(names & forbidden)
    if active_forbidden:
        results.fail(f'localization/Nav2 nodes present: {active_forbidden}')
    else:
        results.passed('Nav2 and AMCL nodes are OFF')

    expected_counts = {
        '/odom': 1,
        '/odometry/filtered': 1,
        '/map': 1,
        '/agv_heading_markers': 1,
    }
    for topic, expected in expected_counts.items():
        count = len(node.get_publishers_info_by_topic(topic))
        if count == expected:
            results.passed(f'{topic}: publisher count {count}')
        else:
            results.fail(f'{topic}: publisher count {count}, expected {expected}')

    command_errors = node.command_monitor.errors()
    if command_errors:
        for error in command_errors:results.fail('Command ownership: '+error)
    else:results.passed('/cmd_vel sole arbiter owner; disarmed/stationary graph and Bridge boundary verified')

    tf_publishers = {
        full_node_name(endpoint)
        for endpoint in node.get_publishers_info_by_topic('/tf')
    }
    if tf_publishers == {'/ekf_filter_node', '/slam_toolbox'}:
        results.passed(
            '/tf publishers exactly EKF (odom) and slam_toolbox (map)'
        )
    else:
        results.fail(f'unexpected /tf publisher set: {sorted(tf_publishers)}')
    static_publishers = node.get_publishers_info_by_topic('/tf_static')
    if len(static_publishers) == 1:
        results.passed('/tf_static publisher count 1')
    else:
        results.fail(
            f'/tf_static publisher count {len(static_publishers)}, expected 1'
        )


def check_transforms(node, results):
    checks = (
        ('map', 'odom'),
        ('odom', 'base_link'),
        ('base_link', 'laser'),
    )
    for target, source in checks:
        try:
            transform = node.tf_buffer.lookup_transform(
                target, source, Time(), timeout=Duration(seconds=1.0)
            )
            results.passed(f'TF {target} -> {source} exists')
            if target == 'base_link' and source == 'laser':
                z_value = transform.transform.translation.z
                if math.isclose(z_value, 0.15, abs_tol=1e-4):
                    results.passed('base_link -> laser z=0.150 m')
                else:
                    results.fail(
                        f'base_link -> laser z={z_value:.4f} m, expected 0.150'
                    )
        except TransformException as error:
            results.fail(f'TF {target} -> {source} unavailable: {error}')
    expected_dynamic = {('map', 'odom'), ('odom', 'base_link')}
    if node.dynamic_tf_pairs == expected_dynamic:
        results.passed(
            'dynamic TF pairs exactly map->odom and odom->base_link'
        )
    else:
        results.fail(
            f'dynamic TF pairs {sorted(node.dynamic_tf_pairs)}, expected '
            f'{sorted(expected_dynamic)}'
        )
    expected_static = {('base_link', 'laser')}
    if node.static_tf_pairs == expected_static:
        results.passed('static TF pair exactly base_link->laser')
    else:
        results.fail(
            f'static TF pairs {sorted(node.static_tf_pairs)}, expected '
            f'{sorted(expected_static)}'
        )


def check_stationary_and_visuals(node, results):
    if node.safety_stop is None:
        results.fail('/esp32_safety has no sample')
    elif node.safety_stop:
        results.passed(
            '/esp32_safety reports watchdog STOP while idle (expected)'
        )
    else:
        cmd_publishers = len(node.get_publishers_info_by_topic('/cmd_vel'))
        if cmd_publishers == 0:
            results.fail(
                '/esp32_safety is not STOP despite zero /cmd_vel publishers'
            )
        else:
            results.info('/esp32_safety reports command-active state')
    if any(not values for values in node.rpm_samples.values()):
        results.fail('wheel RPM telemetry incomplete')
    else:
        maximum = max(
            abs(value)
            for values in node.rpm_samples.values()
            for value in values
        )
        left_latest = node.rpm_samples['left'][-1]
        right_latest = node.rpm_samples['right'][-1]
        if maximum <= 1.0:
            results.passed(
                f'wheel RPM idle: L={left_latest:.2f}, '
                f'R={right_latest:.2f}, max_abs={maximum:.2f}'
            )
        else:
            results.fail(
                f'wheel RPM is not idle/noise-free: L={left_latest:.2f}, '
                f'R={right_latest:.2f}, max_abs={maximum:.2f}'
            )
    results.info(
        'PWM is not exposed as a ROS topic; idle gate uses zero /cmd_vel '
        'publishers plus wheel RPM telemetry'
    )
    if any(not values for values in node.encoder_samples.values()):
        results.fail('raw encoder telemetry incomplete')
    else:
        spans = {
            side: max(values) - min(values)
            for side, values in node.encoder_samples.items()
        }
        if max(spans.values()) <= 5:
            results.passed(
                f'raw encoders stationary: span L={spans["left"]}, '
                f'R={spans["right"]} ticks'
            )
        else:
            results.fail(
                f'raw encoders changed while preflight expects stationary: '
                f'span L={spans["left"]}, R={spans["right"]} ticks'
            )
    if node.chassis_ok:
        results.passed('/chassis_outline: base_link, X +/-0.07, Y +/-0.13')
    else:
        results.fail(f'/chassis_outline invalid: {node.chassis_detail}')
    if node.heading_ok:
        results.passed('/agv_heading_markers uses map frame with X/Y/text markers')
    else:
        results.fail('/agv_heading_markers missing or malformed')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=float, default=12.0)
    args = parser.parse_args()
    if args.duration < 8.0:
        parser.error('--duration must be at least 8 seconds')

    rclpy.init()
    node = PreflightNode()
    results = Results()
    deadline = time.monotonic() + args.duration
    try:
        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
        check_rates_and_stamps(node, results)
        check_graph(node, results)
        check_transforms(node, results)
        check_stationary_and_visuals(node, results)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    if results.failures:
        print('\nMAPPING PREFLIGHT: FAIL')
        for failure in results.failures:
            print(f'  - {failure}')
        return 1
    print('\nMAPPING PREFLIGHT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
