"""LOCAL_KEYBOARD auth/lease tests; synthetic key/status, no ROS or motion."""
import copy
import hashlib
import hmac
import json
import os
from pathlib import Path
import time
import threading
import pty
import signal
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient
import agv_mobile_api as api

KEY = b'SYNTHETIC_LOCAL_KEY_ONLY_32_BYTES!'
KEY = KEY.ljust(32, b'_')[:32]


@pytest.fixture
def rig(monkeypatch):
    app = api.create_app(mock=True, start_runtime=False)
    r = app.state.runtime
    r.mock = False
    r.config['safety']['live_commands_enabled'] = True
    r.auth.enabled = True
    monkeypatch.setattr(r.auth, 'configured', lambda: True)
    monkeypatch.setattr(r.auth, 'valid', lambda _: False)  # No PIN session.
    r.local_keyboard_key = KEY
    r.local_host_boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    monkeypatch.setattr(r, '_local_terminal_valid', lambda _: True, raising=False)
    selected, stopped = [], []
    state = {'available': True, 'key_available': True, 'graph_errors': [],
             'last_output': [0., 0.], 'armed': False, 'phase': 'STOPPED',
             'active_source': None}
    r.bridge.command_mux = NS(snapshot=lambda: dict(state), stop=lambda: stopped.append(True))
    monkeypatch.setattr(r.bridge, 'select_command_source', lambda s: (selected.append(s) or True, 'TEST_ONLY'), raising=False)
    snapshot = {'mode': 'MAPPING', 'ros_ready': True,
        'robot_safety': {'fresh': True, 'status': {'manual_approval': {'authorized': False}}}}
    monkeypatch.setattr(r.bridge, 'snapshot', lambda: copy.deepcopy(snapshot))
    with TestClient(app, client=('127.0.0.1', 23456)) as client:
        yield r, client, selected, stopped, state


def signed(payload):
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return {'payload': payload, 'signature': hmac.new(KEY, raw, hashlib.sha256).hexdigest()}


def envelope(r, action='open', sequence=1, session_id=''):
    return signed({'version': 1, 'scope': 'LOCAL_KEYBOARD',
        'api_instance': r.backend_id, 'host_boot_id': r.local_host_boot,
        'uid': os.getuid(), 'pid': 123, 'start_ticks': '12345', 'tty': '/dev/pts/99',
        'action': action, 'sequence': sequence, 'session_id': session_id,
        'nonce': 'a' * 32, 'issued_at': time.time()})


def post(client, body):
    return client.post('/api/v1/control/local_keyboard', json=body)


def test_open_authenticates_without_pin_selects_only_and_never_arms(rig):
    r, c, selected, stopped, state = rig
    response = post(c, envelope(r))
    assert response.status_code == 200
    assert response.json()['armed'] is False
    assert selected == ['KEYBOARD'] and r.arm_owner is None
    assert r.source_selection_live()


@pytest.mark.parametrize('field,value', [('uid', 999999), ('api_instance', 'old_boot_api'), ('issued_at', 0.)])
def test_stale_or_wrong_identity_requests_are_rejected(rig, field, value):
    r, c, selected, *_ = rig
    request = envelope(r)
    request['payload'][field] = value
    request = signed(request['payload'])
    assert post(c, request).status_code == 403
    assert selected == []


def test_bad_signature_and_replay_cannot_create_owners(rig):
    r, c, selected, *_ = rig
    request = envelope(r)
    bad = copy.deepcopy(request); bad['signature'] = '0' * 64
    assert post(c, bad).status_code == 403
    assert post(c, request).status_code == 200
    assert post(c, request).status_code == 409
    assert selected == ['KEYBOARD']


def test_drive_intent_without_manual_approval_stays_disarmed(rig):
    r, c, selected, _, state = rig
    session = post(c, envelope(r)).json()['session_id']
    state.update(active_source='KEYBOARD', phase='SELECTED')
    response = post(c, envelope(r, 'arm', 2, session))
    assert response.status_code == 409
    assert response.json()['detail']['code'] == 'MANUAL_APPROVAL_PENDING'
    assert r.arm_owner is None


def test_heartbeat_timeout_and_explicit_close_release_source(rig):
    r, c, _, stopped, _ = rig
    session = post(c, envelope(r)).json()['session_id']
    assert post(c, envelope(r, 'ping', 2, session)).status_code == 200
    ident = r.source_connection
    r.control_connections[ident]['ping'] -= 1.
    assert not r.source_selection_live()
    r.expire_local_keyboard()
    assert stopped and r.source_owner is None and r.local_keyboard is None


def test_existing_other_source_cannot_be_silently_taken_over(rig):
    r, c, selected, _, state = rig
    state.update(active_source='WEB', phase='SELECTED')
    assert post(c, envelope(r)).status_code == 409
    assert selected == []


def test_valid_signed_mode_uses_shared_arm_gates_without_pin_or_browser(rig, monkeypatch):
    r, c, _, _, state = rig
    session = post(c, envelope(r)).json()['session_id']
    state.update(active_source='KEYBOARD', phase='SELECTED')
    # Synthetic Bridge-accepted evidence only: never emitted to ROS/real issuer.
    accepted = {'authorized': True, 'scope': 'MANUAL_SUPERVISED',
        'operation_mode': 'MAPPING_MANUAL', 'control_mode': 'MANUAL_OPEN_LOOP',
        'acceptance_stage': 'INITIAL_TRIAL', 'command_profile': 'MAPPING_020_V1',
        'allowed_sources': ['KEYBOARD'], 'operator_stationary_observed': True,
        'odometry_trusted': False,
        'limits': {'linear_m_s': .20, 'reverse_m_s': .03, 'angular_rad_s': .05}}
    monkeypatch.setattr(r.bridge, 'snapshot', lambda: {'nav_state': 'NOT_READY',
        'robot_safety': {'status': {'manual_approval': accepted}}})
    monkeypatch.setattr(r, 'arm_gate', lambda: {'ready': True, 'reasons': []})
    monkeypatch.setattr(r.bridge, 'acknowledge_control', lambda: True, raising=False)
    r.bridge.lock = threading.RLock()
    assert r.arm_owner is None
    response = post(c, envelope(r, 'arm', 2, session))
    assert response.status_code == 200 and response.json()['armed'] is True
    assert r.motion_enabled and r.source_selection_live()
    assert r.auth.valid(r.arm_owner) is False  # Auth came from signed local TTY.
    assert post(c, envelope(r, 'close', 3, session)).status_code == 200
    assert r.arm_owner is None and r.source_owner is None


def test_close_is_a_zero_only_release_not_an_arm_request(rig):
    r, c, _, stopped, _ = rig
    session = post(c, envelope(r)).json()['session_id']
    result = post(c, envelope(r, 'close', 2, session))
    assert result.status_code == 200 and result.json()['released'] is True
    assert stopped and r.local_keyboard is None and r.arm_owner is None


def test_peer_foreground_tty_auth_does_not_require_api_to_own_that_tty():
    read_fd, write_fd = os.pipe()
    child, master = pty.fork()
    if child == 0:
        try:
            os.close(read_fd)
            identity = {'pid': os.getpid(), 'uid': os.getuid(), 'tty': os.ttyname(0),
                'start_ticks': Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19]}
            os.write(write_fd, json.dumps(identity).encode());os.close(write_fd)
            signal.pause()
        finally:os._exit(0)
    os.close(write_fd)
    try:
        identity = json.loads(os.read(read_fd, 2048))
        assert api.Runtime._local_terminal_valid(NS(), identity) is True
    finally:
        os.close(read_fd);os.close(master)
        try:os.kill(child, signal.SIGTERM)
        except ProcessLookupError:pass
        os.waitpid(child, 0)


def test_local_auth_does_not_require_web_pin_configuration_or_unlock_web(rig, monkeypatch):
    r, c, selected, *_ = rig
    monkeypatch.setattr(r.auth, 'configured', lambda: False)
    assert r.commands_enabled is False  # Existing Web command gate stays locked.
    response = post(c, envelope(r))
    assert response.status_code == 200
    assert selected == ['KEYBOARD']
    assert r.operator_commands_enabled(r.source_owner)
    assert r.commands_enabled is False


def test_web_session_cannot_arm_a_terminal_owned_source(rig, monkeypatch):
    r, c, *_ = rig
    assert post(c, envelope(r)).status_code == 200
    monkeypatch.setattr(r.auth, 'valid', lambda token: token == 'SYNTHETIC_WEB')
    monkeypatch.setattr(r, 'arm_gate', lambda: {'ready': True, 'reasons': []})
    monkeypatch.setattr(r.bridge, 'acknowledge_control', lambda: True, raising=False)
    r.control_connections['synthetic_web'] = {'token': 'SYNTHETIC_WEB', 'ping': time.monotonic()}
    r.bridge.lock = threading.RLock()
    monkeypatch.setattr(r.bridge, 'snapshot', lambda: {'nav_state': 'NOT_READY'})
    response = c.post('/api/v1/control/arm', headers={'x-agv-token': 'SYNTHETIC_WEB'},
        json={'confirmed': True, 'physical_stop_released': True,
              'connection_id': 'synthetic_web', 'command_epoch': r.command_epoch})
    assert response.status_code == 409
    assert response.json()['detail']['code'] == 'SOURCE_OWNED_BY_ANOTHER_SESSION'
    assert r.arm_owner is None
