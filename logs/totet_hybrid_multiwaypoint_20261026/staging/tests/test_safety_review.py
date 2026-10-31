"""P0 concurrency/security regressions. Only ASGI, fixtures and real timeout threads.
No live API/ROS/network/process lifecycle calls.
"""
import ast,copy,json,threading,time
from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_integration import Runtime,goal_handler
from test_mission import Ports,prep,start
from mission_core import Mission
from mission_api import attach,MissionPulse

S=Path(__file__).parents[1]
MEASUREMENTS=[]
@pytest.fixture(scope='module',autouse=True)
def record_latencies():
    yield
    dest=S.parent/'safety_review/latencies.json'
    dest.write_text(json.dumps({'scope':'OFFLINE_FIXTURES_NOT_PHYSICAL_STOP','measurements':MEASUREMENTS},indent=2)+'\n')

def thread_call(fn):
    errors=[];done=threading.Event()
    def run():
        try:fn()
        except BaseException as e:errors.append(e)
        finally:done.set()
    t=threading.Thread(target=run,daemon=True);t.start();return t,done,errors


def test_actual_production_lock_is_reentrant():
    tree=ast.parse((S.parent/'baseline/mobile_app/backend/agv_mobile_api.py').read_text())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Runtime')
    init=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='__init__')
    assignment=next(n for n in init.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Attribute) and x.attr=='command_lock' for x in n.targets))
    lock=eval(compile(ast.Expression(assignment.value),'PRODUCTION_LOCK','eval'),{'threading':threading})
    def nested():
        with lock:
            with lock:pass
    t,done,errors=thread_call(nested);assert done.wait(.3) and not errors


def test_blocked_history_fsync_does_not_block_stop_or_callback(tmp_path,monkeypatch):
    import mission_core
    p=Ports();m=Mission(p,history_dir=tmp_path);began=threading.Event();release=threading.Event()
    def fsync(_):began.set();assert release.wait(2.)
    monkeypatch.setattr(mission_core.os,'fsync',fsync)
    worker,started,errors=thread_call(lambda:start(m,prep(m)))
    try:
        assert began.wait(.5)
        begin=time.monotonic()
        stop,stopped,stoperrors=thread_call(lambda:m.interrupt('OPERATOR_STOP'))
        assert stopped.wait(.20),'STOP blocked by fsync holding command_lock'
        MEASUREMENTS.append({'case':'interrupt_while_fsync_blocked','elapsed_sec':time.monotonic()-begin,'limit_sec':.2})
        begin=time.monotonic()
        callback,seen,cb_errors=thread_call(lambda:m.view())
        assert seen.wait(.20),'mission view/callback blocked by history I/O'
        MEASUREMENTS.append({'case':'mission_view_while_fsync_blocked','elapsed_sec':time.monotonic()-begin,'limit_sec':.2})
        assert p.stops and not stoperrors and not cb_errors
    finally:
        release.set();worker.join(1.)
        if hasattr(m,'flush_history'):m.flush_history(1.)
    assert not errors


def test_pulse_error_handling_never_runs_stop_on_safety_thread():
    entered=threading.Event();release=threading.Event()
    class Broken:
        def tick(self):raise RuntimeError('fixture failure')
        def interrupt(self,*a):entered.set();release.wait(1.)
    pulse=MissionPulse(Broken());pulse.pulse()
    # Old implementation consumes the done exception in the calling safety thread.
    time.sleep(.03)
    begin=time.monotonic();t,done,errors=thread_call(pulse.pulse)
    try:
        assert done.wait(.15),'50ms safety pulse blocked in mission STOP error handler'
        MEASUREMENTS.append({'case':'safety_pulse_while_worker_halt_blocked','elapsed_sec':time.monotonic()-begin,'limit_sec':.15})
    finally:release.set();t.join(1);pulse.close()
    assert not errors


def api_fixture(monkeypatch,tmp_path):
    import rviz_goal_proposals,mit_sessions
    monkeypatch.setattr(rviz_goal_proposals,'map_sha',lambda:'a'*64)
    monkeypatch.setattr(mit_sessions,'navigation_operator_activity',lambda *a:True)
    r=Runtime();h,typ=goal_handler(r);app=FastAPI();stops=[]
    attach(app,r,r.authorize,h,lambda:stops.append('OFFICIAL_STOP_FIXTURE'),typ)
    r.mission.history_dir=tmp_path
    return r,h,typ,TestClient(app),stops

@pytest.mark.parametrize('route',['/api/v1/nav/mission','/api/v1/nav/mission/history'])
@pytest.mark.parametrize('token',[None,'BAD_TOKEN'])
def test_mission_get_requires_pin_session(monkeypatch,tmp_path,route,token):
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path)
    try:
        headers={'x-agv-token':token} if token else {}
        assert client.get(route,headers=headers).status_code==401
    finally:r.mission_pulse.close()


def test_all_mission_responses_redact_binding_and_credentials(monkeypatch,tmp_path):
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path)
    headers={'x-agv-token':'TEST_PIN_TOKEN'}
    pre=client.post('/api/v1/nav/mission/preview',headers=headers,json={'points':[{'x':1,'y':0,'yaw_deg':0}]}).json()
    started=client.post('/api/v1/nav/mission/start',headers=headers,json={'preview_id':pre['preview_id'],'confirmed':True,'client_request_id':'safe'}).json()
    if hasattr(r.mission,'flush_history'):assert r.mission.flush_history(1.)
    r.mission.persist()
    values=[pre,started,client.get('/api/v1/nav/mission',headers=headers).json(),client.get('/api/v1/nav/mission/history',headers=headers).json(),client.post('/api/v1/nav/mission/cancel',headers=headers).json()]
    forbidden={'binding','session_binding','lease','lease_id','token','pin','receipt','signature','secret','session','connection','epoch','generation','backend','boot'}
    def check(v):
        if isinstance(v,dict):
            assert not (set(v)&forbidden),'private binding/credential exposed: '+str(set(v)&forbidden)
            for child in v.values():check(child)
        elif isinstance(v,list):
            for child in v:check(child)
    try:
        for v in values:check(v);assert 'TEST_PIN_TOKEN' not in json.dumps(v)
    finally:r.mission_pulse.close()


def test_global_dispatch_flag_is_not_a_capability(monkeypatch,tmp_path):
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path)
    # Fault injection: a leftover process-global boolean must never admit an external request.
    r.mission.data={'state':'AUTHORIZED','waypoints':[]};r._mission_dispatching=True
    r.previews['external']={'points':[{'x':2.,'y':0.,'yaw_deg':0.,'wait_sec':0.}]}
    # Register actual serialized production goal wrapper separately in concurrency tests.
    app=FastAPI();app.post('/api/v1/nav/goal')(h);client=TestClient(app)
    try:
        response=client.post('/api/v1/nav/goal',headers={'x-agv-token':'TEST_PIN_TOKEN'},json={'x':2.,'y':0.,'yaw_deg':0.,'confirmed':True,'preview_id':'external'})
        assert response.status_code==409 and response.json()['detail']['code']=='MISSION_ACTIVE'
        assert not r.sends
    finally:r.mission_pulse.close()


def serialized_goal(r):
    """Restore the real production decorator, omitted by old AST unit fixtures."""
    from functools import wraps
    from test_integration import TREE
    h,typ=goal_handler(r)
    outer=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='create_app')
    fn=copy.deepcopy(next(n for n in outer.body if isinstance(n,ast.FunctionDef) and n.name=='serialized_command'))
    ns={'runtime':r,'Callable':object,'Any':object,'wraps':wraps}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'ACTUAL_SERIALIZED_COMMAND','exec'),ns)
    return ns['serialized_command'](h),typ


def stop_handler(r):
    from test_integration import TREE
    outer=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name=='create_app')
    fn=copy.deepcopy(next(n for n in outer.body if isinstance(n,ast.FunctionDef) and n.name=='stop'));fn.decorator_list=[]
    ns={'runtime':r,'Any':object}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'ACTUAL_OFFICIAL_STOP','exec'),ns)
    return ns['stop']

@pytest.mark.parametrize('external_token',['TEST_PIN_TOKEN','OTHER_OPERATOR_TOKEN'])
def test_concurrent_http_internal_and_external_goals(monkeypatch,tmp_path,external_token):
    import rviz_goal_proposals,mit_sessions
    monkeypatch.setattr(rviz_goal_proposals,'map_sha',lambda:'a'*64)
    monkeypatch.setattr(mit_sessions,'navigation_operator_activity',lambda *a:True)
    r=Runtime();oldauth=r.authorize
    r.authorize=lambda t:None if t=='OTHER_OPERATOR_TOKEN' else oldauth(t)
    h,typ=serialized_goal(r);app=FastAPI();attach(app,r,r.authorize,h,lambda:None,typ)
    r.mission.history_dir=tmp_path;app.post('/api/v1/nav/goal')(h);client=TestClient(app)
    headers={'x-agv-token':'TEST_PIN_TOKEN'}
    pre=client.post('/api/v1/nav/mission/preview',headers=headers,json={'points':[{'x':1,'y':0,'yaw_deg':0}]}).json()
    began=threading.Event();release=threading.Event();answers={}
    def arbiter():began.set();assert release.wait(2.);return True,''
    r.arbiter.request_navigation=arbiter
    t,done,errors=thread_call(lambda:answers.setdefault('mission',client.post('/api/v1/nav/mission/start',headers=headers,json={'preview_id':pre['preview_id'],'confirmed':True,'client_request_id':'concurrent'})))
    try:
        assert began.wait(.5)
        u,outside,other_errors=thread_call(lambda:answers.setdefault('external',client.post('/api/v1/nav/goal',headers={'x-agv-token':external_token},json={'x':8,'y':0,'yaw_deg':0,'confirmed':True,'preview_id':'external'})))
        assert not outside.wait(.04) # The real serialized wrapper prevents overlap.
        release.set();assert done.wait(.6) and outside.wait(.6)
        assert not errors and not other_errors
        assert answers['mission'].status_code==202
        assert answers['external'].status_code==409 and answers['external'].json()['detail']['code']=='MISSION_ACTIVE'
        assert r.sends==[(1.,0.,0.)]
    finally:release.set();t.join(1.);r.mission.flush_history(1.);r.mission_pulse.close()


def test_internal_scope_cannot_authorize_a_cloned_http_request(monkeypatch,tmp_path):
    from mission_api import _internal_goal,internal_goal_allowed
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path)
    r.mission.data={'state':'AUTHORIZED','waypoints':[]}
    req=typ(x=1,y=0,yaw_deg=0,confirmed=True,preview_id='same-value')
    scope=_internal_goal.set((r,req,'TEST_PIN_TOKEN',lambda:True))
    try:
        assert internal_goal_allowed(r,req,'TEST_PIN_TOKEN')
        assert not internal_goal_allowed(r,typ(**req.model_dump()),'TEST_PIN_TOKEN')
        assert not internal_goal_allowed(r,req,'OTHER_OPERATOR_TOKEN')
        app=FastAPI();app.post('/api/v1/nav/goal')(h)
        res=TestClient(app).post('/api/v1/nav/goal',headers={'x-agv-token':'TEST_PIN_TOKEN'},json=req.model_dump())
        assert res.status_code==409 and not r.sends
    finally:_internal_goal.reset(scope);r.mission_pulse.close()
    assert not internal_goal_allowed(r,req,'TEST_PIN_TOKEN')


def test_official_stop_during_between_leg_readiness_prevents_goal(monkeypatch,tmp_path):
    import rviz_goal_proposals,mit_sessions
    monkeypatch.setattr(rviz_goal_proposals,'map_sha',lambda:'a'*64)
    monkeypatch.setattr(mit_sessions,'navigation_operator_activity',lambda *a:True)
    r=Runtime();h,typ=serialized_goal(r);app=FastAPI()
    r.cancel_sequence=lambda:None;r.arbiter.stopped=lambda reason:None
    def bridge_stop():r.armed=False;return {'state':'STOPPED','confirmed':True,'fixture_only':True}
    r.bridge.stop=bridge_stop;stop=stop_handler(r)
    attach(app,r,r.authorize,h,stop,typ);r.mission.history_dir=tmp_path;app.post('/api/v1/stop')(stop);client=TestClient(app)
    headers={'x-agv-token':'TEST_PIN_TOKEN'}
    pre=client.post('/api/v1/nav/mission/preview',headers=headers,json={'points':[{'x':1,'y':0,'yaw_deg':0},{'x':2,'y':0,'yaw_deg':0}]}).json()
    res=client.post('/api/v1/nav/mission/start',headers=headers,json={'preview_id':pre['preview_id'],'confirmed':True,'client_request_id':'once'})
    assert res.status_code==202
    r.state.update(active_goal=None,nav_state='SUCCEEDED',goal_terminal={'generation':r.bridge.goal_generation,'goal_id':r.bridge.goal_id,'state':'SUCCEEDED','error_code':0})
    r.mission.tick();assert r.mission.view()['state']=='BETWEEN_WAYPOINTS'
    began=threading.Event();release=threading.Event()
    def readiness():began.set();assert release.wait(2.);return {'ready':True}
    r.goal_gate=readiness
    t,done,errors=thread_call(r.mission.tick)
    try:
        assert began.wait(.5)
        r.web_manual=None # Skip only web-revoke transport: no ROS clients in this fixture.
        begin=time.monotonic();response=client.post('/api/v1/stop');latency=time.monotonic()-begin
        assert latency<.2 and response.status_code==200
        MEASUREMENTS.append({'case':'official_stop_http_during_next_leg_readiness','elapsed_sec':latency,'limit_sec':.2})
        assert r.stop_requested and r.command_epoch==5 and r.mission.view()['state']=='PAUSED_NEEDS_OPERATOR'
        release.set();assert done.wait(.6) and not errors
        r.mission.tick();assert len(r.sends)==1 and r.arm_owner is None
    finally:release.set();t.join(1.);r.mission.flush_history(1.);r.mission_pulse.close()


def test_cancel_then_late_success_cannot_advance(monkeypatch,tmp_path):
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path);headers={'x-agv-token':'TEST_PIN_TOKEN'}
    pre=client.post('/api/v1/nav/mission/preview',headers=headers,json={'points':[{'x':1,'y':0,'yaw_deg':0},{'x':2,'y':0,'yaw_deg':0}]}).json()
    client.post('/api/v1/nav/mission/start',headers=headers,json={'preview_id':pre['preview_id'],'confirmed':True,'client_request_id':'cancel-race'})
    uid=r.bridge.goal_id;gen=r.bridge.goal_generation
    res=client.post('/api/v1/nav/mission/cancel',headers=headers)
    assert res.status_code==200 and res.json()['state']=='CANCELED' and stops
    r.state.update(active_goal=None,nav_state='SUCCEEDED',goal_terminal={'generation':gen,'goal_id':uid,'state':'SUCCEEDED','error_code':0})
    for _ in range(3):r.mission.tick()
    assert len(r.sends)==1 and r.mission.view()['state']=='CANCELED'
    r.mission.flush_history(1.);r.mission_pulse.close()


def test_history_disk_error_stops_without_reentering_io(tmp_path,monkeypatch):
    import mission_core
    p=Ports();m=Mission(p,history_dir=tmp_path)
    monkeypatch.setattr(mission_core.os,'fsync',lambda fd:(_ for _ in ()).throw(OSError('disk full')))
    start(m,prep(m));until=time.monotonic()+.6
    while not p.stops and time.monotonic()<until:time.sleep(.005)
    assert p.stops and m.view()['reason']=='MISSION_HISTORY_WRITE_FAILED'
    assert not m.flush_history(.05);m.close_history()

@pytest.mark.parametrize('operation',['idempotent_start','tick_to_interrupt','cancel_nested_lock','history_error_nested_lock'])
def test_nested_control_paths_complete_with_real_rlock_and_timeout(operation):
    p=Ports();m=Mission(p);v=prep(m);start(m,v)
    def run():
        if operation=='idempotent_start':start(m,v)
        elif operation=='tick_to_interrupt':p.error='LEASE_EXPIRED';m.tick()
        elif operation=='cancel_nested_lock':
            with p.lock:m.interrupt('OPERATOR_CANCEL',state='CANCELED')
        else:m._history_failed(OSError('disk full'))
    t,done,errors=thread_call(run)
    assert done.wait(.3) and not errors,'nested RLock path deadlocked'


def test_async_history_timeout_stops_but_does_not_block_worker(tmp_path,monkeypatch):
    import mission_core
    p=Ports();m=Mission(p,history_dir=tmp_path);began=threading.Event();release=threading.Event()
    monkeypatch.setattr(mission_core.os,'fsync',lambda fd:(began.set(),release.wait(2.)))
    start(m,prep(m));assert began.wait(.5)
    try:
        # Simulate elapsed writer budget without making a test sleep2 seconds.
        with m._history.cv:m._history.started=time.monotonic()-2.1
        begin=time.monotonic();m.tick();elapsed=time.monotonic()-begin
        assert elapsed<.15 and p.stops and m.view()['reason']=='MISSION_HISTORY_WRITE_TIMEOUT'
        MEASUREMENTS.append({'case':'history_stall_interrupt','elapsed_sec':elapsed,'limit_sec':.15})
        assert len(m._history.pending)<=1 # Coalescing latest snapshot, not unbounded writes.
    finally:release.set();m.flush_history(1.);m.close_history()


def test_history_flush_under_motion_lock_is_rejected_fast(tmp_path):
    p=Ports();m=Mission(p,history_dir=tmp_path);start(m,prep(m))
    try:
        with p.lock:
            begin=time.monotonic()
            with pytest.raises(RuntimeError,match='HISTORY_FLUSH_UNDER_COMMAND_LOCK'):m.flush_history(.5)
            assert time.monotonic()-begin<.1
    finally:m.flush_history(1.);m.close_history()


def test_public_nested_status_cannot_smuggle_binding(monkeypatch,tmp_path):
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path)
    private={'binding':{'token':'DO_NOT_EXPOSE'}}
    r.mission.data={'state':'FAILED','home_error':{'position_m':.1,'yaw_deg':20.,**private},
        'waypoints':[{'x':1.,'y':0.,'yaw_deg':0.,'status':'FAILED','arrival_error':{'position_m':.2,**private}}]}
    try:
        response=client.get('/api/v1/nav/mission',headers={'x-agv-token':'TEST_PIN_TOKEN'})
        assert response.status_code==200 and 'DO_NOT_EXPOSE' not in response.text and 'binding' not in response.text
    finally:r.mission_pulse.close()

@pytest.mark.parametrize('route',['/api/v1/nav/mission','/api/v1/nav/mission/history'])
def test_valid_operator_can_read_without_motion_lease(monkeypatch,tmp_path,route):
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path);r.receipt=False
    try:
        response=client.get(route,headers={'x-agv-token':'TEST_PIN_TOKEN'})
        assert response.status_code==200 and not r.sends and not stops
    finally:r.mission_pulse.close()


def test_history_stall_during_readiness_cannot_admit_next_goal(monkeypatch,tmp_path):
    import mission_core
    r,h,typ,client,stops=api_fixture(monkeypatch,tmp_path)
    began=threading.Event();release=threading.Event()
    monkeypatch.setattr(mission_core.os,'fsync',lambda fd:(began.set(),release.wait(2.)))
    def gate():
        assert began.wait(.5)
        with r.mission._history.cv:r.mission._history.started=time.monotonic()-2.1
        return {'ready':True}
    r.goal_gate=gate
    try:
        pre=r.mission.preview([{'x':1.,'y':0.,'yaw_deg':0.}],'NONE','TEST_PIN_TOKEN')
        r.mission.start(pre['preview_id'],'TEST_PIN_TOKEN',True,'history-stall')
        assert not r.sends and stops and r.mission.view()['state']=='PAUSED_NEEDS_OPERATOR'
    finally:release.set();r.mission.flush_history(1.);r.mission_pulse.close()


def test_slow_action_callback_does_not_block_stop_and_late_result_is_fenced():
    from types import SimpleNamespace as NS
    from test_integration import method
    fn=method('RosBridge','_goal_result',{'Any':object})
    p=Ports();m=Mission(p);start(m,prep(m))
    b=NS(lock=threading.RLock(),goal_generation=1,goal_id='old-uuid',nav_error_msg=None)
    began=threading.Event();release=threading.Event()
    def result():began.set();assert release.wait(2.);return NS(status=4,result=NS(error_code=0,error_msg=''))
    t,done,errors=thread_call(lambda:fn(b,NS(result=result),1))
    def halt(reason):
        with p.lock,b.lock:b.goal_generation+=1;p.stops.append(reason)
    p.halt=halt
    try:
        assert began.wait(.5);begin=time.monotonic()
        st,stopped,stoperrors=thread_call(lambda:m.interrupt('STOP_DURING_CALLBACK'))
        assert stopped.wait(.2) and not stoperrors
        MEASUREMENTS.append({'case':'stop_while_actual_result_callback_waiting','elapsed_sec':time.monotonic()-begin,'limit_sec':.2})
        release.set();assert done.wait(.5) and not errors
        assert not hasattr(b,'goal_terminal') and m.view()['state']=='PAUSED_NEEDS_OPERATOR'
        m.tick();assert len(p.calls)==1
    finally:release.set();t.join(1.)
