import json,time
from types import SimpleNamespace as NS
import pytest
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
import agv_mobile_api as api

def test_bridge_pending_stop_returns_current_rejection_not_old_expiry():
 gate=NS(reason='MANUAL_APPROVAL_EXPIRED',manual_permission=lambda:False,
   manual_snapshot=lambda:{'authorized':False,'reason':'MANUAL_APPROVAL_EXPIRED'})
 n=NS(ultrasonic_role='OPTIONAL_TELEMETRY',require_command_arbiter=True,
   command_owner_valid=lambda:True,refresh_commissioning=lambda:None,
   _last_stop_sent_mono=10.,_last_stop_ack_mono=9.,
   commissioning_stationary_verified=lambda:False,manual_stop_transport_ready=lambda:False,
   commissioning_gate=gate)
 reply=CmdVelUSB.manual_authorize_motion(n,None,NS())
 body=json.loads(reply.message)
 assert not reply.success
 assert body.get('reason_code')=='STOP_PROOF_NOT_READY'
 assert body['manual_approval']['reason']!='MANUAL_APPROVAL_EXPIRED'
 assert gate.reason=='MANUAL_APPROVAL_EXPIRED' # Historical diagnostics untouched.

def pending(rig,code):
 r,g,s,rs,m,calls,proof,private=rig
 ident='b'*32
 r.local_keyboard={'ident':ident,'token':'TEST_LOCAL_ONLY','grant_phase':'WAIT_ACCEPT',
 'grant_deadline':time.monotonic()+3,'expires':time.monotonic()+100,
 'grant_context':dict(rs['context']),'stop_baseline':None,
 'authorize_future':NS(done=lambda:True,result=lambda:NS(success=False,message=json.dumps({
 'reason_code':code,'manual_approval':{'authorized':False,'reason':'STOP proof not ready'}})))}
 r.operator_owner_valid=lambda _:True
 return r,g,s,rs,m,calls,proof,private

def test_local_stop_race_retries_one_fresh_handshake_with_original_deadline(rig):
 r,g,s,rs,m,calls,proof,private=pending(rig,'STOP_PROOF_NOT_READY')
 deadline=r.local_keyboard['grant_deadline'];expires=r.local_keyboard['expires']
 r.advance_local_keyboard()
 assert r.local_keyboard['grant_phase']=='WAIT_STOP'
 assert r.local_keyboard['grant_deadline']==deadline and r.local_keyboard['expires']==expires
 assert calls==['STOP'] and r.arm_owner is None and m['last_output']==[0.,0.]
 # A second transport refusal is terminal, never infinite retry.
 r.local_keyboard['grant_phase']='WAIT_ACCEPT';r.advance_local_keyboard()
 assert r.local_keyboard['grant_phase']=='FAILED'
 assert r.local_keyboard['grant_error_code']=='AUTH_REJECTED'

@pytest.mark.parametrize('code',['MANUAL_APPROVAL_REJECTED','MANUAL_APPROVAL_FILE_INVALID'])
def test_invalid_receipt_never_retries_as_stop_race(rig,code):
 r,*_=pending(rig,code);r.advance_local_keyboard()
 assert r.local_keyboard['grant_phase']=='FAILED'

@pytest.mark.parametrize('fault',[None,'expired','late_delivery','context','source'])
def test_bridge_new_local_receipt_uses_actual_current_signature_time_context(rig,monkeypatch,fault):
 import os
 import pi_esp32_bridge.cmd_vel_usb as usb
 from commissioning_operator_approval import local_keyboard_session_payload
 from pi_esp32_bridge.commissioning_authorization import sign_payload
 r,g,s,rs,m,calls,proof,private=rig
 p=local_keyboard_session_payload(g.context(),{'uid':os.geteuid(),'pid':123,'start_ticks':'123','tty':'/dev/pts/99'},'a'*32)
 if fault=='expired':p.update(issued_at_unix=time.time()-301,expires_at_unix=time.time()-1)
 if fault=='late_delivery':p.update(issued_at_unix=time.time()-6,expires_at_unix=time.time()+100)
 if fault=='context':p['context']['epoch_nonce']='old'
 if fault=='source':p['allowed_sources']=['WEB']
 token=sign_payload(p,b'X'*32);writes=[]
 monkeypatch.setattr(usb,'read_private_file',lambda *args:b'X'*32)
 monkeypatch.setattr(usb,'read_token',lambda _:token)
 g.reason='MANUAL_APPROVAL_EXPIRED'
 n=NS(ultrasonic_role='OPTIONAL_TELEMETRY',require_command_arbiter=True,
 command_owner_valid=lambda:True,refresh_commissioning=lambda:None,
 _last_stop_sent_mono=10.,_last_stop_ack_mono=10.01,commissioning_stationary_verified=lambda:False,
 manual_stop_transport_ready=lambda:True,commissioning_gate=g,
 _commissioning_key_path='MOCK',_motion_certificate_path='MOCK',
 send_command=lambda v,w:(writes.append((v,w)) or True))
 response=CmdVelUSB.manual_authorize_motion(n,None,NS());body=json.loads(response.message)
 assert response.success==(fault is None)
 if fault is None:
  assert body['manual_approval']['authorized'] and body['manual_approval']['command_profile']=='MAPPING_020_V2'
  assert writes==[(0.,0.)] and body['grants_arm'] is False
 else:assert body['reason_code']=='MANUAL_APPROVAL_REJECTED' and not writes

def test_stop_retry_refuses_changed_uart_context(rig):
 r,g,s,rs,m,calls,*_=pending(rig,'STOP_PROOF_NOT_READY')
 rs['context']['connection_epoch_nonce']='different'
 r.advance_local_keyboard()
 assert r.local_keyboard['grant_phase']=='FAILED'
