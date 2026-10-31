import copy, sys, threading
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).parents[1]/'mobile_app/backend'))

class Ports:
    def __init__(self):
        self.lock=threading.RLock();self.time=100.;self.calls=[];self.stops=[];self.error=None
        self.b={'backend':'boot-api','boot':'boot','map_sha':'a'*64,'revision':1,'epoch':2,'connection':'c','session':'s','lease':'lease','generation':'gen','client':'WEB'}
        self.p={'x':0.,'y':0.,'yaw_deg':30.,'timestamp':100.}
        self.busy=False;self.generation=0;self.uid=None;self.result=None
    def now(self):return self.time
    def binding(self,token,armed=False):
        if self.error:raise ValueError(self.error)
        return copy.deepcopy(self.b)
    def pose(self):return copy.deepcopy(self.p)
    def idle(self):return not self.busy
    def validate(self,point):
        if abs(point['x'])>30:raise ValueError('INVALID_GOAL')
    def plan(self,start,end):
        if end['x']==13:raise ValueError('NO_VALID_PATH')
        return {'ready':True,'path':[{'x':start['x'],'y':start['y']},{'x':end['x'],'y':end['y']}],'length_m':abs(end['x']-start['x'])+abs(end['y']-start['y'])}
    def dispatch(self,point,token,permit):
        self.generation+=1;self.uid='uuid'+str(self.generation);self.calls.append(copy.deepcopy(point));self.busy=True
        return {'generation':self.generation,'goal_id':self.uid}
    def observe(self):return {'generation':self.generation,'goal_id':self.uid,'result':self.result,'phase':'EXECUTING'}
    def halt(self,reason):self.stops.append(reason);self.busy=False
    def terminal(self,state='SUCCEEDED',uid=None,generation=None):
        self.busy=False;self.p.update(self.calls[-1]);self.result={'state':state,'goal_id':uid or self.uid,'generation':generation or self.generation,'error_code':0}

@pytest.fixture
def setup():
    from mission_core import Mission
    p=Ports();return p,Mission(p)

def prep(m,pts=None,mode='NONE'):
    return m.preview(pts or [{'x':1.,'y':0.,'yaw_deg':0.}],mode,'pin')

def start(m,v):return m.start(v['preview_id'],'pin',True,'intent1')

def test_one_goal_and_no_early_second(setup):
    p,m=setup;v=prep(m);start(m,v);m.tick();assert len(p.calls)==1
    p.terminal();m.tick();assert m.view()['state']=='SUCCEEDED'

def test_five_goals_and_return_pose(setup):
    p,m=setup;v=prep(m,[{'x':float(x),'y':0.,'yaw_deg':0.} for x in range(1,6)],'POSE');start(m,v)
    for i in range(6):
        assert len(p.calls)==i+1;p.terminal();m.tick();m.tick()
    assert m.view()['state']=='SUCCEEDED';assert p.calls[-1]['x']==0 and p.calls[-1]['yaw_deg']==30
    assert m.view()['home_error']['position_m']==0

def test_position_return_does_not_force_original_yaw(setup):
    p,m=setup;v=prep(m,mode='POSITION');start(m,v);p.terminal();m.tick();m.tick()
    assert p.calls[-1]['yaw_deg']!=30;p.terminal();p.p['yaw_deg']=123;m.tick()
    assert m.view()['state']=='SUCCEEDED' and m.view()['home_error']['yaw_deg']==93

@pytest.mark.parametrize('error',['LEASE_EXPIRED','WEBSOCKET_LOST','ARM_LOST','MUX_NOT_SELECTED','STOP_ACK_INVALID'])
def test_real_authority_loss_halts_without_next_goal(setup,error):
    p,m=setup;start(m,prep(m,[{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}]))
    p.error=error;m.tick();assert len(p.calls)==1 and p.stops and m.view()['state']=='PAUSED_NEEDS_OPERATOR'

@pytest.mark.parametrize('key',['epoch','map_sha','revision','connection','backend','boot','session','lease','generation','client'])
def test_binding_change_invalidates(setup,key):
    p,m=setup;start(m,prep(m));p.b[key]='changed';m.tick();assert m.view()['state']=='PAUSED_NEEDS_OPERATOR'

def test_late_duplicate_results_do_not_advance(setup):
    p,m=setup;start(m,prep(m,[{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}]))
    p.terminal(uid='foreign');m.tick();assert len(p.calls)==1
    p.terminal();m.tick();m.tick();assert len(p.calls)==2
    m.tick();assert len(p.calls)==2 and m.view()['state']=='RUNNING_WAYPOINT'

@pytest.mark.parametrize('state',['FAILED','ABORTED','CANCELED'])
def test_abort_stops_chain(setup,state):
    p,m=setup;start(m,prep(m));p.terminal(state);m.tick();assert m.view()['state'] in ('FAILED','CANCELED') and p.stops

def test_preview_expiry_and_map_changes(setup):
    p,m=setup;v=prep(m);p.time+=61
    with pytest.raises(ValueError):start(m,v)
    assert not p.calls

def test_duplicate_start_never_replays(setup):
    p,m=setup;v=prep(m);start(m,v);start(m,v);assert len(p.calls)==1

def test_stop_then_reconnect_never_resumes(setup):
    p,m=setup;start(m,prep(m));m.interrupt('STOP');p.error=None;m.tick();assert len(p.calls)==1
    assert m.view()['state']=='PAUSED_NEEDS_OPERATOR'

def test_no_authority_or_confirmation_no_dispatch(setup):
    p,m=setup;v=prep(m)
    with pytest.raises(ValueError):m.start(v['preview_id'],'pin',False,'req')
    p.error='NOT_ARMED'
    with pytest.raises(ValueError):start(m,v)
    assert not p.calls

def test_planner_failure_or_outside_map_no_dispatch(setup):
    p,m=setup
    for x in [13,99]:
        with pytest.raises(ValueError):prep(m,[{'x':x,'y':0.,'yaw_deg':0.}])
    assert not p.calls

def test_home_estimator_error_not_hidden(setup):
    p,m=setup;start(m,prep(m,mode='POSE'));p.terminal();m.tick();m.tick();p.terminal();p.p['x']=.12;p.p['yaw_deg']=60;m.tick()
    assert m.view()['state']=='FAILED' and m.view()['home_error']['position_m']==pytest.approx(.12)

def test_manual_pose_jump_aborts_old_snapshot(setup):
    p,m=setup;v=prep(m);p.p['x']=1
    with pytest.raises(ValueError):start(m,v)
    assert not p.calls

def test_reboot_history_never_restores_running(tmp_path,setup):
    from mission_core import Mission
    p,m=setup;m.history_dir=tmp_path;start(m,prep(m));m.persist()
    n=Mission(p,history_dir=tmp_path);assert n.view()['state']=='IDLE' and n.history()
    n.tick();assert len(p.calls)==1

def test_failed_repreview_invalidates_old_plan(setup):
    p,m=setup;old=prep(m)
    with pytest.raises(ValueError):prep(m,[{'x':13.,'y':0.,'yaw_deg':0.}])
    with pytest.raises(ValueError):start(m,old)
    assert not p.calls

def test_preview_obstacle_appears_during_planning(setup):
    p,m=setup
    def planner(start,end):m.interrupt('STOP_DURING_PLANNING');return {'ready':True,'path':[start,end],'length_m':1.}
    p.plan=planner
    with pytest.raises(ValueError):prep(m)
    assert not p.calls


def test_goal_near_current_pose_requires_action_success(setup):
    p,m=setup;start(m,prep(m,[{'x':.01,'y':0.,'yaw_deg':30.}]))
    assert m.view()['state']=='RUNNING_WAYPOINT';p.terminal();m.tick();assert m.view()['state']=='SUCCEEDED'


def test_stationary_wait_never_sends_before_zero(setup):
    p,m=setup;start(m,prep(m,[{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}]))
    p.terminal();m.tick();p.busy=True;m.tick();assert len(p.calls)==1
    p.time+=26;m.tick();assert m.view()['state']=='PAUSED_NEEDS_OPERATOR'


def test_home_snapshot_captured_at_start_not_preview(setup):
    p,m=setup;v=prep(m,mode='POSE');p.p['x']=.03;p.p['timestamp']=101
    start(m,v);assert m.view()['home']['x']==.03 and m.view()['waypoints'][-1]['x']==.03


def test_preview_total_budget_is_finite(setup):
    p,m=setup;original=p.plan
    def slow(a,b):p.time+=11;return original(a,b)
    p.plan=slow
    with pytest.raises(ValueError):prep(m,[{'x':float(i),'y':0.,'yaw_deg':0.} for i in range(3)])
    assert not p.calls


def test_preview_invalidated_by_telemetry_binding_change(setup):
    p,m=setup;prep(m);p.b['epoch']+=1;m.tick()
    assert m.view()['state']=='PAUSED_NEEDS_OPERATOR' and not p.calls


def test_configurable_home_tolerance_without_changing_nav2(setup):
    from mission_core import Mission,MissionConfig
    p,_=setup;m=Mission(p,config=MissionConfig(home_position_m=.1,home_yaw_deg=10))
    start(m,prep(m,mode='POSE'));p.terminal();m.tick();m.tick();p.terminal();p.p['x']=.11;m.tick()
    assert m.view()['state']=='FAILED'
    with pytest.raises(ValueError):MissionConfig(home_position_m=float('inf'))


def test_nav2_abort_preserves_exact_error_code_and_message(setup):
    p,m=setup;start(m,prep(m));p.terminal('ABORTED');p.result.update(error_code=105,error_message='FAILED_TO_MAKE_PROGRESS');m.tick()
    assert m.view()['last_nav2_result']['error_code']==105
    assert m.view()['waypoints'][0]['result']['error_message']=='FAILED_TO_MAKE_PROGRESS'


def test_rejects_nonfinite_planner_path(setup):
    p,m=setup;p.plan=lambda a,b:{'ready':True,'path':[{'x':float('nan'),'y':0.}], 'length_m':1.}
    with pytest.raises(ValueError):prep(m)
    assert not p.calls


def test_history_write_failure_never_blocks_stop(setup):
    p,m=setup;start(m,prep(m))
    def broken():raise OSError('Disk full')
    m.persist=broken
    m.interrupt('LEASE_EXPIRED')
    assert p.stops and m.view()['state']=='PAUSED_NEEDS_OPERATOR'


def test_receipt_expiry_during_leg_stops_and_never_auto_resumes(setup):
    p,m=setup;expiry=p.time+300.;original=p.binding
    def binding(token,armed=False):
        if p.time>=expiry:raise ValueError('WEB_SESSION_EXPIRED')
        return original(token,armed)
    p.binding=binding
    start(m,prep(m,[{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}]))
    p.time+=299.;m.tick();assert m.view()['state']=='RUNNING_WAYPOINT'
    p.time+=1.;m.tick();assert p.stops and m.view()['reason']=='WEB_SESSION_EXPIRED'
    expiry=p.time+300.;p.terminal();m.tick();assert len(p.calls)==1 and m.view()['state']=='PAUSED_NEEDS_OPERATOR'


def test_expiry_between_legs_prevents_next_dispatch(setup):
    p,m=setup;start(m,prep(m,[{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}]))
    p.terminal();m.tick();assert m.view()['state']=='BETWEEN_WAYPOINTS'
    p.error='WEB_SESSION_EXPIRED';m.tick();assert len(p.calls)==1 and p.stops


def test_existing_idle_manager_navigation_vs_between_leg():
    import mit_sessions
    from types import SimpleNamespace as N
    runtime=N(bridge=N(snapshot=lambda:{'nav_state':'NAVIGATING'}))
    grant={'source':'NAV2','activity':0.,'navigation_idle_since':300.}
    assert mit_sessions.web_idle_age(runtime,grant,350.)==0.
    runtime.bridge.snapshot=lambda:{'nav_state':'SUCCEEDED'}
    assert mit_sessions.web_idle_age(runtime,grant,329.)==29.
    assert mit_sessions.web_idle_age(runtime,grant,330.)==30.


def test_preview_budget_warns_without_extending_authority(setup):
    p,m=setup;p.authority_budget=lambda:{'web_grant_remaining_sec':5.,'receipt_max_sec':300.,'idle_timeout_sec':30.,'motion_authorized_by_this_info':False}
    v=prep(m);b=v['authority_budget']
    assert b['warning']=='AUTHORITY_BUDGET_INSUFFICIENT' and b['optimistic_min_travel_sec']==10.
    assert b['whole_mission_guaranteed'] is False and not p.calls
