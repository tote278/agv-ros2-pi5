"""ROS 2 adapter for the checksummed R1 USB-serial protocol."""

import math
import json

import rclpy
from rcl_interfaces.msg import IntegerRange, ParameterDescriptor, SetParametersResult
from rclpy.parameter import Parameter
from std_msgs.msg import Bool, Float32, Int32
from std_srvs.srv import Trigger
from serial import SerialException

from .cmd_vel_uart import CmdVelUART
from .imu_receiver import ImuReceiver
from .protocol import ProtocolError, decode_frame, encode_frame, parse_telemetry
from .ultrasonic_guard import UltrasonicGuard
from .ultrasonic_diagnostics import UltrasonicDiagnostics


PWM_MIN_ACTIVE = 110
PWM_DEFAULT = 120
PWM_MAX_MAPPING = 140


def validate_mapping_pwm(value):
    """Return true only for integer PWM values allowed during mapping."""
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and PWM_MIN_ACTIVE <= value <= PWM_MAX_MAPPING
    )


class CmdVelUSB(CmdVelUART):
    """Reuse odometry/watchdog behavior while replacing the legacy wire codec."""

    def __init__(self):
        self.tx_sequence = 0
        self.mapping_pwm = PWM_DEFAULT
        self.ultrasonic_guard = UltrasonicGuard()
        self.ultrasonic_diagnostics = UltrasonicDiagnostics()
        super().__init__('cmd_vel_usb')
        # No runtime/Web switch may bypass operator-approved commissioning.
        self.ultrasonic_guard.hardware_verified = bool(self.declare_parameter(
            'ultrasonic_hardware_verified', False,
            ParameterDescriptor(read_only=True, description='Commissioning gate; verify real wiring/firmware/freshness before enabling')
        ).value)
        if not self.ultrasonic_guard.hardware_verified:
            self.get_logger().warning('Ultrasonic hardware not commissioned: motion locked at UART; do not bypass commissioning to ARM')
        self.imu_receiver = ImuReceiver(self)
        descriptor = ParameterDescriptor(
            description='Temporary 1 kHz mapping-mode PWM ceiling',
            integer_range=[IntegerRange(
                from_value=PWM_MIN_ACTIVE,
                to_value=PWM_MAX_MAPPING,
                step=1,
            )],
        )
        self.mapping_pwm = int(self.declare_parameter(
            'mapping_pwm', PWM_DEFAULT, descriptor
        ).value)
        if not validate_mapping_pwm(self.mapping_pwm):
            raise ValueError(
                f'mapping_pwm must be {PWM_MIN_ACTIVE}..{PWM_MAX_MAPPING}'
            )
        self.add_on_set_parameters_callback(self.set_parameters_callback)
        self.left_pwm_publisher = self.create_publisher(
            Int32, '/motor_pwm_left', 10
        )
        self.right_pwm_publisher = self.create_publisher(
            Int32, '/motor_pwm_right', 10
        )
        self.applied_mapping_pwm_publisher = self.create_publisher(
            Int32, '/mapping_pwm_applied', 10
        )
        self.pwm_frequency_publisher = self.create_publisher(
            Int32, '/motor_pwm_frequency_hz', 10
        )
        self.get_logger().info(
            f'Mapping PWM policy: 1000 Hz, active={PWM_MIN_ACTIVE}..'
            f'{self.mapping_pwm}, hard_max={PWM_MAX_MAPPING}'
        )
        self.create_service(Trigger, '/ultrasonic/status', self.ultrasonic_status)
        self.create_service(Trigger, '/ultrasonic/acknowledge', self.ultrasonic_acknowledge)
        self.create_timer(.02, self.ultrasonic_stop_timer)

    def ultrasonic_status(self, request, response):
        response.success = True
        status = self.ultrasonic_guard.snapshot()
        status['telemetry_diagnostics'] = self.ultrasonic_diagnostics.snapshot()
        response.message = json.dumps(status, allow_nan=False)
        return response

    def ultrasonic_acknowledge(self, request, response):
        # Permission to accept NEW commands only; never replay a cached command.
        self.latest_command = (0., 0.)
        self.last_cmd_time = None
        response.success = self.ultrasonic_guard.acknowledge()
        response.message = json.dumps(self.ultrasonic_guard.snapshot(), allow_nan=False)
        return response

    def ultrasonic_stop_timer(self):
        if any(self.latest_command) and not self.ultrasonic_guard.allow_motion():
            self.latest_command = (0., 0.)
            self.last_cmd_time = None
            self.watchdog_stop_sent = self.send_command(0., 0.)
            self.get_logger().error('ULTRASONIC STOP: '+self.ultrasonic_guard.snapshot()['reason'])

    def set_parameters_callback(self, parameters):
        requested = None
        for parameter in parameters:
            if parameter.name != 'mapping_pwm':
                continue
            if (
                parameter.type_ != Parameter.Type.INTEGER
                or not validate_mapping_pwm(parameter.value)
            ):
                return SetParametersResult(
                    successful=False,
                    reason=(
                        f'mapping_pwm must be an integer from '
                        f'{PWM_MIN_ACTIVE} through {PWM_MAX_MAPPING}'
                    ),
                )
            requested = int(parameter.value)

        if requested is not None:
            self.mapping_pwm = requested
            # A runtime limit change is atomic with a hard stop. Motion can
            # resume only after a fresh teleop command using the new ceiling.
            self.latest_command = (0.0, 0.0)
            self.last_cmd_time = None
            self.watchdog_stop_sent = self.send_command(0.0, 0.0)
            self.get_logger().info(
                f'mapping_pwm set to {self.mapping_pwm}; STOP sent'
            )
        return SetParametersResult(successful=True)

    def next_sequence(self):
        sequence = self.tx_sequence
        self.tx_sequence = (self.tx_sequence + 1) & 0xFFFF
        return sequence

    def send_command(self, linear, angular):
        if self.ser is None:
            return False
        if (linear or angular) and not self.ultrasonic_guard.allow_motion():
            linear = angular = 0.
            self.latest_command = (0., 0.)
            self.last_cmd_time = None
        packet = encode_frame(
            'CMD', self.next_sequence(),
            (float(linear), float(angular), self.mapping_pwm),
        )
        try:
            self.ser.write(packet)
            self.get_logger().debug(
                f'TX -> ESP32 | {packet.decode("ascii").rstrip()}'
            )
            return True
        except (SerialException, OSError) as error:
            self.close_serial_after_error('write', error)
            return False

    def handle_serial_line(self, line):
        if not line.startswith(chr(36)):
            self.get_logger().debug(
                f'Ignoring non-R1 serial line: {line}'
            )
            return
        try:
            frame = decode_frame(line)
        except ProtocolError as error:
            self.get_logger().warning(f'Ignoring invalid R1 frame: {error}')
            return

        if frame.frame_type == 'TEL':
            self.handle_telemetry_frame(frame)
        elif frame.frame_type == 'IMU':
            self.imu_receiver.accept(frame)
        elif frame.frame_type == 'ERR':
            detail = ','.join(frame.fields)
            self.get_logger().warning(
                f'ESP32 error for seq={frame.sequence}: {detail}'
            )
        elif frame.frame_type == 'HELLO':
            self.ultrasonic_diagnostics.accept_hello(frame)
            self.get_logger().info(
                f'ESP32 hello: {",".join(frame.fields)}'
            )
        elif frame.frame_type == 'ACK':
            self.get_logger().debug(
                f'ESP32 ACK seq={frame.sequence}: {",".join(frame.fields)}'
            )
        else:
            self.get_logger().debug(
                f'Ignoring R1 frame type {frame.frame_type}'
            )

    def handle_telemetry_frame(self, frame):
        try:
            telemetry = parse_telemetry(frame)
        except ProtocolError as error:
            self.get_logger().warning(f'Ignoring invalid telemetry: {error}')
            return
        numeric_values = (
            telemetry.rpm_left,
            telemetry.rpm_right,
            telemetry.ultrasonic_left_mm,
            telemetry.ultrasonic_center_mm,
            telemetry.ultrasonic_right_mm,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            return
        self.ultrasonic_diagnostics.accept_telemetry(telemetry)
        self.ultrasonic_guard.update((telemetry.ultrasonic_left_mm,
                                      telemetry.ultrasonic_center_mm,
                                      telemetry.ultrasonic_right_mm))
        self.ultrasonic_stop_timer()
        self.encoder_left = telemetry.encoder_left
        self.encoder_right = telemetry.encoder_right
        self.left_encoder_publisher.publish(
            Int32(data=telemetry.encoder_left)
        )
        self.right_encoder_publisher.publish(
            Int32(data=telemetry.encoder_right)
        )
        self.left_rpm_publisher.publish(Float32(data=telemetry.rpm_left))
        self.right_rpm_publisher.publish(Float32(data=telemetry.rpm_right))
        self.ultrasonic_left_publisher.publish(
            Float32(data=telemetry.ultrasonic_left_mm)
        )
        self.ultrasonic_center_publisher.publish(
            Float32(data=telemetry.ultrasonic_center_mm)
        )
        self.ultrasonic_right_publisher.publish(
            Float32(data=telemetry.ultrasonic_right_mm)
        )
        self.safety_publisher.publish(Bool(data=telemetry.safety_stop))
        if telemetry.pwm_left is not None:
            self.left_pwm_publisher.publish(Int32(data=telemetry.pwm_left))
            self.right_pwm_publisher.publish(Int32(data=telemetry.pwm_right))
            self.applied_mapping_pwm_publisher.publish(
                Int32(data=telemetry.mapping_pwm)
            )
            self.pwm_frequency_publisher.publish(
                Int32(data=telemetry.pwm_frequency_hz)
            )
        self.update_odometry(
            telemetry.encoder_left,
            telemetry.encoder_right,
            telemetry.uptime_ms,
        )


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = CmdVelUSB()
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
