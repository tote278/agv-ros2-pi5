import importlib.util
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path.cwd()
sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'src/pi_esp32_bridge'),str(ROOT/'src/totet_command_arbiter')]

def terminal():
 spec=importlib.util.spec_from_file_location('direct_terminal',ROOT/'tools/rviz_nav2_supervisor.py')
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

class Transport:
 def __init__(self):self.connected=True;self.calls=[];self.phase='NONE';self.armed=False;self.direct=True;self.reject=False
 def api(self,path,body=None):
  self.calls.append((path,body))
  if path.endswith('/rviz/proposal'):return {'direct_route_available':self.direct}
  if path.endswith('/control/state'):return {'command_epoch':4,'connection_id':'TEST','armed':self.armed,'arm_owned':self.armed,'web_authority':{'phase':self.phase,'ready':self.phase=='READY','owned':self.phase=='READY','source':'NAV2','armed':self.armed}}
  if path.endswith('/navigation/evidence'):return {'entries':{k:{'status':'VALID','path':'/TEST/'+k,'sha256':'a'*64} for k in ['odometry_validated','stop_under_load_verified','physical_cutoff_verified','costmap_obstacle_verified','map_environment_verified','supervised_navigation_trial']}}
  if path.endswith('/navigation/review'):
   if body:return {'ok':True}
   return {'review_idle':{'ready':True},'context':{},'navigation_session_id':'TEST','client_sha256':'b'*64,'map_sha256':'c'*64}
  if path.endswith('/control/source'):self.phase='READY';return {'ok':True}
  if path.endswith('/nav/readiness?preflight=true'):return {'ready':True}
  if path.endswith('/control/arm'):
   if self.reject:raise RuntimeError('ARM_BLOCKED')
   self.armed=True;return {'armed':True}
  if path.endswith('/status'):return {'nav_state':'IDLE','active_goal':None,'cancel_pending':False,'control':{'armed':self.armed}}
  return {'ok':True}

def test_activate_once_uses_existing_endpoints_no_goal_or_preview():
 m=terminal();t=Transport();answers=iter(['REVIEW','ARM'])
 s=m.Supervisor(t,lambda _:next(answers),lambda *_:None)
 s.activate_direct()
 assert t.armed
 assert sum(p.endswith('/control/arm') for p,b in t.calls)==1
 assert sum(p.endswith('/navigation/review') and b is not None for p,b in t.calls)==1
 assert not any(p.endswith('/nav/goal') or p.endswith('/rviz/preview') for p,b in t.calls)

@pytest.mark.parametrize('fault',['not_direct','declined_review','declined_arm','disconnected','arm_rejected'])
def test_direct_activation_never_bypasses_operator_or_backend(fault):
 m=terminal();t=Transport();answers=iter(['no' if fault=='declined_review' else 'REVIEW','no' if fault=='declined_arm' else 'ARM'])
 if fault=='not_direct':t.direct=False
 if fault=='disconnected':t.connected=False
 if fault=='arm_rejected':t.reject=True
 s=m.Supervisor(t,lambda _:next(answers),lambda *_:None)
 with pytest.raises(RuntimeError):s.activate_direct()
 assert not t.armed
 assert not any(p.endswith('/nav/goal') for p,b in t.calls)
 if fault=='declined_review':assert not any(p.endswith('/control/source') or p.endswith('/control/arm') for p,b in t.calls)

def test_native_bt_direct_launch_and_mux_output_default():
 from launch import LaunchContext
 spec=importlib.util.spec_from_file_location('direct_launch',ROOT/'src/pi_esp32_bridge/launch/nav2_conservative.launch.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 d=m.generate_launch_description();c=LaunchContext();c.launch_configurations.update(use_sim_time='false',params_file=str(ROOT/'src/pi_esp32_bridge/config/nav2_conservative.yaml'),extra_params_file=str(ROOT/'src/pi_esp32_bridge/config/nav2_noop_overlay.yaml'),map=str(ROOT/'maps/totet_20261010_102243.yaml'),command_output='/command/nav2_raw')
 bt=next(a for a in d.entities if getattr(a,'node_executable',None)=='bt_navigator');bt._perform_substitutions(c)
 assert not any(src=='goal_pose' and dest!='/goal_pose' for src,dest in (bt.expanded_remapping_rules or []))
 smoother=next(a for a in d.entities if getattr(a,'node_executable',None)=='velocity_smoother');smoother._perform_substitutions(c)
 assert ('cmd_vel_smoothed','/command/nav2_raw') in smoother.expanded_remapping_rules

@pytest.mark.parametrize('armed',[False,True])
def test_direct_rviz_click_records_only_current_armed_operator_activity(armed,monkeypatch):
 import agv_mobile_api as api
 import mit_sessions
 calls=[]
 r=object.__new__(api.Runtime);r.mock=False
 r.arm_owner='TEST';r.arm_connection='LINK';r.arm_epoch=4;r.command_epoch=4;r.stop_requested=False
 r.source_owner='TEST';r.source_connection='LINK'
 r.web_manual={'source':'NAV2','phase':'READY','token':'TEST'}
 r.operator_commands_enabled=lambda _:armed;r.operator_owner_valid=lambda _:True;r.connection_live=lambda _:True
 r.control_connections={'LINK':{'token':'TEST'}}
 monkeypatch.setattr(mit_sessions,'navigation_operator_activity',lambda runtime,token,kind:calls.append((token,kind)) or True)
 assert r.record_rviz_goal_activity()==armed
 assert calls==([('TEST','GOAL_EDIT')] if armed else [])


def test_direct_goal_callback_notifies_activity_without_sending_goal(monkeypatch):
 import agv_mobile_api as api
 import rviz_goal_proposals as p
 monkeypatch.setattr(p,'map_sha',lambda:'d'*64)
 b=object.__new__(api.RosBridge);b.rviz_proposals=p.ProposalBuffer();calls=[]
 b.rviz_goal_activity=lambda:calls.append('actual_click')
 b.logger=NS(info=lambda *a:None)
 now=time.time();stamp=NS(sec=int(now),nanosec=int(now%1*1e9))
 msg=NS(header=NS(frame_id='map',stamp=stamp),pose=NS(position=NS(x=.1,y=.1,z=0),orientation=NS(x=0,y=0,z=0,w=1)))
 b._rviz_goal_callback(msg);b._rviz_goal_callback(msg)
 assert calls==['actual_click'] # duplicate message cannot count twice
 # Real callback has no action client or velocity publisher in this fixture.

@pytest.mark.parametrize('fault',['unarmed','lease','stop','health','deadman'])
def test_actual_nav_adapter_mux_rejects_unpermitted_motion(fault):
 from totet_command_arbiter.core import LeaseMux
 clock=[10.];m=LeaseMux(lambda:clock[0]);lease='a'*32
 assert m.select('NAV2',lease,1);clock[0]+=.01;m.tick(healthy=True,stationary=True,stop_ack_at=clock[0])
 assert m.renew('NAV2',lease,2,armed=fault!='unarmed')
 accepted=m.ingest('NAV2',lease,1,clock[0],.1,0)
 if fault=='unarmed':assert not accepted
 else:assert accepted
 if fault=='lease':clock[0]+=.31
 if fault=='deadman':clock[0]+=.26;assert m.renew('NAV2',lease,3,armed=True)
 if fault=='stop':m.stop('Operator STOP')
 assert m.tick(healthy=fault!='health')==(0.,0.)
 assert fault=='unarmed' or m.phase=='STOPPED'

def test_actual_nav2_inputs_successive_goals_same_armed_lease_when_fresh():
 from totet_command_arbiter.core import LeaseMux
 clock=[10.];m=LeaseMux(lambda:clock[0]);lease='a'*32
 m.select('NAV2',lease,1);clock[0]+=.01;m.tick(healthy=True,stationary=True,stop_ack_at=clock[0]);m.renew('NAV2',lease,2,armed=True)
 for seq,(v,w) in enumerate([(.1,0),(0,0),(0,.2),(0,0),(.1,0)],1):
  clock[0]+=.05;assert m.renew('NAV2',lease,seq+2,armed=True)
  assert m.ingest('NAV2',lease,seq,clock[0],v,w)
  assert m.tick(healthy=True)==(v,w)
  assert m.armed and m.lease_id==lease

def test_activation_waits_for_actual_mux_armed_not_just_http_accepted(monkeypatch):
 m=terminal();t=Transport();original=t.api;reads=[]
 def api(path,body=None):
  v=original(path,body)
  if path.endswith('/control/state'):
   reads.append(t.armed)
   v['web_authority']['armed']=t.armed and len(reads)>6
  return v
 t.api=api;answers=iter(['REVIEW','ARM']);s=m.Supervisor(t,lambda _:next(answers),lambda *_:None)
 s.activate_direct()
 assert len(reads)>6
