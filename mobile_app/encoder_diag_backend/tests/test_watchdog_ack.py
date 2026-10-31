from mobile_app.encoder_diag_backend.engine import DiagnosticEngine
from mobile_app.encoder_diag_backend.tests.mock_adapter import FakeClock, MockAdapter


def idle_watchdog(tmp_path):
    clock, adapter = FakeClock(), MockAdapter()
    engine = DiagnosticEngine(adapter, tmp_path, clock)
    adapter.attach(engine)
    adapter.start()
    engine.safety_value(True)  # Current firmware's expected idle no-command STOP.
    engine.arm('operator', True, True)
    assert adapter.commands == []  # Arming does NOT clear watchdog by itself.
    return engine, adapter, clock


def test_IDLE_WATCHDOG_ZERO_ACK_BEFORE_NONZERO(tmp_path):
    e, a, _ = idle_watchdog(tmp_path)
    e.press('operator', .05)
    assert a.commands == [(0, 0)]
    assert e.pending_command is not None
    e.safety_value(False)  # Fresh mock firmware acknowledgement of ZERO.
    e.tick()
    assert a.commands[-1] == (.05, 0)
    assert e.pending_command is None


def test_WATCHDOG_NO_ACK_ZERO_LOCK(tmp_path):
    e, a, c = idle_watchdog(tmp_path)
    e.press('operator', .05)
    for _ in range(7):
        c.advance(.05)
        e.heartbeat('operator')
        e.refresh()
        e.tick()
    assert not e.bench and not e.deadman
    assert e.last_reason == 'ESP32 ZERO ACK TIMEOUT'
    assert all(command == (0, 0) for command in a.commands)


def test_RELEASE_WHILE_WAITING_ACK_NO_REPLAY(tmp_path):
    e, a, _ = idle_watchdog(tmp_path)
    e.press('operator', .05)
    e.release('operator')
    e.safety_value(False)
    e.heartbeat('operator')
    e.tick()
    assert not e.deadman and e.pending_command is None
    assert all(command == (0, 0) for command in a.commands)


def test_WATCHDOG_STOP_WHILE_RUNNING_ZERO(tmp_path):
    e, a, _ = idle_watchdog(tmp_path)
    e.press('operator', .05)
    e.safety_value(False)
    e.tick()
    e.safety_value(True)
    assert a.commands[-1] == (0, 0)
    assert not e.bench and not e.deadman
