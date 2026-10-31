import math
import unittest

from pi_esp32_bridge.cmd_vel_uart import (
    CmdVelUART,
    integrate_diff_drive,
    signed_int32_delta,
)
from pi_esp32_bridge.protocol import (
    ProtocolError,
    decode_frame,
    encode_frame,
    parse_telemetry,
)


class OdometryMathTest(unittest.TestCase):
    WHEEL_RADIUS = 0.034
    CPR_LEFT = 747.8
    CPR_RIGHT = 749.2

    def test_int32_rollover_forward(self):
        self.assertEqual(
            signed_int32_delta(-(1 << 31), (1 << 31) - 1),
            1,
        )

    def test_int32_rollover_reverse(self):
        self.assertEqual(
            signed_int32_delta((1 << 31) - 1, -(1 << 31)),
            -1,
        )

    def test_midpoint_straight_line(self):
        x, y, theta, distance, delta_theta = integrate_diff_drive(
            0.0, 0.0, 0.0, 0.1, 0.1, 0.218
        )
        self.assertAlmostEqual(x, 0.1)
        self.assertAlmostEqual(y, 0.0)
        self.assertAlmostEqual(theta, 0.0)
        self.assertAlmostEqual(distance, 0.1)
        self.assertAlmostEqual(delta_theta, 0.0)

    def test_midpoint_turn_sign(self):
        x, y, theta, _, delta_theta = integrate_diff_drive(
            0.0, 0.0, 0.0, 0.05, 0.10, 0.218
        )
        self.assertGreater(x, 0.0)
        self.assertGreater(y, 0.0)
        self.assertGreater(theta, 0.0)
        self.assertGreater(delta_theta, 0.0)
        self.assertLessEqual(abs(theta), math.pi)

    def test_measured_cpr_and_forward_encoder_signs(self):
        circumference = 2.0 * math.pi * self.WHEEL_RADIUS
        raw_left = self.CPR_LEFT
        raw_right = -self.CPR_RIGHT
        distance_left = 1 * raw_left / self.CPR_LEFT * circumference
        distance_right = -1 * raw_right / self.CPR_RIGHT * circumference
        self.assertAlmostEqual(distance_left, circumference)
        self.assertAlmostEqual(distance_right, circumference)

        x, y, theta, distance, delta_theta = integrate_diff_drive(
            0.0, 0.0, 0.0, distance_left, distance_right, 0.218
        )
        self.assertAlmostEqual(x, circumference)
        self.assertAlmostEqual(y, 0.0)
        self.assertAlmostEqual(theta, 0.0)
        self.assertAlmostEqual(distance, circumference)
        self.assertAlmostEqual(delta_theta, 0.0)

    def test_rejects_encoder_outside_int32(self):
        frame = decode_frame(encode_frame(
            'TEL', 1,
            (100, 1 << 31, 0, 0.0, 0.0, -1.0, -1.0, -1.0, 1, 10),
        ))
        with self.assertRaisesRegex(ProtocolError, 'int32'):
            parse_telemetry(frame)

    def test_serial_backlog_processes_complete_lines_before_size_limit(self):
        payload = b'ACK\n' * (CmdVelUART.MAX_RX_BUFFER // 4 + 10)

        class FakeSerial:
            in_waiting = len(payload)

            def read(self, _size):
                return payload

        class FakeBridge:
            ser = FakeSerial()
            rx_buffer = bytearray()
            MAX_RX_BUFFER = CmdVelUART.MAX_RX_BUFFER

            def __init__(self):
                self.lines = []

            def handle_serial_line(self, line):
                self.lines.append(line)

        bridge = FakeBridge()
        CmdVelUART.poll_serial(bridge)
        self.assertEqual(len(bridge.lines), len(payload.splitlines()))
        self.assertEqual(bridge.rx_buffer, bytearray())


if __name__ == '__main__':
    unittest.main()
