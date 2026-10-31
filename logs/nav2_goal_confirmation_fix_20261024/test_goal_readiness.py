"""Actual HTTP handlers, isolated in-memory action/authority adapters; no ROS/signing."""
import sys,time
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge')]
import agv_mobile_api as api
from fastapi import HTTPException
from fastapi.testclient import TestClient
@pytest.fixture
def rig(monkeypatch):
 monkeypatch.setattr(api.ControlAuth,'_stored_pin',lambda self:None)
 app=api.create_app(mock=True,start_runtime=False);r=app.state.runtime;r.mock=False;r.config['safety']['live_commands_enabled']=True
 raw={'active_goal':None,'cancel_pending':False,'nav_state':'IDLE'};mux={'last_output':[0.,0.],'active_source':'NAV2','phase':'SELECTED'}
 flags={'pin':True,'authority':True,'armed':False,'proof':True,'stack':True,'gate_calls':0,'motion_checks':0,'action_calls':[]}
 r.auth.enabled=True;r.auth.configured=lambda:True
 r.auth.valid=lambda t:flags['pin'] and t=='MOCK_ONLY'
 r.source_owner='MOCK_ONLY';r.sequence=[];r.bridge.teleop=NS(active=False)
 r.bridge.command_mux=NS(snapshot=lambda:dict(mux));r.bridge.snapshot=lambda:dict(raw)
 r.navigation_motion_ready=lambda s:flags['authority'] and mux['active_source']=='NAV2' and mux['phase']=='SELECTED'
 def require_motion(t,*a,**kw):
  flags['motion_checks']+=1
  if not flags['armed'] or not flags['authority']:raise HTTPException(409,detail={'code':'CONTROL_LOCKED','message':'MOCK not armed/authority'})
 r.require_motion=require_motion
 r.arm_gate=lambda:{'checks':[] if flags['proof'] else [{'code':'UART_STOP_PROOF','state':'FAIL'}],'reasons':[] if flags['proof'] else ['MOCK staleACK']}
 def gate():
  flags['gate_calls']+=1
  if flags['stack']:r._goal_gate_pass_time=time.monotonic();r._goal_gate_selection='/MOCK/map.yaml';r._goal_gate_pass_epoch=r.command_epoch
  return {'ready':flags['stack'],'reasons':[] if flags['stack'] else ['MOCK stackFAIL'],'gate':'MOCK_ONLY'}
 r.goal_gate=gate;r.status=lambda:{**raw,'navigation_ready':flags['stack'],'selected_map':{'yaml':'/MOCK/map.yaml'}}
 r.consume_preview=lambda *a:None;r.arbiter.request_navigation=lambda:(True,'MOCK ready')
 def fake_goal(*args):flags['action_calls'].append(args);return True,'MOCK goal accepted'
 r.bridge.send_goal=fake_goal
 return TestClient(app),r,raw,mux,flags
H={'X-AGV-Token':'MOCK_ONLY'}
def test_selected_disarmed_preflight_before_arm_never_moves(rig):
 c,r,s,m,f=rig;v=c.get('/api/v1/nav/readiness?preflight=true',headers=H).json()
 assert v['ready'] and v['preflight_only'] and not v['grants_motion'],v
 assert f['motion_checks']==0 and not f['action_calls'] and not f['armed']
 assert not c.get('/api/v1/nav/readiness',headers=H).json()['ready']
@pytest.mark.parametrize('fault',['auth','owner','receipt','source','pending','nonzero','goal','cancel','teleop','sequence','unknown'])
def test_preflight_never_bypasses_real_authority_idle_gates(rig,fault):
 c,r,s,m,f=rig
 if fault=='auth':f['pin']=False
 if fault=='owner':r.source_owner='OTHER'
 if fault=='receipt':f['authority']=False
 if fault=='source':m['active_source']='WEB'
 if fault=='pending':m['phase']='STOPPED'
 if fault=='nonzero':m['last_output']=[.01,0.]
 if fault=='goal':s['active_goal']={'x':1}
 if fault=='cancel':s['cancel_pending']=True
 if fault=='teleop':r.bridge.teleop.active=True
 if fault=='sequence':r.sequence=[{}]
 if fault=='unknown':s['nav_state']='UNKNOWN'
 v=c.get('/api/v1/nav/readiness?preflight=true',headers=H).json();assert not v['ready'] and not v['grants_motion'];assert f['gate_calls']==0 and not f['action_calls']
def test_authority_revoked_while_slow_preflight_does_not_report_pass(rig):
 c,r,s,m,f=rig
 def slow():f['authority']=False;return {'ready':True,'reasons':[]}
 r.goal_gate=slow
 assert not c.get('/api/v1/nav/readiness?preflight=true',headers=H).json()['ready']
def test_selected_preflight_arm_and_explicit_fake_action_boundary(rig):
 c,r,s,m,f=rig
 assert c.get('/api/v1/nav/readiness?preflight=true',headers=H).json()['ready']
 body={'x':.1,'y':0.,'yaw_deg':0.,'confirmed':True,'preview_id':'MOCK_VALID_PREVIEW'}
 assert c.post('/api/v1/nav/goal',headers=H,json=body).status_code==409 and not f['action_calls']
 f['armed']=True # explicit fake operator ARM boundary, no production action.
 assert c.get('/api/v1/nav/readiness',headers=H).json()['ready']
 assert not f['action_calls']
 response=c.post('/api/v1/nav/goal',headers=H,json=body)
 assert response.status_code==202,response.text
 assert len(f['action_calls'])==1
@pytest.mark.parametrize('fault',['proof','receipt','arm','gate_expired','not_confirmed'])
def test_real_goal_handler_still_denies_unsafe_dispatch(rig,fault):
 c,r,s,m,f=rig;f['armed']=True;c.get('/api/v1/nav/readiness',headers=H)
 body={'x':.1,'y':0.,'yaw_deg':0.,'confirmed':True,'preview_id':'MOCK_VALID_PREVIEW'}
 if fault=='proof':f['proof']=False
 if fault=='receipt':f['authority']=False
 if fault=='arm':f['armed']=False
 if fault=='gate_expired':r._goal_gate_pass_time=time.monotonic()-6
 if fault=='not_confirmed':body['confirmed']=False
 assert c.post('/api/v1/nav/goal',headers=H,json=body).status_code in (409,503)
 assert not f['action_calls']
