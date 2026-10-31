#!/usr/bin/env python3
"""Express aligned BNO055 angular velocity in base_link for EKF shadow use.

The raw IMU topic remains unchanged. This relay intentionally marks orientation
and linear acceleration unavailable, so no unmeasured IMU translation is
asserted or fused.
"""

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu


class ImuGyroBaseRelay(Node):
    def __init__(self):
        super().__init__('imu_gyro_base_relay')
        self.declare_parameter('input_topic', '/imu/data_raw')
        self.declare_parameter('output_topic', '/imu/gyro_ekf')
        self.declare_parameter('target_frame', 'base_link')
        input_topic = str(self.get_parameter('input_topic').value)
        output_topic = str(self.get_parameter('output_topic').value)
        self.target_frame = str(self.get_parameter('target_frame').value)
        self.publisher = self.create_publisher(Imu, output_topic, 10)
        self.subscription = self.create_subscription(
            Imu, input_topic, self.imu_callback, 10)
        self.get_logger().info(
            f'Gyro-only relay: {input_topic} -> {output_topic}; '
            f'axes expressed in {self.target_frame}'
        )
        self.get_logger().warning(
            'Using accepted X-forward/Y-left/Z-up alignment. Orientation and '
            'linear acceleration are marked unavailable; no IMU position is '
            'invented.'
        )

    def imu_callback(self, source):
        output = Imu()
        output.header.stamp = source.header.stamp
        output.header.frame_id = self.target_frame
        output.orientation.w = 1.0
        output.orientation_covariance[0] = -1.0
        output.angular_velocity = source.angular_velocity
        output.angular_velocity_covariance = list(
            source.angular_velocity_covariance)
        output.linear_acceleration_covariance[0] = -1.0
        self.publisher.publish(output)


def main():
    rclpy.init()
    node = ImuGyroBaseRelay()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
