import time
import pytest
from fastapi.testclient import TestClient

from mobile_app.encoder_diag_backend.server import create_app
from mobile_app.encoder_diag_backend.tests.mock_adapter import MockAdapter


def until(ws, predicate):
    for _ in range(150):
        packet = ws.receive_json()
        if predicate(packet):
            return packet
    raise AssertionError('No matching packet')


def telemetry(ws):
    return until(ws, lambda p: p['type'] == 'telemetry')


def test_HTTP_WEBSOCKET_READONLY(tmp_path):
    adapter = MockAdapter(threaded=True)
    with TestClient(create_app(adapter, tmp_path)) as client:
        response = client.get('/')
        assert response.status_code == 200
        assert 'Motor &amp; Encoder' in response.text
        assert client.get('/app.js').status_code == 200
        assert client.get('/style.css').status_code == 200
        assert client.get('/api/export/samples').status_code == 404
        with client.websocket_connect('/ws') as ws:
            assert ws.receive_json()['type'] == 'hello'
            assert telemetry(ws)['safety']['bench'] is False
            time.sleep(.15)
        assert adapter.commands == []
        assert client.get('/api/state').json()['nonzero_count'] == 0


def test_WS_DISCONNECT_ZERO_INTEGRATION(tmp_path):
    adapter = MockAdapter(threaded=True)
    with TestClient(create_app(adapter, tmp_path)) as client:
        with client.websocket_connect('/ws') as ws:
            ws.receive_json()
            lease = telemetry(ws)['lease_id']
            ws.send_json(dict(action='arm', seq=1, bench=True, confirmed=True, lease=lease))
            until(ws, lambda p: p['type'] == 'ack' and p['action'] == 'arm')
            ws.send_json(dict(action='press', seq=2, linear=.08, lease=lease))
            until(ws, lambda p: p['type'] == 'ack' and p['action'] == 'press')
        for _ in range(100):
            if adapter.commands and adapter.commands[-1] == (0, 0):
                break
            time.sleep(.01)
        assert adapter.commands[-1] == (0, 0)
        assert client.get('/api/state').json()['safety']['bench'] is False
        with client.websocket_connect('/ws') as ws:
            ws.receive_json()
            lease = telemetry(ws)['lease_id']
            ws.send_json(dict(action='press', seq=1, linear=.08, lease=lease))
            error = until(ws, lambda p: p['type'] == 'error')
            assert 'REQUIRED' in error['message']


def test_CSV_HTTP_EXPORT(tmp_path):
    adapter = MockAdapter(threaded=True)
    with TestClient(create_app(adapter, tmp_path)) as client:
        with client.websocket_connect('/ws') as ws:
            ws.receive_json()
            ws.send_json(dict(action='record_start', seq=1))
            until(ws, lambda p: p['type'] == 'ack' and p['action'] == 'record_start')
            time.sleep(.15)
            live_export = client.get('/api/export/samples')
            assert live_export.status_code == 200
            assert live_export.text.startswith('timestamp,encoder_left_raw')
            ws.send_json(dict(action='record_stop', seq=2))
            until(ws, lambda p: p['type'] == 'ack' and p['action'] == 'record_stop')
        response = client.get('/api/export/samples')
        assert response.status_code == 200
        assert response.text.startswith('timestamp,encoder_left_raw')
        assert len(response.text.splitlines()) >= 2
        assert client.get('/api/export/events').status_code == 200
        assert client.get('/api/export/../../etc/passwd').status_code == 404
        assert adapter.commands == []


def test_CROSS_ORIGIN_WS_BLOCK(tmp_path):
    adapter = MockAdapter(threaded=True)
    with TestClient(create_app(adapter, tmp_path)) as client:
        with pytest.raises(Exception):
            with client.websocket_connect('/ws', headers={'origin': 'http://attacker.invalid'}):
                pass
        assert adapter.commands == []


def test_PRESS_CONFLICT_INTEGRATION(tmp_path):
    adapter = MockAdapter(threaded=True)
    adapter.conflicts = ['/control_center']
    with TestClient(create_app(adapter, tmp_path)) as client:
        with client.websocket_connect('/ws') as ws:
            ws.receive_json()
            lease = telemetry(ws)['lease_id']
            ws.send_json(dict(action='arm', seq=1, bench=True, confirmed=True, lease=lease))
            error = until(ws, lambda p: p['type'] == 'error')
            assert error['message'] == 'CMD_VEL CONFLICT'
        assert not adapter.publisher and adapter.commands == []
