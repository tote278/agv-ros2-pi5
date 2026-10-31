"""Optional IMU receiver inside the existing serial owner; no serial writes."""
import json
import math
import time

from sensor_msgs.msg import Imu
from std_msgs.msg import String

from .protocol import ProtocolError, parse_imu


def diagonal3(values):
    if len(values) != 3 or not all(math.isfinite(v) and v > 0 for v in values):
        raise ValueError('IMU covariance needs three positive finite variances')
    result = [0.0] * 9
    result[0], result[4], result[8] = values
    return result


class ImuReceiver:
    def __init__(self, node):
        self.node = node
        self.frame = node.declare_parameter('imu_frame', 'imu_link').value
        # Provisional uncertainty floors, NOT a measured sensor noise model.
        # sigma gyro=0.05 rad/s (~2.9 deg/s), accel=0.5 m/s2.
        self.gyro_cov = diagonal3(node.declare_parameter(
            'imu_gyro_covariance_diagonal', [0.0025] * 3).value)
        self.accel_cov = diagonal3(node.declare_parameter(
            'imu_accel_covariance_diagonal', [0.25] * 3).value)
        self.pub = node.create_publisher(Imu, '/imu/data_raw', 10)
        self.status_pub = node.create_publisher(String, '/imu/status', 10)
        self.last_packet = None
        self.last_sample = None
        self.status = {'present': False, 'valid': False, 'reason': 'no IMU frame'}
        self.timer = node.create_timer(1.0, self.publish_status)

    def accept(self, frame):
        try:
            sample = parse_imu(frame)
        except ProtocolError as error:
            self.node.get_logger().warning(f'Ignoring IMU frame: {error}', throttle_duration_sec=5)
            return
        self.last_packet = time.monotonic()
        self.status = {
            'present': sample.present, 'valid': sample.valid and sample.age_ms <= 150,
            'imu_age_ms': sample.age_ms,
            'calibration': {
                'sys': sample.calibration_sys,
                'gyr': sample.calibration_gyro,
                'acc': sample.calibration_accel,
                'mag': sample.calibration_mag,
            },
            'system_status': sample.status, 'error': sample.error,
            'transport_error': sample.transport_error,
            'failed_step': sample.failed_step,
            'chip_id': hex(sample.chip_id), 'uptime_ms': sample.uptime_ms,
            'quaternion_xyzw_diagnostic_only': sample.quaternion_xyzw,
        }
        if not self.status['valid'] or sample.uptime_ms == self.last_sample:
            return
        self.last_sample = sample.uptime_ms
        message = Imu()
        message.header.stamp = self.node.get_clock().now().to_msg()
        message.header.frame_id = self.frame
        # Sensor quaternion reference/mounting not yet validated for ROS ENU.
        message.orientation_covariance[0] = -1.0
        message.orientation.w = 1.0
        message.angular_velocity.x, message.angular_velocity.y, message.angular_velocity.z = sample.gyro_rad_s
        message.linear_acceleration.x, message.linear_acceleration.y, message.linear_acceleration.z = sample.accel_m_s2
        message.angular_velocity_covariance = self.gyro_cov
        message.linear_acceleration_covariance = self.accel_cov
        self.pub.publish(message)

    def publish_status(self):
        status = dict(self.status)
        age = None if self.last_packet is None else time.monotonic() - self.last_packet
        status['receive_age_s'] = age
        if age is None or age > 0.5:
            status['valid'] = False
            status['reason'] = 'IMU telemetry missing/stale'
        self.status_pub.publish(String(data=json.dumps(status)))
