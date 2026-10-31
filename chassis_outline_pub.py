#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PolygonStamped, Point32


class ChassisOutlinePublisher(Node):
    def __init__(self):
        super().__init__('chassis_outline_publisher')

        self.pub = self.create_publisher(
            PolygonStamped,
            '/chassis_outline',
            10
        )

        self.timer = self.create_timer(0.2, self.publish_outline)

        # Khung thật:
        # X = +/-0.07  -> 140 mm
        # Y = +/-0.13  -> 260 mm
        self.points = [
            ( 0.07,  0.13),
            ( 0.07, -0.13),
            (-0.07, -0.13),
            (-0.07,  0.13),
        ]

        self.get_logger().info(
            'Chassis outline ready: 260 x 140 mm, frame=base_link'
        )

    def publish_outline(self):
        msg = PolygonStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'base_link'

        for x, y in self.points:
            p = Point32()
            p.x = float(x)
            p.y = float(y)
            p.z = 0.01
            msg.polygon.points.append(p)

        self.pub.publish(msg)


def main():
    rclpy.init()
    node = ChassisOutlinePublisher()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
