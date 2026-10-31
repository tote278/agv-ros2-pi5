"""Normal input pause only; synthetic API/mux/key, no ROS or motor."""
import copy,time
import pytest
import agv_mobile_api as api
from test_local_keyboard_authority import rig,envelope,post

@pytest.fixture
def active(rig,monkeypatch):
    r,c,selected,stopped,state=rig
    session=post(c,envelope(r)).json()['session_id']
    r.local_keyboard['grant_phase']='READY_ARM'
    bound={k:'TEST_ONLY' for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')}
    r.local_keyboard['grant_context']=bound
    a={'authorized':True,'scope':'LOCAL_KEYBOARD','operation_mode':'MAPPING_MANUAL',
        'control_mode':'MANUAL_OPEN_LOOP','acceptance_stage':'LOCAL_SESSION','command_profile':'MAPPING_020_V2',
        'allowed_sources':['KEYBOARD'],'operator_stationary_observed':False,'odometry_trusted':False,
        'physical_verification':'NOT_ASSERTED_BY_LOCAL_AUTH','local_session_id':session,
        'limits':{'linear_m_s':.2,'reverse_m_s':.03,'angular_rad_s':.15}}
    value={'nav_state':'NOT_READY','robot_safety':{'fresh':True,'status':{
        'context':bound,'manual_approval':a,'core_telemetry_fresh':True,'stop_transaction':{'last_stop_ack_mono':time.monotonic()}}}}
    monkeypatch.setattr(r.bridge,'snapshot',lambda:copy.deepcopy(value))
    state.update(phase='SELECTED',active_source='KEYBOARD',armed=True,last_output=[.2,0.])
    r.arm_owner=r.local_keyboard['token'];r.arm_connection=session;r.arm_epoch=r.command_epoch
    return r,c,state,value,session,stopped


def test_pause_disarms_zeroes_but_retains_same_terminal_deadline(active):
    r,c,state,value,session,stopped=active
    expires=r.local_keyboard['expires'];token=r.local_keyboard['token']
    result=post(c,envelope(r,'pause',2,session))
    assert result.status_code==200 and result.json()['grant_phase']=='PAUSED'
    assert result.json()['armed'] is False and r.arm_owner is None
    assert r.local_keyboard['ident']==session and r.local_keyboard['expires']==expires
    assert r.source_owner==token and stopped
    assert r.source_selection_live()


def test_new_key_can_prepare_paused_session_but_background_never_regrants_or_arms(active):
    r,c,state,value,session,stopped=active
    assert post(c,envelope(r,'pause',2,session)).status_code==200
    state.update(phase='STOPPED',active_source=None,armed=False,last_output=[0.,0.],reason='Priority STOP')
    expires=r.local_keyboard['expires']
    for _ in range(5):api.Runtime.advance_local_keyboard(r)
    assert r.local_keyboard['grant_phase']=='PAUSED' and r.arm_owner is None
    result=post(c,envelope(r,'prepare',3,session))
    assert result.status_code==200 and result.json()['grant_phase']=='WAIT_STOP'
    assert r.local_keyboard['expires']==expires and r.arm_owner is None


@pytest.mark.parametrize('fault',['revoked','mux_lease_timeout'])
def test_pause_never_relabels_fault_or_revocation_as_normal_wait_input(active,fault):
    r,c,state,value,session,stopped=active
    if fault=='revoked':value['robot_safety']['status']['manual_approval'].update(authorized=False,reason='TEST_ONLY_UART_FAULT')
    else:state.update(phase='STOPPED',reason='Operator lease/connection expired')
    result=post(c,envelope(r,'pause',2,session))
    assert result.json()['grant_phase']=='FAILED' and r.arm_owner is None
    assert post(c,envelope(r,'prepare',3,session)).status_code==409


def test_pause_does_not_extend_ttl_or_accept_an_expired_session(active):
    r,c,state,value,session,stopped=active
    assert post(c,envelope(r,'pause',2,session)).status_code==200
    r.local_keyboard['expires']=time.monotonic()-1
    result=post(c,envelope(r,'prepare',3,session))
    assert result.status_code==409 and result.json()['detail']['code']=='LOCAL_SESSION_EXPIRED'
    assert r.local_keyboard is None and r.arm_owner is None


def test_resume_waits_for_authorize_reply_not_old_cached_same_session_grant(active,monkeypatch):
    from types import SimpleNamespace as NS
    r,c,state,value,session,stopped=active
    r.local_keyboard['grant_phase']='WAIT_ACCEPT'
    r.local_keyboard['authorize_future']=NS(done=lambda:False)
    value['robot_safety']['status']['uart']={'stop_confirmation_pending':False}
    selected=[]
    monkeypatch.setattr(r.bridge,'select_command_source',lambda source:(selected.append(source) or True,'TEST_ONLY'))
    api.Runtime.advance_local_keyboard(r)
    assert selected==[] and r.local_keyboard['grant_phase']=='WAIT_ACCEPT'
