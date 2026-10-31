import time
import pytest
from types import SimpleNamespace
from fastapi.testclient import TestClient
from agv_mobile_api import create_app
from fastapi import HTTPException


def app_fixture():
    app=create_app(mock=False,start_runtime=False);r=app.state.runtime
    r.config['safety']['live_commands_enabled']=False
    r.auth.valid=lambda token:token=='SYNTHETIC_TEST_ONLY'
    r.control_connections['SYNTHETIC_LINK']={'token':'SYNTHETIC_TEST_ONLY','ping':time.monotonic()}
    r.arm_gate=lambda *_:{'ready':False,'reasons':['SYNTHETIC_TEST_ONLY: physical motion not permitted']}
    r.bridge.command_mux=SimpleNamespace(snapshot=lambda:{'available':True,'key_available':True,'phase':'IDLE'})
    selected=[]
    r.bridge.select_command_source=lambda source:(selected.append(source) or True,'Selection only; no ARM')
    return app,r,selected


def test_source_selection_gate_is_independent_of_disabled_motion_but_requires_pin():
    app,r,selected=app_fixture();headers={'x-agv-token':'SYNTHETIC_TEST_ONLY'}
    with TestClient(app) as c:
        d=c.get('/api/v1/control/state',headers=headers).json()
        assert d['arm_gate']['ready'] is False and d['armed'] is False
        assert d['source_selection_gate']['ready'] is True
        assert d['source_selection_gate']['requires_arm'] is False
        assert c.get('/api/v1/control/state').json()['source_selection_gate']['ready'] is False
        for source in ('WEB','KEYBOARD',None):
            response=c.post('/api/v1/control/source',json={'source':source,'command_epoch':r.command_epoch},headers=headers)
            assert response.status_code==200
            assert response.json()['source_selection_only'] is True
            assert response.json()['armed'] is False
        assert c.post('/api/v1/control/arm',json={'confirmed':True,'physical_stop_released':True,'command_epoch':0},headers=headers).status_code==503
    assert selected==['WEB','KEYBOARD',None] and r.arm_owner is None


def test_unavailable_mux_does_not_gain_selection_permission_even_with_pin():
    app,r,selected=app_fixture();r.bridge.command_mux.snapshot=lambda:{'available':False,'key_available':False}
    with TestClient(app) as c:
        d=c.get('/api/v1/control/state',headers={'x-agv-token':'SYNTHETIC_TEST_ONLY'}).json()
        assert d['source_selection_gate']['ready'] is False


def test_disarmed_source_lease_still_requires_live_authenticated_owner_connection():
    app,r,selected=app_fixture()
    r.source_owner='SYNTHETIC_TEST_ONLY';r.source_connection='SYNTHETIC_LINK'
    assert r.source_selection_live() is True
    r.control_connections['SYNTHETIC_LINK']['ping']=time.monotonic()-4.
    assert r.source_selection_live() is False
    r.control_connections={'NEW_LINK':{'token':'SYNTHETIC_TEST_ONLY','ping':time.monotonic()}}
    assert r.source_selection_live() is False  # Reconnect does not auto-resume old lease.


@pytest.mark.parametrize('sensor_condition',['missing','invalid','commissioning_pending'])
def test_sensor_restrictions_preserve_monitor_and_disarmed_source_access(sensor_condition):
    """Characterize existing permission boundary, not physical commissioning."""
    app=create_app(mock=False,start_runtime=False);r=app.state.runtime
    token='SYNTHETIC_TEST_ONLY'
    r.auth.valid=lambda value:value==token
    r.control_connections['SYNTHETIC_LINK']={'token':token,'ping':time.monotonic()}
    r.bridge.command_mux=SimpleNamespace(snapshot=lambda:{'available':True,'key_available':True,'phase':'IDLE','graph_errors':[]})
    if sensor_condition!='missing':
        r.bridge.ultrasonic_guard={'hardware_verified':False,'blocked':True,'releasable':False,
            'measurement_age_verified':True,'latched':True,
            'commissioning':{'commissioned':False,'motion_authorized':False},
            'channels':{n:{'state':'INVALID' if sensor_condition=='invalid' else 'VALID',
                'distance_m':None if sensor_condition=='invalid' else .4,'age_sec':.1}
                for n in ('left','center','right')}}
        r.bridge.ultrasonic_guard_seen=time.monotonic()
    with TestClient(app) as c:
        assert c.get('/api/v1/status').status_code==200  # No PIN/ARM for monitoring.
        gate=c.get('/api/v1/control/state',headers={'x-agv-token':token}).json()
        assert gate['source_selection_gate']['ready'] is True
        assert gate['source_selection_gate']['grants_motion'] is False
        assert gate['arm_gate']['ready'] is False and gate['armed'] is False
    with pytest.raises(HTTPException) as denied:r.require_motion(token)
    assert denied.value.status_code==409 and denied.value.detail['code']=='CONTROL_LOCKED'
