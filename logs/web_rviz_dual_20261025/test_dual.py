import importlib.util,time,threading
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
import agv_mobile_api as api
from fastapi import HTTPException
ROOT=Path.cwd()
spec=importlib.util.spec_from_file_location('dual_base',ROOT/'logs/nav2_goal_confirmation_fix_20261024/test_goal_readiness.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
H=base.H
@pytest.fixture
def rig(monkeypatch):
 gen=base.rig.__wrapped__(monkeypatch);c,r,s,m,f=gen
 r.web_manual={'navigation_client':'WEB','source':'NAV2','phase':'READY','token':'MOCK_ONLY','ident':'conn','expires':time.monotonic()+120,'activity':time.monotonic()}
 r.source_connection='conn';r.bridge.rviz_goal_gated=lambda:True;r.bridge.initial_pose_input_safe=lambda:True;m.update(available=True,armed=True,healthy=True)
 r.map_cache.meta={'revision':1};r.validate_points=lambda pts:[];r.ensure_saved_map=lambda:None
 r.bridge.plan_rviz_path=lambda point:{'ready':True,'path':[{'x':0.,'y':0.,'yaw_deg':0.},point],'length_m':.2}
 r.bridge.publish_rviz_preview=lambda result:None
 r.consume_preview=api.Runtime.consume_preview.__get__(r)
 return c,r,s,m,f

def test_web_preview_computes_path_without_navigate_or_arm(rig):
 c,r,s,m,f=rig
 v=c.post('/api/v1/control/preview',headers=H,json={'kind':'goal','points':[{'x':.1,'y':0.,'yaw_deg':0.}]}).json()
 assert v['valid'] and len(v['path'])==2 and v['planner_checked']
 assert not f['action_calls'] and not f['armed']

@pytest.mark.parametrize('fault',['planner','epoch','map','owner','mode','route'])
def test_web_preview_never_accepts_stale_or_wrong_mode(rig,fault):
 c,r,s,m,f=rig
 def plan(pt):
  if fault=='epoch':r.command_epoch+=1
  if fault=='map':r.map_cache.meta['revision']=2
  if fault=='owner':r.source_owner='OTHER'
  if fault=='mode':r.web_manual['navigation_client']='RVIZ'
  return {'ready':fault!='planner','path':[pt],'length_m':.2}
 r.bridge.plan_rviz_path=plan
 if fault=='route':r.bridge.rviz_goal_gated=lambda:False
 v=c.post('/api/v1/control/preview',headers=H,json={'kind':'goal','points':[{'x':.1,'y':0.,'yaw_deg':0.}]} )
 assert v.status_code==409 and not r.previews and not f['action_calls']

def test_two_web_goals_same_arm_requires_new_preview_each_and_never_duplicate(rig):
 c,r,s,m,f=rig;f['armed']=True
 for x in (.1,.2):
  v=c.post('/api/v1/control/preview',headers=H,json={'kind':'goal','points':[{'x':x,'y':0.,'yaw_deg':0.}]}).json();assert v['valid']
  assert c.get('/api/v1/nav/readiness?preflight=true',headers=H).json()['ready']
  body={**v['points'][0],'preview_id':v['preview_id'],'confirmed':True}
  q=c.post('/api/v1/nav/goal',headers=H,json=body);assert q.status_code==202,q.text
  assert c.post('/api/v1/nav/goal',headers=H,json=body).status_code==409
 assert len(f['action_calls'])==2

@pytest.mark.parametrize('fault',['mode','route','arm','proof','receipt'])
def test_final_web_goal_checks_mode_and_unchanged_authority_gates(rig,fault):
 c,r,s,m,f=rig;f['armed']=True
 v=c.post('/api/v1/control/preview',headers=H,json={'kind':'goal','points':[{'x':.1,'y':0.,'yaw_deg':0.}]}).json();c.get('/api/v1/nav/readiness?preflight=true',headers=H)
 if fault=='mode':r.web_manual['navigation_client']='RVIZ'
 if fault=='route':r.bridge.rviz_goal_gated=lambda:False
 if fault=='arm':f['armed']=False
 if fault=='proof':f['proof']=False
 if fault=='receipt':f['authority']=False
 assert c.post('/api/v1/nav/goal',headers=H,json={**v['points'][0],'preview_id':v['preview_id'],'confirmed':True}).status_code==409
 assert not f['action_calls']

def test_initial_pose_invalidates_old_preview_and_epoch_only_after_authorized_publish(monkeypatch):
 r=object.__new__(api.Runtime);r.previews={'OLD':{}};r.command_epoch=2;r._goal_gate_pass_time=123;r._goal_gate_selection='old';r.cancel_sequence=lambda:None
 r.invalidate_for_relocalization()
 assert r.command_epoch==3 and not r.previews and r._goal_gate_pass_time==0


def test_candidate_native_goal_gate_not_second_action_sender(rig,monkeypatch):
 c,r,s,m,f=rig;messages=[];f['armed']=True
 r.arm_owner='MOCK_ONLY';r.arm_connection='conn';r.arm_epoch=r.command_epoch;r.stop_requested=False
 r.operator_commands_enabled=lambda _:True;r.operator_owner_valid=lambda _:True;r.connection_live=lambda _:True;r.control_connections={'conn':{'token':'MOCK_ONLY'}}
 r.bridge.forward_rviz_goal=lambda msg:messages.append(msg)
 r.events=api.StructuredEventLog();now=time.time();msg=NS(header=NS(stamp=NS(sec=int(now),nanosec=int((now%1)*1e9))));m['armed_at_unix']=now-1
 # Same grant WEB refuses native goals; switching UI alone cannot change owner.
 assert not r.admit_rviz_goal(msg) and not messages
 r.web_manual['navigation_client']='RVIZ'
 assert r.admit_rviz_goal(msg) and messages==[msg] and not f['action_calls']
 r.stop_requested=True
 assert not r.admit_rviz_goal(msg) and len(messages)==1


def test_localization_gate_requires_no_source_disarmed_and_current_pwm(rig):
 c,r,s,m,f=rig
 s.update(control={'armed':False},esp32={'telemetry':{k:{'available':True,'value':0,'age_sec':.1} for k in ('pwm_left','pwm_right','rpm_left','rpm_right')}},stop_status={'state':'STOPPED','confirmed':True})
 assert not r.relocalization_stationary(s)
 r.source_owner=None;r.arm_owner=None;r.web_manual=None;m.update(active_source=None,requested_source=None,armed=False,last_output=[0.,0.])
 assert r.relocalization_stationary(s)
 s['esp32']['telemetry']['pwm_left']['age_sec']=1.
 assert not r.relocalization_stationary(s)

def test_late_action_result_cannot_overwrite_new_goal():
 b=object.__new__(api.RosBridge);b.lock=threading.Lock();b.goal_generation=2;b.nav_state='NAVIGATING';b.active_goal={'x':2};b.cancel_pending=False;b.goal_handle=object()
 f=NS(result=lambda:NS(status=6,result=NS(error_code=105,error_msg='OLD FAILURE')))
 b._goal_result(f,1)
 assert b.nav_state=='NAVIGATING' and b.active_goal=={'x':2}
 b._goal_result(f,2)
 assert b.nav_state=='FAILED' and b.active_goal is None and b.nav_error_code==105


def test_same_armed_session_continuation_does_not_reuse_another_lease(rig):
 c,r,s,m,f=rig
 r.arm_owner='MOCK_ONLY';r.arm_connection='conn';r.arm_epoch=r.command_epoch;r.stop_requested=False
 r.operator_commands_enabled=lambda _:True;r.operator_owner_valid=lambda _:True;r.connection_live=lambda _:True;r.control_connections={'conn':{'token':'MOCK_ONLY'}}
 m.update(lease_id='a'*32)
 r.web_manual['nav_arm_binding']={'lease_id':'a'*32,'command_epoch':r.command_epoch,'connection_id':'conn'}
 s.update(safety_stop=True,robot_safety={'fresh':True,'status':{'core_telemetry_fresh':True,'uart':{'command_protocol':'R1','stop_confirmation_pending':False},'stop_transaction':{'last_stop_sent_mono':time.monotonic()-20,'last_stop_ack_mono':time.monotonic()-19}}},esp32={'telemetry':{k:{'available':True,'value':0.,'age_sec':.1} for k in ('pwm_left','pwm_right','rpm_left','rpm_right')}})
 assert r.navigation_session_continuation(s)
 m['lease_id']='b'*32
 assert not r.navigation_session_continuation(s)
 m['lease_id']='a'*32;r.command_epoch+=1
 assert not r.navigation_session_continuation(s)

@pytest.mark.parametrize('fault',['none','stale_pwm','owner','hardware_fault','fault_latch'])
def test_stop_relocate_new_initial_pose_never_keeps_old_goals(rig,fault):
 c,r,s,m,f=rig;published=[]
 r.source_owner=None;r.source_connection=None;r.arm_owner=None;r.web_manual=None
 m.update(active_source=None,requested_source=None,phase='STOPPED',armed=False)
 s.update(mode='NAVIGATION',command_state='STOPPED',map_loaded=True,lifecycle_states={'map_server':'active','amcl':'active'},stop_status={'state':'STOPPED','confirmed':True},esp32={'telemetry':{k:{'available':True,'value':0,'age_sec':.01} for k in ('rpm_left','rpm_right','pwm_left','pwm_right')}})
 r.localization_gate=lambda *a:{'ready':True,'reasons':[]}
 r.status=lambda:{**s,'selected_map':{'valid':True,'yaml':'TEST_ONLY'}}
 r.bridge.set_initial_pose=lambda *a:published.append(a) or True
 v=c.post('/api/v1/control/preview',headers=H,json={'kind':'initial_pose','points':[{'x':.2,'y':.1,'yaw_deg':30.}]}).json()
 r.previews['OLD_GOAL']={'expires':time.monotonic()+10,'kind':'goal'};before=r.command_epoch
 if fault=='stale_pwm':s['esp32']['telemetry']['pwm_left']['age_sec']=1.
 if fault=='owner':r.source_owner='OTHER'
 if fault=='hardware_fault':s['hardware_stop']=True
 if fault=='fault_latch':s['command_state']='FAULT'
 q=c.post('/api/v1/localization/initial_pose',headers=H,json={**v['points'][0],'preview_id':v['preview_id'],'confirmed':True})
 if fault=='none':
  assert q.status_code==200,q.text
  assert published==[(.2,.1,30.)] and r.command_epoch==before+1 and not r.previews and not q.json()['converged'] and not r.arm_owner
 else:assert q.status_code==409 and not published and r.command_epoch==before


def test_old_action_response_after_new_generation_cancels_only_old_handle():
 b=object.__new__(api.RosBridge);b.lock=threading.Lock();b.goal_generation=2;b.nav_state='NAVIGATING';b.active_goal={'x':2};cancels=[]
 b._goal_response(NS(result=lambda:NS(accepted=True,cancel_goal_async=lambda:cancels.append('old'))),1)
 assert cancels==['old'] and b.active_goal=={'x':2} and b.nav_state=='NAVIGATING'

@pytest.mark.parametrize('fault',['none','source','epoch','lease','pin','ttl','heartbeat','pwm','ack_pending','core_stale','hardware','failed_goal'])
def test_continuation_is_not_initial_arm_or_auth_recovery(rig,fault):
 c,r,s,m,f=rig
 r.arm_owner='MOCK_ONLY';r.arm_connection='conn';r.arm_epoch=r.command_epoch;r.stop_requested=False
 r.operator_commands_enabled=lambda _:True;r.operator_owner_valid=lambda _:fault!='pin';r.connection_live=lambda _:fault!='heartbeat';r.control_connections={'conn':{'token':'MOCK_ONLY'}}
 m['lease_id']='a'*32
 r.web_manual['nav_arm_binding']={'lease_id':'a'*32,'command_epoch':r.command_epoch,'connection_id':'conn'}
 s.update(safety_stop=True,robot_safety={'fresh':True,'status':{'core_telemetry_fresh':True,'uart':{'command_protocol':'R1','stop_confirmation_pending':False},'stop_transaction':{'last_stop_sent_mono':time.monotonic()-20,'last_stop_ack_mono':time.monotonic()-19}}},esp32={'telemetry':{k:{'available':True,'value':0.,'age_sec':.1} for k in ('pwm_left','pwm_right','rpm_left','rpm_right')}})
 if fault=='source':f['authority']=False
 if fault=='epoch':r.command_epoch+=1
 if fault=='lease':m['lease_id']='b'*32
 if fault=='ttl':r.web_manual['expires']=time.monotonic()-1
 if fault=='pwm':s['esp32']['telemetry']['pwm_left']['value']=10
 if fault=='ack_pending':s['robot_safety']['status']['uart']['stop_confirmation_pending']=True
 if fault=='core_stale':s['robot_safety']['fresh']=False
 if fault=='hardware':s['hardware_stop']=True
 if fault=='failed_goal':s['nav_state']='FAILED'
 assert r.navigation_session_continuation(s)==(fault=='none')


def test_rviz_initialpose_gate_rejects_owner_stale_duplicate_before_publication(rig):
 c,r,s,m,f=rig;published=[]
 r.source_owner=None;r.source_connection=None;r.arm_owner=None;r.web_manual=None
 m.update(active_source=None,requested_source=None,phase='STOPPED',armed=False)
 s.update(mode='NAVIGATION',command_state='STOPPED',map_loaded=True,stop_status={'state':'STOPPED','confirmed':True},esp32={'telemetry':{k:{'available':True,'value':0,'age_sec':.01} for k in ('rpm_left','rpm_right','pwm_left','pwm_right')}})
 r.status=lambda:dict(s);r.localization_gate=lambda *a:{'ready':True};r.bridge.set_initial_pose=lambda *a:published.append(a) or True
 now=time.time();msg=NS(header=NS(frame_id='map',stamp=NS(sec=int(now),nanosec=int(now%1*1e9))),pose=NS(pose=NS(position=NS(x=.1,y=.2),orientation=NS(x=0.,y=0.,z=0.,w=1.))))
 assert r.admit_rviz_initial_pose(msg);assert published==[(.1,.2,0.)]
 assert not r.admit_rviz_initial_pose(msg) and len(published)==1
 r.source_owner='OTHER';msg.header.stamp.nanosec+=1
 assert not r.admit_rviz_initial_pose(msg) and len(published)==1


def test_missing_mux_stop_never_executes_legacy_domain7_shell(monkeypatch):
 b=object.__new__(api.RosBridge);b.command_mux=None;b.lock=threading.Lock();b.stop_status={'state':'STOPPING'}
 calls=[]
 def forbidden(*a,**k):calls.append(a);return NS(returncode=1)
 monkeypatch.setattr(api.subprocess,'run',forbidden)
 b._safe_stop_worker()
 assert not calls, 'Legacy shell STOP must never be called'
 assert b.stop_status['state']=='UNCONFIRMED' and not b.stop_status['confirmed']
 assert 'MUX' in b.stop_status['message']


def test_idle_expiry_cannot_be_revived_before_next_background_worker_tick(rig):
 c,r,s,m,f=rig
 r.web_manual['activity']=time.monotonic()-31
 q=c.post('/api/v1/control/preview',headers=H,json={'kind':'goal','points':[{'x':.1,'y':.1,'yaw_deg':0.}]})
 assert q.status_code==409 and not r.previews and not f['action_calls']
