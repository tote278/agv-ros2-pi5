#!/usr/bin/env python3
"""Display ROS-forward +X and left +Y with raw yaw diagnostics; never change TF."""

import argparse
import math

import rclpy
from builtin_interfaces.msg import Duration as DurationMsg
from geometry_msgs.msg import Point
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.time import Time
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray


def normalize_angle(angle):
    """Normalize radians to [-pi, pi], keeping positive pi readable."""
    normalized = (angle + math.pi) % (2.0 * math.pi) - math.pi
    if math.isclose(normalized, -math.pi) and angle > 0.0:
        return math.pi
    return normalized


def quaternion_yaw(x, y, z, w):
    return math.atan2(
        2.0 * (w * z + x * y),
        1.0 - 2.0 * (y * y + z * z),
    )


def update_unwrapped(previous_yaw, accumulated_yaw, current_yaw):
    if previous_yaw is None:
        return current_yaw, 0.0
    accumulated_yaw += normalize_angle(current_yaw - previous_yaw)
    return current_yaw, accumulated_yaw


def angle_text_values(yaw, relative_yaw):
    return (
        math.degrees(normalize_angle(yaw)),
        math.degrees(normalize_angle(math.pi / 2.0 - yaw)),
        math.degrees(relative_yaw),
    )


def body_axis_vectors(yaw):
    """Return map-frame unit vectors for base_link +X (FWD) and +Y (LEFT)."""
    forward = (math.cos(yaw), math.sin(yaw))
    left = (-math.sin(yaw), math.cos(yaw))
    return forward, left


def visual_front_yaw(yaw):
    """Keep display forward aligned with positive body velocity, without offset."""
    return normalize_angle(yaw)


def display_degrees(angle):
    """0..360 visual label; avoid printing 360 for floating-point negative zero."""
    degrees = math.degrees(angle) % 360.0
    return 0.0 if math.isclose(degrees, 360.0, abs_tol=1e-9) else degrees


def _point(x, y, z):
    point = Point()
    point.x = float(x)
    point.y = float(y)
    point.z = float(z)
    return point


class HeadingDisplay(Node):
    def __init__(self):
        super().__init__('agv_heading_display')
        self.declare_parameter('fixed_frame', 'map')
        self.declare_parameter('robot_frame', 'base_link')
        self.declare_parameter('axis_length', 0.23)
        self.declare_parameter('publish_rate', 5.0)
        self.fixed_frame = str(self.get_parameter('fixed_frame').value)
        self.robot_frame = str(self.get_parameter('robot_frame').value)
        self.axis_length = float(self.get_parameter('axis_length').value)
        rate = float(self.get_parameter('publish_rate').value)
        if self.axis_length <= 0.0 or rate <= 0.0:
            raise ValueError('axis_length and publish_rate must be positive')

        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.publisher = self.create_publisher(
            MarkerArray, '/agv_heading_markers', 1
        )
        self.reset_service = self.create_service(
            Trigger, '/reset_agv_heading_zero', self.reset_relative_zero
        )
        self.previous_yaw = None
        self.relative_yaw = 0.0
        self.latest_yaw = None
        self.last_tf_warning_ns = 0
        self.cleanup_pending = True
        self.timer = self.create_timer(1.0 / rate, self.publish_markers)
        self.get_logger().info(
            f'Heading display ready: {self.fixed_frame} -> '
            f'{self.robot_frame}; FRONT (+X), LEFT (+Y), display offset 0 deg; '
            'raw TF yaw unchanged'
        )

    def reset_relative_zero(self, _request, response):
        if self.latest_yaw is None:
            response.success = False
            response.message = 'No map -> base_link transform received yet'
            return response
        self.previous_yaw = self.latest_yaw
        self.relative_yaw = 0.0
        response.success = True
        response.message = 'Relative yaw zero reset at current heading'
        return response

    def _marker(self, marker_id, marker_type, stamp):
        marker = Marker()
        marker.header.frame_id = self.fixed_frame
        marker.header.stamp = stamp
        marker.ns = 'agv_heading'
        marker.id = marker_id
        marker.type = marker_type
        marker.action = Marker.ADD
        marker.pose.orientation.w = 1.0
        marker.lifetime = DurationMsg(sec=0, nanosec=400_000_000)
        return marker

    def _axis_marker(
        self, marker_id, x, y, yaw, color, stamp, *, pose_geometry=False
    ):
        marker = self._marker(marker_id, Marker.ARROW, stamp)
        if pose_geometry:
            # Pose-based ARROW always uses its local +X as the visual arrow
            # direction. Its display rotation is independent of the raw TF yaw.
            marker.pose.position = _point(x, y, 0.06)
            marker.pose.orientation.z = math.sin(yaw / 2.0)
            marker.pose.orientation.w = math.cos(yaw / 2.0)
            marker.scale.x = self.axis_length
            marker.scale.y = 0.040
            marker.scale.z = 0.055
        else:
            direction_x, direction_y = body_axis_vectors(yaw)[0]
            marker.points = [
                _point(x, y, 0.06),
                _point(
                    x + self.axis_length * direction_x,
                    y + self.axis_length * direction_y,
                    0.06,
                ),
            ]
            marker.scale.x = 0.018
            marker.scale.y = 0.040
            marker.scale.z = 0.055
        marker.color.r, marker.color.g, marker.color.b = color
        marker.color.a = 0.95
        return marker

    def publish_markers(self):
        try:
            transform = self.tf_buffer.lookup_transform(
                self.fixed_frame,
                self.robot_frame,
                Time(),
                timeout=Duration(seconds=0.05),
            )
        except TransformException as error:
            now_ns = self.get_clock().now().nanoseconds
            if now_ns - self.last_tf_warning_ns >= 5_000_000_000:
                self.get_logger().warning(
                    f'Waiting for {self.fixed_frame} -> {self.robot_frame}: '
                    f'{error}'
                )
                self.last_tf_warning_ns = now_ns
            return

        translation = transform.transform.translation
        rotation = transform.transform.rotation
        yaw = quaternion_yaw(rotation.x, rotation.y, rotation.z, rotation.w)
        self.previous_yaw, self.relative_yaw = update_unwrapped(
            self.previous_yaw, self.relative_yaw, yaw
        )
        self.latest_yaw = yaw
        yaw_deg, to_y_deg, delta_deg = angle_text_values(
            yaw, self.relative_yaw
        )
        stamp = self.get_clock().now().to_msg()
        x, y = translation.x, translation.y

        # The forward-motion bag proved +vx moves along TF +X. The old display
        # +pi offset inverted its projection and falsely depicted backward travel.
        # No TF or odometry data is altered; visual and raw forward now agree.
        display_yaw = visual_front_yaw(yaw)
        visual_left_yaw = display_yaw + math.pi / 2.0
        visual_front = self._axis_marker(
            0, x, y, display_yaw, (1.0, 0.15, 0.10), stamp,
            pose_geometry=True,
        )
        visual_left = self._axis_marker(
            1, x, y, visual_left_yaw, (0.15, 1.0, 0.20), stamp
        )
        text = self._marker(3, Marker.TEXT_VIEW_FACING, stamp)
        text.pose.position = _point(x, y, 0.36)
        text.scale.z = 0.075
        text.color.r = text.color.g = text.color.b = text.color.a = 1.0
        text.text = (
            f'FRONT (+X): {display_degrees(display_yaw):.1f} deg [offset 0]\n'
            f'LEFT (+Y): {display_degrees(visual_left_yaw):.1f} deg\n'
            f'TF +X (RAW): {yaw_deg:+.1f} deg\n'
            f'TO TF +Y (RAW): {to_y_deg:+.1f} deg\n'
            f'DELTA (RAW): {delta_deg:+.1f} deg'
        )
        markers = []
        if self.cleanup_pending:
            cleanup = Marker()
            cleanup.header.frame_id = self.fixed_frame
            cleanup.header.stamp = stamp
            cleanup.action = Marker.DELETEALL
            markers.append(cleanup)
            self.cleanup_pending = False
        # Stable namespace and IDs overwrite the current markers in place.
        # The short lifetime also removes them if this publisher disappears.
        markers.extend((visual_front, visual_left, text))
        self.publisher.publish(MarkerArray(markers=markers))


def self_test():
    for input_deg, expected_deg in ((0, 0), (90, 90), (180, 180), (270, 270)):
        raw_yaw = math.radians(input_deg)
        before = angle_text_values(raw_yaw, 1.23)
        front = visual_front_yaw(raw_yaw)
        actual_deg = display_degrees(front)
        assert math.isclose(actual_deg, expected_deg, abs_tol=1e-9)
        assert angle_text_values(raw_yaw, 1.23) == before
        forward, _ = body_axis_vectors(front)
        left, _ = body_axis_vectors(front + math.pi/2.0)
        assert math.isclose(sum(a*b for a,b in zip(forward,left)), 0.0, abs_tol=1e-9)
        # Forward velocity must project positively onto the displayed nose.
        raw_forward, _ = body_axis_vectors(raw_yaw)
        assert math.isclose(sum(a*b for a,b in zip(raw_forward,forward)), 1.0, abs_tol=1e-9)
        print(f'RAW {input_deg} deg -> FRONT (+X) {actual_deg:.0f} deg: PASS')
    print('ZERO_OFFSET/FORWARD_PROJECTION/RAW_UNCHANGED/LEFT_PERPENDICULAR: PASS')
    vector_cases = (
        (0.0, (1.0, 0.0), (0.0, 1.0)),
        (90.0, (0.0, 1.0), (-1.0, 0.0)),
        (180.0, (-1.0, 0.0), (0.0, -1.0)),
        (-90.0, (0.0, -1.0), (1.0, 0.0)),
    )
    for yaw_deg, expected_forward, expected_left in vector_cases:
        forward, left = body_axis_vectors(math.radians(yaw_deg))
        for actual, expected in zip(forward, expected_forward):
            assert math.isclose(actual, expected, abs_tol=1e-9)
        for actual, expected in zip(left, expected_left):
            assert math.isclose(actual, expected, abs_tol=1e-9)

    cases = ((0.0, 0.0, 90.0), (90.0, 90.0, 0.0), (-90.0, -90.0, 180.0))
    for source_deg, expected_yaw, expected_to_y in cases:
        yaw_deg, to_y_deg, _ = angle_text_values(
            math.radians(source_deg), 0.0
        )
        assert math.isclose(yaw_deg, expected_yaw, abs_tol=1e-9)
        assert math.isclose(abs(to_y_deg), abs(expected_to_y), abs_tol=1e-9)

    previous = math.radians(179.0)
    accumulated = 0.0
    previous, accumulated = update_unwrapped(
        previous, accumulated, math.radians(-179.0)
    )
    assert math.isclose(math.degrees(accumulated), 2.0, abs_tol=1e-9)
    previous, accumulated = update_unwrapped(
        previous, accumulated, math.radians(179.0)
    )
    assert math.isclose(math.degrees(accumulated), 0.0, abs_tol=1e-9)
    print('HEADING_MATH_TEST: PASS')
    print('BODY_AXIS_TEST: PASS')
    print('RAW TF yaw 0: +X=(+X), +Y=(+Y)')
    print('RAW TF yaw +90: +X=(+Y), +Y=(-X)')
    print('RAW TF yaw 180: +X=(-X), +Y=(-Y)')
    print('RAW TF yaw -90: +X=(-Y), +Y=(+X)')
    print('wrap 179 -> -179 -> relative delta +2 deg (not -358 deg)')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    args, ros_args = parser.parse_known_args()
    if args.self_test:
        self_test()
        return
    rclpy.init(args=ros_args)
    node = HeadingDisplay()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
