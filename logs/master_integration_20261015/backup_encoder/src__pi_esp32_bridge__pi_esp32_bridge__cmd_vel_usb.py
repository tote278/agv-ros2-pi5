"""ROS 2 adapter for the checksummed R1 USB-serial protocol."""

import math
import json
import time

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
from .ultrasonic_measurements import parse_measurements


PWM_MIN_ACTIVE = 110
PWM_DEFAULT = 120
PWM_MAX_MAPPING = 140


def lock_transport_motion(node, reason):
    """Revoke cached commands and release window after a wire/epoch fault."""
    node.latest_command = (0., 0.)
    node.last_cmd_time = None
    node.watchdog_stop_sent = False  # A failed STOP must remain retryable.
    node._stop_confirmation_pending = True
    node._stop_ack_sequence = None
    node.ultrasonic_guard.latched = True
    node.ultrasonic_guard.reason = reason
    node.ultrasonic_guard.clear_since = None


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
            ParameterDescriptor(read_only=True, description='Commissioning gate remains false; launch overrides cannot replace approved physical evidence'),
            ignore_override=True,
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
        # Explicit SI adapters in the same node; preserve all legacy mm topics.
        self.ultrasonic_si_publishers = {name: self.create_publisher(
            Float32, '/ultrasonic/'+name+'/distance_m', 10)
            for name in ('left', 'center', 'right')}

    def ultrasonic_status(self, request, response):
        response.success = True
        status = self.ultrasonic_guard.snapshot()
        status['telemetry_diagnostics'] = self.ultrasonic_diagnostics.snapshot()
        error_at = getattr(self, '_esp32_error_at', None)
        status['uart'] = {
            'command_protocol': 'R1',
            'esp32_error_count': getattr(self, '_esp32_error_count', 0),
            'last_error': getattr(self, '_esp32_error', None),
            'last_error_sequence': getattr(self, '_esp32_error_sequence', None),
            'last_error_age_sec': None if error_at is None else max(0., time.monotonic()-error_at),
            'stop_retry_period_sec': .5,
            'stop_confirmation_pending': getattr(self, '_stop_confirmation_pending', False),
        }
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

    def open_serial(self):
        if self.ser is not None or time.monotonic() < self.next_open_attempt:
            return
        lock_transport_motion(self, 'UART_RECONNECT: fresh evidence and acknowledgement required')
        # Base reconnect cannot replay cached motion after the lock above.
        CmdVelUART.open_serial(self)
        if self.ser is not None:
            self.watchdog_stop_sent = self.send_command(0., 0.)

    def close_serial_after_error(self, operation, error):
        lock_transport_motion(self, 'UART_'+operation.upper()+'_FAILED: '+str(error)[:160])
        CmdVelUART.close_serial_after_error(self, operation, error)

    def check_command_watchdog(self):
        if getattr(self, '_stop_confirmation_pending', False):
            now = time.monotonic()
            previous = getattr(self, '_stop_retry_at', None)
            if previous is None or now-previous >= .5:
                # Retry even when a rejected STOP produces no more ERR frames.
                # Keep this rate bound when UART is disconnected or writes fail.
                self._stop_retry_at = now
                self.watchdog_stop_sent = self.send_command(0., 0.)
            return
        CmdVelUART.check_command_watchdog(self)

    def send_command(self, linear, angular):
        if self.ser is None:
            return False
        # USB overrides the legacy implementation, so its output boundary must
        # enforce the same limits BEFORE fixed-point serialization/frame length.
        linear, angular = float(linear), float(angular)
        if not (math.isfinite(linear) and math.isfinite(angular)):
            linear = angular = 0.
        linear = max(-.08, min(.10, linear))
        angular = max(-.30, min(.30, angular))
        if (linear or angular) and not self.ultrasonic_guard.allow_motion():
            linear = angular = 0.
            self.latest_command = (0., 0.)
            self.last_cmd_time = None
        sequence = self.next_sequence()
        packet = encode_frame(
            'CMD', sequence,
            (float(linear), float(angular), self.mapping_pwm),
        )
        try:
            written = self.ser.write(packet)
            if written != len(packet):
                raise SerialException(f'Incomplete R1 write: {written}/{len(packet)} bytes')
            if linear == 0. and angular == 0.:
                self._stop_ack_sequence = sequence
                self._stop_retry_at = time.monotonic()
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
        elif frame.frame_type == 'UST':
            try:
                measurements = parse_measurements(frame)
            except ProtocolError as error:
                self.get_logger().warning(f'Ignoring invalid UST: {error}')
                return
            self.ultrasonic_guard.update_measurements(measurements)
            self.ultrasonic_stop_timer()
        elif frame.frame_type == 'ERR':
            detail = ','.join(frame.fields)
            now = time.monotonic()
            previous_stop = self.watchdog_stop_sent
            had_motion = any(self.latest_command)
            last_tx = getattr(self, '_stop_retry_at', None)
            self._esp32_error_count = getattr(self, '_esp32_error_count', 0)+1
            self._esp32_error = detail[:160]
            self._esp32_error_sequence = frame.sequence
            self._esp32_error_at = now
            # seq=0 TOO_LONG cannot be correlated to an accepted command; it
            # still invalidates the wire transaction and must never keep motion.
            lock_transport_motion(self, 'UART_ERR: '+detail[:160])
            # A rejected STOP can otherwise produce an ERR/STOP feedback flood.
            # Always stop fresh motion immediately, then retry at a bounded rate.
            if had_motion or not previous_stop or last_tx is None or now-last_tx >= .5:
                self.watchdog_stop_sent = self.send_command(0., 0.)
            else:
                self.watchdog_stop_sent = previous_stop
            last_log = getattr(self, '_esp32_error_log_at', None)
            if last_log is None or now-last_log >= 2.:
                self.get_logger().warning(
                    f'ESP32 error for seq={frame.sequence}: {detail}; motion latched, STOP only'
                )
                self._esp32_error_log_at = now
        elif frame.frame_type == 'HELLO':
            self.ultrasonic_diagnostics.accept_hello(frame)
            lock_transport_motion(self, 'ESP32_BOOT: commissioning epoch invalidated')
            # A new boot does not prove the same firmware/hardware identity.
            # Recommission with operator evidence; never inherit a prior true flag.
            self.ultrasonic_guard = UltrasonicGuard(
                clock=self.ultrasonic_guard.clock,
                hardware_verified=False)
            self.watchdog_stop_sent = self.send_command(0., 0.)
            self.get_logger().info(
                f'ESP32 hello: {",".join(frame.fields)}'
            )
        elif frame.frame_type == 'ACK':
            if (getattr(self, '_stop_confirmation_pending', False)
                    and frame.sequence == getattr(self, '_stop_ack_sequence', None)
                    and frame.fields in (('OK',), ('OUTPUT_DISABLED',))):
                self._stop_confirmation_pending = False
                # Wire acceptance is not commissioning, ARM or latch release.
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
        if not self.ultrasonic_guard.measurement_mode:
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
        for name, channel in self.ultrasonic_guard.snapshot()['channels'].items():
            # -1 remains an invalid sentinel, never a safe/clear distance.
            self.ultrasonic_si_publishers[name].publish(Float32(
                data=channel['distance_m'] if channel['distance_m'] is not None else -1.))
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
