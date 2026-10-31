"""PIN/ARM/Goal safety regressions, in-memory adapters only, NO ROS calls."""
import time
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
from live_web_fixture import Fixture


@pytest.fixture
def control(monkeypatch):
    monkeypatch.setenv('TOTE_FIXTURE_PIN','fixture-only-pin')
    f=Fixture();f.runtime.config['safety']['live_commands_enabled']=True
    f.state.update(on=True,map=True,nav=True);f.tick()
    f.bridge.send_goal=f.test_goal
    published=[];f.bridge._publish_twist=lambda x,y:published.append((x,y))
    with TestClient(f.app) as c:
        token=c.post('/api/v1/control/session',json={'pin':'fixture-only-pin'}).json()['token']
        h={'X-AGV-Token':token}
        yield f,c,h,token,published


def authenticate(ws,token):
    ws.receive_json();ws.send_json({'type':'authenticate','token':token})
    for _ in range(5):
        p=ws.receive_json()
        if p.get('status',{}).get('control',{}).get('session_authenticated'):return
    pytest.fail('No authenticated fixture WS')


def arm(c,h):
    state=c.get('/api/v1/control/state',headers=h).json()
    return c.post('/api/v1/control/arm',headers=h,json={'confirmed':True,'physical_stop_released':True,
        'connection_id':state['connection_id'],'command_epoch':state['command_epoch']})


def goal(c,h):
    p=c.post('/api/v1/control/preview',headers=h,json={'kind':'goal','points':[{'x':.5,'y':.5,'yaw_deg':90}]}).json()
    assert p['valid']
    return {**p['points'][0],'preview_id':p['preview_id'],'confirmed':True}


def test_pin_session_and_physical_confirmation_required(control):
    f,c,h,t,p=control
    assert arm(c,{}).status_code==401
    assert arm(c,h).status_code==409  # no authenticated WS
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        assert c.post('/api/v1/control/arm',headers=h,json={'confirmed':True}).status_code==409
        assert not f.runtime.motion_enabled and not p and not f.goal_messages


def test_idle_watchdog_stop_is_not_physical_estop_and_arm_never_moves(control):
    f,c,h,t,p=control
    assert f.runtime.status()['safety_stop'] is True
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        assert arm(c,h).status_code==200
        assert f.runtime.motion_enabled and not p and not f.goal_messages
        assert c.get('/api/v1/control/state',headers=h).json()['arm_owned']


def test_goal_requires_arm_then_explicit_goal_and_no_overwrite(control):
    f,c,h,t,p=control
    body=goal(c,h)
    assert not c.get('/api/v1/nav/readiness',headers=h).json()['ready']
    assert c.post('/api/v1/nav/goal',headers=h,json=body).status_code==409
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
        assert c.get('/api/v1/nav/readiness',headers=h).json()['ready']
        assert not f.goal_messages
        assert c.post('/api/v1/nav/goal',headers=h,json=body).status_code==202
        assert len(f.goal_messages)==1 and not p
        assert c.post('/api/v1/nav/goal',headers=h,json=body).status_code in (409,503)
        f.bridge.nav_state='IDLE';f.bridge.active_goal=None


def test_stop_has_no_pin_and_revokes_arm_immediately(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
        assert c.post('/api/v1/stop').status_code==200
        assert not f.runtime.motion_enabled and f.runtime.stop_requested
        assert f.stop_requests
        assert c.post('/api/v1/nav/goal',headers=h,json=goal(c,h)).status_code==409
        assert arm(c,h).status_code==409  # worker fixture has not confirmed STOP
        f.bridge.stop_status={'state':'STOPPED','confirmed':True}
        assert arm(c,h).status_code==200
        assert not f.runtime.stop_requested and not f.goal_messages


@pytest.mark.parametrize('fault',['safety_unknown','rpm','pwm','tf','lifecycle','hardware_stop','hardware_unknown','safety_fault','unconfirmed'])
def test_arm_refuses_unknown_or_unsafe(control,fault):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        if fault=='safety_unknown':f.bridge.rates['safety'].samples=[]
        if fault=='rpm':f.bridge._telemetry_callback('rpm_left',NS(data=1.))
        if fault=='pwm':f.bridge._telemetry_callback('pwm_right',NS(data=100))
        if fault=='tf':f.bridge.pose={'available':False,'frame':'map','x':None,'y':None,'yaw_deg':None}
        if fault=='lifecycle':f.bridge.lifecycle_states['controller_server']='inactive'
        if fault=='unconfirmed':f.bridge.stop_status={'state':'UNCONFIRMED','confirmed':False}
        if fault in ('hardware_stop','safety_fault'):
            original=f.runtime.status
            f.runtime.status=lambda:{**original(),fault:True}
        if fault=='hardware_unknown':
            original=f.runtime.status
            f.runtime.status=lambda:{**original(),'hardware_stop':None}
        r=arm(c,h);assert r.status_code==409,r.text
        assert r.json()['detail']['reasons'] and not f.runtime.motion_enabled
        assert not f.goal_messages and not p


def test_refresh_and_reconnect_never_rearm(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
    assert not f.runtime.motion_enabled
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        assert not f.runtime.motion_enabled
        assert not c.get('/api/v1/nav/readiness',headers=h).json()['ready']


@pytest.mark.parametrize('expired',['heartbeat','pin'])
def test_timeout_cannot_accept_goal(control,expired):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
        if expired=='heartbeat':f.runtime.control_connections[f.runtime.arm_connection]['ping']=time.monotonic()-4
        else:f.runtime.auth._tokens[t]=time.monotonic()-1
        assert not f.runtime.motion_enabled
        assert c.post('/api/v1/nav/goal',headers=h,json=goal(c,h)).status_code in (401,409)
        assert not f.goal_messages


def test_initial_pose_is_possible_before_arm_and_resume_is_not_arm(control):
    f,c,h,t,p=control
    assert c.get('/api/v1/localization/readiness').json()['ready']
    assert c.post('/api/v1/control/sequence/resume',headers=h,json={}).status_code==409
    assert not f.runtime.motion_enabled and not f.goal_messages


def test_old_arm_request_cannot_unlock_after_reconnect(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        old=c.get('/api/v1/control/state',headers=h).json()['connection_id']
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        r=c.post('/api/v1/control/arm',headers=h,json={'confirmed':True,'physical_stop_released':True,'connection_id':old})
        assert r.status_code==409 and not f.runtime.motion_enabled


def test_stop_during_arm_validation_wins(control,monkeypatch):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        original=f.runtime.arm_gate
        def concurrent_stop(*a,**k):
            value=original(*a,**k)
            f.runtime.command_epoch+=1;f.runtime.stop_requested=True
            return value
        monkeypatch.setattr(f.runtime,'arm_gate',concurrent_stop)
        assert arm(c,h).status_code==409
        assert not f.runtime.motion_enabled and not p and not f.goal_messages


def test_stop_epoch_blocks_late_arm_even_before_stop_lock(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
        f.runtime.command_epoch+=1  # STOP's first nonblocking operation.
        assert not f.runtime.motion_enabled
        assert c.post('/api/v1/nav/goal',headers=h,json=goal(c,h)).status_code==409


def test_failed_goal_needs_stop_ack_and_arm_without_faking_result(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);f.bridge.nav_state='FAILED'
        assert f.runtime.status()['command_state']=='FAULT'
        assert arm(c,h).status_code==409
        c.post('/api/v1/stop')
        f.bridge.stop_status={'state':'STOPPED','confirmed':True}
        assert arm(c,h).status_code==200
        s=f.runtime.status()
        assert s['nav_state']=='FAILED' and s['command_state']=='IDLE'
        assert not f.goal_messages
        c.get('/api/v1/nav/readiness',headers=h)
        assert c.post('/api/v1/nav/goal',headers=h,json=goal(c,h)).status_code==202
        f.bridge.nav_state='IDLE';f.bridge.active_goal=None


def test_stale_arm_before_stop_cannot_rearm_same_connection(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        s=c.get('/api/v1/control/state',headers=h).json()
        old={'confirmed':True,'physical_stop_released':True,'connection_id':s['connection_id'],'command_epoch':s['command_epoch']}
        c.post('/api/v1/stop');f.bridge.stop_status={'state':'STOPPED','confirmed':True}
        assert c.post('/api/v1/control/arm',headers=h,json=old).status_code==409
        assert not f.runtime.motion_enabled and not f.goal_messages
        assert arm(c,h).status_code==200


def test_cancel_keeps_existing_lease_but_never_auto_sends_next_goal(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
        c.get('/api/v1/nav/readiness',headers=h)
        assert c.post('/api/v1/nav/goal',headers=h,json=goal(c,h)).status_code==202
        f.bridge.cancel=f.test_cancel
        assert c.post('/api/v1/nav/cancel').status_code==200
        assert f.runtime.motion_enabled and len(f.goal_messages)==1
        assert not f.stop_requests


def test_restart_never_inherits_arm_from_configuration(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
        other=Fixture();other.runtime.config['safety']['live_commands_enabled']=True
        assert other.runtime.commands_enabled and not other.runtime.motion_enabled


def test_stop_during_action_server_wait_prevents_dispatch(control):
    from agv_mobile_api import RosBridge
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t);assert arm(c,h).status_code==200
        sent=[]
        def wait(_):
            f.runtime.stop_requested=True  # Nonblocking STOP latch, before lock acquisition.
            return True
        f.bridge.action_client=NS(wait_for_server=wait,send_goal_async=sent.append)
        ok,_=RosBridge.send_goal(f.bridge,.5,.5,0)
        assert not ok and not sent and not f.goal_messages


def test_arm_paused_sequence_does_not_resume_it(control):
    f,c,h,t,p=control
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,t)
        f.runtime.sequence=[{'x':.5,'y':.5,'yaw_deg':90,'wait_sec':0}]
        f.runtime.sequence_paused=True;f.runtime.arbiter.state='PAUSED'
        assert arm(c,h).status_code==200
        assert f.runtime.sequence_paused and not f.goal_messages
        assert c.post('/api/v1/control/sequence/resume',headers=h,json={}).status_code==200
        assert len(f.goal_messages)==1 and not f.runtime.sequence_paused
        f.bridge.nav_state='IDLE';f.bridge.active_goal=None;f.runtime.cancel_sequence()
