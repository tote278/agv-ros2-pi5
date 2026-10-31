#!/usr/bin/env python3
"""Read-only, synchronized heading/scan/encoder evidence; never publishes."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from geometry_msgs.msg import PolygonStamped, Twist
from nav_msgs.msg import Odometry, OccupancyGrid
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import Int32, Float32, Bool
from tf2_msgs.msg import TFMessage
from visualization_msgs.msg import MarkerArray
from rcl_interfaces.msg import Log
from rosidl_runtime_py.convert import message_to_ordereddict


def yaw(q):
    return math.atan2(2*(q.w*q.z + q.x*q.y), 1-2*(q.y*q.y + q.z*q.z))


class Snapshot(Node):
    def __init__(self, output):
        super().__init__('heading_lidar_readonly_snapshot')
        self.output = output
        self.arrivals = defaultdict(list)
        self.raw = defaultdict(list)
        self.last = {}
        self.owners = defaultdict(set)
        self.logs = []
        self.message_info_fields = set()
        self.file = (output / 'samples.jsonl').open('x')
        best = QoSProfile(depth=100, reliability=ReliabilityPolicy.BEST_EFFORT)
        latched = QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        topics = {
            '/cmd_vel': Twist, '/encoder_left_raw': Int32,
            '/encoder_right_raw': Int32, '/wheel_rpm_left': Float32,
            '/wheel_rpm_right': Float32, '/motor_pwm_left': Int32,
            '/motor_pwm_right': Int32, '/esp32_safety': Bool,
            '/odom': Odometry, '/odometry/filtered': Odometry,
            '/imu/data_raw': Imu, '/scan': LaserScan,
            '/scan_filtered': LaserScan, '/chassis_outline': PolygonStamped,
            '/agv_heading_markers': MarkerArray, '/tf': TFMessage,
            '/tf_static': TFMessage, '/map': OccupancyGrid, '/rosout': Log,
        }
        for topic, cls in topics.items():
            self.create_subscription(cls, topic,
                lambda msg, info, t=topic: self.record(t, msg, info),
                latched if topic in ('/tf_static', '/map') else best)

    def record(self, topic, msg, info):
        now = time.monotonic()
        self.arrivals[topic].append(now)
        self.last[topic] = msg
        data = dict(message_to_ordereddict(msg))
        if topic in ('/scan', '/scan_filtered'):
            sectors = {}
            for angle in (0, 90, -90, 180):
                values = []
                for i, value in enumerate(msg.ranges):
                    a = msg.angle_min + i * msg.angle_increment
                    diff = math.atan2(math.sin(a-math.radians(angle)), math.cos(a-math.radians(angle)))
                    if abs(diff) <= math.radians(5) and math.isfinite(value):
                        values.append(value)
                sectors[str(angle)] = {'valid': len(values), 'min_m': min(values) if values else None}
            data['sectors_degrees'] = sectors
            # Full scan is saved for independent comparison, not just a sector verdict.
        if topic == '/map':
            data.pop('data', None)
        if topic.endswith('_raw') and hasattr(msg, 'data'):
            self.raw[topic].append(msg.data)
        if topic in ('/tf', '/tf_static'):
            self.message_info_fields.update(info.keys())
            # Jazzy MessageInfo on this installation does not expose publisher GID.
            # Do not invent per-packet authority when the middleware omits it.
            gid = bytes(info['publisher_gid']).hex() if 'publisher_gid' in info else 'GID_UNAVAILABLE'
            for tf in msg.transforms:
                self.owners[f'{tf.header.frame_id}->{tf.child_frame_id}'].add(gid)
        if topic == '/rosout' and msg.level >= 30:
            self.logs.append(data)
        self.file.write(json.dumps({'utc_ns': time.time_ns(), 'receive_monotonic': now,
            'topic': topic, 'message': data}, allow_nan=True) + '\n')

    def summary(self):
        results = {'read_only': True, 'rates': {}, 'raw': {}, 'tf_authorities': {}}
        for topic, arrivals in self.arrivals.items():
            results['rates'][topic] = {'samples': len(arrivals), 'hz':
                (len(arrivals)-1)/(arrivals[-1]-arrivals[0]) if len(arrivals)>1 else None}
        for topic, values in self.raw.items():
            steps = [b-a for a,b in zip(values, values[1:])]
            results['raw'][topic] = {'start': values[0], 'end': values[-1],
                'span': max(values)-min(values), 'nonzero_steps': sum(s != 0 for s in steps),
                'min_step': min(steps, default=0), 'max_step': max(steps, default=0)}
        publishers = {}
        for topic in ('/tf', '/tf_static'):
            for info in self.get_publishers_info_by_topic(topic):
                publishers[bytes(info.endpoint_gid).hex()] = info.node_namespace.rstrip('/')+'/'+info.node_name
        for pair, gids in self.owners.items():
            results['tf_authorities'][pair] = [publishers.get(gid, gid) for gid in gids]
        for topic in ('/wheel_rpm_left','/wheel_rpm_right','/motor_pwm_left','/motor_pwm_right','/esp32_safety'):
            results[topic] = self.last[topic].data if topic in self.last else None
        for topic in ('/odom', '/odometry/filtered'):
            if topic in self.last:
                msg = self.last[topic]
                results[topic] = {'x': msg.pose.pose.position.x, 'y': msg.pose.pose.position.y,
                    'yaw_deg': math.degrees(yaw(msg.pose.pose.orientation)),
                    'vx': msg.twist.twist.linear.x, 'wz': msg.twist.twist.angular.z}
        for topic in ('/scan', '/scan_filtered'):
            if topic in self.last:
                msg = self.last[topic]
                results[topic] = {'frame': msg.header.frame_id, 'count': len(msg.ranges),
                    'angle_min_deg': math.degrees(msg.angle_min), 'angle_max_deg': math.degrees(msg.angle_max),
                    'angle_increment_deg': math.degrees(msg.angle_increment)}
        results['cmd_vel_publishers'] = self.count_publishers('/cmd_vel')
        results['tf_graph_publishers'] = publishers
        results['tf_message_info_fields'] = sorted(self.message_info_fields)
        results['warnings'] = self.logs
        (self.output/'summary.json').write_text(json.dumps(results, indent=2)+'\n')
        print(json.dumps(results, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--duration', type=float, default=15)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.duration <= 120:
        parser.error('duration must be 1..120 s')
    args.output.mkdir(parents=True, exist_ok=False)
    rclpy.init()
    node = Snapshot(args.output)
    try:
        end = time.monotonic()+args.duration
        while rclpy.ok() and time.monotonic()<end:
            rclpy.spin_once(node, timeout_sec=0.05)
        node.summary()
    finally:
        node.file.close()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
