"""New V2 profile/session regressions. TEST_ONLY; no ROS nodes, serial or real ARM."""
import copy,json,threading,time
from types import SimpleNamespace as NS
import pytest
from test_local_keyboard_policy import fixture,KEY
from pi_esp32_bridge.commissioning_authorization import sign_payload
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from totet_command_arbiter.node import manual_trial_metadata
from totet_command_arbiter.client import LeaseInput
from safe_keyboard_teleop import KeyLease,local_auth_message
import agv_mobile_api as api
from commissioning_operator_approval import local_keyboard_session_payload

LIMITS={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.15}

def v2():
    g,p,w,c=fixture()
    p.update(command_profile='MAPPING_020_V2',limits=dict(LIMITS))
    return g,p,w,c


def test_new_signed_profile_matches_issuer_bridge_mux_api_and_input_bounds():
    g,p,w,c=v2()
    issued=local_keyboard_session_payload(g.context(),p['identity'],p['local_session_id'],now=1000)
    assert issued['command_profile']=='MAPPING_020_V2' and issued['limits']==LIMITS
    assert g.accept(sign_payload(issued,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    a=g.manual_snapshot()
    assert manual_trial_metadata(a)==(True,LIMITS)
    assert api.manual_open_loop_status({'manual_approval':a})
    client=LeaseInput('KEYBOARD',lambda _:None,clock=lambda:10)
    client.seen=10;client.state={'phase':'SELECTED','active_source':'KEYBOARD','lease_id':'a'*32,
        'command_profile':'MAPPING_020_V2','motion_authorized':True,'command_limits':LIMITS}
    assert client.bounds()==LIMITS
    assert g.manual_velocity_allowed(.2,.15) and g.manual_velocity_allowed(-.03,-.15)
    for command in ((.201,0),(-.031,0),(0,.151)):
        assert not g.manual_velocity_allowed(*command)


def test_old_signed_profile_never_inherits_higher_turn_limit():
    g,p,*_=fixture()
    assert g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    assert g.manual_velocity_allowed(.2,.05) and not g.manual_velocity_allowed(.2,.15)
    g,p,*_=fixture();p['limits']=dict(LIMITS)
    assert not g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)


def test_speed_starts_point20_reduces_and_survives_arm_handshake_reset():
    k=KeyLease(.2,.15,reverse=.03,adjustable=True)
    assert k.selected_linear==.2 and k.command(0)==(0,0)
    k.press('x',1,forward_limit=.2);assert k.selected_linear==.18
    k.reset() # lease generation/ARM handshake clears command, not operator selection
    k.press('i',1.1);assert k.command(1.11,limits=LIMITS)==(.18,0)
    k.press('w',1.12,forward_limit=.2);assert k.selected_linear==.2
    k.press('+',1.13,forward_limit=.2);assert k.selected_linear==.2
    k.press(' ',1.14);assert k.command(1.15)==(0,0)
    for n in range(12):k.press('-',2+n,forward_limit=.2)
    assert k.selected_linear==0
    k.press(',',20);assert k.command(20.01,limits=LIMITS)==(-.03,0)
    k.press('l',21);assert k.command(21.01,limits=LIMITS)==(0,-.15)
    assert k.command(21.3,limits=LIMITS)==(0,0)


def runtime(phase,value):
    stops=[];events=[]
    local={'ident':'b'*32,'token':'TEST_ONLY','grant_phase':phase,'grant_deadline':time.monotonic()+3}
    r=NS(command_lock=threading.RLock(),local_keyboard=local,arm_owner=None,
        operator_owner_valid=lambda _:True,events=NS(add=lambda *x:events.append(x)),
        bridge=NS(snapshot=lambda:value,command_mux=NS(stop=lambda:stops.append(True))))
    r.fail_local_keyboard=lambda *args:api.Runtime.fail_local_keyboard(r,*args)
    return r,stops,events


def test_revoke_becomes_one_failed_transition_and_one_stop_without_retry():
    value={'robot_safety':{'fresh':True,'status':{'manual_approval':{
        'authorized':False,'reason':'MCU_STOP_DURING_MOTION'}}}}
    r,stops,events=runtime('READY',value)
    for _ in range(10):api.Runtime.advance_local_keyboard(r)
    assert r.local_keyboard['grant_phase']=='FAILED'
    assert r.local_keyboard['grant_error_code']=='AUTH_REVOKED'
    assert r.local_keyboard['grant_error']=='MCU_STOP_DURING_MOTION'
    assert stops==[True] and len(events)==1


def test_rejected_service_json_is_reduced_to_exact_reason_not_dumped():
    value={'robot_safety':{'fresh':True,'status':{}}}
    r,stops,events=runtime('WAIT_ACCEPT',value)
    r.local_keyboard['authorize_future']=NS(done=lambda:True,result=lambda:NS(success=False,
        message=json.dumps({'grants_arm':False,'manual_approval':{
            'authorized':False,'reason':'TEST_ONLY_STOP_PROOF_NOT_READY','command_profile':None}})))
    api.Runtime.advance_local_keyboard(r)
    reply={'grant_phase':'FAILED','reason_code':r.local_keyboard['grant_error_code'],
        'grant_error':r.local_keyboard['grant_error']}
    assert reply['grant_error']=='TEST_ONLY_STOP_PROOF_NOT_READY'
    assert 'grants_arm' not in local_auth_message(reply) and '{' not in local_auth_message(reply)
    for _ in range(10):api.Runtime.advance_local_keyboard(r)
    assert stops==[True] and len(events)==1


def test_expiry_is_distinct_from_reconnect_and_never_auto_renews():
    value={'robot_safety':{'fresh':True,'status':{'manual_approval':{
        'authorized':False,'reason':'MANUAL_APPROVAL_EXPIRED'}}}}
    r,stops,_=runtime('READY',value);api.Runtime.advance_local_keyboard(r)
    assert r.local_keyboard['grant_error_code']=='AUTH_EXPIRED' and stops==[True]
    g,p,w,c=v2();assert g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    w[0]=1301;c[0]=311
    assert not g.manual_permission() and not g.manual_snapshot()['authorized']


def test_core_motion_telemetry_is_not_required_to_be_stationary_but_stop_and_stale_still_fail(monkeypatch):
    now=[10.];monkeypatch.setattr('pi_esp32_bridge.cmd_vel_usb.time.monotonic',lambda:now[0])
    n=NS(_manual_in_motion=True,_manual_started_at=9.9,
        _commissioning_stationary={'at':10.,'safety_stop':False,'rpm_left':123.,'rpm_right':100.,'pwm_left':120,'pwm_right':120})
    for _ in range(40):
        now[0]+=.05;n._commissioning_stationary['at']=now[0]
        assert CmdVelUSB.manual_core_healthy(n)
    n._commissioning_stationary['safety_stop']=True
    assert not CmdVelUSB.manual_core_healthy(n)
    n._commissioning_stationary['safety_stop']=False;now[0]+=1
    assert not CmdVelUSB.manual_core_healthy(n)


def test_expired_worker_session_reports_expiry_not_generic_stale_replay(monkeypatch):
    from collections import deque
    identity={'uid':1000,'pid':123,'start_ticks':'1234','tty':'/dev/pts/9','nonce':'c'*32}
    local={'ident':'b'*32,'token':'TEST_ONLY','identity':identity,'expires':time.monotonic()-1}
    r=NS(command_lock=threading.RLock(),local_keyboard=local,local_ended=deque(maxlen=32),
        operator_owner_valid=lambda _:False,events=NS(add=lambda *_:None),connection_lost=lambda _:None)
    api.Runtime.expire_local_keyboard(r)
    assert r.local_keyboard is None
    r.local_keyboard_key=b'TEST_ONLY';r.backend_id='TEST_ONLY';r.local_host_boot='TEST_ONLY'
    r._local_terminal_valid=lambda _:True
    request={**identity,'action':'ping','session_id':'b'*32}
    monkeypatch.setattr(api,'verify_local_keyboard',lambda *_:request)
    with pytest.raises(api.HTTPException) as e:api.Runtime.local_keyboard_action(r,{})
    assert e.value.detail['code']=='LOCAL_SESSION_EXPIRED'
