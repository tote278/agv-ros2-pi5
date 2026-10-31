#!/usr/bin/env python3
"""Passive readiness checks for TOTE AGV localization/Nav2 mode."""

from __future__ import annotations

import argparse
from collections import defaultdict
import importlib.util
import math
from pathlib import Path
import sys
import time

from command_topology import CommandMonitor
import rclpy
from geometry_msgs.msg import Twist
from lifecycle_msgs.srv import GetState
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import Bool, Float32, Int32
from tf2_msgs.msg import TFMessage
from tf2_ros import Buffer, TransformException, TransformListener


WORKSPACE = Path(__file__).resolve().parents[1]
MAP_TOOL = WORKSPACE / "tools" / "map_selection.py"
LIFECYCLE_NODES = (
    "map_server", "amcl", "planner_server", "controller_server",
    "behavior_server", "bt_navigator", "smoother_server", "velocity_smoother",
)


def load_map_module():
    spec = importlib.util.spec_from_file_location("agv_map_selection", MAP_TOOL)
    if spec is None or spec.loader is None:
        raise RuntimeError("map selection helper cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def full_node_name(endpoint) -> str:
    namespace = endpoint.node_namespace.rstrip("/")
    return f"{namespace}/{endpoint.node_name}" if namespace else f"/{endpoint.node_name}"


class NavCheck(Node):
    def __init__(self):
        super().__init__("agv_nav_preflight")
        self.command_monitor = CommandMonitor(self)
        self.arrivals = defaultdict(list)
        self.stamps = defaultdict(list)
        self.pwm = {"left": [], "right": []}
        self.rpm = {"left": [], "right": []}
        self.safety = None
        self.cmd_samples = []
        self.dynamic_pairs = set()
        self.static_pairs = set()
        best_effort = QoSProfile(
            history=HistoryPolicy.KEEP_LAST, depth=30,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )
        regular = QoSProfile(depth=30)
        latched = QoSProfile(
            history=HistoryPolicy.KEEP_LAST, depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        for topic, message_type, qos in (
            ("/odom", Odometry, regular),
            ("/scan", LaserScan, best_effort),
            ("/imu/data_raw", Imu, best_effort),
            ("/map", OccupancyGrid, latched),
        ):
            self.create_subscription(
                message_type, topic,
                lambda message, name=topic: self.record(name, message), qos)
        self.create_subscription(Twist, "/cmd_vel", self.cmd, regular)
        self.create_subscription(Int32, "/motor_pwm_left", lambda m: self.pwm["left"].append(int(m.data)), regular)
        self.create_subscription(Int32, "/motor_pwm_right", lambda m: self.pwm["right"].append(int(m.data)), regular)
        self.create_subscription(Float32, "/wheel_rpm_left", lambda m: self.rpm["left"].append(float(m.data)), regular)
        self.create_subscription(Float32, "/wheel_rpm_right", lambda m: self.rpm["right"].append(float(m.data)), regular)
        self.create_subscription(Bool, "/esp32_safety", lambda m: setattr(self, "safety", bool(m.data)), regular)
        self.create_subscription(TFMessage, "/tf", lambda m: self.tf(m, False), regular)
        self.create_subscription(TFMessage, "/tf_static", lambda m: self.tf(m, True), latched)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

    def record(self, topic, message):
        self.arrivals[topic].append(time.monotonic())
        stamp = message.header.stamp.sec + message.header.stamp.nanosec * 1e-9
        self.stamps[topic].append(stamp)

    def cmd(self, message):
        self.cmd_samples.append((float(message.linear.x), float(message.angular.z)))

    def tf(self, message, static):
        destination = self.static_pairs if static else self.dynamic_pairs
        for transform in message.transforms:
            destination.add((transform.header.frame_id.lstrip("/"), transform.child_frame_id.lstrip("/")))

    def lifecycle_state(self, name: str) -> str:
        client = self.create_client(GetState, f"/{name}/get_state")
        if not client.wait_for_service(timeout_sec=0.5):
            return "service unavailable"
        future = client.call_async(GetState.Request())
        rclpy.spin_until_future_complete(self, future, timeout_sec=1.0)
        if not future.done() or future.result() is None:
            return "no response"
        return str(future.result().current_state.label)


def rate(samples) -> float:
    if len(samples) < 2 or samples[-1] <= samples[0]:
        return 0.0
    return (len(samples) - 1) / (samples[-1] - samples[0])


class Report:
    def __init__(self):
        self.failures = []

    def ok(self, text):
        print(f"[PASS] {text}")

    def info(self, text):
        print(f"[INFO] {text}")

    def fail(self, text):
        self.failures.append(text)
        print(f"[FAIL] {text}")


def inspect_map(report: Report, explicit_map: str | None):
    module = load_map_module()
    try:
        info = module.inspect_map(explicit_map) if explicit_map else module.selected_info()
        source = "passive test override" if explicit_map else "selected final map"
        report.ok(f"{source}: {info['yaml']}")
        report.info(f"map image={info['image']}, {info['width']}x{info['height']} @ {info['resolution']} m")
        return info
    except Exception as error:
        report.fail(str(error))
        return None


def check_runtime(node: NavCheck, report: Report, require_localized: bool):
    names = {f"/{name}" for name in node.get_node_names()}
    if "/slam_toolbox" in names:
        report.fail("slam_toolbox is running in navigation mode")
    else:
        report.ok("slam_toolbox mapping node is OFF")
    if "/ekf_filter_node" in names:
        report.ok("EKF owns odom -> base_link; Bridge TF remains OFF")
    else:
        report.fail("EKF owner missing in V3.2 navigation core")
    localized = True
    try:
        node.tf_buffer.lookup_transform("map", "base_link", Time(), timeout=Duration(seconds=0.5))
    except TransformException:
        localized = False
    for name in LIFECYCLE_NODES:
        state = node.lifecycle_state(name)
        if name in ("map_server", "amcl") or localized:
            (report.ok if state == "active" else report.fail)(f"{name}: {state}")
        elif state in ("unconfigured", "inactive"):
            report.info(f"{name}: {state} (waiting for AMCL initial pose)")
        else:
            report.fail(f"{name}: {state}")

    limits = {
        "/odom": (15.0, 25.0),
        "/scan": (7.0, 13.0),
        "/imu/data_raw": (15.0, 25.0),
    }
    ros_now = node.get_clock().now().nanoseconds * 1e-9
    for topic, (minimum, maximum) in limits.items():
        measured = rate(node.arrivals[topic])
        if minimum <= measured <= maximum:
            report.ok(f"{topic}: {measured:.2f} Hz")
        else:
            report.fail(f"{topic}: {measured:.2f} Hz, expected {minimum:.0f}..{maximum:.0f}")
        stamps = node.stamps[topic]
        if stamps and all(now > before for before, now in zip(stamps, stamps[1:])):
            age = ros_now - stamps[-1]
            if -0.25 <= age <= 1.0:
                report.ok(f"{topic}: timestamps increasing, age={age:.3f}s")
            else:
                report.fail(f"{topic}: timestamp age={age:.3f}s")
        else:
            report.fail(f"{topic}: missing/non-increasing timestamps")
    if node.arrivals["/map"]:
        report.ok("/map OccupancyGrid received from map_server")
    else:
        report.fail("/map OccupancyGrid not received")

    topic_publishers = {
        topic: len(node.get_publishers_info_by_topic(topic))
        for topic in ("/odom", "/scan", "/map")
    }
    for topic, count in topic_publishers.items():
        (report.ok if count == 1 else report.fail)(f"{topic}: publisher count {count}, expected 1")

    tf_nodes = {full_node_name(item) for item in node.get_publishers_info_by_topic("/tf")}
    if tf_nodes == {"/amcl", "/ekf_filter_node"}:
        report.ok("/tf publishers exactly AMCL and EKF")
    else:
        report.fail(f"unexpected /tf publishers: {sorted(tf_nodes)}")
    static_nodes = {full_node_name(item) for item in node.get_publishers_info_by_topic("/tf_static")}
    if len(static_nodes) == 1 and next(iter(static_nodes)).startswith("/static_transform_publisher"):
        report.ok("/tf_static publisher exactly base_link -> laser publisher")
    else:
        report.fail(f"unexpected /tf_static publishers: {sorted(static_nodes)}")

    for target, source in (("odom", "base_link"), ("base_link", "laser")):
        try:
            transform = node.tf_buffer.lookup_transform(target, source, Time(), timeout=Duration(seconds=1.0))
            report.ok(f"TF {target} -> {source} exists")
            if (target, source) == ("base_link", "laser"):
                z = transform.transform.translation.z
                (report.ok if math.isclose(z, 0.15, abs_tol=1e-4) else report.fail)(f"base_link -> laser z={z:.3f} m")
        except TransformException as error:
            report.fail(f"TF {target} -> {source}: {error}")
    try:
        node.tf_buffer.lookup_transform("map", "base_link", Time(), timeout=Duration(seconds=0.5))
        report.ok("LOCALIZATION: map -> base_link exists")
    except TransformException:
        localized = False
        if require_localized:
            report.fail("LOCALIZATION: initial pose/converged map -> base_link is missing")
        else:
            report.info("LOCALIZATION: WAITING_FOR_INITIAL_POSE (expected before RViz 2D Pose Estimate)")

    nonzero = [(linear, angular) for linear, angular in node.cmd_samples if abs(linear) > 1e-4 or abs(angular) > 1e-4]
    if nonzero:
        report.fail(f"non-zero /cmd_vel observed ({len(nonzero)} samples)")
    else:
        report.ok('/cmd_vel: no non-zero samples observed')
    # TF lookups above block this single executor; refresh passive evidence
    # before applying the original .3s/.5s freshness predicates.
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=.02)
        now = time.monotonic()
        if (node.command_monitor.status is not None and node.command_monitor.driver is not None
                and 0 <= now-node.command_monitor.status_at <= .3
                and 0 <= now-node.command_monitor.driver_at <= .5):
            break
    for error in node.command_monitor.errors(allow_armed_nav_idle=require_localized):report.fail('Command ownership: '+error)
    if all(node.pwm.values()):
        latest = (node.pwm["left"][-1], node.pwm["right"][-1])
        (report.ok if latest == (0, 0) else report.fail)(f"motor PWM L/R={latest[0]}/{latest[1]}")
    else:
        report.fail("motor PWM telemetry missing")
    if all(node.rpm.values()):
        maximum = max(abs(value) for side in node.rpm.values() for value in side)
        (report.ok if maximum <= 1.0 else report.fail)(f"wheel RPM max abs={maximum:.2f}")
    else:
        report.fail("wheel RPM telemetry missing")
    return localized


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=8.0)
    parser.add_argument("--map", help="passive test override; does not select/promote this map")
    parser.add_argument("--require-localized", action="store_true")
    args = parser.parse_args()
    if args.duration < 5.0:
        parser.error("--duration must be at least 5 seconds")
    report = Report()
    inspect_map(report, args.map)
    rclpy.init()
    node = NavCheck()
    try:
        deadline = time.monotonic() + args.duration
        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
        localized = check_runtime(node, report, args.require_localized)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    if report.failures:
        print("\nNAV PREFLIGHT: FAIL")
        for failure in report.failures:
            print(f"  - {failure}")
        return 1
    if localized:
        print("\nNAV PREFLIGHT: LOCALIZED_READY")
    else:
        print("\nNAV PREFLIGHT: READY_FOR_INITIAL_POSE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
