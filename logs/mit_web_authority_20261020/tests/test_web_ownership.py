"""HTTP/API synthetic integration; no runtime.start, ROS, UART or robot requests."""
import sys,time,copy,hashlib
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[3]
STAGE=Path(__file__).resolve().parents[1]/'staging'
sys.path[:0]=[str(STAGE/'mobile_app/backend'),str(STAGE/'tools'),str(ROOT/'mobile_app/backend'),str(ROOT/'tools')]
import agv_mobile_api as api
import mit_sessions as web
from pi_esp32_bridge.commissioning_authorization import AuthorizationGate

@pytest.fixture
def rig(monkeypatch,tmp_path):
 monkeypatch.setattr(api,'private_key',lambda _:b'X'*32)
 monkeypatch.setattr(api.ControlAuth,'_stored_pin',lambda _:None)
 monkeypatch.setattr(api,'WEB_ROOT',ROOT/'mobile_app/web_map');monkeypatch.setattr(api,'CONTROL_ROOT',ROOT/'mobile_app/web_control')
 app=api.create_app(mock=True,start_runtime=False);r=app.state.runtime
 r.config['safety']['live_commands_enabled']=True;r.auth.valid=lambda t:t in ('phone','browser')
 # mock=True is synthetic transport only; route still checks real token/source state.
 state={'available':True,'key_available':True,'graph_errors':[],'last_output':[0.,0.],
        'armed':False,'phase':'STOPPED','active_source':None,'requested_source':None}
 g=AuthorizationGate('TEST_BOOT','a'*64,key=b'X'*32)
 s=r.bridge.snapshot();s.update(mode='MAPPING',ros_ready=True,safety_stop=True,active_goal=None,cancel_pending=False)
 s['esp32']={'telemetry':{k:{'available':True,'value':0} for k in ('pwm_left','pwm_right')}}
 s['robot_safety']={'fresh':True,'status':{'core_telemetry_fresh':True,'context':g.context(),
 'manual_approval':g.manual_snapshot(),'stop_transaction':{'last_stop_sent_mono':time.monotonic()-.1,'last_stop_ack_mono':time.monotonic()-.05},
 'uart':{'command_protocol':'R1','stop_confirmation_pending':False}}}
 calls=[]
 def stopped():
  calls.append('STOP');state.update(armed=False,phase='STOPPED',active_source=None,requested_source=None,last_output=[0.,0.])
 def proof():
  tx=s['robot_safety']['status']['stop_transaction'];now=time.monotonic();tx.update(last_stop_sent_mono=now-.001,last_stop_ack_mono=now,manual_start_ready=True)
 def authorize():
  import json
  token=json.loads((tmp_path/'.config/totet/ultrasonic_commissioning/motion_approval.json').read_text())
  accepted=g.accept(token,scope='WEB_MANUAL_SESSION',stationary=False,independent_stop_ready=True)
  s['robot_safety']['status']['manual_approval']=g.manual_snapshot()
  return NS(done=lambda:True,result=lambda:NS(success=accepted))
 def revoke():
  calls.append('REVOKE');g.revoke('TEST_ONLY');s['robot_safety']['status'].update(context=g.context(),manual_approval=g.manual_snapshot());proof()
  return NS(done=lambda:True,result=lambda:NS(success=True))
 r.bridge.command_mux=NS(snapshot=lambda:dict(state),stop=stopped)
 r.bridge.local_authorize_client=NS(service_is_ready=lambda:True,call_async=lambda _:authorize())
 r.bridge.web_revoke_client=NS(service_is_ready=lambda:True,call_async=lambda _:revoke())
 r.bridge.types={'Trigger':NS(Request=lambda:None)}
 r.bridge.snapshot=lambda:copy.deepcopy(s)
 r.bridge.select_command_source=lambda source:(state.update(phase='SELECTED',active_source=source) or True,'TEST_ONLY')
 monkeypatch.setattr(Path,'home',classmethod(lambda cls:tmp_path))
 private=tmp_path/'.config/totet/ultrasonic_commissioning';private.mkdir(parents=True,mode=0o700)
 c=TestClient(app)
 return r,c,s,state,calls,proof

def link(c,t='phone'):
 q=c.post('/api/v1/control/connection',headers={'X-AGV-Token':t},json={'action':'open'})
 assert q.status_code==200,q.text
 return q.json()['connection_id']

def action(r,c,i,token='phone',action='acquire'):
 return c.post('/api/v1/control/web_authority',headers={'X-AGV-Token':token},json={'action':action,'connection_id':i,'command_epoch':r.command_epoch})

def ready(r,c,i,proof):
 q=action(r,c,i);assert q.status_code==200,q.text
 proof();web.advance_web(r);web.advance_web(r);web.advance_web(r)
 assert r.web_manual['phase']=='READY'
 assert r.arm_owner is None


def test_pin_client_bound_not_auto_acquired(rig):
 r,c,s,state,calls,proof=rig
 assert c.post('/api/v1/control/connection',headers={'X-AGV-Token':'wrong'},json={'action':'open'}).status_code==401
 i=link(c);assert r.web_manual is None and not calls
 assert action(r,c,i,'browser').status_code==403
 ready(r,c,i,proof)
 assert r.web_manual['token']=='phone' and r.arm_owner is None and calls==['STOP']
 assert s['robot_safety']['status']['manual_approval']['allowed_sources']==['WEB']

@pytest.mark.parametrize('owner',['LOCAL_KEYBOARD:test','browser','NAV2'])
def test_no_takeover(rig,owner):
 r,c,s,state,calls,proof=rig;i=link(c);r.source_owner=owner
 assert action(r,c,i).status_code==409 and not calls
 assert r.source_owner==owner


def test_release_requires_new_stop_and_revoke_before_other_owner(rig):
 r,c,s,state,calls,proof=rig;i=link(c);j=link(c,'browser');ready(r,c,i,proof)
 assert action(r,c,j,'browser').status_code==409
 assert action(r,c,i,action='release').json()['phase']=='RELEASING'
 web.advance_web(r);assert r.source_owner=='phone' and 'REVOKE' not in calls
 assert action(r,c,j,'browser').status_code==409
 proof();web.advance_web(r);web.advance_web(r)
 assert r.web_manual is None and r.source_owner is None and r.arm_owner is None
 assert calls.count('REVOKE')==1
 assert action(r,c,j,'browser').status_code==200

@pytest.mark.parametrize('cause',['idle','heartbeat','pin','ttl'])
def test_expiry_blocks_and_waits_for_stop(rig,cause):
 r,c,s,state,calls,proof=rig;i=link(c);ready(r,c,i,proof)
 if cause=='idle':r.web_manual['activity']-=31
 if cause=='heartbeat':r.control_connections[i]['ping']-=1
 if cause=='pin':r.auth.valid=lambda _:False
 if cause=='ttl':r.web_manual['expires']=0
 web.advance_web(r)
 assert r.web_manual['phase']=='RELEASING' and r.source_owner=='phone'
 proof();web.advance_web(r);web.advance_web(r)
 assert r.web_manual is None and r.source_owner is None


def test_nonowner_delayed_sequence_and_release_deny_commands(rig):
 r,c,s,state,calls,proof=rig;i=link(c);ready(r,c,i,proof)
 def send(token='phone',seq=2,linear=0):
  return c.post('/api/v1/teleop',headers={'X-AGV-Token':token},json={'linear':linear,'angular':0,'connection_id':i,'command_epoch':r.command_epoch,'sequence':seq})
 assert send('browser',linear=.05).status_code in (403,409)
 assert send().status_code==200
 assert send(seq=1,linear=.05).status_code==409
 action(r,c,i,action='release')
 assert send(seq=3,linear=.05).status_code==409


def test_inflight_authorize_must_settle_before_revoke(rig):
 r,c,s,state,calls,proof=rig;i=link(c);assert action(r,c,i).status_code==200
 done=[False];r.web_manual.update(phase='WAIT_AUTH',future=NS(done=lambda:done[0]))
 web.web_release(r,'TEST_RELEASE');proof();web.advance_web(r)
 assert r.web_manual['phase']=='RELEASING' and 'REVOKE' not in calls
 done[0]=True;web.advance_web(r);web.advance_web(r)
 assert r.web_manual is None and calls.count('REVOKE')==1


def test_revoke_reply_without_new_epoch_cannot_free_owner(rig):
 r,c,s,state,calls,proof=rig;i=link(c);ready(r,c,i,proof)
 r.bridge.web_revoke_client=NS(service_is_ready=lambda:True,call_async=lambda _:NS(done=lambda:True,result=lambda:NS(success=True)))
 action(r,c,i,action='release');proof();web.advance_web(r)
 s['robot_safety']['status']['manual_approval']['authorized']=False
 web.advance_web(r)
 assert r.web_manual['phase']=='WAIT_REVOKE' and r.source_owner=='phone'


def test_authenticated_browser_binding_not_misclassified_as_http_app(rig):
 r,c,s,state,calls,proof=rig
 r.control_connections['browser-ws']={'token':'browser','ping':time.monotonic()}
 assert action(r,c,'browser-ws','browser').status_code==200
 # validation proceeds to WEB state gate, not APP_CONNECTION_INVALID.
 q=c.post('/api/v1/teleop',headers={'X-AGV-Token':'browser'},json={'connection_id':'browser-ws','command_epoch':r.command_epoch,'sequence':1})
 assert q.status_code==409 and q.json()['detail']['code']=='WEB_NOT_OWNER_OR_RELEASING'


def test_keyboard_can_open_after_confirmed_web_release_without_restart(rig,monkeypatch):
 import os
 from pi_esp32_bridge.commissioning_authorization import sign_payload
 r,c,s,state,calls,proof=rig;i=link(c);ready(r,c,i,proof)
 action(r,c,i,action='release');proof();web.advance_web(r);web.advance_web(r)
 assert r.source_owner is None and r.web_manual is None
 r._local_terminal_valid=lambda _:True
 payload={'version':1,'scope':'LOCAL_KEYBOARD','api_instance':r.backend_id,'host_boot_id':r.local_host_boot,
 'uid':os.geteuid(),'pid':123,'start_ticks':'123','tty':'/dev/pts/99','action':'open','sequence':1,
 'session_id':'','nonce':'d'*32,'issued_at':time.time()}
 result=TestClient(c.app,client=('127.0.0.1',23456)).post('/api/v1/control/local_keyboard',json=sign_payload(payload,b'X'*32))
 assert result.status_code==200,result.text
 assert r.local_keyboard is not None and r.source_owner.startswith('LOCAL_KEYBOARD:')
 assert r.arm_owner is None


def test_api_consumes_web_metadata_with_real_source_and_client_binding(rig):
 r,c,s,state,calls,proof=rig;i=link(c);ready(r,c,i,proof)
 rs=s['robot_safety']['status'];rs.update(ultrasonic_role='OPTIONAL_TELEMETRY',motion_permitted=True,
 command_boundary={'require_arbiter':True,'owner_fault':False})
 assert api.manual_open_loop_status(rs)
 assert api.manual_transport_ready(s)
 assert r.manual_motion_ready(s)
 rs['manual_approval']['web_session_id']='c'*32
 assert not r.manual_motion_ready(s)
