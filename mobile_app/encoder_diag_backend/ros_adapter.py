"""Subscribe existing ROS data only. Never open serial or duplicate the bridge."""
import threading
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.duration import Duration
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from std_msgs.msg import Bool, Float32, Int32


class RosAdapter:
    def __init__(self):
        rclpy.init(args=[])
        self.node = Node("agv_encoder_diag")
        self.publisher = None  # No publisher and no ZERO on read-only startup.
        self.engine = None
        self.executor = SingleThreadedExecutor()
        self.executor.add_node(self.node)
        self.stop_event = threading.Event()
        self.spin_thread = self.watch_thread = None

    def attach(self, engine):
        self.engine = engine
        for side in ("left", "right"):
            self.node.create_subscription(Int32, f"/encoder_{side}_raw",
                lambda msg, s=side: engine.raw(s, msg.data), qos_profile_sensor_data)
            self.node.create_subscription(Float32, f"/wheel_rpm_{side}",
                lambda msg, s=side: engine.value(s, "rpm", msg.data), qos_profile_sensor_data)
            self.node.create_subscription(Int32, f"/motor_pwm_{side}",
                lambda msg, s=side: engine.value(s, "pwm", msg.data), qos_profile_sensor_data)
        self.node.create_subscription(Bool, "/esp32_safety",
            lambda msg: engine.safety_value(msg.data), qos_profile_sensor_data)
        self.node.create_subscription(Int32, "/mapping_pwm_applied", self.mapping, qos_profile_sensor_data)
        self.node.create_subscription(Odometry, "/odom", self.odom, qos_profile_sensor_data)
        self.node.create_subscription(Twist, "/cmd_vel",
            lambda msg: engine.observe_command(msg.linear.x, msg.angular.z), qos_profile_sensor_data)

    def mapping(self, msg):
        with self.engine.lock:
            self.engine.mapping_pwm = msg.data

    def odom(self, msg):
        with self.engine.lock:
            self.engine.odom = dict(linear_x=msg.twist.twist.linear.x, angular_z=msg.twist.twist.angular.z)

    def refresh(self):
        names = self.node.get_node_names_and_namespaces()
        endpoints = self.node.get_publishers_info_by_topic("/cmd_vel")
        own_nodes = names.count(("agv_encoder_diag", "/"))
        own = [e for e in endpoints if e.node_name == "agv_encoder_diag" and e.node_namespace == "/"]
        conflicts = [e.node_namespace.rstrip("/") + "/" + e.node_name for e in endpoints
                     if not (self.publisher is not None and own_nodes == 1 and len(own) == 1 and e in own)]
        subscribers = self.node.get_subscriptions_info_by_topic("/cmd_vel")
        bridge = (("cmd_vel_usb", "/") in names and any(
            e.node_name == "cmd_vel_usb" and e.node_namespace == "/" for e in subscribers))
        return dict(connected=rclpy.ok() and bool(self.spin_thread and self.spin_thread.is_alive()),
                    bridge=bridge, conflicts=conflicts, publisher=self.publisher is not None,
                    duplicate_node=own_nodes != 1)

    def ensure_publisher(self):
        if self.publisher is None:
            # Volatile, depth 1, short lifespan: no latched/replayed commands.
            qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                             durability=DurabilityPolicy.VOLATILE, lifespan=Duration(seconds=0.15))
            self.publisher = self.node.create_publisher(Twist, "/cmd_vel", qos)

    def publish(self, linear, angular):
        if self.publisher is None:
            raise RuntimeError("PUBLISHER NOT EXPLICITLY ARMED")
        msg = Twist()
        msg.linear.x, msg.angular.z = float(linear), float(angular)
        self.publisher.publish(msg)

    def start(self):
        def spin():
            try:
                self.executor.spin()
            except Exception as exc:
                if not self.stop_event.is_set():
                    self.engine.fail(f"ROS SPIN ERROR: {exc}")
            finally:
                if not self.stop_event.is_set():
                    self.engine.fail("ROS DISCONNECTED")

        def watch():
            last_graph = 0.0
            while not self.stop_event.is_set():
                try:
                    now = time.monotonic()
                    if now - last_graph >= 0.1:
                        self.engine.refresh()
                        last_graph = now
                    self.engine.tick()
                except Exception as exc:
                    self.engine.fail(f"BACKEND WATCHDOG ERROR: {exc}")
                self.stop_event.wait(0.05)

        self.spin_thread = threading.Thread(target=spin, daemon=True, name="diag-ros")
        self.spin_thread.start()
        self.watch_thread = threading.Thread(target=watch, daemon=True, name="diag-watchdog")
        self.watch_thread.start()

    def close(self):
        self.engine.disarm("BACKEND SHUTDOWN")
        # Allow the emergency ZERO to leave DDS before destroying our endpoint.
        if self.publisher is not None:
            time.sleep(0.1)
        self.stop_event.set()
        if self.watch_thread:
            self.watch_thread.join(timeout=2)
        self.executor.shutdown(timeout_sec=2)
        if self.spin_thread:
            self.spin_thread.join(timeout=2)
        self.node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
