"""Drive-intent STOP refresh; synthetic transport only, never production ARM."""
import time
import pytest
import agv_mobile_api as api
from test_local_keyboard_authority import rig, post, envelope


@pytest.fixture
def ready(rig, monkeypatch):
    r,c,selected,stopped,state=rig
    session=post(c,envelope(r)).json()['session_id']
    local=r.local_keyboard
    local['grant_phase']='READY'
    state.update(active_source='KEYBOARD',phase='SELECTED')
    now=time.monotonic()
    value={'mode':'MAPPING','safety_stop':True,'esp32':{'telemetry':{
        k:{'available':True,'value':0} for k in ('pwm_left','pwm_right')}},
        'robot_safety':{'fresh':True,'status':{'core_telemetry_fresh':True,
            'uart':{'command_protocol':'R1','stop_confirmation_pending':False},
            'manual_approval':{'authorized':True,'scope':'LOCAL_KEYBOARD','local_session_id':session},
            'stop_transaction':{'last_stop_sent_mono':now-7,'last_stop_ack_mono':now-6}}}}
    monkeypatch.setattr(r.bridge,'snapshot',lambda:value)
    monkeypatch.setattr(api,'manual_open_loop_status',lambda rs:rs['manual_approval']['authorized'])
    def no_arm(*args,**kwargs):pytest.fail('STOP refresh must not invoke ARM')
    monkeypatch.setattr(r,'arm_control',no_arm)
    return r,c,selected,state,value,session


def test_stale_ack_prepare_starts_new_stop_without_arm_or_receipt(ready):
    r,c,selected,state,value,session=ready
    response=post(c,envelope(r,'prepare',2,session))
    assert response.status_code==200
    assert response.json()['grant_phase']=='WAIT_ARM_STOP'
    assert selected==['KEYBOARD'] and r.arm_owner is None
    api.Runtime.advance_local_keyboard(r)
    assert r.local_keyboard['grant_phase']=='WAIT_ARM_STOP' # old ACK insufficient
    tx=value['robot_safety']['status']['stop_transaction']
    now=time.monotonic();tx.update(last_stop_sent_mono=now-.02,last_stop_ack_mono=now-.01,manual_start_ready=True)
    api.Runtime.advance_local_keyboard(r)
    assert r.local_keyboard['grant_phase']=='READY_ARM'
    response=post(c,envelope(r,'prepare',3,session))
    assert response.json()['grant_phase']=='READY_ARM'
    assert selected==['KEYBOARD'] and r.arm_owner is None


def test_ack_without_stop_flag_waits_then_times_out_fail_closed(ready):
    r,c,_,_,value,session=ready
    assert post(c,envelope(r,'prepare',2,session)).status_code==200
    now=time.monotonic()
    value['robot_safety']['status']['stop_transaction'].update(
        last_stop_sent_mono=now-.02,last_stop_ack_mono=now-.01)
    value['safety_stop']=False
    api.Runtime.advance_local_keyboard(r)
    assert r.local_keyboard['grant_phase']=='WAIT_ARM_STOP'
    r.local_keyboard['grant_deadline']=now-1
    api.Runtime.advance_local_keyboard(r)
    assert r.local_keyboard['grant_phase']=='FAILED' and r.arm_owner is None


def test_expired_prepared_proof_refreshes_but_direct_arm_cannot_skip_handshake(ready):
    r,c,selected,_,value,session=ready
    response=post(c,envelope(r,'arm',2,session))
    assert response.status_code==409
    r.local_keyboard['grant_phase']='READY_ARM'
    response=post(c,envelope(r,'prepare',3,session))
    assert response.status_code==200 and response.json()['grant_phase']=='WAIT_ARM_STOP'
    assert selected==['KEYBOARD'] and r.arm_owner is None


def test_revoked_capability_never_reselects_source(ready):
    r,c,selected,_,value,session=ready
    value['robot_safety']['status']['manual_approval']['authorized']=False
    response=post(c,envelope(r,'prepare',2,session))
    assert response.status_code==409 and selected==[] and r.arm_owner is None


def test_only_explicit_arm_event_after_prepare_calls_shared_arm_gate(ready,monkeypatch):
    r,c,_,_,value,session=ready
    r.local_keyboard['grant_phase']='READY_ARM'
    calls=[]
    def blocked(*args,**kwargs):
        calls.append(kwargs)
        raise api.HTTPException(409,detail={'code':'TEST_ONLY_INDEPENDENT_FAULT'})
    monkeypatch.setattr(r,'arm_control',blocked)
    response=post(c,envelope(r,'arm',2,session))
    assert response.status_code==409 and response.json()['detail']['code']=='TEST_ONLY_INDEPENDENT_FAULT'
    assert calls==[{'local_terminal':True}] and r.arm_owner is None
