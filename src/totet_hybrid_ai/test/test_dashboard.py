"""Real HTTP boundaries; no ROS, motion or training fixture."""
import importlib
import json
import socket
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest


def dashboard_class():
    try:
        module = importlib.import_module('totet_hybrid_ai.dashboard')
    except ModuleNotFoundError:
        pytest.fail('GET-only Dashboard has not been implemented')
    return module.Dashboard


def fixture_snapshot():
    return {'state': 'READY_SHADOW', 'reasons': [], 'sensors': {'scan': {'valid': True, 'state': 'FRESH', 'age_sec': .02}},
            'tf_valid': True, 'models': {'dl': {'valid': True, 'state': 'READY', 'output': [.1]}},
            'geometry': {'risk': .2}, 'motion_permission': False, 'events': [],
            'provenance': 'SYNTHETIC_TEST_ONLY', 'generated_mono': time.monotonic(),
            'metrics': {'dl_ms': 3.2}, 'resources': {'cpu_percent': 12., 'ram_mb': 100., 'temperature_c': 48.},
            'scan_points': [[.1, .2]], 'history': [{'dl_ms': 3.2, 'rl_ms': 4.1}]}


def fetch(server, path='/api/status', method='GET', data=None):
    request = Request(f'http://127.0.0.1:{server.port}{path}', method=method, data=data)
    return urlopen(request, timeout=3)


def test_fixture_provenance_and_false_motion_permission_reach_http():
    server = dashboard_class()(fixture_snapshot, port=0).start()
    try:
        with fetch(server) as response:
            value = json.load(response)
            assert response.headers['Cache-Control'] == 'no-store'
        assert value['provenance'] == 'SYNTHETIC_TEST_ONLY'
        assert value['motion_permission'] is False
        assert value['resources']['temperature_c'] == 48.
    finally:
        server.close()


@pytest.mark.parametrize('method', ['POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS'])
def test_mutation_methods_have_no_endpoint(method):
    server = dashboard_class()(fixture_snapshot, port=0).start()
    try:
        with pytest.raises(HTTPError) as caught:
            fetch(server, method=method)
        assert caught.value.code == 405
    finally:
        server.close()


@pytest.mark.parametrize('timestamp', ['stale', 'future', 'absent'])
def test_untrusted_clock_clears_live_measurements(timestamp):
    value = fixture_snapshot()
    value['provenance'] = 'LIVE'
    value['generated_mono'] = {'stale': time.monotonic()-30, 'future': time.monotonic()+30, 'absent': None}[timestamp]
    server = dashboard_class()(lambda: value, port=0).start()
    try:
        result = json.load(fetch(server))
        assert result['provenance'] == 'OFFLINE'
        assert result['state'] == 'OFFLINE'
        assert result['sensors'] == {} and result['models'] == {}
        assert result['resources'] == {} and result['scan_points'] == []
        assert result['history'] == []
    finally:
        server.close()


def test_provider_exception_clears_previous_live_snapshot():
    failed = threading.Event()
    def provider():
        if failed.is_set():
            raise RuntimeError('fixture disconnected')
        value = fixture_snapshot()
        value['provenance'] = 'LIVE'
        return value
    server = dashboard_class()(provider, port=0).start()
    try:
        assert json.load(fetch(server))['provenance'] == 'LIVE'
        failed.set()
        time.sleep(.65)
        result = json.load(fetch(server))
        assert result['provenance'] == 'OFFLINE' and result['resources'] == {}
    finally:
        server.close()


def test_nonloopback_bind_is_rejected():
    with pytest.raises(ValueError):
        dashboard_class()(fixture_snapshot, host='0.0.0.0', port=0)


def test_get_body_and_unknown_paths_are_rejected():
    server = dashboard_class()(fixture_snapshot, port=0).start()
    try:
        for path, data, code in [('/api/status', b'write', 413), ('/api/arm', None, 404), ('/../supervisor.py', None, 404)]:
            with pytest.raises(HTTPError) as caught:
                fetch(server, path=path, data=data)
            assert caught.value.code == code
        assert 'TOTET' in fetch(server, '/').read().decode()
        assert fetch(server, '/app.js').headers['Content-Type'].startswith('application/javascript')
    finally:
        server.close()


def test_slow_http_clients_are_bounded_and_time_out():
    server = dashboard_class()(fixture_snapshot, port=0).start()
    sockets = []
    try:
        for _ in range(12):
            client = socket.create_connection(('127.0.0.1', server.port), timeout=1)
            client.sendall(b'GET /api/status HTTP/1.1\r\n')
            sockets.append(client)
        time.sleep(.1)
        assert len([t for t in threading.enumerate() if t.name.startswith('hybrid-http-client')]) <= 4
        time.sleep(2.2)
        assert json.load(fetch(server))['provenance'] == 'SYNTHETIC_TEST_ONLY'
    finally:
        for client in sockets:
            client.close()
        server.close()


def test_nonfinite_and_unbounded_provider_data_cannot_break_json():
    def provider():
        value = fixture_snapshot()
        value['resources']['cpu_percent'] = float('nan')
        value['scan_points'] = [[1., 2.]] * 10000
        value['history'] = [{'dl_ms': 1.}] * 1000
        value['motion_permission'] = True
        return value
    server = dashboard_class()(provider, port=0).start()
    try:
        result = json.load(fetch(server))
        assert result['resources']['cpu_percent'] is None
        assert len(result['scan_points']) <= 4096 and len(result['history']) <= 300
        assert result['motion_permission'] is False
    finally:
        server.close()
