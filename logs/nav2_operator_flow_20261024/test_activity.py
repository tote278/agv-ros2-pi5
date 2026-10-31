"""Actual activity HTTP boundary with an isolated in-memory runtime. No production IO."""
import sys,time,importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge')]
import agv_mobile_api as api
import mit_sessions as ms
from fastapi.testclient import TestClient
@pytest.fixture
def rig(monkeypatch):
 monkeypatch.setattr(api.ControlAuth,'_stored_pin',lambda self:None)
 r=api.create_app(mock=True,start_runtime=False);runtime=r.state.runtime
 clock=[100.];monkeypatch.setattr(ms.time,'monotonic',lambda:clock[0])
 runtime.auth.valid=lambda t:t=='TEST_ONLY'
 runtime.navigation_motion_ready=lambda s:True
 runtime.source_owner='TEST_ONLY';runtime.source_connection='operator'
 runtime.control_connections={'operator':{'token':'TEST_ONLY','ping':100.}}
 g=dict(source='NAV2',phase='READY',token='TEST_ONLY',ident='operator',expires=220.,activity=100.)
 runtime.web_manual=g;runtime.connection_live=lambda l:bool(l) and 0<=clock[0]-l['ping']<=3
 return TestClient(r),runtime,g,clock
H={'X-AGV-Token':'TEST_ONLY'}
def send(c,r,t,sequence=1,**override):
 body=dict(connection_id='operator',command_epoch=r.command_epoch,sequence=sequence,kind='MAP_INTERACTION');body.update(override)
 return c.post('/api/v1/navigation/activity',headers=H,json=body)

def test_map_selection_activity_60s_does_not_expire_or_extend_receipt(rig):
 c,r,g,t=rig
 for seq,at in enumerate([110,120,130,140,150,160],1):
  t[0]=at;r.control_connections['operator']['ping']=at
  response=send(c,r,t,seq);assert response.status_code==200,response.text
  assert response.json()['grants_motion'] is False and g['activity']==at and g['expires']==220
 assert not r.arm_owner and not r.sequence

@pytest.mark.parametrize('fault',['idle','receipt','epoch','connection','pin','revoke','source','mux','heartbeat','untrusted_kind'])
def test_invalid_activity_cannot_refresh_authority(rig,fault):
 c,r,g,t=rig;t[0]=110;body={}
 r.control_connections['operator']['ping']=110
 if fault=='idle':t[0]=130;r.control_connections['operator']['ping']=130
 if fault=='receipt':g['expires']=110
 if fault=='epoch':body['command_epoch']=r.command_epoch+1
 if fault=='connection':body['connection_id']='monitor'
 if fault=='pin':r.auth.valid=lambda _:False
 if fault=='revoke':g['phase']='RELEASING'
 if fault=='source':g['source']='WEB'
 if fault=='mux':r.navigation_motion_ready=lambda s:False
 if fault=='heartbeat':r.control_connections['operator']['ping']=100
 if fault=='untrusted_kind':body['kind']='TELEMETRY'
 response=send(c,r,t,**body);assert response.status_code in (401,409,422),response.text
 assert g['activity']==100 and g['expires']<=220

def test_sequence_replay_does_not_keep_abandoned_session(rig):
 c,r,g,t=rig;t[0]=110;r.control_connections['operator']['ping']=110
 assert send(c,r,t).status_code==200
 t[0]=120;r.control_connections['operator']['ping']=120
 assert send(c,r,t).status_code==409 and g['activity']==110
 t[0]=140;r.control_connections['operator']['ping']=140
 assert send(c,r,t,2).status_code==409 and g['activity']==110

def test_real_state_machine_pending_selected_and_idle_release(rig):
 c,r,g,t=rig
 m={'available':True,'graph_errors':[],'phase':'SWITCHING','active_source':None,'requested_source':'NAV2','armed':False,'last_output':[0.,0.],'lease_id':'TESTLEASE','generation':'TESTGEN'}
 rs={'manual_approval':{'scope':'NAVIGATION_SUPERVISED','authorized':True,'navigation_session_id':'sid'},'context':{},'stop_transaction':{'navigation_start_ready':True}}
 raw={'nav_state':'IDLE','robot_safety':{'fresh':True,'status':rs}}
 r.bridge.snapshot=lambda:raw
 r.bridge.command_mux=NS(snapshot=lambda:m,stop=lambda:m.update(phase='STOPPED',active_source=None))
 r.bridge.cancel=lambda:(True,'FAKE cancel')
 g.update(phase='WAIT_SELECT',scope='NAVIGATION_SUPERVISED',session='sid',context={},deadline=105.)
 ms.advance_web(r);assert g['phase']=='WAIT_SELECT' and not r.arm_owner
 t[0]=101;m.update(phase='SELECTED',active_source='NAV2')
 ms.advance_web(r);assert g['phase']=='READY' and not r.arm_owner
 for seq,at in enumerate([110,120,130,140,150,160],1):
  t[0]=at;r.control_connections['operator']['ping']=at
  assert send(c,r,t,seq).status_code==200
  ms.advance_web(r);assert g['phase']=='READY' and r.source_owner=='TEST_ONLY'
 t[0]=190;r.control_connections['operator']['ping']=190
 ms.advance_web(r);assert g['phase']=='RELEASING' and g['reason']=='WEB_IDLE_TIMEOUT'
 assert r.arm_owner is None

def test_unrelated_client_cannot_record_activity(rig):
 c,r,g,t=rig;t[0]=110;r.control_connections['operator']['ping']=110
 r.source_owner='OTHER'
 assert send(c,r,t).status_code==409 and g['activity']==100
