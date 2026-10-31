"""Unchanged Runtime ARM/prepare checks, fake signed state and transport only.

No Runtime constructor, ROS start, private files, signer or production socket.
"""
import copy
import json
import threading
from types import SimpleNamespace as Obj
import pytest
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from test_v343_bridge import api,contract,OUT,TOKEN


def fixture(monkeypatch):
    clock=Obj(now=100.)
    monkeypatch.setattr(api,'time',Obj(monotonic=lambda:clock.now))
    monkeypatch.setattr(contract,'time',Obj(monotonic=lambda:clock.now))
    r=api.Runtime.__new__(api.Runtime)
    r.mock=False;r.command_lock=threading.RLock();r.command_epoch=7
    r.local_keyboard=None;r.auth=Obj(valid=lambda token:token==TOKEN)
    r.source_owner=r.arm_owner=TOKEN;r.source_connection=r.arm_connection='ISOLATED_CONN';r.arm_epoch=7
    r.arm_reason='SYNTHETIC_ALREADY_ARMED';r.stop_requested=False
    r.sequence=None;r.sequence_paused=False;r.map_loading=False;r.manual_owner=None
    r.control_connections={'ISOLATED_CONN':{'token':TOKEN,'kind':'HTTP_APP','ping':100.,'motion_sequence':10}}
    r.operator_commands_enabled=lambda token:token==TOKEN
    r.arbiter=Obj(state='IDLE');events=[];sent=[]
    r.events=Obj(add=lambda *args:events.append(args))
    context={k:'FAKE_'+k for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')}
    r.web_manual={'phase':'READY','token':TOKEN,'ident':'ISOLATED_CONN','session':'a'*32,'source':'WEB',
        'scope':'WEB_MANUAL_SESSION','context':context,'expires':390.,'activity':99.,'deadline':98.,
        'motion_cycle':{'command_epoch':7,'lease_id':'FAKE_LEASE','zero_at':98.,'stop_baseline':97.}}
    mux={'available':True,'key_available':True,'graph_errors':[],'phase':'SELECTED',
        'active_source':'WEB','armed':True,'healthy':True,'last_output':[0.,0.],'lease_id':'FAKE_LEASE'}
    approval={'authorized':True,'scope':'WEB_MANUAL_SESSION','web_session_id':'a'*32,
        'operation_mode':'MAPPING_MANUAL','control_mode':'MANUAL_OPEN_LOOP','acceptance_stage':'WEB_SESSION',
        'allowed_sources':['WEB'],'operator_stationary_observed':False,'odometry_trusted':False,
        'physical_verification':'NOT_ASSERTED_BY_WEB_AUTH','command_profile':'WEB_MAPPING_010_V1',
        'limits':{'linear_m_s':.1,'reverse_m_s':.03,'angular_rad_s':.15}}
    tx={'last_stop_sent_mono':98.01,'last_stop_ack_mono':98.02,'manual_start_ready':False,'stationary_verified':True}
    s={'mode':'MAPPING','ros_ready':True,'safety_available':True,'safety_stop':True,
        'hardware_stop':False,'safety_fault':False,'nav_state':'IDLE','active_goal':None,'cancel_pending':False,
        'stop_status':{'state':'IDLE','confirmed':False},'esp32':{'telemetry':{k:{'available':True,'value':0.} for k in ('pwm_left','pwm_right')}},
        'control':{'command_mux':mux},'robot_safety':{'fresh':True,'status':{
            'ultrasonic_role':'OPTIONAL_TELEMETRY','core_telemetry_fresh':True,'motion_permitted':True,
            'manual_approval':approval,'context':context,'stop_transaction':tx,
            'command_boundary':{'require_arbiter':True,'owner_fault':False},
            'uart':{'command_protocol':'R1','stop_confirmation_pending':False}}}}
    def send_zero(linear,angular):
        assert (linear,angular)==(0.,0.)
        sent.append((linear,angular))
        clock.now+=.03
        tx.update(last_stop_sent_mono=clock.now-.02,last_stop_ack_mono=clock.now-.01)
        return True
    bridge=Obj(snapshot=lambda:copy.deepcopy(s),command_mux=Obj(snapshot=lambda:copy.deepcopy(mux),send=send_zero),teleop=Obj(active=False))
    bridge.acknowledge_control=lambda:api.RosBridge.acknowledge_control(bridge)
    r.bridge=bridge;r.status=lambda:copy.deepcopy(s)
    return r,s,clock,sent,events


def test_exact_409_is_ARM_repeating_consumed_admission_not_ZERO_or_lease_revoke(monkeypatch):
    r,s,clock,sent,events=fixture(monkeypatch)
    assert r.arm_gate()['ready'] and r.web_cycle_stop_ready(r.bridge.snapshot())
    assert not r.bridge.acknowledge_control()  # strict admission proof consumed
    with pytest.raises(HTTPException) as error:
        r.arm_control(api.ArmRequest(confirmed=True,physical_stop_released=True,connection_id='ISOLATED_CONN',command_epoch=7),TOKEN)
    assert error.value.status_code==409
    assert error.value.detail=='Transport/approval chưa xác nhận an toàn; không ARM, không gửi chuyển động'
    assert r.arm_owner==TOKEN and r.command_epoch==7 and r.web_manual['phase']=='READY'
    assert not sent and not events
    (OUT/'evidence/exact_arm_409_reproduction.json').write_text(json.dumps({
        'scope':'actual Runtime.arm_control/arm_gate/RosBridge.acknowledge_control; synthetic signed state/IO',
        'endpoint':'/api/v1/control/arm','http_status':409,'backend_code':None,'detail':error.value.detail,
        'phase':r.web_manual['phase'],'armed':r.motion_enabled,'command_epoch':r.command_epoch,
        'manual_start_ready':s['robot_safety']['status']['stop_transaction']['manual_start_ready'],
        'cycle_zero_ready':r.web_cycle_stop_ready(r.bridge.snapshot()),'lease_id':s['control']['command_mux']['lease_id'],
        'zero_commands_sent':sent,'revoke':False,'physical':'NOT_VERIFIED'},ensure_ascii=False,indent=2)+'\n')


def test_prepare_preserves_same_ARM_and_requires_NEW_ACK_after_stale_zero_proof(monkeypatch):
    r,s,clock,sent,events=fixture(monkeypatch)
    tx=s['robot_safety']['status']['stop_transaction'];tx.update(last_stop_sent_mono=91.,last_stop_ack_mono=92.)
    assert not r.web_cycle_stop_ready(r.bridge.snapshot())
    baseline=tx['last_stop_ack_mono']
    app=FastAPI();contract.attach_web_authority(app,r)
    with TestClient(app) as client:
        reply=client.post('/api/v1/control/web_authority',headers={'X-AGV-Token':TOKEN},json={
            'action':'prepare','connection_id':'ISOLATED_CONN','command_epoch':7})
    assert reply.status_code==200,reply.text
    assert reply.json()['requires_arm'] is False
    assert reply.json()['requires_new_input'] is True
    assert sent==[(0.,0.)]
    assert tx['last_stop_ack_mono']>baseline
    assert tx['last_stop_sent_mono']>=r.web_manual['motion_cycle']['zero_at']
    assert r.arm_owner==TOKEN and r.arm_epoch==r.command_epoch==7
    assert r.web_manual['phase']=='READY' and s['control']['command_mux']['armed']


@pytest.mark.parametrize('fault',['epoch','grant','lease','heartbeat'])
def test_consumed_proof_continuation_never_accepts_real_authority_loss(monkeypatch,fault):
    r,s,clock,sent,events=fixture(monkeypatch)
    if fault=='epoch':s['robot_safety']['status']['context']={**r.web_manual['context'],'connection_epoch_nonce':'CHANGED'}
    if fault=='grant':s['robot_safety']['status']['manual_approval']['authorized']=False
    if fault=='lease':s['control']['command_mux']['lease_id']='REPLACED_LEASE'
    if fault=='heartbeat':r.control_connections['ISOLATED_CONN']['ping']=99.
    assert not r.web_cycle_stop_ready(r.bridge.snapshot())
    assert not r.refresh_web_cycle_zero(TOKEN,'ISOLATED_CONN')
    assert not sent
