"""Execute actual staged handler/method ASTs, replacing external ROS/authority only.
No import of agv_mobile_api global app or Runtime.start; no lifespan/service calls.
"""
import ast,copy,math,sys,threading,time
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi import HTTPException,Header,FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel,Field,field_validator
S=Path(__file__).parents[1];sys.path.insert(0,str(S/'mobile_app/backend'))
SOURCE=(S/'mobile_app/backend/agv_mobile_api.py').read_text();TREE=ast.parse(SOURCE)

def method(class_name,name,ns):
    c=next(n for n in TREE.body if isinstance(n,ast.ClassDef) and n.name==class_name)
    node=copy.deepcopy(next(n for n in c.body if isinstance(n,ast.FunctionDef) and n.name==name));node.decorator_list=[]
    exec(compile(ast.Module(body=[node],type_ignores=[]),'ACTUAL_STAGED:'+name,'exec'),ns);return ns[name]

def goal_handler(r):
    ns={'runtime':r,'require_auth':lambda token:r.authorize(token),'HTTPException':HTTPException,'Header':Header,'Any':object,'time':time,'math':math,'normalize_yaw_deg':lambda x:(x+180)%360-180}
    classes=[copy.deepcopy(n) for n in TREE.body if isinstance(n,ast.ClassDef) and n.name in ('PoseRequest','Waypoint','GoalRequest')]
    ns.update(BaseModel=BaseModel,Field=Field,field_validator=field_validator)
    exec(compile(ast.Module(body=classes,type_ignores=[]),'ACTUAL_REQUEST_MODELS','exec'),ns)
    outer=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='create_app')
    fn=copy.deepcopy(next(n for n in outer.body if isinstance(n,ast.FunctionDef) and n.name=='nav_goal'));fn.decorator_list=[]
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'ACTUAL_STAGED_NAV_GOAL','exec'),ns)
    return ns['nav_goal'],ns['GoalRequest']

class Runtime:
    def __init__(self):
        self.command_lock=threading.RLock();self.mock=False;self.commands_enabled=True;self.backend_id='api';self.command_epoch=4;self.source_connection='conn';self.source_owner='TEST_PIN_TOKEN';self.sequence=[];self.previews={};self.sends=[];self.armed=True;self.receipt=True;self.blocked=False
        self.web_manual={'session':'s','navigation_client':'WEB'};self._goal_gate_pass_time=time.monotonic();self._goal_gate_selection='map.yaml'
        self.events=NS(add=lambda *a:None);self.arbiter=NS(request_navigation=lambda:(True,''),canceled=lambda:None)
        self.state={'active_goal':None,'cancel_pending':False,'nav_state':'IDLE','navigation_ready':True,'selected_map':{'yaml':'map.yaml'},
            'pose':{'available':True,'frame':'map','source':'TF map->base_link','timestamp':time.time(),'x':0.,'y':0.,'yaw_deg':0.},
            'localization_state':'LOCALIZED','amcl_pose':{'available':True,'frame':'map','source':'/amcl_pose','x':0.,'y':0.,'yaw_deg':0.,'timestamp':time.time(),'covariance':{'x_variance':.01,'y_variance':.01,'yaw_variance':.01}},
            'esp32':{'telemetry':{k:{'available':True,'value':0.,'age_sec':.01} for k in ('pwm_left','pwm_right','rpm_left','rpm_right')}}}
        self.mux={'last_output':[0.,0.],'lease_id':'lease','generation':'generation','armed':True,'healthy':True}
        self.bridge=NS(snapshot=lambda:copy.deepcopy(self.state),command_mux=NS(snapshot=lambda:copy.deepcopy(self.mux)),teleop=NS(active=False),goal_generation=0,goal_id=None,
            node=NS(get_clock=lambda:NS(now=lambda:NS(nanoseconds=int(time.time()*1e9)))))
        def send(x,y,yaw):
            if self.blocked:return False,'Planner/costmap blocked'
            self.sends.append((x,y,yaw));self.bridge.goal_generation+=1;self.bridge.goal_id='actual-uuid-'+str(self.bridge.goal_generation)
            self.state.update(nav_state='NAVIGATING',active_goal={'x':x,'y':y,'yaw_deg':yaw},goal_id=self.bridge.goal_id,goal_generation=self.bridge.goal_generation,goal_terminal=None)
            return True,'submitted'
        self.bridge.send_goal=send;self.bridge.plan_rviz_path=lambda end,start=None:{'ready':True,'length_m':1.,'path':[start,end]}
        self.map_cache=NS(snapshot=lambda:({'revision':1},b'png'))
    def authorize(self,t):
        if t!='TEST_PIN_TOKEN':raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
    def require_navigation_client(self,client,t):
        self.authorize(t)
        if not self.receipt or client!=self.web_manual['navigation_client']:raise HTTPException(409,detail={'code':'NAVIGATION_CLIENT_MISMATCH'})
    def navigation_motion_ready(self,s):return self.receipt
    def require_motion(self,t):
        if not self.armed:raise HTTPException(409,detail={'code':'CONTROL_LOCKED'})
    def arm_gate(self):return {'checks':[],'reasons':[]}
    def status(self):return copy.deepcopy(self.state)
    def consume_preview(self,ident,points,kind,token):
        assert self.previews.pop(ident)['points']==points
    def validate_points(self,points):return []
    def goal_gate(self):self._goal_gate_pass_time=time.monotonic();return {'ready':True}

@pytest.fixture
def actual(monkeypatch):
    import rviz_goal_proposals
    monkeypatch.setattr(rviz_goal_proposals,'map_sha',lambda:'a'*64)
    from mission_api import RuntimePorts
    from mission_core import Mission
    r=Runtime();handler,typ=goal_handler(r);stops=[]
    def stop():
        stops.append('OFFICIAL_STOP_HANDLER_STUB');r.armed=False
    ports=RuntimePorts(r,r.authorize,handler,stop,typ);mission=Mission(ports);r.mission=mission
    return r,handler,typ,mission,stops


def test_existing_real_goal_handler_used_for_mission(actual):
    r,handler,typ,m,stops=actual
    v=m.preview([{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}],'NONE','TEST_PIN_TOKEN')
    m.start(v['preview_id'],'TEST_PIN_TOKEN',True,'id');assert len(r.sends)==1
    with pytest.raises(HTTPException) as ex:handler(typ(x=8.,y=1.,yaw_deg=0.,confirmed=True),'TEST_PIN_TOKEN')
    assert ex.value.detail['code']=='MISSION_ACTIVE'
    # Actual UUID/result fields now supplied by copied bridge _goal_result contract.
    uid=r.bridge.goal_id;gen=r.bridge.goal_generation
    r.state.update(active_goal=None,nav_state='SUCCEEDED',pose={**r.state['pose'],'x':1.},goal_terminal={'generation':gen,'goal_id':uid,'state':'SUCCEEDED','error_code':0})
    m.tick();m.tick();assert r.sends==[(1.,0.,0.),(2.,0.,0.)]

@pytest.mark.parametrize('field',['armed','receipt'])
def test_existing_goal_gates_still_deny(actual,field):
    r,h,typ,m,stops=actual;setattr(r,field,False)
    with pytest.raises(HTTPException):h(typ(x=1,y=0,yaw_deg=0,confirmed=True),'TEST_PIN_TOKEN')
    assert not r.sends


def test_actual_action_result_not_http_acceptance(actual):
    r,h,typ,m,stops=actual
    ns={'Any':object};fn=method('RosBridge','_goal_result',ns) if any(isinstance(n,ast.ClassDef) and n.name=='RosBridge' for n in TREE.body) else None
    if fn is None:
        name=next(n.name for n in TREE.body if isinstance(n,ast.ClassDef) and any(isinstance(c,ast.FunctionDef) and c.name=='_goal_result' for c in n.body));fn=method(name,'_goal_result',ns)
    bridge=NS(lock=threading.RLock(),goal_generation=3,goal_id='uuid',nav_error_msg=None)
    fn(bridge,NS(result=lambda:NS(status=4,result=NS(error_code=0,error_msg=''))),generation=3)
    assert bridge.goal_terminal=={'generation':3,'goal_id':'uuid','state':'SUCCEEDED','error_code':0,'error_message':''}
    fn(bridge,NS(result=lambda:NS(status=6,result=NS(error_code=105,error_msg='FAILED_TO_MAKE_PROGRESS'))),generation=2)
    assert bridge.nav_state=='SUCCEEDED' # Old callback did not overwrite new result.


def test_actual_planner_method_use_start_no_navigation():
    from typing import Any
    name=next(n.name for n in TREE.body if isinstance(n,ast.ClassDef) and any(isinstance(c,ast.FunctionDef) and c.name=='plan_rviz_path' for c in n.body))
    fn=method(name,'plan_rviz_path',{'time':time,'math':math,'yaw_to_quaternion':lambda deg:(0,0,math.sin(math.radians(deg)/2),math.cos(math.radians(deg)/2))})
    def pose():return NS(header=NS(frame_id='',stamp=None),pose=NS(position=NS(x=0,y=0),orientation=NS(z=0,w=1)))
    got=[]
    result=NS(path=NS(header=NS(frame_id='map'),poses=[pose(),pose()]),error_code=0,error_msg='')
    handle=NS(accepted=True,get_result_async=lambda:NS(done=lambda:True,result=lambda:NS(status=4,result=result)))
    def sent(goal):got.append(goal);return NS(done=lambda:True,result=lambda:handle)
    bridge=NS(node=NS(get_clock=lambda:NS(now=lambda:NS(to_msg=lambda:0))),types={'ComputePathToPose':NS(Goal=lambda:NS(goal=pose(),start=pose()))},compute_path_client=NS(wait_for_server=lambda _:True,send_goal_async=sent))
    out=fn(bridge,{'x':2.,'y':1.,'yaw_deg':0.},start={'x':1.,'y':1.,'yaw_deg':90.})
    assert out['ready'] and got[0].use_start is True and got[0].start.pose.position.x==1.
    assert got[0].planner_id=='GridBased'


def test_stop_during_slow_readiness_no_dispatch(actual):
    r,h,typ,m,stops=actual
    v=m.preview([{'x':1.,'y':0.,'yaw_deg':0.}],'NONE','TEST_PIN_TOKEN')
    r.goal_gate=lambda:(m.interrupt('CONCURRENT_STOP'),{'ready':True})[1]
    m.start(v['preview_id'],'TEST_PIN_TOKEN',True,'id');assert not r.sends and m.view()['state']=='PAUSED_NEEDS_OPERATOR'


def test_http_routes_offline_with_real_mission_module(actual,monkeypatch):
    import mit_sessions,mission_api
    r,h,typ,m,stops=actual
    monkeypatch.setattr(mit_sessions,'navigation_operator_activity',lambda *a:True)
    app=FastAPI();mission_api.attach(app,r,r.authorize,h,lambda:stops.append('OFFICIAL_STOP'),typ)
    # No lifespan, Runtime.start or ROS; server is in-process ASGI transport only.
    client=TestClient(app);headers={'x-agv-token':'TEST_PIN_TOKEN'}
    assert client.get('/api/v1/nav/mission',headers=headers).status_code==200
    pre=client.post('/api/v1/nav/mission/preview',headers=headers,json={'points':[{'x':1,'y':0,'yaw_deg':0}]}).json()
    assert pre['grants_motion'] is False and not r.sends
    r.mission.history_dir=None
    res=client.post('/api/v1/nav/mission/start',headers=headers,json={'preview_id':pre['preview_id'],'confirmed':True,'client_request_id':'http-once'})
    assert res.status_code==202 and len(r.sends)==1
    res=client.post('/api/v1/nav/mission/start',headers=headers,json={'preview_id':pre['preview_id'],'confirmed':True,'client_request_id':'http-once'})
    assert res.status_code==202 and len(r.sends)==1


def test_mission_pulse_does_not_block_safety_worker_or_overlap():
    from mission_api import MissionPulse
    begin=threading.Event();finish=threading.Event();calls=[]
    class Slow:
        def tick(self):calls.append(1);begin.set();finish.wait(1.)
        def interrupt(self,*a):pass
    pulse=MissionPulse(Slow());t=time.monotonic();pulse.pulse();assert time.monotonic()-t<.05
    assert begin.wait(.5)
    for _ in range(50):pulse.pulse()
    assert len(calls)==1
    finish.set();pulse.close()


def test_actual_arm_gate_stop_proof_is_not_bypassed(actual):
    r,h,typ,m,stops=actual
    v=m.preview([{'x':1.,'y':0.,'yaw_deg':0.}],'NONE','TEST_PIN_TOKEN')
    r.arm_gate=lambda:{'checks':[{'code':'UART_STOP_PROOF','state':'FAIL'}],'reasons':['Fresh ACK required']}
    r.navigation_session_continuation=lambda _:False
    m.start(v['preview_id'],'TEST_PIN_TOKEN',True,'id');assert not r.sends and stops


def test_new_obstacle_goal_rejection_stops_without_skip(actual):
    r,h,typ,m,stops=actual
    v=m.preview([{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}],'NONE','TEST_PIN_TOKEN')
    m.start(v['preview_id'],'TEST_PIN_TOKEN',True,'id');uid=r.bridge.goal_id;gen=r.bridge.goal_generation
    r.state.update(active_goal=None,nav_state='SUCCEEDED',pose={**r.state['pose'],'x':1.},goal_terminal={'generation':gen,'goal_id':uid,'state':'SUCCEEDED','error_code':0})
    m.tick();r.blocked=True;m.tick();assert len(r.sends)==1 and m.view()['state']=='PAUSED_NEEDS_OPERATOR' and stops


def test_slow_gate_cannot_use_changed_authority_after_readiness(actual):
    r,h,typ,m,stops=actual
    v=m.preview([{'x':1.,'y':0.,'yaw_deg':0.}],'NONE','TEST_PIN_TOKEN')
    r.goal_gate=lambda:(setattr(r,'command_epoch',5),{'ready':True})[1]
    m.start(v['preview_id'],'TEST_PIN_TOKEN',True,'id');assert not r.sends and stops


def test_existing_single_goal_unaffected_when_mission_idle(actual):
    r,h,typ,m,stops=actual
    r.previews['single']={'points':[{'x':1.,'y':0.,'yaw_deg':0.,'wait_sec':0.}]}
    result=h(typ(x=1.,y=0.,yaw_deg=0.,confirmed=True,preview_id='single'),'TEST_PIN_TOKEN')
    assert result['ok'] and r.sends==[(1.,0.,0.)] and m.view()['state']=='IDLE'


def test_home_pose_rejects_odom_stale_and_unknown_covariance(actual):
    r,h,typ,m,stops=actual
    for mutate in [lambda:r.state['pose'].update(source='/odom'),lambda:r.state['pose'].update(timestamp=time.time()-2.),lambda:r.state['amcl_pose'].update(covariance=None)]:
        saved=copy.deepcopy(r.state);mutate()
        with pytest.raises(ValueError):m.ports.pose()
        r.state=saved


def test_late_feedback_after_terminal_cannot_resurrect_executing():
    fn=method('RosBridge','_goal_feedback',{'Any':object,'math':math})
    b=NS(lock=threading.RLock(),goal_generation=7,nav_state='SUCCEEDED',action_phase='SUCCEEDED',cancel_pending=False,distance_remaining=0.)
    f=NS(distance_remaining=9.,navigation_time=NS(sec=1,nanosec=0),estimated_time_remaining=None)
    fn(b,NS(feedback=f),7)
    assert b.action_phase=='SUCCEEDED' and b.distance_remaining==0.


def test_runtime_ports_expired_grant_reports_precise_cause(actual):
    r,h,typ,m,stops=actual
    v=m.preview([{'x':1.,'y':0.,'yaw_deg':0.}],'NONE','TEST_PIN_TOKEN')
    m.start(v['preview_id'],'TEST_PIN_TOKEN',True,'id')
    r.web_manual['expires']=time.monotonic()-1.
    m.tick();assert m.view()['reason']=='WEB_SESSION_EXPIRED' and stops and len(r.sends)==1
