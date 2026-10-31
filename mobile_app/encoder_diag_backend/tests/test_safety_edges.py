import time
import pytest
from fastapi.testclient import TestClient

from mobile_app.encoder_diag_backend.engine import DiagnosticEngine
from mobile_app.encoder_diag_backend.server import create_app
from mobile_app.encoder_diag_backend.tests.mock_adapter import FakeClock, MockAdapter
from mobile_app.encoder_diag_backend.tests.test_web import telemetry, until


def test_QUEUED_PRESS_EXPIRED_NO_REPLAY(tmp_path):
    adapter = MockAdapter(threaded=True)
    with TestClient(create_app(adapter, tmp_path)) as client:
        with client.websocket_connect('/ws') as ws:
            ws.receive_json()
            lease = telemetry(ws)['lease_id']
            ws.send_json(dict(action='arm', seq=1, bench=True, confirmed=True, lease=lease))
            until(ws, lambda p: p['type'] == 'ack' and p['action'] == 'arm')
            time.sleep(.4)
            ws.send_json(dict(action='press', seq=2, lease=lease, linear=.1))
            error = until(ws, lambda p: p['type'] == 'error')
            assert 'EXPIRED' in error['message']
            assert adapter.commands == []


def test_STALE_HEARTBEATS_CANNOT_EXTEND_RUN(tmp_path):
    adapter = MockAdapter(threaded=True)
    with TestClient(create_app(adapter, tmp_path)) as client:
        with client.websocket_connect('/ws') as ws:
            ws.receive_json()
            lease = telemetry(ws)['lease_id']
            ws.send_json(dict(action='arm', seq=1, bench=True, confirmed=True, lease=lease))
            until(ws, lambda p: p['type'] == 'ack' and p['action'] == 'arm')
            ws.send_json(dict(action='press', seq=2, lease=lease, linear=.05))
            until(ws, lambda p: p['type'] == 'ack' and p['action'] == 'press')
            time.sleep(.4)
            for sequence in range(3, 10):
                ws.send_json(dict(action='heartbeat', seq=sequence, lease=lease, held=True))
                time.sleep(.02)
            assert adapter.commands[-1] == (0, 0)
            assert not client.get('/api/state').json()['safety']['bench']


def test_EXPLICIT_ARMED_STOP_ZERO(tmp_path):
    clock, adapter = FakeClock(), MockAdapter()
    engine = DiagnosticEngine(adapter, tmp_path, clock)
    adapter.attach(engine)
    adapter.start()
    engine.arm('operator', True, True)
    engine.stop('OPERATOR STOP')
    assert adapter.commands == [(0, 0)]
    assert engine.post_stop['status'] == 'RUNNING'


def test_COASTING_NOT_FALSE_TICK(tmp_path):
    clock, adapter = FakeClock(), MockAdapter()
    engine = DiagnosticEngine(adapter, tmp_path, clock)
    adapter.attach(engine)
    adapter.start()
    engine.stop()
    clock.advance(.6)
    engine.value('left', 'rpm', 4.0)
    engine.value('left', 'pwm', 0)
    engine.raw('left', 12003)
    assert engine.post_stop['wheels']['left']['ticks'] == 3
    assert engine.post_stop['wheels']['left']['false_ticks'] == 0
    assert adapter.commands == []


def test_NON_DICT_WS_MESSAGE_FAILS_CLOSED(tmp_path):
    adapter = MockAdapter(threaded=True)
    with TestClient(create_app(adapter, tmp_path)) as client:
        with client.websocket_connect('/ws') as ws:
            ws.receive_json()
            ws.send_json(['bad'])
            assert until(ws, lambda p: p['type'] == 'error')['message'] == 'OBJECT REQUIRED'
        assert adapter.commands == []
