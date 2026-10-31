"""V3.4 request trace vs current production models/HTTP adapter.

ASGI TestClient + fake idle transport only. Does NOT create Runtime or ROS, read
private keys, run the signed issuer or certify physical/manual admission.
"""
import copy
import json
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace as Obj

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'mobile_app/backend'), str(ROOT / 'src/pi_esp32_bridge')]
import mit_sessions as contract
from agv_mobile_api import ArmRequest, PinRequest, TeleopRequest

TRACE = ROOT / 'mobile_app/mit_tote_agv_v2/releases/v3_4/evidence/synthetic_contract_trace.json'
TOKEN = 'SYNTHETIC_SESSION'


def test_shipped_controller_requests_validate_against_real_backend_models():
    trace = json.loads(TRACE.read_text())
    assert trace['kind'] == 'SYNTHETIC_CONTROLLER_REQUEST_TRACE_NO_NETWORK'
    models = {'auth': PinRequest, 'link': contract.ConnectionRequest, 'close': contract.ConnectionRequest,
              'authority': contract.WebAuthorityRequest, 'release': contract.WebAuthorityRequest,
              'arm': ArmRequest, 'motion': TeleopRequest, 'zero': TeleopRequest}
    checked = set()
    for request in trace['requests']:
        if request['channel'] in models:
            model = models[request['channel']].model_validate(request['payload'])
            checked.add(request['channel'])
            assert request['headers']['X-AGV-Token'] == ('' if request['channel'] == 'auth' else TOKEN)
            if request['channel'] in ('motion', 'zero'):
                assert model.ttl_ms == 250 and not model.takeover
                assert -.03 <= model.linear <= .10 and abs(model.angular) <= .15
    assert set(models) <= checked


@pytest.fixture
def adapter():
    state = {'available': True, 'key_available': True, 'armed': False, 'last_output': [0., 0.],
             'phase': 'STOPPED', 'active_source': None, 'requested_source': None, 'graph_errors': []}
    snapshot = {'ros_ready': True, 'mode': 'MAPPING', 'active_goal': None, 'cancel_pending': False,
                'hardware_stop': False, 'safety_fault': False,
                'robot_safety': {'fresh': True, 'status': {'manual_approval': {}, 'stop_transaction': {}}}}
    stops = []
    r = Obj(command_lock=threading.RLock(), control_connections={}, command_epoch=7,
            auth=Obj(valid=lambda token: token == TOKEN), source_owner=None, arm_owner=None,
            local_keyboard=None, web_manual=None, commands_enabled=True, manual_owner=None,
            sequence=None, local_keyboard_key=b'T' * 32, source_connection=None,
            motion_enabled=False, bridge=Obj(snapshot=lambda: copy.deepcopy(snapshot),
            command_mux=Obj(snapshot=lambda: copy.deepcopy(state), stop=lambda: stops.append('FAKE_STOP')),
            teleop=Obj(active=False)))
    r.connection_live = lambda link: bool(link and 0 <= time.monotonic() - link['ping'] <= .5)
    # Only used before any authority grant; no fake completion of STOP/revoke.
    r.connection_lost = lambda ident: r.control_connections.pop(ident, None)
    app = FastAPI()
    contract.attach(app, r)
    contract.attach_web_authority(app, r)
    return r, TestClient(app), state, stops


def test_real_http_app_open_ping_binding_and_web_acquire_endpoint(adapter):
    r, client, mux, stops = adapter
    headers = {'X-AGV-Token': TOKEN}
    assert client.post('/api/v1/control/connection', json={'action': 'open'}).status_code == 401
    opened = client.post('/api/v1/control/connection', headers=headers, json={'action': 'open', 'client_id': 'TOTET_MIT_V3_4'})
    assert opened.status_code == 200 and opened.json()['grants_motion'] is False
    ident = opened.json()['connection_id']
    assert r.control_connections[ident]['kind'] == 'HTTP_APP'
    assert client.post('/api/v1/control/connection', headers=headers, json={'action': 'open'}).status_code == 409
    assert client.post('/api/v1/control/connection', headers=headers, json={'action': 'ping', 'connection_id': ident, 'sequence': 1}).status_code == 200
    request = next(q['payload'] for q in json.loads(TRACE.read_text())['requests'] if q['channel'] == 'authority')
    request = {**request, 'connection_id': ident}
    response = client.post('/api/v1/control/web_authority', headers=headers, json=request)
    assert response.status_code == 200, response.text
    assert response.json()['phase'] == 'WAIT_STOP' and response.json()['ready'] is False
    assert r.source_owner == TOKEN and r.arm_owner is None and not r.motion_enabled
    assert stops == ['FAKE_STOP']
    # Endpoint acceptance is not signed authorization, ARM or permission to emit nonzero.


def test_real_http_sequence_validator_rejects_late_motion_after_zero(adapter):
    r, client, _, _ = adapter
    ident = client.post('/api/v1/control/connection', headers={'X-AGV-Token': TOKEN}, json={'action': 'open'}).json()['connection_id']
    payloads = [q['payload'] for q in json.loads(TRACE.read_text())['requests'] if q['channel'] in ('motion', 'zero')]
    previous = None
    for payload in payloads:
        request = TeleopRequest.model_validate({**payload, 'connection_id': ident})
        contract.validate_http_motion(r, request, TOKEN)
        if previous is not None:
            assert request.sequence > previous
        previous = request.sequence
    late = TeleopRequest.model_validate({**payloads[0], 'connection_id': ident})
    with pytest.raises(HTTPException) as error:
        contract.validate_http_motion(r, late, TOKEN)
    assert error.value.detail['code'] == 'STALE_MOTION_SEQUENCE'
    with pytest.raises(HTTPException):
        contract.validate_http_motion(r, late, 'FOREIGN_SYNTHETIC_TOKEN')


@pytest.mark.parametrize('owner', ['OTHER_BROWSER', 'LOCAL_KEYBOARD:TEST', 'NAV2'])
def test_real_acquire_denies_existing_owner_without_side_effects(adapter, owner):
    r, client, _, stops = adapter
    headers = {'X-AGV-Token': TOKEN}
    ident = client.post('/api/v1/control/connection', headers=headers, json={'action': 'open'}).json()['connection_id']
    r.source_owner = owner
    response = client.post('/api/v1/control/web_authority', headers=headers,
        json={'action': 'acquire', 'connection_id': ident, 'command_epoch': 7, 'command_profile': 'WEB_MAPPING_010_V1'})
    assert response.status_code == 409 and response.json()['detail']['code'] == 'SOURCE_BUSY'
    assert r.source_owner == owner and not stops
