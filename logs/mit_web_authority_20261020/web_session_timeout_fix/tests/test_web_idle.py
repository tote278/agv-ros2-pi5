import time,json,copy
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
import agv_mobile_api as api
import mit_sessions as ws

@pytest.fixture
def video(rig,monkeypatch):
 r,g,s,rs,m,calls,proof,private=rig
 clock=[100.];monkeypatch.setattr(time,'monotonic',lambda:clock[0]);g.clock=lambda:clock[0];g.last_now=None
 link=r.control_connections['link'];link['ping']=clock[0]
 r.operator_owner_valid=lambda t:t=='MOCK_PIN';r.operator_commands_enabled=lambda _:True
 s.update(control={'command_mux':m},safety_available=True,stop_status={'state':'IDLE'})
 r.bridge.acknowledge_control=lambda:api.RosBridge.acknowledge_control(NS(snapshot=lambda:s))
 proof();client=TestClient(r.test_app);h={'X-AGV-Token':'MOCK_PIN'}
 response=client.post('/api/v1/control/web_authority',headers=h,json={'action':'acquire','connection_id':'link','command_epoch':0})
 assert response.status_code==200
 clock[0]+=.02;proof();rs['stop_transaction']['manual_start_ready']=True
 for _ in range(5):ws.advance_web(r)
 assert r.web_manual['phase']=='READY'
 clock[0]=104.;link['ping']=104.;proof()
 reply=client.post('/api/v1/control/arm',headers=h,json={'confirmed':True,'physical_stop_released':True,'connection_id':'link','command_epoch':0})
 assert reply.status_code==200,reply.text
 m['armed']=True # Fake MUX consumes the API arm heartbeat; no ROS publisher.
 return r,g,s,rs,m,calls,proof,private,clock,client,h

def test_arm_is_real_operator_activity_but_heartbeat_never_resets_idle(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 assert r.web_manual['activity']==104.
 clock[0]=110.;r.control_connections['link']['ping']=110.;ws.advance_web(r)
 assert r.web_manual['activity']==104.
 status=ws.web_state(r,'MOCK_PIN')
 assert status['idle_timeout_sec']==30 and status['idle_remaining_sec']==24
 assert status['heartbeat_age_sec']==0

def test_video_120_seconds_heartbeat_live_idle_releases_pin_link_survives(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 snapshots=[]
 for delta in [10,20,30,60,120]:
  clock[0]=104.+delta
  r.control_connections['link']['ping']=clock[0] # real liveness, not operator intent
  ws.advance_web(r)
  if delta<30:
   assert r.web_manual['phase']=='READY' and ws.web_state(r,'MOCK_PIN')['armed'] is True
  else:
   for _ in range(3):proof();ws.advance_web(r)
   assert r.web_manual is None and r.arm_owner is None and r.source_owner is None
   assert ws.web_state(r,'MOCK_PIN')['ready'] is False
   assert ws.web_state(r,'MOCK_PIN')['reason']=='WEB_IDLE_TIMEOUT'
   assert 'link' in r.control_connections # connected PIN client can explicitly reacquire
  snapshots.append({'elapsed_since_arm':delta,'state':ws.web_state(r,'MOCK_PIN'),'armed':r.arm_owner is not None})
 # A stale command from the released grant cannot restart.
 reply=client.post('/api/v1/teleop',headers=h,json={'linear':.03,'angular':0.,'connection_id':'link','sequence':1,'command_epoch':0})
 assert reply.status_code==409
 # Explicit acquire uses a different signed session; no silent renewal.
 old=json.loads((private/'motion_approval.json').read_text())['payload']
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'acquire','connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==200,reply.text
 clock[0]+=.02;proof();rs['stop_transaction']['manual_start_ready']=True
 for _ in range(5):ws.advance_web(r)
 new=json.loads((private/'motion_approval.json').read_text())['payload'];assert new['web_session_id']!=old['web_session_id'] and new['context']['epoch_nonce']!=old['context']['epoch_nonce']
 assert r.arm_owner is None
 # Another authenticated browser cannot become a concurrent owner.
 r.auth.valid=lambda t:t in ('MOCK_PIN','OTHER_PIN');r.control_connections['other']={'token':'OTHER_PIN','ping':clock[0]}
 reply=client.post('/api/v1/control/web_authority',headers={'X-AGV-Token':'OTHER_PIN'},json={'action':'acquire','connection_id':'other','command_epoch':r.command_epoch})
 assert reply.status_code==409
 from pathlib import Path
 Path('logs/mit_web_authority_20261020/web_session_timeout_fix/test_only_120s_timeline.json').write_text(json.dumps({'transport':'FAKE_ONLY','timeline':snapshots},indent=2))

@pytest.mark.parametrize('failure,expected',[('heartbeat','WEB_HEARTBEAT_TIMEOUT'),('ttl','WEB_SESSION_EXPIRED'),('pin','WEB_PIN_EXPIRED'),('wrong_link','WEB_CONNECTION_NOT_OWNED')])
def test_timeout_reasons_are_distinct_and_fail_closed(video,failure,expected):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 if failure=='heartbeat':clock[0]=108.
 if failure=='ttl':r.web_manual['expires']=104.
 if failure=='pin':r.auth.valid=lambda _:False
 if failure=='wrong_link':r.control_connections['link']['token']='OTHER'
 ws.advance_web(r)
 assert r.web_manual['reason']==expected and r.arm_owner is None and m['last_output']==[0.,0.]


def test_real_disconnect_removes_browser_link_even_while_releasing(video):
 r,*_=video;r.connection_lost('link')
 assert 'link' not in r.control_connections and r.web_manual['phase']=='RELEASING'


def test_ack_stale_is_start_gate_failure_not_session_expiry(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 clock[0]=110.;r.control_connections['link']['ping']=110.;rs['stop_transaction']['manual_start_ready']=False
 ws.advance_web(r);assert r.web_manual['phase']=='READY'
 gate=r.arm_gate(s);assert not gate['ready']
 assert {x['code'] for x in gate['checks'] if x['state']=='FAIL'}=={'UART_STOP_PROOF'}

def test_mux_lease_loss_cannot_leave_registry_ready(video):
 r,g,s,rs,m,*_=video;m.update(phase='STOPPED',active_source=None)
 ws.advance_web(r)
 assert r.web_manual['phase']=='RELEASING' and r.web_manual['reason']=='WEB_SOURCE_LEASE_LOST'
 assert not ws.web_state(r,'MOCK_PIN')['ready']

def test_actual_signed_ttl_expiry_not_renewed_by_recent_activity(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 clock[0]=401.;r.control_connections['link']['ping']=401.;r.web_manual['activity']=399.
 rs['manual_approval']=g.manual_snapshot();assert not rs['manual_approval']['authorized']
 ws.advance_web(r);assert r.web_manual['reason']=='WEB_SESSION_EXPIRED'
 assert r.arm_owner is None and not ws.web_state(r,'MOCK_PIN')['ready']

def test_real_websocket_handler_binds_ping_to_authenticated_connection(rig):
 r,g,s,rs,m,calls,proof,private=rig
 r.realtime=lambda **_: {'status':{'control':{},'robot_safety':{'fresh':True,'status':rs}}}
 r.control_conditions=lambda *args:[]
 client=TestClient(r.test_app);before=set(r.control_connections)
 with client.websocket_connect('/ws/realtime?token=MOCK_PIN') as socket:
  packet=socket.receive_json();assert packet['status']['control']['session_authenticated']
  ident=packet['status']['control']['connection_id'];assert ident not in before
  r.control_connections[ident]['ping']=time.monotonic()-.25
  socket.send_json({'type':'ping','client_time_ms':123})
  for _ in range(12):
   if socket.receive_json().get('type')=='pong':break
  else:pytest.fail('No authenticated pong')
  assert r.control_connections[ident]['token']=='MOCK_PIN' and time.monotonic()-r.control_connections[ident]['ping']<.25
 assert ident not in r.control_connections
