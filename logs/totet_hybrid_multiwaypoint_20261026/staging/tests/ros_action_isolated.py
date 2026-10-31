"""Real rclpy Action transport, fake Nav2 server; never import Runtime/global API.
Only ROS domain186, localhost, unique action namespace. No velocity publisher.
"""
import ast,copy,json,math,os,threading,time,types,uuid
from pathlib import Path
assert os.environ.get('ROS_DOMAIN_ID')=='186'
assert os.environ.get('ROS_AUTOMATIC_DISCOVERY_RANGE')=='LOCALHOST'
import rclpy
from rclpy.action import ActionServer,ActionClient,CancelResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from nav2_msgs.action import NavigateToPose
source=Path(__file__).parents[1]/'mobile_app/backend/agv_mobile_api.py'
tree=ast.parse(source.read_text());cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='RosBridge')
methods=['send_goal','_goal_response','_goal_feedback','_goal_result','cancel']
ns={'Any':object,'math':math,'yaw_to_quaternion':lambda y:(0,0,math.sin(math.radians(y)/2),math.cos(math.radians(y)/2))}
for name in methods:
    fn=copy.deepcopy(next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==name));fn.decorator_list=[]
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(source),'exec'),ns)
class Bridge:pass
for name in methods:setattr(Bridge,name,ns[name])
rclpy.init();server_node=rclpy.create_node('totet_fake_nav2_'+uuid.uuid4().hex[:8]);client_node=rclpy.create_node('totet_action_test_'+uuid.uuid4().hex[:8])
records=[];out=[]
def execute(handle):
    x=handle.request.pose.pose.position.x;ident=bytes(handle.goal_id.uuid).hex();records.append({'uuid':ident,'x':x})
    f=NavigateToPose.Feedback();f.distance_remaining=1.;f.navigation_time.sec=1;handle.publish_feedback(f)
    if x==3.:
        until=time.monotonic()+3
        while not handle.is_cancel_requested and time.monotonic()<until:time.sleep(.01)
        assert handle.is_cancel_requested
        handle.canceled()
    else:
        time.sleep(.08)
        if x==2.:handle.abort()
        else:handle.succeed()
    result=NavigateToPose.Result();result.error_code=105 if x==2. else 0;result.error_msg='FAILED_TO_MAKE_PROGRESS' if x==2. else ''
    return result
name='/totet_offline_'+uuid.uuid4().hex+'/navigate_to_pose'
server=ActionServer(server_node,NavigateToPose,name,execute,callback_group=ReentrantCallbackGroup(),cancel_callback=lambda _:CancelResponse.ACCEPT)
client=ActionClient(client_node,NavigateToPose,name)
executor=MultiThreadedExecutor(num_threads=3);executor.add_node(server_node);executor.add_node(client_node)
thread=threading.Thread(target=executor.spin,daemon=True);thread.start()
b=Bridge();b.node=client_node;b.action_client=client;b.types={'NavigateToPose':NavigateToPose};b.motion_allowed=lambda:True
b.lock=threading.RLock();b.goal_generation=0;b.nav_state='IDLE';b.goal_handle=None;b.cancel_pending=False
b.command_mux=types.SimpleNamespace(snapshot=lambda:{'available':True},input=types.SimpleNamespace(state={'active_source':'NAV2'}))
def wait(predicate):
    end=time.monotonic()+4
    while not predicate() and time.monotonic()<end:time.sleep(.005)
    assert predicate(),'bounded wait failed'
try:
    assert client.wait_for_server(3.)
    for x,expected in [(1.,'SUCCEEDED'),(2.,'FAILED'),(3.,'CANCELED')]:
        assert b.send_goal(x,0.,0.)[0];wait(lambda:b.goal_handle is not None)
        uid=b.goal_id;gen=b.goal_generation
        assert len(uid)==32
        if x==3.:
            wait(lambda:b.distance_remaining==1.)
            assert not b.send_goal(99.,0.,0.)[0] # No implicit preemption.
            assert b.cancel()[0]
        wait(lambda:b.goal_terminal is not None)
        assert b.goal_terminal['state']==expected and b.goal_terminal['goal_id']==uid
        assert b.goal_terminal['generation']==gen and records[-1]['uuid']==uid
        assert b.goal_terminal['error_code']==(105 if x==2. else 0)
        out.append({'case':expected,'uuid':uid,'generation':gen,'terminal':dict(b.goal_terminal),'action_phase':b.action_phase,'pass':True})
    # Old cancel/success/feedback must not affect newly issued generation.
    oldgen=b.goal_generation;assert b.send_goal(4.,0.,0.)[0];wait(lambda:b.goal_terminal is not None)
    terminal=dict(b.goal_terminal);phase=b.action_phase
    for status in (4,5,6):
        b._goal_result(types.SimpleNamespace(result=lambda:types.SimpleNamespace(status=status,result=NavigateToPose.Result())),oldgen)
        assert b.goal_terminal==terminal
    f=NavigateToPose.Feedback();f.distance_remaining=999.
    b._goal_feedback(types.SimpleNamespace(feedback=f),oldgen);assert b.distance_remaining!=999. and b.action_phase==phase
    # Same-generation feedback after terminal must also remain terminal.
    b._goal_feedback(types.SimpleNamespace(feedback=f),b.goal_generation)
    assert b.action_phase==phase and b.distance_remaining!=999.
    # A superseded accepted reply is canceled and never installed as current handle.
    canceled=[]
    oldhandle=types.SimpleNamespace(accepted=True,cancel_goal_async=lambda:canceled.append(True))
    b._goal_response(types.SimpleNamespace(result=lambda:oldhandle),oldgen)
    assert canceled==[True] and b.goal_terminal==terminal
    out.append({'case':'late_result_feedback_and_acceptance_fences','pass':True})
    assert len(records)==4
    # Actual Mission state machine + actual bridge methods + real DDS Action result.
    # Authority, TF and stationary telemetry remain injected OFFLINE fixtures.
    import sys
    sys.path.insert(0,str(source.parent))
    from mission_core import Mission
    class Ports:
        lock=threading.RLock()
        def now(self):return time.monotonic()
        def binding(self,token,armed=False):return {'boot':'fake','epoch':1,'map':'fake','lease':'fake'}
        def pose(self):return {'x':records[-1]['x'] if records and b.nav_state=='SUCCEEDED' else 0.,'y':0.,'yaw_deg':0.,'timestamp':time.time()}
        def idle(self):return b.nav_state!='NAVIGATING' and not b.cancel_pending
        def validate(self,p):pass
        def plan(self,a,z):return {'ready':True,'path':[a,z],'length_m':abs(a['x']-z['x'])}
        def dispatch(self,p,t,permit):
            assert permit();ok,reason=b.send_goal(p['x'],p['y'],p['yaw_deg']);assert ok,reason
            return {'generation':b.goal_generation,'goal_id':b.goal_id}
        def observe(self):return {'generation':b.goal_generation,'goal_id':b.goal_id,'result':b.goal_terminal,'phase':b.action_phase}
        def halt(self,reason):raise AssertionError('Unexpected isolated mission halt: '+reason)
    ports=Ports();mission=Mission(ports);home=ports.pose()['x'];first=len(records)
    pre=mission.preview([{'x':x,'y':0.,'yaw_deg':0.} for x in (10.,11.,12.)],'POSE','fake')
    mission.start(pre['preview_id'],'fake',True,'explicit-offline-confirmation')
    until=time.monotonic()+8
    while mission.view()['state']!='SUCCEEDED' and time.monotonic()<until:
        mission.tick();time.sleep(.01)
    assert mission.view()['state']=='SUCCEEDED',mission.view()
    assert [r['x'] for r in records[first:]]==[10.,11.,12.,home]
    assert len({r['uuid'] for r in records})==len(records)
    out.append({'case':'real_action_three_waypoints_return_pose','pass':True,'completed':mission.view()['completed'],'home_error':mission.view()['home_error'],'pose_fixture_not_physical':True})
    # Only action protocol publishers on fake server/client; no cmd_vel topic.
    topics=[n for n,_ in client_node.get_topic_names_and_types()]
    assert not any('cmd_vel' in n for n in topics)
    print(json.dumps({'domain':186,'localhost':True,'action_name':name,'actual_rclpy':True,'actual_staged_methods':methods,'cases':out,'goals_to_fake_server':records,'topics':topics,'production_contact':False},indent=2))
finally:
    executor.shutdown(timeout_sec=2);thread.join(2);client.destroy();server.destroy();client_node.destroy_node();server_node.destroy_node();rclpy.shutdown()
