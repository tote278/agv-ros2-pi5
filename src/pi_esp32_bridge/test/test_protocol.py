import io
import unittest
from contextlib import redirect_stderr

from pi_esp32_bridge.serial_console import receive_available
from pi_esp32_bridge.cmd_vel_usb import validate_mapping_pwm

from pi_esp32_bridge.protocol import (
    LineFramer,
    ProtocolError,
    decode_frame,
    encode_frame,
    parse_telemetry,
)


class ProtocolTest(unittest.TestCase):
    def test_command_round_trip(self):
        raw = encode_frame('CMD', 42, (0.125, -0.5))
        frame = decode_frame(raw)
        self.assertEqual(frame.frame_type, 'CMD')
        self.assertEqual(frame.sequence, 42)
        self.assertEqual(frame.fields, ('0.1250', '-0.5000'))

    def test_checksum_failure(self):
        raw = bytearray(encode_frame('PING', 7))
        raw[4] ^= 1
        with self.assertRaisesRegex(ProtocolError, 'checksum mismatch'):
            decode_frame(bytes(raw))

    def test_rejects_non_finite_command(self):
        with self.assertRaisesRegex(ProtocolError, 'non-finite'):
            encode_frame('CMD', 1, (float('nan'), 0.0))

    def test_parse_telemetry(self):
        frame = decode_frame(encode_frame(
            'TEL', 9,
            (1000, 10, -11, 2.5, -3.5, -1.0, 420.0, -1.0, 1, 25),
        ))
        telemetry = parse_telemetry(frame)
        self.assertEqual(telemetry.encoder_left, 10)
        self.assertEqual(telemetry.encoder_right, -11)
        self.assertTrue(telemetry.safety_stop)
        self.assertEqual(telemetry.ultrasonic_center_mm, 420.0)
        self.assertIsNone(telemetry.mapping_pwm)

    def test_parse_mapping_pwm_telemetry(self):
        frame = decode_frame(encode_frame(
            'TEL', 10,
            (
                1050, 12, -13, 3.0, -4.0, -1.0, -1.0, -1.0, 0, 25,
                115, -120, 120, 1000,
            ),
        ))
        telemetry = parse_telemetry(frame)
        self.assertEqual(telemetry.pwm_left, 115)
        self.assertEqual(telemetry.pwm_right, -120)
        self.assertEqual(telemetry.mapping_pwm, 120)
        self.assertEqual(telemetry.pwm_frequency_hz, 1000)

    def test_mapping_pwm_validation(self):
        for value in (110, 120, 130, 140):
            self.assertTrue(validate_mapping_pwm(value))
        for value in (0, 100, 109, 141, 255, 120.0, True):
            self.assertFalse(validate_mapping_pwm(value))

    def test_line_framer_handles_chunks(self):
        first = encode_frame('PING', 1)
        second = encode_frame('PING', 2)
        framer = LineFramer()
        self.assertEqual(framer.feed(first[:5]), [])
        lines = framer.feed(first[5:] + second)
        self.assertEqual([decode_frame(line).sequence for line in lines], [1, 2])


    def test_console_keeps_valid_frame_after_noise(self):
        valid = encode_frame('PING', 17)

        class FakePort:
            in_waiting = len(valid) + len(b'boot noise\n')

            def read(self, _size):
                return b'boot noise\n' + valid

        frames = receive_available(FakePort(), LineFramer())
        self.assertEqual([frame.sequence for frame in frames], [17])

    def test_console_recovers_after_oversized_boot_noise(self):
        valid = encode_frame('PING', 18)

        class FakePort:
            def __init__(self):
                self.chunks = [b'x' * 65, valid]

            @property
            def in_waiting(self):
                return len(self.chunks[0])

            def read(self, _size):
                return self.chunks.pop(0)

        port = FakePort()
        framer = LineFramer(maximum=64)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(receive_available(port, framer), [])
        frames = receive_available(port, framer)
        self.assertEqual([frame.sequence for frame in frames], [18])


if __name__ == '__main__':
    unittest.main()
