"""SYNTHETIC_TEST_ONLY PIN/WS/STOP; no ROS, serial or hardware subprocesses."""
import time
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from agv_mobile_api import create_app


def app_fixture(monkeypatch):
    app=create_app(mock=False,start_runtime=False);r=app.state.runtime
    r.auth.pin_env='TOTET_SESSION_TEST_ONLY';monkeypatch.setenv(r.auth.pin_env,'SYNTHETIC_TEST_ONLY')
    r.bridge.stop=lambda:{'ok':True}  # No agv_stop.sh or ROS.
    snap=r.bridge.snapshot;r.bridge.snapshot=lambda:{**snap(),'mode':'MAPPING'}
    stops=[]
    r.bridge.command_mux=NS(snapshot=lambda:{'available':True,'key_available':True,'graph_errors':[],'phase':'IDLE'},stop=lambda:stops.append(True))
    r.bridge.select_command_source=lambda s:(True,'SYNTHETIC_TEST_ONLY; no transport')
    return app,r,stops


def authenticated(ws,token):
    ws.receive_json();ws.send_json({'type':'authenticate','token':token})
    for _ in range(10):
        p=ws.receive_json()
        if p.get('status',{}).get('control',{}).get('session_authenticated'):return p
    raise AssertionError('No authenticated telemetry')


def test_stop_source_changes_and_ws_reconnect_preserve_valid_pin_but_not_lease(monkeypatch):
    app,r,stops=app_fixture(monkeypatch)
    with TestClient(app) as c:
        token=c.post('/api/v1/control/session',json={'pin':'SYNTHETIC_TEST_ONLY'}).json()['token'];h={'x-agv-token':token}
        with c.websocket_connect('/ws/realtime') as ws:
            packet=authenticated(ws,token)
            assert packet['status']['control']['session']['expires_in_sec']>0
            for source in ('WEB','KEYBOARD',None):
                assert c.post('/api/v1/control/source',json={'source':source,'command_epoch':r.command_epoch},headers=h).status_code==200
                assert r.auth.valid(token) and r.arm_owner is None
            assert c.post('/api/v1/stop').status_code==200
            assert r.auth.valid(token)
            assert c.post('/api/v1/control/source',json={'source':'WEB','command_epoch':r.command_epoch},headers=h).status_code==200
        assert r.auth.valid(token) and r.source_owner is None and stops
        with c.websocket_connect('/ws/realtime') as ws:
            packet=authenticated(ws,token)
            assert packet['status']['control']['session_authenticated'] and r.source_owner is None and r.arm_owner is None


def test_expired_session_closes_authenticated_ws_with_auth_reason(monkeypatch):
    app,r,stops=app_fixture(monkeypatch)
    with TestClient(app) as c:
        token=c.post('/api/v1/control/session',json={'pin':'SYNTHETIC_TEST_ONLY'}).json()['token']
        with c.websocket_connect('/ws/realtime') as ws:
            authenticated(ws,token)
            with r.auth._lock:r.auth._tokens[token]=time.monotonic()-1
            try:
                for _ in range(4):ws.receive_json()
            except WebSocketDisconnect as error:
                assert error.code==4401
            else:pytest.fail('Expired authenticated WS stayed open')
        assert not r.auth.valid(token) and r.arm_owner is None


def test_readonly_viewer_disconnect_does_not_stop_authenticated_source_owner(monkeypatch):
    app,r,stops=app_fixture(monkeypatch);losses=[];r.transport_lost=lambda:losses.append('OWNER_LOST')
    with TestClient(app) as c:
        token=c.post('/api/v1/control/session',json={'pin':'SYNTHETIC_TEST_ONLY'}).json()['token']
        with c.websocket_connect('/ws/realtime') as controller:
            authenticated(controller,token)
            assert c.post('/api/v1/control/source',headers={'x-agv-token':token},json={'source':'WEB','command_epoch':0}).status_code==200
            with c.websocket_connect('/ws/realtime') as viewer:viewer.receive_json()
            assert not losses and r.source_selection_live() and not stops
        assert losses==['OWNER_LOST'] and not r.source_selection_live() and stops
