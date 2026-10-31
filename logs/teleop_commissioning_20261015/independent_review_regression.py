"""Bounded offline review regressions. No Node construction or real serial."""
import copy

import pi_esp32_bridge.cmd_vel_usb as usb
from pi_esp32_bridge.protocol import encode_frame
from test_commissioning_authorization import gate, token
from test_commissioning_bridge import prepare


def test_unsigned_envelope_cannot_replay_consumed_approval():
    state = gate.__wrapped__()
    authorization, _, _ = state
    receipt = token(authorization)
    assert authorization.accept(receipt, scope='ULTRASONIC_COMMISSIONING', stationary=True)
    modified = copy.deepcopy(receipt)
    modified['unsigned_transport_note'] = 'same signed approval, different envelope'
    assert not authorization.accept(modified, scope='ULTRASONIC_COMMISSIONING', stationary=True)


def test_revocation_timer_shares_stop_retry_budget(tmp_path, monkeypatch):
    state = gate.__wrapped__()
    node, _, clock, wall = prepare(state, tmp_path)
    monkeypatch.setattr(usb.time, 'monotonic', lambda: clock[0])
    error = encode_frame('ERR', 0, ('TOO_LONG',)).decode()
    for i in range(20):
        clock[0] = 101.0 + i*.02
        wall[0] = 1001.0 + i*.02
        node.handle_serial_line(error)
        node.ultrasonic_stop_timer()
    assert all(b',0.0000,0.0000,' in frame for frame in node.ser.writes)
    assert len(node.ser.writes) <= 2
