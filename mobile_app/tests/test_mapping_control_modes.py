"""SYNTHETIC_TEST_ONLY: mode gate regression, no ROS/serial/ARM/motor calls."""
import copy,time
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
from agv_mobile_api import create_app


def rig():
    r=create_app(mock=False,start_runtime=False).state.runtime
    r.config['safety']['live_commands_enabled']=True
    r.auth.configured=lambda:True  # Synthetic configured auth, never operator PIN.
    zero={k:{'available':True,'value':0.} for k in ('rpm_left','rpm_right','pwm_left','pwm_right')}
    guard={'hardware_verified':True,'releasable':True,'blocked':False,'latched':False,'measurement_age_verified':True,
           'commissioning':{'commissioned':True,'motion_authorized':True},
           'command_boundary':{'require_arbiter':True,'owner_fault':False},
           'uart':{'command_protocol':'R1','stop_confirmation_pending':False},
           'stop_transaction':{'last_stop_sent_mono':10.,'last_stop_ack_mono':10.01,'stationary_verified':True},
           'channels':{k:{'state':'VALID'} for k in ('left','center','right')}}
    s={'mode':'MAPPING','ros_ready':True,'safety_available':True,'safety_stop':True,'navigation_ready':False,
       'stop_status':{'state':'STOPPED','confirmed':True},'esp32':{'telemetry':zero},
       'ultrasonic':{'guard_fresh':True,'guard':guard},'nav_state':'NOT_READY',
       'control':{'command_mux':{'available':True,'key_available':True,'graph_errors':[],
                  'phase':'SELECTED','active_source':'WEB','healthy':True}}}
    return r,s


def test_mapping_manual_does_not_require_amcl_nav2_goal_or_path():
    r,s=rig();g=r.arm_gate(s)
    assert g['ready'],g
    assert g['operation_mode']=='MAPPING_MANUAL'
    assert next(c for c in g['checks'] if c['code']=='NAV2_LOCALIZATION')['state']=='NOT_REQUIRED_IN_MAPPING'
    assert not r.motion_enabled  # Inspecting a gate never ARM.


def test_auto_navigation_still_requires_localization_and_nav2():
    r,s=rig();s['mode']='NAVIGATION';s['control']['command_mux']['active_source']='NAV2'
    g=r.arm_gate(s);assert not g['ready']
    assert g['operation_mode']=='NAVIGATION_AUTO'
    assert 'AMCL' in ';'.join(g['reasons'])


@pytest.mark.parametrize('fault',['hardware','commissioning','approval','uart','ack','stationary','fresh','boundary','mux','pwm'])
def test_mapping_keeps_real_safety_gates_fail_closed(fault):
    r,s=rig();assert r.arm_gate(s)['ready'];g=s['ultrasonic']['guard']
    if fault=='hardware':g['hardware_verified']=False
    if fault=='commissioning':g['commissioning']['commissioned']=False
    if fault=='approval':g['commissioning']['motion_authorized']=False
    if fault=='uart':g['uart']['command_protocol']='LEGACY'
    if fault=='ack':g['stop_transaction']['last_stop_ack_mono']=9.
    if fault=='stationary':g['stop_transaction']['stationary_verified']=False
    if fault=='fresh':s['ultrasonic']['guard_fresh']=False
    if fault=='boundary':g['command_boundary']['owner_fault']=True
    if fault=='mux':s['control']['command_mux']['graph_errors']=['duplicate cmd publisher']
    if fault=='pwm':s['esp32']['telemetry']['pwm_left']['value']=5.
    assert not r.arm_gate(s)['ready']


def test_monitor_mode_has_no_motion_authority_or_synthetic_ready_claim():
    r,s=rig();s['control']['command_mux']['active_source']=None;s['control']['command_mux']['phase']='IDLE'
    g=r.arm_gate(s);assert g['operation_mode']=='MONITOR_ONLY' and not g['ready']


def test_navigation_source_cannot_be_selected_in_mapping_and_pin_survives_errors(monkeypatch):
    app=create_app(mock=False,start_runtime=False);r=app.state.runtime
    r.auth.pin_env='TOTET_SYNTHETIC_ONLY_PIN';monkeypatch.setenv(r.auth.pin_env,'SYNTHETIC_TEST_ONLY')
    r.bridge.snapshot=lambda:{'mode':'MAPPING'}
    r.bridge.command_mux=NS(snapshot=lambda:{'available':True,'key_available':True,'graph_errors':[]},stop=lambda:None)
    r.bridge.select_command_source=lambda s:(True,'SYNTHETIC_TEST_ONLY')
    with TestClient(app) as c:
        login=c.post('/api/v1/control/session',json={'pin':'SYNTHETIC_TEST_ONLY'}).json()
        assert login['expires_in_sec']>0
        token=login['token'];h={'x-agv-token':token}
        r.control_connections['test']={'token':token,'ping':time.monotonic()}
        response=c.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0})
        assert response.status_code==409 and response.json()['detail']['code']=='SOURCE_MODE_MISMATCH'
        assert r.auth.valid(token)
        r.bridge.command_mux.snapshot=lambda:{'available':False,'key_available':True}
        response=c.post('/api/v1/control/source',headers=h,json={'source':'WEB','command_epoch':0})
        assert response.status_code==409 and response.json()['detail']['code']=='SOURCE_NOT_READY'
        assert r.auth.valid(token)
        assert c.post('/api/v1/control/source',json={'source':'WEB','command_epoch':0}).json()['detail']['code']=='AUTH_REQUIRED'


def test_monitor_web_access_is_pass_even_when_pin_and_arm_are_missing():
    r,s=rig();s['control']['command_mux']['active_source']=None;s['control']['command_mux']['phase']='IDLE'
    s['control']['arm_gate']=r.arm_gate(s)
    conditions={c['code']:c for c in r.control_conditions(s)}
    assert conditions['WEB_ACCESS']['state']=='PASS'
    assert conditions['WEB_ACCESS']['pin_state']=='PENDING'
    assert conditions['ARM_MOTION']['state']=='NOT_REQUIRED_IN_MONITOR'


@pytest.mark.parametrize('nav_state',['NAVIGATING','UNKNOWN'])
def test_mapping_blocks_existing_or_unconfirmed_external_action_even_without_goal_id(nav_state):
    r,s=rig();assert r.arm_gate(s)['ready']
    s['nav_state']=nav_state;s['goal_id']=None;s['active_goal']=None
    g=r.arm_gate(s)
    assert not g['ready']
    assert next(c for c in g['checks'] if c['code']=='COMMAND_IDLE')['state']=='FAIL'
