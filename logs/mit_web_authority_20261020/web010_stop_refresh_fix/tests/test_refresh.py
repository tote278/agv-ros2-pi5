import sys,time,json,copy,hashlib
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
import agv_mobile_api as api
import mit_sessions as ws
sys.path.insert(0,str(Path('logs/mit_web_authority_20261020/web_session_timeout_fix/tests').resolve()))
from test_web_idle import video


def prepare_fixture(video,monkeypatch,*,ack_delay=1.7,selection_delay=2.25,consumed=True):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 clock[0]=110.;r.control_connections['link']['ping']=110.
 rs['stop_transaction']['manual_start_ready']=not consumed
 start=clock[0];selected=[];writes=[];r.bridge.teleop=api.TeleopSafety(lambda v,w:writes.append((v,w)))
 def stop():
  calls.append('STOP');rs['uart']['stop_confirmation_pending']=True
  # Transport delay: MUX still reports OLD SELECTED/armed lease until a later tick.
 r.bridge.command_mux.stop=stop
 def select(source):
  assert not m['armed'] and m['active_source'] is None and m['requested_source'] is None
  assert not rs['uart']['stop_confirmation_pending']
  selected.append(clock[0]);m.update(phase='SWITCHING',requested_source=source)
  return True,'TEST_ONLY_SELECT'
 r.bridge.select_command_source=select
 def tick(_):
  clock[0]+=.02;r.control_connections['link']['ping']=clock[0]
  if clock[0]-start>=ack_delay and not selected:
   m.update(armed=False,phase='STOPPED',active_source=None,requested_source=None)
   rs['uart']['stop_confirmation_pending']=False;proof()
  if selected and clock[0]-start>=selection_delay:
   m.update(armed=False,phase='SELECTED',active_source='WEB',requested_source=None)
   rs['stop_transaction']['manual_start_ready']=True;proof()
  ws.advance_web(r)
 monkeypatch.setattr(api.time,'sleep',tick)
 return r,g,s,rs,m,calls,proof,private,clock,client,h,start,selected,writes


def test_actual_wait_select_beyond_old_two_second_cutoff_succeeds_same_three_second_deadline(video,monkeypatch):
 r,g,s,rs,m,calls,proof,private,clock,client,h,start,selected,writes=prepare_fixture(video,monkeypatch)
 expires=r.web_manual['expires'];old=json.loads((private/'motion_approval.json').read_text())['payload']
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'prepare','connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==200,reply.text
 assert selected[0]>=start+.4 and start+2.2<clock[0]<start+3.
 assert r.web_manual['phase']=='READY' and r.arm_owner is None and not m['armed']
 assert r.web_manual['expires']==expires and not writes
 new=json.loads((private/'motion_approval.json').read_text())['payload']
 assert new['command_profile']=='WEB_MAPPING_010_V1' and new['web_session_id']==old['web_session_id']
 assert new['expires_at_unix']<=old['expires_at_unix']+.1
 # The operator's NEW ARM and a NEW intent, fake transport only.
 reply=client.post('/api/v1/control/arm',headers=h,json={'confirmed':True,'physical_stop_released':True,'connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==200,reply.text
 m['armed']=True
 reply=client.post('/api/v1/teleop',headers=h,json={'linear':.03,'angular':0.,'connection_id':'link','command_epoch':r.command_epoch,'sequence':1})
 assert reply.status_code==200,reply.text
 assert writes and writes[0][:2]==(.03,0.)
 client.post('/api/v1/teleop',headers=h,json={'linear':0.,'angular':0.,'connection_id':'link','command_epoch':r.command_epoch,'sequence':2})
 client.post('/api/v1/control/web_authority',headers=h,json={'action':'release','connection_id':'link','command_epoch':r.command_epoch})
 assert r.arm_owner is None and r.web_manual['phase']=='RELEASING' and writes[-1]==(0.,0.)
 stale=client.post('/api/v1/teleop',headers=h,json={'linear':.03,'angular':0.,'connection_id':'link','command_epoch':r.command_epoch-1,'sequence':1})
 assert stale.status_code==409 and writes[-1]==(0.,0.)


def test_stale_unconsumed_proof_waits_old_lease_stop_before_select_without_resigning(video,monkeypatch):
 r,g,s,rs,m,calls,proof,private,clock,client,h,start,selected,writes=prepare_fixture(video,monkeypatch,consumed=False)
 old=(private/'motion_approval.json').read_bytes()
 rs['stop_transaction']['manual_start_ready']=False
 r.disarm('TEST_ONLY_NEW_OPERATOR_ARM_INTENT')
 r.refresh_web_stop_for_arm('MOCK_PIN','link')
 assert r.web_manual['phase']=='READY'
 assert (private/'motion_approval.json').read_bytes()==old and not writes


def test_missing_new_ack_times_out_at_shared_deadline_without_select(video,monkeypatch):
 r,g,s,rs,m,calls,proof,private,clock,client,h,start,selected,writes=prepare_fixture(video,monkeypatch,ack_delay=10.)
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'prepare','connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==409 and reply.json()['detail']['code']=='WEB_STOP_REFRESH_TIMEOUT'
 assert reply.json()['detail']['stage']=='WAIT_STOP_REFRESH' and clock[0]>=start+3.
 assert not selected and all(w==(0.,0.) for w in writes) and r.arm_owner is None


@pytest.mark.parametrize('reason,retry',[('STOP_PROOF_NOT_READY',True),('MANUAL_APPROVAL_EXPIRED',False),('MANUAL_APPROVAL_REJECTED',False)])
def test_authorize_exact_reason_single_bounded_stop_precondition_retry(video,reason,retry):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 gr=r.web_manual;deadline=clock[0]+3;expires=gr['expires']
 gr.update(phase='WAIT_AUTH',deadline=deadline,future=NS(done=lambda:True,result=lambda:NS(success=False,message=json.dumps({'reason_code':reason}))))
 ws.advance_web(r)
 assert gr['service_reason']==reason and gr['expires']==expires and gr['deadline']==deadline
 if retry:
  assert gr['phase']=='WAIT_STOP_REFRESH' and gr['refresh_retry']
  gr['phase']='WAIT_AUTH';ws.advance_web(r)
 assert gr['phase']=='RELEASING' if not retry else gr['phase']=='RELEASING'
 assert gr['reason']=='WEB_AUTH_REJECTED: '+reason and r.arm_owner is None


def test_authorize_success_waits_for_its_new_ack_before_select(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 gr=r.web_manual;gr.update(phase='WAIT_AUTH',deadline=clock[0]+3,future=NS(done=lambda:True,result=lambda:NS(success=True)))
 rs['uart']['stop_confirmation_pending']=True
 before=m.copy();ws.advance_web(r);assert gr['phase']=='WAIT_AUTH' and m==before


def test_expiry_and_binding_still_revoke_not_refresh(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 r.web_manual['expires']=clock[0];ws.advance_web(r)
 assert r.web_manual['reason']=='WEB_SESSION_EXPIRED' and r.arm_owner is None


def test_web010_request_independent_of_keyboard_limits_and_web020_review(rig):
 r,g,s,rs,m,calls,proof,private=rig;r.control_connections['link']['ping']=time.monotonic()
 client=TestClient(r.test_app);h={'X-AGV-Token':'MOCK_PIN'}
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'acquire','connection_id':'link','command_epoch':0,'command_profile':'WEB_MAPPING_020_V1'})
 assert reply.status_code==409 and reply.json()['detail']['code']=='SPEED020_REVIEW_REQUIRED'
 assert r.web_manual is None and r.source_owner is None
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'acquire','connection_id':'link','command_epoch':0,'command_profile':'WEB_MAPPING_010_V1'})
 assert reply.status_code==200,reply.text
 time.sleep(.02);proof();rs['stop_transaction']['manual_start_ready']=True
 for _ in range(5):ws.advance_web(r)
 assert r.web_manual['phase']=='READY' and rs['manual_approval']['command_profile']=='WEB_MAPPING_010_V1'
 assert rs['manual_approval']['limits']['linear_m_s']==.1


def test_control_page_version_pins_actual_javascript_and_no_store(rig):
 r,*_=rig;client=TestClient(r.test_app)
 reply=client.get('/control');sha=hashlib.sha256((api.CONTROL_ROOT/'app.js').read_bytes()).hexdigest()
 assert reply.status_code==200 and reply.headers['cache-control']=='no-store'
 assert reply.headers['x-totet-app-sha256']==sha and '/control-assets/app.js?v='+sha in reply.text
 script=client.get('/control-assets/app.js?v='+sha)
 assert hashlib.sha256(script.content).hexdigest()==sha


def test_context_change_during_stop_refresh_never_rebinds_receipt(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 r.web_manual.update(phase='WAIT_STOP_REFRESH',deadline=clock[0]+3,refresh_reauthorize=True)
 rs['context']={**rs['context'],'connection_epoch_nonce':'NEW_UART_NOT_OLD_REVIEW'}
 ws.advance_web(r)
 assert r.web_manual['reason']=='WEB_CONTEXT_CHANGED' and r.arm_owner is None


def test_real_pin_handlers_and_authenticated_websocket_with_fake_robot(rig,monkeypatch):
 r,g,s,rs,m,calls,proof,private=rig
 # Test-only PIN stored in memory, never reads/changes the production PIN.
 salt='aa'*16;r.auth.pin_env='TOTET_FAKE_TEST_ONLY_PIN_ENV';monkeypatch.delenv(r.auth.pin_env,raising=False)
 r.auth._stored_pin=lambda:{'salt':salt,'digest':hashlib.pbkdf2_hmac('sha256',b'TEST_ONLY_6729',bytes.fromhex(salt),200000).hex()}
 r.auth.valid=lambda t:api.ControlAuth.valid(r.auth,t)
 r.realtime=lambda **_: {'status':{'control':{},'robot_safety':{'fresh':True,'status':rs}}}
 r.control_conditions=lambda *args:[];r.control_connections.clear()
 client=TestClient(r.test_app)
 assert client.post('/api/v1/control/session',json={'pin':'WRONG_TEST_ONLY'}).status_code==401
 reply=client.post('/api/v1/control/session',json={'pin':'TEST_ONLY_6729'});assert reply.status_code==200
 token=reply.json()['token']
 with client.websocket_connect('/ws/realtime?token='+token) as socket:
  packet=socket.receive_json();ident=packet['status']['control']['connection_id']
  assert packet['status']['control']['session_authenticated']
  socket.send_json({'type':'ping','client_time_ms':1})
  for _ in range(12):
   if socket.receive_json().get('type')=='pong':break
  else:pytest.fail('Authenticated heartbeat missing')
  assert r.control_connections[ident]['token']==token
 assert ident not in r.control_connections and r.arm_owner is None


def test_original_two_second_wait_reproduces_timeout_despite_fresh_ack(video,monkeypatch):
 import ast,textwrap,types
 r,g,s,rs,m,calls,proof,private,clock,client,h,start,selected,writes=prepare_fixture(video,monkeypatch)
 old=Path('logs/mit_web_authority_20261020/web010_stop_refresh_fix/backup/mobile_app/backend/agv_mobile_api.py').read_text()
 tree=ast.parse(old);cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Runtime')
 method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='refresh_web_stop_for_arm')
 source=textwrap.dedent('\n'.join(old.splitlines()[method.lineno-1:method.end_lineno]))
 env={'time':time,'HTTPException':api.HTTPException};exec(source,env)
 # Replace just this test object's method; production files/processes untouched.
 r.refresh_web_stop_for_arm=types.MethodType(env['refresh_web_stop_for_arm'],r)
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'prepare','connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==409 and reply.json()['detail']['code']=='WEB_STOP_REFRESH_TIMEOUT'
 assert start+2.<=clock[0]<start+2.1 and selected
 assert clock[0]-rs['stop_transaction']['last_stop_ack_mono']<5
 assert all(w==(0.,0.) for w in writes)
