import ast,copy,threading,time
from pathlib import Path
from types import SimpleNamespace as N
import pytest
from fastapi.testclient import TestClient
from compat_factory import factory,S,REPORT
from test_integration import method
from test_mission import Ports,prep,start
from mission_core import Mission

@pytest.mark.parametrize('flag',[0,1])
def test_real_factory_capability_routes_and_web_assets(flag,tmp_path):
    app,r=factory(S/'mobile_app/backend/agv_mobile_api.py',flag)
    if flag:r.mission.history_dir=tmp_path
    try:
        c=TestClient(app);health=c.get('/api/v1/health').json()
        assert health['features']['multi_waypoint']=={'supported':bool(flag),'api_version':1}
        assert health['backend_id']==r.backend_id
        res=c.get('/api/v1/nav/mission');assert res.status_code==(401 if flag else 404)
        res=c.get('/api/v1/nav/mission',headers={'X-AGV-Token':'TEST_PIN_TOKEN'});assert res.status_code==(200 if flag else 404)
        page=c.get('/control');assert page.status_code==200
        assert '<script src="/control-assets/mission.js"' not in page.text
        assert c.get('/control-assets/app.js').status_code==200
        assert c.get('/api/v1/map/meta').json()['width']==2
        assert c.get('/api/v1/map/image.png').content==b'OFFLINE_IMAGE_BYTES'
    finally:
        if flag:r.mission_pulse.close()

@pytest.mark.parametrize('flag',[0,1])
def test_existing_web_goal_stop_cancel_initial_pose_with_real_routes(flag,tmp_path):
    app,r=factory(S/'mobile_app/backend/agv_mobile_api.py',flag)
    if flag:r.mission.history_dir=tmp_path
    c=TestClient(app);headers={'X-AGV-Token':'TEST_PIN_TOKEN'}
    try:
        r.previews['one']={'points':[{'x':1.,'y':0.,'yaw_deg':0.,'wait_sec':0.}]}
        res=c.post('/api/v1/nav/goal',headers=headers,json={'x':1,'y':0,'yaw_deg':0,'confirmed':True,'preview_id':'one'})
        assert res.status_code==202 and r.sends==[(1.,0.,0.)]
        assert c.post('/api/v1/nav/cancel').status_code==200
        r.state.update(nav_state='IDLE',active_goal=None);r.web_manual=None;r.source_owner=None
        r.mux.update(armed=False,active_source=None,requested_source=None)
        r.previews['pose']={'points':[{'x':2.,'y':1.,'yaw_deg':90.,'wait_sec':0.}]}
        res=c.post('/api/v1/localization/initial_pose',headers=headers,json={'x':2,'y':1,'yaw_deg':90,'confirmed':True,'preview_id':'pose'})
        assert res.status_code==200 and r.poses==[(2.,1.,90.)]
        assert c.post('/api/v1/stop').status_code==200
    finally:
        if flag:r.mission_pulse.close()

@pytest.mark.parametrize('count',[1,3,5])
def test_waypoint_feature_preserves_operator_order(count):
    p=Ports();m=Mission(p)
    xs=[4.,1.,3.,2.,5.][:count];v=prep(m,[{'x':x,'y':0.,'yaw_deg':10.} for x in xs]);start(m,v)
    for _ in xs:p.terminal();m.tick();m.tick()
    assert [v['x'] for v in p.calls]==xs and m.view()['state']=='SUCCEEDED'

@pytest.mark.parametrize('mode',['POSITION','POSE'])
def test_three_waypoints_plus_return_home_feature_preserved(mode):
    p=Ports();m=Mission(p);xs=[3.,1.,2.]
    start(m,prep(m,[{'x':x,'y':0.,'yaw_deg':0.} for x in xs],mode))
    for _ in range(4):p.terminal();m.tick();m.tick()
    assert [v['x'] for v in p.calls]==xs+[0.] and m.view()['completed']==4 and m.view()['state']=='SUCCEEDED'


def test_stop_at_second_waypoint_never_dispatches_third():
    p=Ports();m=Mission(p);start(m,prep(m,[{'x':x,'y':0.,'yaw_deg':0.} for x in (1.,2.,3.)]))
    p.terminal();m.tick();m.tick();assert len(p.calls)==2
    m.interrupt('OPERATOR_STOP');p.terminal()
    for _ in range(5):m.tick()
    assert len(p.calls)==2 and m.view()['state']=='PAUSED_NEEDS_OPERATOR'

@pytest.mark.parametrize('flag',[0,1])
def test_single_planner_preview_and_auth_denials_unchanged(flag,tmp_path,monkeypatch):
    import mit_sessions
    monkeypatch.setattr(mit_sessions,'navigation_operator_activity',lambda *a:True)
    app,r=factory(S/'mobile_app/backend/agv_mobile_api.py',flag)
    c=TestClient(app);headers={'X-AGV-Token':'TEST_PIN_TOKEN'}
    try:
        res=c.post('/api/v1/control/preview',headers=headers,json={'kind':'goal','points':[{'x':1,'y':0,'yaw_deg':0}]})
        assert res.status_code==200 and res.json()['planner_checked'] and not r.sends
        assert c.post('/api/v1/nav/goal',json={'x':1,'y':0,'yaw_deg':0,'confirmed':True}).status_code==401
        r.armed=False
        res=c.post('/api/v1/nav/goal',headers=headers,json={'x':1,'y':0,'yaw_deg':0,'confirmed':True})
        assert res.status_code==409 and res.json()['detail']['code']=='CONTROL_LOCKED' and not r.sends
        r.armed=True;r.receipt=False
        assert c.post('/api/v1/nav/goal',headers=headers,json={'x':1,'y':0,'yaw_deg':0,'confirmed':True}).status_code==409
    finally:
        if flag:r.mission_pulse.close()

@pytest.mark.parametrize('flag',[0,1])
def test_websocket_status_ping_and_reconnect_readonly(flag,tmp_path):
    app,r=factory(S/'mobile_app/backend/agv_mobile_api.py',flag);r.web_manual=None
    c=TestClient(app)
    try:
        for _ in range(2):
            with c.websocket_connect('/ws/realtime?client_id=OFFLINE_COMPAT') as ws:
                packet=ws.receive_json();assert packet['type']=='telemetry' and packet['visual']['scan']['points']==[[1,0]]
                ws.send_json({'type':'ping','client_time_ms':123})
                packet=ws.receive_json();assert packet['type']=='pong' and packet['client_time_ms']==123
        assert len(r.losses)==2 and not r.sends and r.arm_owner is None
    finally:
        if flag:r.mission_pulse.close()


def test_rviz_admission_contract_preserved():
    from compat_factory import RuntimeFixture
    from fastapi import HTTPException
    r=RuntimeFixture();forwarded=[];r.bridge.forward_rviz_goal=forwarded.append
    fn=method('Runtime','admit_rviz_goal',{'HTTPException':HTTPException,'time':time})
    r.web_manual.update(source='NAV2',expires=time.monotonic()+300)
    r.web_manual['navigation_client']='RVIZ';r.motion_enabled=True;r.record_rviz_goal_activity=lambda:True
    r.mux['armed_at_unix']=time.time()-1
    stamp=time.time();msg=N(header=N(stamp=N(sec=int(stamp),nanosec=int((stamp%1)*1e9))))
    assert fn(r,msg) and len(forwarded)==1
    r.motion_enabled=False;assert not fn(r,msg) and len(forwarded)==1
    r.motion_enabled=True;r.web_manual['navigation_client']='WEB';assert not fn(r,msg) and len(forwarded)==1


def test_actual_bridge_terminal_fields_and_stationary_gate(monkeypatch):
    import rviz_goal_proposals
    monkeypatch.setattr(rviz_goal_proposals,'map_sha',lambda:'a'*64)
    from compat_factory import RuntimeFixture
    from test_integration import goal_handler,TREE
    from mission_api import RuntimePorts
    r=RuntimeFixture();h,typ=goal_handler(r);m=Mission(RuntimePorts(r,r.authorize,h,lambda:None,typ));r.mission=m
    b=r.bridge;b.lock=threading.RLock();b.nav_error_msg=None;b.nav_state='IDLE';b.action_phase='IDLE';b.active_goal=None;b.cancel_pending=False;b.goal_terminal=None
    # Snapshot projections are compiled from the EXACT RosBridge.snapshot dict expressions.
    cls=next(n for n in TREE.body if isinstance(n,ast.ClassDef) and n.name=='RosBridge')
    snapshot=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='snapshot')
    fields={}
    wanted={'nav_state','active_goal','goal_id','goal_generation','goal_terminal','cancel_pending','action_phase'}
    for n in ast.walk(snapshot):
        if isinstance(n,ast.Dict):
            for key,val in zip(n.keys,n.values):
                if isinstance(key,ast.Constant) and key.value in wanted:fields[key.value]=compile(ast.Expression(val),'REAL_BRIDGE_SNAPSHOT_FIELDS','eval')
    assert set(fields)==wanted
    def snap():return {**copy.deepcopy(r.state),**{k:eval(v,{'self':b}) for k,v in fields.items()}}
    b.snapshot=snap;r.status=snap;oldsend=b.send_goal
    def send(*args):
        answer=oldsend(*args);b.active_goal={'x':args[0],'y':args[1],'yaw_deg':args[2]};b.nav_state='NAVIGATING';b.cancel_pending=False;b.goal_terminal=None;return answer
    b.send_goal=send
    points=[{'x':1.,'y':0.,'yaw_deg':0.},{'x':2.,'y':0.,'yaw_deg':0.}]
    v=m.preview(points,'NONE','TEST_PIN_TOKEN');m.start(v['preview_id'],'TEST_PIN_TOKEN',True,'real-terminal')
    result=method('RosBridge','_goal_result',{'Any':object})
    result(b,N(result=lambda:N(status=4,result=N(error_code=0,error_msg=''))),b.goal_generation)
    assert b.active_goal is None and b.goal_handle is None and b.cancel_pending is False
    # Action terminal is insufficient if measured wheel/bridge output isn't stationary.
    r.state['esp32']['telemetry']['pwm_left']['value']=10.
    m.tick();m.tick();assert len(r.sends)==1 and m.view()['state']=='BETWEEN_WAYPOINTS'
    r.state['esp32']['telemetry']['pwm_left']['value']=0.
    threads=[threading.Thread(target=m.tick) for _ in range(8)]
    for t in threads:t.start()
    for t in threads:t.join(.5);assert not t.is_alive()
    assert len(r.sends)==2 and r.sends[-1][0]==2.


def test_safety_worker_50ms_body_budget_baseline_vs_staging(monkeypatch):
    import json,mit_sessions
    from mission_api import MissionPulse
    monkeypatch.setattr(mit_sessions,'expire_http_connections',lambda r:None)
    monkeypatch.setattr(mit_sessions,'advance_web',lambda r:None)
    output={};release=threading.Event()
    class Slow:
        def tick(self):release.wait(2.)
        def interrupt(self,*a):pass
    for label,path,enabled in [('baseline',REPORT/'baseline/mobile_app/backend/agv_mobile_api.py',False),('staged_OFF',S/'mobile_app/backend/agv_mobile_api.py',False),('staged_ON_busy_task',S/'mobile_app/backend/agv_mobile_api.py',True)]:
        t=ast.parse(path.read_text());cls=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='Runtime');fn=copy.deepcopy(next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='_command_worker'))
        ns={'time':time};exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),'exec'),ns)
        elapsed=[]
        class Stop:
            count=0;began=None
            def wait(self,sec):
                assert sec==.05
                now=time.perf_counter()
                if self.began is not None:elapsed.append(now-self.began)
                self.began=now;self.count+=1;return self.count>200
        r=N(_worker_stop=Stop(),web_manual=None,arm_owner=None,command_lock=threading.RLock(),sequence=[],sequence_paused=False,mock=False,
            expire_local_keyboard=lambda:None,advance_local_keyboard=lambda:None,command_tick=lambda:None)
        if enabled:r.mission_pulse=MissionPulse(Slow())
        begin=time.monotonic();ns['_command_worker'](r)
        if enabled:release.set();r.mission_pulse.close()
        assert len(elapsed)==200 and max(elapsed)<.05
        output[label]={'iterations':len(elapsed),'max_body_sec':max(elapsed),'p95_body_sec':sorted(elapsed)[189],'total_sec':time.monotonic()-begin,'wait_argument_sec':.05}
    output['scope']='Actual source worker body; wait/hardware/authority fixtures, no ROS/no wall-clock scheduler guarantee'
    (REPORT/'compatibility_review/SAFETY_WORKER_BUDGET.json').write_text(json.dumps(output,indent=2)+'\n')


def test_critical_production_methods_and_interfaces_unchanged():
    before=ast.parse((REPORT/'baseline/mobile_app/backend/agv_mobile_api.py').read_text());after=ast.parse((S/'mobile_app/backend/agv_mobile_api.py').read_text())
    names=['admit_rviz_goal','admit_rviz_initial_pose','relocalization_stationary','require_navigation_client','navigation_motion_ready','arm_gate','require_motion','consume_preview','_scan_callback','_tf_health_timer','realtime','realtime_socket','initial_pose']
    for name in names:
        find=lambda tree:ast.dump(next(n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name),include_attributes=False)
        assert find(before)==find(after),name


def test_thirty_waypoints_limit_and_no_order_optimization():
    p=Ports();m=Mission(p);points=[{'x':float(i%5+1),'y':float(i//5),'yaw_deg':float(i)} for i in range(30)]
    with pytest.raises(ValueError,match='MISSION_SHAPE_INVALID'):prep(m,points+[points[0]])
    start(m,prep(m,points))
    for _ in points:p.terminal();m.tick();m.tick()
    assert [(q['x'],q['y'],q['yaw_deg']) for q in p.calls]==[(q['x'],q['y'],q['yaw_deg']) for q in points]
    assert m.view()['completed']==30 and m.view()['state']=='SUCCEEDED'


def test_feature_on_real_mission_routes_one_confirmation_three_legs(tmp_path,monkeypatch):
    import mit_sessions,rviz_goal_proposals
    monkeypatch.setattr(mit_sessions,'navigation_operator_activity',lambda *a:True)
    monkeypatch.setattr(rviz_goal_proposals,'map_sha',lambda:'a'*64)
    app,r=factory(S/'mobile_app/backend/agv_mobile_api.py',1);r.mission.history_dir=tmp_path
    c=TestClient(app);headers={'X-AGV-Token':'TEST_PIN_TOKEN'}
    try:
        xs=[3.,1.,2.];pre=c.post('/api/v1/nav/mission/preview',headers=headers,json={'points':[{'x':x,'y':0,'yaw_deg':0} for x in xs]}).json()
        response=c.post('/api/v1/nav/mission/start',headers=headers,json={'preview_id':pre['preview_id'],'confirmed':True,'client_request_id':'ONE_CONFIRMATION'})
        assert response.status_code==202
        for i in range(3):
            assert len(r.sends)==i+1
            r.state.update(nav_state='SUCCEEDED',active_goal=None,goal_terminal={'generation':r.bridge.goal_generation,'goal_id':r.bridge.goal_id,'state':'SUCCEEDED','error_code':0})
            r.mission.tick();r.mission.tick()
        assert [q[0] for q in r.sends]==xs
        assert c.get('/api/v1/nav/mission',headers=headers).json()['mission']['state']=='SUCCEEDED'
    finally:r.mission.flush_history(1.);r.mission_pulse.close()
