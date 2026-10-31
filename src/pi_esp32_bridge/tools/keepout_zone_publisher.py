#!/usr/bin/env python3
"""Publish configured keepout polygons as red RViz markers."""
import argparse
import yaml

import rclpy
from geometry_msgs.msg import Point
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from visualization_msgs.msg import Marker, MarkerArray


class Publisher(Node):
    def __init__(self, config):
        super().__init__('keepout_zone_publisher')
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.publisher = self.create_publisher(MarkerArray, '/keepout_zones', qos)
        self.config = config
        self.create_timer(1.0, self.publish)

    def publish(self):
        result = MarkerArray()
        if not self.config.get('enabled', False):
            self.publisher.publish(result)
            return
        now = self.get_clock().now().to_msg()
        for index, zone in enumerate(self.config.get('zones', [])):
            points = zone.get('points', [])
            if len(points) < 3:
                continue
            marker = Marker()
            marker.header.frame_id = 'map'
            marker.header.stamp = now
            marker.ns = 'keepout_zones'
            marker.id = index
            marker.type = Marker.LINE_STRIP
            marker.action = Marker.ADD
            marker.pose.orientation.w = 1.0
            marker.scale.x = 0.04
            marker.color.r = 1.0
            marker.color.a = 1.0
            marker.text = str(zone.get('name', f'zone_{index}'))
            marker.points = [Point(x=float(x), y=float(y), z=0.03) for x, y in points]
            marker.points.append(marker.points[0])
            result.markers.append(marker)
        self.publisher.publish(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    config = yaml.safe_load(open(args.config, encoding='utf-8')) or {}
    rclpy.init()
    node = Publisher(config)
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
