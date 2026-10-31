import math
import time

import rclpy
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import Bool, Float32, Int32
from tf2_ros import TransformBroadcaster

import serial
from serial import SerialException


INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1
UINT32_MODULUS = 1 << 32
DEFAULT_POSE_COVARIANCE_DIAGONAL = [
    0.01, 0.04, 1.0e6, 1.0e6, 1.0e6, 0.08,
]
DEFAULT_TWIST_COVARIANCE_DIAGONAL = [
    0.02, 1.0e6, 1.0e6, 1.0e6, 1.0e6, 0.04,
]


def signed_int32_delta(current, previous):
    """Return a signed encoder delta while accounting for int32 rollover."""
    if not (INT32_MIN <= current <= INT32_MAX):
        raise ValueError('current encoder count is outside int32 range')
    if not (INT32_MIN <= previous <= INT32_MAX):
        raise ValueError('previous encoder count is outside int32 range')
    return ((current - previous + (1 << 31)) % UINT32_MODULUS) - (1 << 31)


def integrate_diff_drive(x, y, theta, distance_left, distance_right,
                         wheel_separation):
    """Integrate one differential-drive sample using midpoint integration."""
    distance = (distance_right + distance_left) / 2.0
    delta_theta = (distance_right - distance_left) / wheel_separation
    heading_midpoint = theta + delta_theta / 2.0
    x += distance * math.cos(heading_midpoint)
    y += distance * math.sin(heading_midpoint)
    theta = math.atan2(
        math.sin(theta + delta_theta),
        math.cos(theta + delta_theta),
    )
    return x, y, theta, distance, delta_theta


def covariance_from_diagonal(values, parameter_name):
    """Return a 6x6 row-major covariance from six positive variances."""
    if len(values) != 6:
        raise ValueError(f'{parameter_name} must contain exactly 6 values')
    diagonal = [float(value) for value in values]
    if not all(math.isfinite(value) and value > 0.0 for value in diagonal):
        raise ValueError(
            f'{parameter_name} values must be finite and greater than zero'
        )
    covariance = [0.0] * 36
    for index, value in enumerate(diagonal):
        covariance[index * 6 + index] = value
    return covariance


class CmdVelUART(Node):
    """Bridge ROS velocity commands and ESP32 telemetry over a non-blocking UART."""

    SERIAL_POLL_PERIOD = 0.02
    SERIAL_RETRY_PERIOD = 2.0
    MAX_RX_BUFFER = 4096

    def __init__(self, node_name='cmd_vel_uart'):
        super().__init__(node_name)

        self.declare_parameter('port', '/dev/ttyUSB0')
        self.declare_parameter('baudrate', 115200)
        self.declare_parameter('cmd_vel_topic', '/cmd_vel')
        self.declare_parameter('command_timeout', 0.5)
        self.declare_parameter('wheel_radius', 0.034)
        self.declare_parameter('wheel_separation', 0.218)
        self.declare_parameter('cpr_left', 747.8)
        self.declare_parameter('cpr_right', 749.2)
        self.declare_parameter('left_sign', 1)
        self.declare_parameter('right_sign', -1)
        self.declare_parameter('odom_frame', 'odom')
        self.declare_parameter('base_frame', 'base_link')
        self.declare_parameter('publish_odom_tf', True)
        self.declare_parameter('max_tick_jump', 1000)
        self.declare_parameter('serial_timeout', 1.0)
        self.declare_parameter(
            'pose_covariance_diagonal', DEFAULT_POSE_COVARIANCE_DIAGONAL
        )
        self.declare_parameter(
            'twist_covariance_diagonal', DEFAULT_TWIST_COVARIANCE_DIAGONAL
        )

        self.port = str(self.get_parameter('port').value)
        self.baudrate = int(self.get_parameter('baudrate').value)
        self.cmd_vel_topic = str(self.get_parameter('cmd_vel_topic').value)
        self.command_timeout = float(
            self.get_parameter('command_timeout').value
        )
        self.wheel_radius = float(self.get_parameter('wheel_radius').value)
        self.wheel_separation = float(
            self.get_parameter('wheel_separation').value
        )
        self.cpr_left = float(self.get_parameter('cpr_left').value)
        self.cpr_right = float(self.get_parameter('cpr_right').value)
        self.left_sign = int(self.get_parameter('left_sign').value)
        self.right_sign = int(self.get_parameter('right_sign').value)
        self.odom_frame = str(self.get_parameter('odom_frame').value)
        self.base_frame = str(self.get_parameter('base_frame').value)
        self.publish_odom_tf = bool(
            self.get_parameter('publish_odom_tf').value
        )
        self.max_tick_jump = int(self.get_parameter('max_tick_jump').value)
        self.serial_timeout = float(self.get_parameter('serial_timeout').value)
        self.pose_covariance = covariance_from_diagonal(
            self.get_parameter('pose_covariance_diagonal').value,
            'pose_covariance_diagonal',
        )
        self.twist_covariance = covariance_from_diagonal(
            self.get_parameter('twist_covariance_diagonal').value,
            'twist_covariance_diagonal',
        )

        if self.baudrate <= 0:
            raise ValueError('baudrate must be greater than zero')
        if self.command_timeout <= 0.0:
            raise ValueError('command_timeout must be greater than zero')
        if self.wheel_radius <= 0.0 or self.wheel_separation <= 0.0:
            raise ValueError('wheel dimensions must be greater than zero')
        if self.cpr_left <= 0.0 or self.cpr_right <= 0.0:
            raise ValueError('encoder CPR values must be greater than zero')
        if self.left_sign not in (-1, 1) or self.right_sign not in (-1, 1):
            raise ValueError('left_sign and right_sign must be either -1 or 1')
        if not self.odom_frame or not self.base_frame:
            raise ValueError('odom_frame and base_frame must not be empty')
        if self.odom_frame == self.base_frame:
            raise ValueError('odom_frame and base_frame must be different')
        if self.max_tick_jump <= 0:
            raise ValueError('max_tick_jump must be greater than zero')
        if self.serial_timeout <= 0.0:
            raise ValueError('serial_timeout must be greater than zero')

        self.ser = None
        self.rx_buffer = bytearray()
        self.next_open_attempt = 0.0

        now = time.monotonic()
        self.start_time = now
        self.last_cmd_time = None
        self.latest_command = (0.0, 0.0)
        self.watchdog_stop_sent = False

        self.encoder_left = None
        self.encoder_right = None
        self.previous_encoder_left = None
        self.previous_encoder_right = None
        self.previous_uptime_ms = None
        self.previous_sample_time = None
        self.last_telemetry_time = None
        self.serial_timeout_reported = False
        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0

        self.left_rpm_publisher = self.create_publisher(
            Float32, '/wheel_rpm_left', 10
        )
        self.right_rpm_publisher = self.create_publisher(
            Float32, '/wheel_rpm_right', 10
        )
        self.left_encoder_publisher = self.create_publisher(
            Int32, '/encoder_left_raw', 10
        )
        self.right_encoder_publisher = self.create_publisher(
            Int32, '/encoder_right_raw', 10
        )
        self.ultrasonic_left_publisher = self.create_publisher(
            Float32, '/ultrasonic_left', 10
        )
        self.ultrasonic_center_publisher = self.create_publisher(
            Float32, '/ultrasonic_center', 10
        )
        self.ultrasonic_right_publisher = self.create_publisher(
            Float32, '/ultrasonic_right', 10
        )
        self.safety_publisher = self.create_publisher(
            Bool, '/esp32_safety', 10
        )
        self.odom_publisher = self.create_publisher(Odometry, '/odom', 10)
        self.tf_broadcaster = (
            TransformBroadcaster(self) if self.publish_odom_tf else None
        )

        self.subscription = self.create_subscription(
            Twist, self.cmd_vel_topic, self.cmd_vel_callback, 10
        )
        self.serial_timer = self.create_timer(
            self.SERIAL_POLL_PERIOD, self.poll_serial
        )
        watchdog_period = min(0.05, self.command_timeout / 2.0)
        self.watchdog_timer = self.create_timer(
            watchdog_period, self.check_command_watchdog
        )
        self.serial_timeout_timer = self.create_timer(
            min(0.5, self.serial_timeout / 2.0),
            self.check_serial_timeout,
        )

        self.open_serial()
        self.get_logger().info(
            f'Bridge ready: {self.cmd_vel_topic} -> {self.port} @ '
            f'{self.baudrate}; odom geometry r={self.wheel_radius:.4f} m, '
            f'track={self.wheel_separation:.4f} m, '
            f'CPR=({self.cpr_left:.3f}, {self.cpr_right:.3f}); '
            f'publish_odom_tf={self.publish_odom_tf}'
        )

    def open_serial(self):
        """Try to open UART without terminating the ROS node on failure."""
        if self.ser is not None:
            return

        now = time.monotonic()
        if now < self.next_open_attempt:
            return
        self.next_open_attempt = now + self.SERIAL_RETRY_PERIOD

        try:
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=0,
                write_timeout=0.1,
                exclusive=True,
            )
            self.rx_buffer.clear()
            self.last_telemetry_time = time.monotonic()
            self.serial_timeout_reported = False
            self.get_logger().info(
                f'UART connected: {self.port} @ {self.baudrate}'
            )
        except (SerialException, OSError) as error:
            self.ser = None
            self.get_logger().warning(
                f'Cannot open UART {self.port}: {error}; retrying every '
                f'{self.SERIAL_RETRY_PERIOD:.1f} s'
            )
            return

        # A newly reconnected ESP32 must promptly receive the current safe state.
        command_age = (
            math.inf if self.last_cmd_time is None else now - self.last_cmd_time
        )
        if command_age <= self.command_timeout:
            self.send_command(*self.latest_command)
        elif self.watchdog_stop_sent:
            self.send_command(0.0, 0.0)

    def close_serial_after_error(self, operation, error):
        self.get_logger().error(f'UART {operation} error: {error}')
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass
        self.ser = None
        self.rx_buffer.clear()
        self.next_open_attempt = time.monotonic() + self.SERIAL_RETRY_PERIOD

    def cmd_vel_callback(self, msg):
        linear = float(msg.linear.x)
        angular = float(msg.angular.z)
        if not (math.isfinite(linear) and math.isfinite(angular)):
            self.get_logger().warning('Ignoring non-finite /cmd_vel command')
            return

        self.latest_command = (linear, angular)
        self.last_cmd_time = time.monotonic()
        self.watchdog_stop_sent = False
        self.send_command(linear, angular)

    def send_command(self, linear, angular):
        if self.ser is None:
            return False

        # Safety clamp at the final UART output boundary.
        linear = float(linear)
        angular = float(angular)

        if not (math.isfinite(linear) and math.isfinite(angular)):
            linear, angular = 0.0, 0.0

        linear = max(-0.08, min(0.10, linear))
        angular = max(-0.30, min(0.30, angular))

        command = f'CMD,{linear:.3f},{angular:.3f}\n'
        try:
            self.ser.write(command.encode('ascii'))
            self.get_logger().debug(f'TX -> ESP32 | {command.rstrip()}')
            return True
        except (SerialException, OSError) as error:
            self.close_serial_after_error('write', error)
            return False

    def check_command_watchdog(self):
        now = time.monotonic()
        reference_time = (
            self.start_time if self.last_cmd_time is None else self.last_cmd_time
        )
        if now - reference_time < self.command_timeout:
            return

        if not self.watchdog_stop_sent and self.send_command(0.0, 0.0):
            self.watchdog_stop_sent = True
            self.get_logger().warning(
                'Command timeout: sent zero STOP using the active bridge wire codec'
            )

    def check_serial_timeout(self):
        if self.last_telemetry_time is None or self.serial_timeout_reported:
            return
        age = time.monotonic() - self.last_telemetry_time
        if age >= self.serial_timeout:
            self.serial_timeout_reported = True
            self.get_logger().warning(
                f'No valid encoder telemetry for {age:.2f} s; '
                'holding the last odometry pose'
            )

    def poll_serial(self):
        if self.ser is None:
            self.open_serial()
            return

        try:
            waiting = self.ser.in_waiting
            if waiting <= 0:
                return
            self.rx_buffer.extend(self.ser.read(waiting))
        except (SerialException, OSError) as error:
            self.close_serial_after_error('read', error)
            return

        while b'\n' in self.rx_buffer:
            raw_line, _, remainder = self.rx_buffer.partition(b'\n')
            self.rx_buffer = bytearray(remainder)
            if len(raw_line) + 1 > self.MAX_RX_BUFFER:
                self.get_logger().warning('Discarding oversized UART line')
                continue
            line = raw_line.decode('utf-8', errors='replace').strip('\r ')
            if line:
                self.handle_serial_line(line)

        if len(self.rx_buffer) > self.MAX_RX_BUFFER:
            self.get_logger().warning(
                'Discarding oversized unterminated UART input; '
                f'bytes={len(self.rx_buffer)}, '
                f'prefix_hex={bytes(self.rx_buffer[:48]).hex()}, '
                f'R1_prefix_present={b"$R1," in self.rx_buffer}'
            )
            self.rx_buffer.clear()

    def handle_serial_line(self, line):
        if line.startswith('TEL,'):
            self.parse_telemetry(line)
        elif line.startswith('ACK'):
            self.get_logger().debug(f'RX <- ESP32 | {line}')
        else:
            self.get_logger().debug(f'Ignoring unknown UART line: {line}')

    def parse_telemetry(self, line):
        fields = line.split(',')
        if len(fields) != 9:
            self.get_logger().warning(
                f'Ignoring malformed TEL line (expected 9 fields): {line}'
            )
            return

        try:
            encoder_left = int(fields[1])
            encoder_right = int(fields[2])
            rpm_left = float(fields[3])
            rpm_right = float(fields[4])
            ultrasonic_left = float(fields[5])
            ultrasonic_center = float(fields[6])
            ultrasonic_right = float(fields[7])
            safety_value = int(fields[8])
        except ValueError:
            self.get_logger().warning(f'Ignoring malformed TEL values: {line}')
            return

        numeric_values = (
            rpm_left,
            rpm_right,
            ultrasonic_left,
            ultrasonic_center,
            ultrasonic_right,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            self.get_logger().warning(f'Ignoring non-finite TEL values: {line}')
            return
        if safety_value not in (0, 1):
            self.get_logger().warning(f'Ignoring invalid TEL safety value: {line}')
            return

        self.encoder_left = encoder_left
        self.encoder_right = encoder_right
        self.left_encoder_publisher.publish(Int32(data=encoder_left))
        self.right_encoder_publisher.publish(Int32(data=encoder_right))
        self.left_rpm_publisher.publish(Float32(data=rpm_left))
        self.right_rpm_publisher.publish(Float32(data=rpm_right))
        self.ultrasonic_left_publisher.publish(Float32(data=ultrasonic_left))
        self.ultrasonic_center_publisher.publish(Float32(data=ultrasonic_center))
        self.ultrasonic_right_publisher.publish(Float32(data=ultrasonic_right))
        self.safety_publisher.publish(Bool(data=bool(safety_value)))
        self.update_odometry(encoder_left, encoder_right)

    def reset_encoder_baseline(self, encoder_left, encoder_right,
                               receive_time, uptime_ms):
        self.previous_encoder_left = encoder_left
        self.previous_encoder_right = encoder_right
        self.previous_sample_time = receive_time
        self.previous_uptime_ms = uptime_ms
        self.publish_odometry(0.0, 0.0)

    def update_odometry(self, encoder_left, encoder_right, uptime_ms=None):
        receive_time = time.monotonic()
        self.last_telemetry_time = receive_time
        self.serial_timeout_reported = False

        try:
            signed_int32_delta(encoder_left, encoder_left)
            signed_int32_delta(encoder_right, encoder_right)
        except ValueError as error:
            self.get_logger().warning(f'Ignoring invalid encoder sample: {error}')
            return

        if uptime_ms is not None and not 0 <= uptime_ms < UINT32_MODULUS:
            self.get_logger().warning(
                f'Ignoring invalid ESP32 uptime_ms: {uptime_ms}'
            )
            return

        if self.previous_encoder_left is None:
            self.reset_encoder_baseline(
                encoder_left, encoder_right, receive_time, uptime_ms
            )
            return

        if uptime_ms is None:
            dt = receive_time - self.previous_sample_time
        else:
            if self.previous_uptime_ms is None:
                self.reset_encoder_baseline(
                    encoder_left, encoder_right, receive_time, uptime_ms
                )
                return
            uptime_rolled_over = (
                uptime_ms < self.previous_uptime_ms
                and self.previous_uptime_ms > 0xF0000000
                and uptime_ms < 0x0FFFFFFF
            )
            if uptime_ms < self.previous_uptime_ms and not uptime_rolled_over:
                self.get_logger().warning(
                    'ESP32 uptime reset detected; resetting encoder baseline '
                    'without changing pose'
                )
                self.reset_encoder_baseline(
                    encoder_left, encoder_right, receive_time, uptime_ms
                )
                return
            delta_uptime_ms = (
                uptime_ms - self.previous_uptime_ms
            ) % UINT32_MODULUS
            dt = delta_uptime_ms / 1000.0

        if dt <= 0.0:
            self.get_logger().warning(
                'Ignoring encoder sample with non-positive dt'
            )
            return

        delta_left_raw = signed_int32_delta(
            encoder_left, self.previous_encoder_left
        )
        delta_right_raw = signed_int32_delta(
            encoder_right, self.previous_encoder_right
        )
        if (
            abs(delta_left_raw) > self.max_tick_jump
            or abs(delta_right_raw) > self.max_tick_jump
        ):
            self.get_logger().warning(
                'Encoder counter discontinuity detected '
                f'(delta_left={delta_left_raw}, '
                f'delta_right={delta_right_raw}); resetting baseline '
                'without changing pose'
            )
            self.reset_encoder_baseline(
                encoder_left, encoder_right, receive_time, uptime_ms
            )
            return

        self.previous_encoder_left = encoder_left
        self.previous_encoder_right = encoder_right
        self.previous_sample_time = receive_time
        self.previous_uptime_ms = uptime_ms

        delta_left = self.left_sign * delta_left_raw
        delta_right = self.right_sign * delta_right_raw
        circumference = 2.0 * math.pi * self.wheel_radius
        distance_left = delta_left / self.cpr_left * circumference
        distance_right = delta_right / self.cpr_right * circumference
        (
            self.x,
            self.y,
            self.theta,
            distance,
            delta_theta,
        ) = integrate_diff_drive(
            self.x,
            self.y,
            self.theta,
            distance_left,
            distance_right,
            self.wheel_separation,
        )
        self.publish_odometry(distance / dt, delta_theta / dt)

    def publish_odometry(self, linear_velocity, angular_velocity):
        stamp = self.get_clock().now().to_msg()
        quaternion_z = math.sin(self.theta / 2.0)
        quaternion_w = math.cos(self.theta / 2.0)

        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = self.odom_frame
        odom.child_frame_id = self.base_frame
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.orientation.z = quaternion_z
        odom.pose.pose.orientation.w = quaternion_w
        odom.twist.twist.linear.x = linear_velocity
        odom.twist.twist.angular.z = angular_velocity
        odom.pose.covariance = self.pose_covariance
        odom.twist.covariance = self.twist_covariance
        self.odom_publisher.publish(odom)

        if self.tf_broadcaster is not None:
            transform = TransformStamped()
            transform.header.stamp = stamp
            transform.header.frame_id = self.odom_frame
            transform.child_frame_id = self.base_frame
            transform.transform.translation.x = self.x
            transform.transform.translation.y = self.y
            transform.transform.rotation.z = quaternion_z
            transform.transform.rotation.w = quaternion_w
            self.tf_broadcaster.sendTransform(transform)

    def stop_robot(self):
        self.send_command(0.0, 0.0)

    def destroy_node(self):
        self.stop_robot()
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass
            self.ser = None
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = CmdVelUART()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
