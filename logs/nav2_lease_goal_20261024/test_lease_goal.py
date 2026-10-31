import sys,time,threading,importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge')]
import mit_sessions as ms
spec=importlib.util.spec_from_file_location('goal_tests',ROOT/'logs/nav2_goal_confirmation_fix_20261024/test_goal_readiness.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
rig=old.rig;H=old.H
@pytest.fixture
def activity(monkeypatch):
 clock=[0.];monkeypatch.setattr(ms.time,'monotonic',lambda:clock[0])
 g=dict(source='NAV2',phase='READY',token='TEST',ident='c',expires=120.,activity=0.)
 r=NS(command_lock=threading.RLock(),web_manual=g,control_connections={'c':{'token':'TEST'}},auth=NS(valid=lambda t:t=='TEST'),connection_live=lambda l:bool(l),navigation_motion_ready=lambda s:True,bridge=NS(snapshot=lambda:{}))
 return r,g,clock

def test_continuous_preview_and_readiness_bounded_by_receipt(activity):
 r,g,t=activity
 for at in range(10,120,10):
  t[0]=at;assert ms.navigation_operator_activity(r,'TEST','GOAL_PREVIEW');assert ms.navigation_operator_activity(r,'TEST','GOAL_READINESS');assert g['expires']==120
 t[0]=120;assert not ms.navigation_operator_activity(r,'TEST','GOAL_READINESS');assert g['activity']==110

@pytest.mark.parametrize('fault',['pin','owner','connection','reconnect','refresh','receipt','idle','source','stop','lease','cutoff','heartbeat_only'])
def test_activity_never_revives_or_bypasses(activity,fault):
 r,g,t=activity;t[0]=10;kind='GOAL_PREVIEW';token='TEST'
 if fault=='pin':r.auth.valid=lambda t:False
 if fault=='owner':token='OTHER'
 if fault=='connection':r.connection_live=lambda l:False
 if fault=='reconnect':r.control_connections={'new':{'token':'TEST'}}
 if fault=='refresh':r.control_connections={}
 if fault=='receipt':t[0]=120
 if fault=='idle':t[0]=30
 if fault=='source':g['source']='WEB'
 if fault=='stop':g['phase']='RELEASING'
 if fault in ('lease','cutoff'):r.navigation_motion_ready=lambda s:False
 if fault=='heartbeat_only':kind='HEARTBEAT'
 assert not ms.navigation_operator_activity(r,token,kind);assert g['activity']==0

@pytest.mark.parametrize('armed',[True,False])
def test_initialpose_rejected_before_localization_mutation(rig,armed):
 c,r,s,m,f=rig;r.arm_owner='MOCK_ONLY' if armed else None
 r.localization_gate=lambda *a:{'ready':True,'reasons':[]}
 s.update(mode='NAVIGATION',selected_map={'valid':True,'yaml':'/MOCK/map.yaml'},map_loaded=True,lifecycle_states={'map_server':'active','amcl':'active'},esp32={'telemetry':{k:{'available':True,'value':0.} for k in ('rpm_left','rpm_right')}})
 changed=[];r.bridge.set_initial_pose=lambda *a:changed.append(a) or True
 response=c.post('/api/v1/localization/initial_pose',headers=H,json={'x':0,'y':0,'yaw_deg':0,'confirmed':True,'preview_id':'MOCK'})
 assert response.status_code==409,response.text
 assert response.json()['detail']['code']=='INITIAL_POSE_REQUIRES_RELEASE';assert not changed

def test_nav2_lease_renew_60_seconds_then_stale_stops_without_reselect(tmp_path):
 import json
 from command_mux_client import MuxAuthority
 key=tmp_path/'test.key';key.write_bytes(b'T'*32);key.chmod(0o600)
 t=[100.];controls=[];stops=[];inputs=[]
 m=MuxAuthority(str(key),controls.append,inputs.append,lambda:stops.append(True),lambda:t[0],lambda:t[0])
 def observe(phase):
  m.observe(json.dumps(dict(version=1,issued_at=t[0],phase=phase,active_source='NAV2' if phase=='SELECTED' else None,lease_id=m.lease,generation='a'*32,key_available=True,armed=False)))
 observe('IDLE');assert m.select('NAV2')[0];m.heartbeat(False,{})
 lease=m.lease
 for i in range(600):
  t[0]+=.1;observe('SELECTED');m.heartbeat(False,{})
  assert m.lease==lease and m.source=='NAV2'
 assert not stops and not inputs and len(controls)==601
 t[0]+=.31;m.heartbeat(False,{});assert stops and m.source is None
 count=len(controls);t[0]+=.1;m.heartbeat(False,{});assert len(controls)==count
