import math
import unittest
from pi_esp32_bridge.protocol import encode_frame, decode_frame, parse_imu, parse_telemetry, ProtocolError
from pi_esp32_bridge.imu_receiver import diagonal3


class ImuProtocolTest(unittest.TestCase):
    def values(self):
        return [1000, 0, -160, 1440, 0, 0, 981, 0, 0, 0, 16384,
                3, 3, 2, 0, 1, 1, 5, 5, 0, 0, 255, 160]

    def test_units_order_and_wire_size(self):
        raw = encode_frame('IMU', 3, self.values())
        self.assertLess(len(raw), 256)
        sample = parse_imu(decode_frame(raw))
        self.assertAlmostEqual(sample.gyro_rad_s[2], math.pi / 2)
        self.assertAlmostEqual(sample.accel_m_s2[2], 9.81)
        self.assertEqual(sample.quaternion_xyzw, (0, 0, 0, 1))
        self.assertEqual((sample.calibration_sys, sample.calibration_gyro,
                          sample.calibration_accel, sample.calibration_mag),
                         (3, 3, 2, 0))

    def test_bad_status_and_integer_range(self):
        for index, value in [(1, 32768), (0, -1), (11, 4), (15, 2),
                             (22, 0), (19, 1)]:
            values = self.values(); values[index] = value
            with self.assertRaises(ProtocolError):
                parse_imu(decode_frame(encode_frame('IMU', 0, values)))

    def test_bad_checksum_rejected(self):
        raw = encode_frame('IMU', 0, self.values()).replace(b'1000', b'1001')
        with self.assertRaises(ProtocolError): decode_frame(raw)

    def test_tel_still_identical(self):
        fields = (1000, 10, -11, 0., 0., -1., -1., -1., 1, 500, 0, 0, 130, 1000)
        value = parse_telemetry(decode_frame(encode_frame('TEL', 0, fields)))
        self.assertEqual(value.encoder_right, -11)
        self.assertEqual(value.pwm_frequency_hz, 1000)

    def test_covariance_rejects_false_certainty(self):
        for values in ([0, 1, 1], [1, float('nan'), 1], [1, 2]):
            with self.assertRaises(ValueError): diagonal3(values)


if __name__ == '__main__': unittest.main()
