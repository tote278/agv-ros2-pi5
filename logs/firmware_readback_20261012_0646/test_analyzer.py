"""Offline fixtures only; never imports serial or ROS."""
import importlib.util
import unittest
from pathlib import Path

root = Path(__file__).parent
spec = importlib.util.spec_from_file_location('analysis', root / 'analyze_readback.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class ReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = Path('/home/nhomtote/.cache/arduino/sketches/42A91F7C8E9F0D55B5BEC18A705E7752')
        cls.app = (root / 'candidate/application.bin').read_bytes()
        raw = bytearray(b'\xff' * 0x400000)
        raw[0x8000:0x8c00] = (cache / 'esp32_robot.ino.partitions.bin').read_bytes()
        raw[0xe000:0x10000] = (cache / 'boot_app0.bin').read_bytes()
        raw[0x10000:0x10000 + len(cls.app)] = cls.app
        cls.raw = bytes(raw)

    def test_valid_image(self):
        self.assertEqual(m.image(self.app), self.app)

    def test_selected_image(self):
        selected = m.analyze(self.raw, self.raw, self.app)['selected_image']
        self.assertEqual(selected['offset'], 0x10000)
        self.assertTrue(selected['candidate_match'])

    def test_erased_slot_not_bootable(self):
        slot = m.analyze(self.raw, self.raw, self.app)['applications'][1]
        self.assertFalse(slot['valid'])
        self.assertTrue(slot['erased'])

    def test_mismatched_dumps(self):
        with self.assertRaises(ValueError):
            m.analyze(self.raw, self.raw[:-1], self.app)

    def test_truncated_image(self):
        with self.assertRaises(ValueError):
            m.image(self.app[:-1])

    def test_corrupt_image_hash(self):
        with self.assertRaises(ValueError):
            m.image(self.app[:-1] + bytes([self.app[-1] ^ 1]))

    def test_corrupt_partition_md5(self):
        raw = bytearray(self.raw)
        raw[0x8010] ^= 1
        with self.assertRaises(ValueError):
            m.partition_table(raw)

    def test_both_ota_crc_invalid(self):
        raw = bytearray(self.raw)
        raw[0xe000 + 28] ^= 1
        raw[0xf000 + 28] ^= 1
        self.assertIsNone(m.analyze(bytes(raw), bytes(raw), self.app)['selected_image'])

    def test_invalid_state_not_selected(self):
        raw = bytearray(self.raw)
        raw[0xe000 + 24:0xe000 + 28] = (3).to_bytes(4, 'little')
        raw[0xf000 + 28] ^= 1
        self.assertIsNone(m.analyze(bytes(raw), bytes(raw), self.app)['selected_image'])


if __name__ == '__main__':
    unittest.main()
