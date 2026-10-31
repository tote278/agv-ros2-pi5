import sys,time,json,copy,types,importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
import agv_mobile_api as api
import mit_sessions as ws
from totet_command_arbiter.core import LeaseMux
sys.path.insert(0,str(Path('logs/mit_web_authority_20261020/web_session_timeout_fix/tests').resolve()))
from test_web_idle import video


def tick_selected(cls=LeaseMux):
 clock=[100.];m=cls(lambda:clock[0]);assert m.select('WEB','a'*32,1)
 m.tick(healthy=True,stationary=True,stop_ack_at=100.);assert m.renew('WEB','a'*32,2,armed=True)
 m.tick(healthy=True);return clock,m


def test_previous_zero_deadman_reproduced_and_fixed_without_changing_nonzero_timeout():
 path=Path('logs/mit_web_authority_20261020/web_release_nav2_fix/backup/src/totet_command_arbiter/totet_command_arbiter/core.py')
 spec=importlib.util.spec_from_file_location('old_web_mux_only',path);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
 for cls,expected in [(old.LeaseMux,'STOPPED'),(LeaseMux,'SELECTED')]:
  clock,m=tick_selected(cls);assert m.ingest('WEB','a'*32,1,100.,.03,0.)
  clock[0]=100.1;assert m.ingest('WEB','a'*32,2,100.1,0.,0.)
  for now in [100.2,100.3,100.4,100.5]:
   clock[0]=now;m.renew('WEB','a'*32,m.control_seq+1,armed=True);assert m.tick(healthy=True)==(0.,0.)
  assert m.phase==expected
 clock,m=tick_selected();m.ingest('WEB','a'*32,1,100.,.03,0.)
 clock[0]=100.26;m.renew('WEB','a'*32,3,armed=True);assert m.tick(healthy=True)==(0.,0.)
 assert m.phase=='STOPPED' and m.reason=='Command deadman expired'


@pytest.fixture
def webmux(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 core=LeaseMux(lambda:clock[0]);assert core.select('WEB','a'*32,1)
 core.tick(healthy=True,stationary=True,stop_ack_at=clock[0]);core.renew('WEB','a'*32,2,armed=True);core.tick(healthy=True)
 writes=[];seq=[0]
 def sync():
  m.update(core.snapshot());m.update(available=True,key_available=True,healthy=True,graph_errors=[],generation='b'*32,last_output=list(core.frame[1:]) if core.frame else [0.,0.])
 def writer(v,w):
  seq[0]+=1;accepted=core.ingest('WEB','a'*32,seq[0],clock[0],v,w)
  assert accepted or (v,w)==(0.,0.)
  writes.append((v,w));sync()
  if not accepted:return
  if not (v or w):
   proof();rs['stop_transaction'].update(last_stop_sent_mono=clock[0],last_stop_ack_mono=clock[0],manual_start_ready=False)
 def stop():core.stop('Priority STOP');sync();calls.append('STOP')
 r.bridge.command_mux.stop=stop;r.bridge.command_mux.send=lambda v,w:(writer(v,w) or True)
 r.bridge.teleop=api.TeleopSafety(writer);sync()
 def post(v,w=0.):
  index=r.control_connections['link'].get('motion_sequence',-1)+1
  return client.post('/api/v1/teleop',headers=h,json={'linear':v,'angular':w,'connection_id':'link','sequence':index,'command_epoch':r.command_epoch})
 def advance(delta):
  clock[0]+=delta;r.control_connections['link']['ping']=clock[0]
  core.renew('WEB','a'*32,core.control_seq+1,armed=True);core.tick(healthy=True);sync();ws.advance_web(r)
 return r,g,s,rs,m,clock,client,h,core,writes,post,advance


def test_forward_zero_left_zero_forward_same_lease_same_arm_same_receipt(webmux):
 r,g,s,rs,m,clock,client,h,core,writes,post,advance=webmux
 gr=r.web_manual;expires=gr['expires'];epoch=r.command_epoch;arm=r.arm_owner
 assert post(.03).status_code==200
 clock[0]+=.05;assert post(0.).status_code==200
 advance(.2);advance(.2);assert gr['phase']=='READY' and core.phase=='SELECTED' and core.lease_id=='a'*32
 assert r.arm_gate(s)['ready'] and rs['stop_transaction']['manual_start_ready'] is False
 assert post(0.,.05).status_code==200
 clock[0]+=.05;assert post(0.).status_code==200
 advance(.2);advance(.2);assert post(.03).status_code==200
 assert r.arm_owner==arm and r.command_epoch==epoch and gr['expires']==expires
 assert writes==[(.03,0.),(0.,0.),(0.,.05),(0.,0.),(.03,0.)]


def test_stale_cycle_proof_refreshes_zero_only_same_lease_no_rearm_or_receipt(webmux,monkeypatch):
 r,g,s,rs,m,clock,client,h,core,writes,post,advance=webmux
 assert post(.03).status_code==200;clock[0]+=.05;assert post(0.).status_code==200
 for _ in range(30):advance(.2)
 assert r.web_manual['phase']=='READY' and not r.web_cycle_stop_ready(s)
 old=(Path.home()/'.config/totet/ultrasonic_commissioning/motion_approval.json').read_bytes();epoch=r.command_epoch
 denied=post(.03);assert denied.status_code==409 and denied.json()['detail']['code']=='START_PROOF_REQUIRED'
 original_writer=r.bridge.command_mux.send
 # Model actual ROS delivery/ACK later, never manufacture production data.
 pending=[]
 r.bridge.command_mux.send=lambda v,w:(pending.append((v,w)) or True)
 def tick(_):
  clock[0]+=.02;r.control_connections['link']['ping']=clock[0]
  if pending:original_writer(*pending.pop())
 monkeypatch.setattr(api.time,'sleep',tick)
 response=client.post('/api/v1/control/web_authority',headers=h,json={'action':'prepare','connection_id':'link','command_epoch':epoch})
 assert response.status_code==200,response.text
 assert response.json()['requires_arm'] is False and response.json()['armed'] is True and response.json()['requires_new_input'] is True
 assert r.command_epoch==epoch and core.lease_id=='a'*32 and writes[-1]==(0.,0.)
 assert (Path.home()/'.config/totet/ultrasonic_commissioning/motion_approval.json').read_bytes()==old
 assert post(.03).status_code==200


@pytest.mark.parametrize('failure',['deadman','heartbeat','ttl','uart','owner','lease'])
def test_real_loss_still_stops_not_treated_as_normal_release(webmux,failure):
 r,g,s,rs,m,clock,client,h,core,writes,post,advance=webmux
 assert post(.03).status_code==200
 if failure=='deadman':advance(.26)
 if failure=='heartbeat':clock[0]+=3.1;ws.advance_web(r)
 if failure=='ttl':r.web_manual['expires']=clock[0];ws.advance_web(r)
 if failure=='uart':rs['core_telemetry_fresh']=False;rs['motion_permitted']=False
 if failure=='owner':r.source_owner='ANOTHER_TEST_OWNER'
 if failure=='lease':m['lease_id']='c'*32
 assert not r.web_cycle_valid(s)
 denied=post(.03);assert denied.status_code in (403,409),denied.text
 assert not any(w!=0. for w in writes[-1]) if failure in ('deadman','heartbeat','ttl') else True


def test_repeated_zero_and_reordered_motion_cannot_restart(webmux):
 r,g,s,rs,m,clock,client,h,core,writes,post,advance=webmux
 assert post(.03).status_code==200;clock[0]+=.05;assert post(0.).status_code==200
 assert post(0.).status_code==200
 n=len(writes)
 late=client.post('/api/v1/teleop',headers=h,json={'linear':.03,'angular':0.,'connection_id':'link','sequence':0,'command_epoch':r.command_epoch})
 assert late.status_code==409 and len(writes)==n and core.frame is None


def test_actual_node_callback_emits_explicit_owner_zero_even_when_already_zero(webmux):
 from totet_command_arbiter.node import CommandArbiter
 from totet_command_arbiter.protocol import input_message
 r,g,s,rs,m,clock,client,h,core,writes,post,advance=webmux
 emitted=[]
 fake=NS(mux=core,health=lambda:(True,True,clock[0]),zero=lambda:emitted.append((0.,0.)),revoke=lambda reason:core.stop(reason),invalid_messages=0)
 callback=CommandArbiter.input_callback(fake,'WEB');clock[0]+=.01
 callback(NS(data=input_message('WEB','a'*32,1,0.,0.,time.time())))
 assert emitted==[(0.,0.)] and core.phase=='SELECTED' and core.frame is None
 callback(NS(data=input_message('WEB','a'*32,2,0.,0.,time.time())))
 assert emitted==[(0.,0.),(0.,0.)] and core.phase=='SELECTED'


def test_missing_ack_cycle_refresh_stops_and_releases_without_rearm(webmux,monkeypatch):
 r,g,s,rs,m,clock,client,h,core,writes,post,advance=webmux
 assert post(.03).status_code==200;clock[0]+=.05;assert post(0.).status_code==200
 for _ in range(30):advance(.2)
 r.bridge.command_mux.send=lambda v,w:True # Fake transport drops ACK, not production telemetry.
 def tick(_):
  clock[0]+=.02;r.control_connections['link']['ping']=clock[0]
  core.renew('WEB','a'*32,core.control_seq+1,armed=True)
 monkeypatch.setattr(api.time,'sleep',tick)
 response=client.post('/api/v1/control/web_authority',headers=h,json={'action':'prepare','connection_id':'link','command_epoch':r.command_epoch})
 assert response.status_code==409 and response.json()['detail']['code']=='WEB_ZERO_REFRESH_TIMEOUT'
 assert r.arm_owner is None and r.web_manual['phase']=='RELEASING' and writes[-1]==(0.,0.)
