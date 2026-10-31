import sys,importlib.util,time
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge')]
spec=importlib.util.spec_from_file_location('rviz_handler_base',ROOT/'logs/nav2_goal_confirmation_fix_20261024/test_goal_readiness.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
rig=base.rig;H=base.H

def test_rviz_proposal_is_passive_and_does_not_dispatch(rig):
 c,r,s,m,f=rig
 response=c.get('/api/v1/nav/rviz/proposal');assert response.status_code==200,response.text
 assert response.json()['grants_motion'] is False and not f['action_calls']

@pytest.fixture
def proposal(rig,monkeypatch):
 import rviz_goal_proposals as mod
 import agv_mobile_api as api
 from types import MethodType
 c,r,s,m,f=rig
 monkeypatch.setattr(mod,'map_sha',lambda:'d'*64)
 r.source_connection='conn';r.control_connections['conn']={'token':'MOCK_ONLY','ping':time.monotonic()}
 r.bridge.rviz_goal_isolated=lambda:True
 r.bridge.plan_rviz_path=lambda point:{'ready':True,'path':[{'x':0.,'y':0.},point], 'length_m':.2}
 r.map_cache.meta={'revision':1};r.validate_points=lambda points:[]
 r.consume_preview=MethodType(api.Runtime.consume_preview,r)
 point=r.rviz_proposals.offer(.1,0.,0.,'d'*64)
 return c,r,s,m,f,point

def test_selected_but_disarmed_can_plan_without_moving(proposal):
 c,r,s,m,f,p=proposal
 result=c.post('/api/v1/nav/rviz/preview',headers=H,json={'proposal_id':p['proposal_id']})
 assert result.status_code==200,result.text
 assert result.json()['valid'] and not result.json()['grants_motion'] and not f['armed'] and not f['action_calls']

@pytest.mark.parametrize('fault',['no_receipt','not_selected','foreign_owner','direct_topic','active_goal'])
def test_proposal_preview_fails_closed(proposal,fault):
 c,r,s,m,f,p=proposal
 if fault=='no_receipt':f['authority']=False
 if fault=='not_selected':m['phase']='SWITCHING'
 if fault=='foreign_owner':r.source_owner='OTHER'
 if fault=='direct_topic':r.bridge.rviz_goal_isolated=lambda:False
 if fault=='active_goal':s['active_goal']={'x':1}
 assert c.post('/api/v1/nav/rviz/preview',headers=H,json={'proposal_id':p['proposal_id']}).status_code==409
 assert not f['action_calls']

def test_planning_cannot_bind_new_proposal_after_slow_reply(proposal):
 c,r,s,m,f,p=proposal
 def slow(point):r.rviz_proposals.offer(.2,0,0,'d'*64);return {'ready':True,'path':[point],'length_m':.1}
 r.bridge.plan_rviz_path=slow
 assert c.post('/api/v1/nav/rviz/preview',headers=H,json={'proposal_id':p['proposal_id']}).status_code==409
 assert not r.previews and not f['action_calls']

def test_rviz_preview_requires_explicit_arm_confirmation_and_is_single_use(proposal):
 c,r,s,m,f,p=proposal
 result=c.post('/api/v1/nav/rviz/preview',headers=H,json={'proposal_id':p['proposal_id']});assert result.status_code==200,result.text
 v=result.json();body={**v['points'][0],'preview_id':v['preview_id'],'confirmed':True}
 assert c.post('/api/v1/nav/goal',headers=H,json=body).status_code==409
 f['armed']=True
 assert c.post('/api/v1/nav/goal',headers=H,json={**body,'confirmed':False}).status_code==409
 c.get('/api/v1/nav/readiness',headers=H)
 assert c.post('/api/v1/nav/goal',headers=H,json=body).status_code==202
 assert c.post('/api/v1/nav/goal',headers=H,json=body).status_code==409
 assert len(f['action_calls'])==1

@pytest.mark.parametrize('fault',['new_proposal','epoch','connection','map','revoke'])
def test_confirm_binding_cannot_replay_changed_intent(proposal,monkeypatch,fault):
 import rviz_goal_proposals as mod
 c,r,s,m,f,p=proposal
 v=c.post('/api/v1/nav/rviz/preview',headers=H,json={'proposal_id':p['proposal_id']}).json()
 f['armed']=True;c.get('/api/v1/nav/readiness',headers=H)
 if fault=='new_proposal':r.rviz_proposals.offer(.2,0,0,'d'*64)
 if fault=='epoch':r.command_epoch+=1
 if fault=='connection':r.source_connection='NEW'
 if fault=='map':monkeypatch.setattr(mod,'map_sha',lambda:'e'*64)
 if fault=='revoke':f['authority']=False
 assert c.post('/api/v1/nav/goal',headers=H,json={**v['points'][0],'preview_id':v['preview_id'],'confirmed':True}).status_code==409
 assert not f['action_calls']

@pytest.mark.parametrize('boundary',['epoch','connection','map_generation'])
def test_old_proposal_cannot_survive_new_control_context(proposal,boundary):
 import rviz_goal_proposals as mod
 c,r,s,m,f,p=proposal
 context=mod.context(r)
 p=r.rviz_proposals.offer(.1,0,0,'d'*64,context=context)
 if boundary=='epoch':r.command_epoch+=1
 if boundary=='connection':r.source_connection='NEW_CONN'
 if boundary=='map_generation':r.map_cache.meta['revision']=2
 assert c.get('/api/v1/nav/rviz/proposal').json()['proposal'] is None
 assert c.post('/api/v1/nav/rviz/preview',headers=H,json={'proposal_id':p['proposal_id']}).status_code==409
