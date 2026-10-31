"""No hardware: mocks all serial operations and elapsed time."""
import importlib.util
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('cap', Path(__file__).with_name('restore_and_capture.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
from pi_esp32_bridge.protocol import encode_frame


class FakeSerial:
    def __init__(self):
        self.dtr = self.rts = self.opened = self.closed = False
        self.port = None
        self.n = 0

    def open(self): self.opened = True
    def close(self): self.closed = True
    def fileno(self): return -100
    def reset_input_buffer(self): pass
    def write(self, *args): raise AssertionError('No bytes may be written')

    def read(self, *args):
        self.n += 1
        if self.n == 1:
            return encode_frame('HELLO', 0, ['esp32_robot', 2, '110', 1000, 8, 110, 120, 140])
        return encode_frame('TEL', self.n, [self.n * 50, 0, 0, 0, 0, -1, -1, -1, 1, 9999, 0, 0, 120, 1000])


ser, now = FakeSerial(), [0]


def clock():
    now[0] += 0.3
    return now[0]


with tempfile.TemporaryDirectory(prefix='totet_capture_mock_') as td:
    out = Path(td) / 'capture.jsonl'
    argv = ['capture', '--motor-power-isolated', '--reset-approved', '--output']
    with patch.object(m.serial, 'Serial', return_value=ser), \
         patch.object(m.subprocess, 'run', return_value=SimpleNamespace(returncode=1)), \
         patch.object(m.termios, 'tcgetattr', return_value=[0, 0, m.termios.HUPCL, 0, 0, 0]), \
         patch.object(m.termios, 'tcsetattr'), \
         patch.object(m.time, 'monotonic', side_effect=clock), \
         patch.object(m.time, 'sleep'), patch.object(sys, 'argv', argv + [str(out)]):
        m.main()
    assert ser.opened and ser.closed and not ser.dtr and not ser.rts
    assert 'HELLO' in out.read_text() and 'telemetry' in out.read_text()
    with patch.object(m.subprocess, 'run', return_value=SimpleNamespace(returncode=0)), \
         patch.object(sys, 'argv', argv + [str(Path(td) / 'owner.jsonl')]):
        try:
            m.main()
        except SystemExit as e:
            assert 'serial has owner' in str(e)
        else:
            raise AssertionError('Owner not blocked')
    with patch.object(sys, 'argv', argv + [str(out)]):
        try:
            m.main()
        except SystemExit as e:
            assert 'overwrite' in str(e)
        else:
            raise AssertionError('Existing evidence not blocked')
print('PASS: capture mock/reset release/no-write/owner/overwrite; no physical port opened')
