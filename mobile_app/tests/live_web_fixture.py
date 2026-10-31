"""LOOPBACK TEST FIXTURE ONLY: original API, mock=False protocol, NO ROS/hardware.

State controls feed in-memory messages into existing web adapters. They never
start sensors, publish ROS, select the production map, or execute robot actions.
"""
import asyncio
import math
import os
import sys
import time
from concurrent.futures import Future
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from agv_mobile_api import create_app


class Fixture:
    def __init__(self):
        self.app = create_app(mock=False, map_yaml="/tmp/tote-web-hardening/NOT_SELECTED.yaml", start_runtime=False)
        self.runtime = self.app.state.runtime
        self.bridge = self.runtime.bridge
        self.bridge.acknowledge_ultrasonic = lambda: True  # In-memory only, no ROS service.
        self.state = dict(on=False, map=False, nav=False, localization_active=False, pose_confirmed=False,
                          pose_yaw=0., goal_active=False, stale_pose=False, stale_scan=False, stale_odom=False, silent=False, legacy=False,
                          tf_before_amcl=False, safety_unknown=False, arm_delay=0.)
        self.runtime.config['safety']['live_commands_enabled'] = os.getenv('TOTE_FIXTURE_COMMANDS') == '1'
        self.runtime.auth.pin_env = 'TOTE_FIXTURE_PIN'
        self.runtime.auth._stored_pin = lambda: None  # Never read production secrets.
        self.initial_messages = []
        self.goal_messages = []
        if os.getenv("TOTE_FIXTURE_LEGACY_INITIAL")=="1":
            self.state.update(on=True,map=True,nav=True,legacy=True)
        self.map_variant = int(os.getenv("TOTE_FIXTURE_MAP_VARIANT", "0"))
        self.map_published = False
        self.bridge.started = True
        self.bridge.start = self.forbid_runtime
        self.runtime.start = self.forbid_runtime
        self.stop_requests = []
        self.bridge._safe_stop_worker = lambda: self.stop_requests.append('TEST_ONLY: no script or ROS command')
        self.bridge.send_goal = self.forbid_runtime
        if os.getenv('TOTE_FIXTURE_GOAL_TEST')=='1':
            self.bridge.send_goal = self.test_goal
            self.bridge.cancel = self.test_cancel
            self.bridge._safe_stop_worker = self.test_stopped
        self.bridge.node = NS(get_clock=lambda: NS(now=self.clock_now),
            get_node_names=lambda: ["amcl", "controller_server", "bt_navigator"] if self.state["nav"] else ["amcl","map_server"] if self.state['localization_active'] else ["slam_toolbox"] if self.state["map"] else [],
            count_publishers=lambda topic: int(self.state["map"] if topic=="/map" else self.state["on"]))
        self.bridge.action_client = NS(server_is_ready=lambda: self.state["nav"])
        self.bridge.tf_buffer = NS(lookup_transform=self.transform)
        self.bridge.types = {"GetState": NS(Request=lambda: NS()), "PoseWithCovarianceStamped": self.initial_message}
        self.bridge.initial_pose_pub = NS(publish=self.initial_messages.append)
        self.bridge.nav_parameters={'yaml_filename':'/TEST_ONLY/not_a_production_selection.yaml'}
        self.bridge.lifecycle_states = {name:"unknown" for name in ["map_server","amcl","planner_server","controller_server","behavior_server","bt_navigator","smoother_server","velocity_smoother"]}
        self.bridge.lifecycle_clients = {}
        for name in self.bridge.lifecycle_states:
            self.bridge.lifecycle_clients[name] = NS(service_is_ready=lambda name=name: self.state["nav"] or (self.state['localization_active'] and name in ('map_server','amcl')), call_async=lambda _: self.lifecycle_reply())
        self.runtime.selection = lambda: dict(selected=self.state["nav"] or self.state['localization_active'], valid=self.state["nav"] or self.state['localization_active'],
            yaml="/TEST_ONLY/not_a_production_selection.yaml" if self.state["nav"] or self.state['localization_active'] else None,
            width=30+self.map_variant*10,height=20,resolution=.1,origin=[-1.,-1.,0.],
            image=None, error=None if self.state["nav"] else "no final map selected")
        self.runtime.ensure_saved_map = lambda: None
        self.runtime.goal_gate = self.test_goal_gate  # NEVER invokes real ROS preflight.
        sys.modules["rclpy.time"] = NS(Time=lambda **_: NS())

    def test_goal(self, x, y, yaw):
        self.goal_messages.append({'x':x,'y':y,'yaw_deg':yaw})
        self.bridge.active_goal=self.goal_messages[-1]
        self.bridge.nav_state='NAVIGATING'
        return True,'TEST_ONLY: in-memory goal accepted, NO ROS action'

    def test_cancel(self):
        self.bridge.nav_state='CANCELED';self.bridge.active_goal=None
        return True,'TEST_ONLY: in-memory cancel, NO ROS action'

    def test_stopped(self):
        self.stop_requests.append('TEST_ONLY: STOP adapter, no ROS/script')
        with self.bridge.lock:
            self.bridge.stop_status={'state':'STOPPED','confirmed':True,'message':'TEST_ONLY: stopped'}

    def test_goal_gate(self):
        ready=self.runtime.status()['navigation_ready']
        if ready:
            self.runtime._goal_gate_pass_time=time.monotonic()
            self.runtime._goal_gate_selection=self.runtime.selection()['yaml']
        return {'ready':ready,'reasons':[] if ready else ['TEST_ONLY: Nav2 not ready'],'gate':'TEST_ONLY_NO_ROS'}

    @staticmethod
    def forbid_runtime(*_):
        raise AssertionError("Fixture MUST NEVER start ROS/hardware")

    @staticmethod
    def clock_now():
        t=time.time();sec=int(t);stamp=NS(sec=sec,nanosec=int((t-sec)*1e9))
        return NS(nanoseconds=int(t*1e9),to_msg=lambda:stamp)

    @staticmethod
    def initial_message():
        return NS(header=NS(frame_id='',stamp=None),pose=NS(pose=NS(position=NS(x=0,y=0,z=0),orientation=NS(x=0,y=0,z=0,w=1)),covariance=[0.]*36))

    @staticmethod
    def header(frame="odom", age=0):
        stamp=time.time()-age;sec=int(stamp)
        return NS(frame_id=frame,stamp=NS(sec=sec,nanosec=int((stamp-sec)*1e9)))

    def pose(self):
        a=math.radians(self.state['pose_yaw'])/2
        return NS(position=NS(x=.125,y=.45,z=0),orientation=NS(x=0,y=0,z=math.sin(a),w=math.cos(a)))

    def odom(self, age=0):
        return NS(header=self.header(age=age),pose=NS(pose=self.pose()),twist=NS(twist=NS(linear=NS(x=0),angular=NS(z=0))))

    def lifecycle_reply(self):
        f=Future();f.set_result(NS(current_state=NS(label="active")));return f

    def transform(self,target,source,_):
        if not self.state["on"]: raise ValueError("Core OFF in test fixture")
        if target=="map" and not (self.state["nav"] or self.state['pose_confirmed'] or self.state['tf_before_amcl']):
            raise ValueError("Localization intentionally absent")
        if source=="laser":
            return NS(header=self.header(target),transform=NS(translation=NS(x=0,y=0,z=.15),rotation=self.pose().orientation))
        return NS(header=self.header(target),transform=NS(translation=self.pose().position,rotation=self.pose().orientation))

    def tick(self):
        s,b=self.state,self.bridge
        if s['goal_active']:
            b.nav_state='NAVIGATING';b.active_goal={'x':.5,'y':.5,'yaw_deg':0}
        if s["on"]:
            b.ultrasonic_guard={'blocked':False,'releasable':True,'latched':False,'hardware_verified':True,
                'reason':'TEST_ONLY_NO_ROS','measurement_age_verified':False,
                'channels':{name:{'state':'VALID','distance_m':1.,'age_sec':0.,'unit':'m'}
                            for name in ('left','center','right')}}
            b.ultrasonic_guard_seen=time.monotonic()
            for name in ('left','center','right'):
                b._telemetry_callback(f'ultrasonic_{name}_mm',NS(data=1000.))
            b._odom_callback(self.odom(2 if s["stale_odom"] else 0))
            b._filtered_callback(self.odom())
            b._imu_callback(NS(header=self.header("imu_link"),angular_velocity=NS(x=0,y=0,z=.0001),linear_acceleration=NS(x=0,y=0,z=9.81)))
            b._scan_callback(NS(header=self.header("map",2 if s["stale_scan"] else 0),ranges=[2.]*180,range_min=.1,range_max=10.,angle_min=0.,angle_increment=math.pi/90))
            b._telemetry_callback("encoder_left",NS(data=123))
            b._telemetry_callback("encoder_right",NS(data=456))
            b._telemetry_callback("rpm_left",NS(data=0.))
            b._telemetry_callback("rpm_right",NS(data=0.))
            b._telemetry_callback("pwm_left",NS(data=0))
            b._telemetry_callback("pwm_right",NS(data=0))
            if s['safety_unknown']:b.rates['safety'].samples=[]
            else:b._safety_callback(NS(data=True))
            if s['nav'] or s['pose_confirmed']:
                b._amcl_callback(NS(header=self.header('map'),pose=NS(pose=self.pose(),covariance=[0.]*36)))
        if s["map"] and not self.map_published:
            width=30+self.map_variant*10
            grid=NS(header=self.header("map"),info=NS(width=width,height=20,resolution=.1,origin=NS(position=NS(x=-1.,y=-1.,z=0.),orientation=self.pose().orientation)),data=[0]*(width*20))
            b._map_callback(grid);self.map_published=True
        if not s["map"]: self.map_published=False
        if s['map']:
            grid=NS(header=self.header('map'),info=NS(width=10,height=10,resolution=.1,
                origin=NS(position=NS(x=-.5,y=-.5,z=0),orientation=NS(x=0,y=0,z=0,w=1))),
                data=[100,99,60,20,0]*20)
            b._costmap_callback(grid,'global');b._costmap_callback(grid,'local')
        b._graph_timer();b._lifecycle_timer();b._tf_health_timer();b._pose_timer()
        if s["stale_pose"]:
            b.pose=dict(available=True,frame="map",x=.125,y=.45,yaw_deg=0.,timestamp=time.time()-2,source="TEST_ONLY_STALE")

    async def loop(self):
        while True:
            if self.state["silent"]: await asyncio.sleep(.1);continue
            self.tick();await asyncio.sleep(.05)


def create_fixture():
    f=Fixture();app=f.app
    initial_state=dict(f.state)
    @app.post('/__fixture/reset')
    def reset():
        # Test isolation only: not present on the production FastAPI application.
        f.runtime.disarm('TEST_ONLY fixture reset',stop_if_active=False)
        f.runtime.control_connections.clear()
        f.runtime.sequence=[];f.runtime.sequence_paused=False
        f.runtime.stop_requested=False
        f.bridge.nav_state='IDLE';f.bridge.active_goal=None
        f.bridge.stop_status={'state':'IDLE','confirmed':False}
        f.bridge.localization_required=False
        f.initial_messages.clear();f.goal_messages.clear();f.stop_requests.clear()
        f.state.update(initial_state)
        return {'ok':True,'no_ros_runtime':True}
    @app.middleware('http')
    async def delayed_arm(request,call_next):
        if request.url.path=='/api/v1/control/arm' and f.state['arm_delay']:
            await asyncio.sleep(float(f.state['arm_delay']))  # NO_ROS timeout fixture only.
        return await call_next(request)
    @asynccontextmanager
    async def lifespan(_):
        task=asyncio.create_task(f.loop())
        try: yield
        finally:
            task.cancel()
            try: await task
            except asyncio.CancelledError: pass
    app.router.lifespan_context=lifespan
    original_status=f.runtime.status
    def status():
        value=original_status()
        if f.state["legacy"]: value.pop("backend_id",None)
        return value
    f.runtime.status=status
    original=f.runtime.realtime
    def realtime(*args,**kwargs):
        if f.state["silent"]:
            # Only for the stalled-frame test: no valid telemetry is emitted.
            return {"type":"fixture_silence"}
        value=original(*args,**kwargs)
        if f.state["legacy"]: value.pop("backend_id",None)
        return value
    f.runtime.realtime=realtime
    @app.get("/__fixture/info")
    def info():
        return {"fixture":"TOTE_WEB_NO_ROS", "no_ros_runtime":True, "variant":f.map_variant,
                "initial_messages":len(f.initial_messages),"goal_messages":len(f.goal_messages),
                "armed":f.runtime.motion_enabled,"stop_requests":len(f.stop_requests)}
    @app.post("/__fixture/state")
    def state(body:dict):
        assert all(k in f.state for k in body)
        f.state.update(body);f.tick()
        return {"ok":True,"state":f.state}
    app.state.fixture=f
    return app


if __name__=="__main__":
    import uvicorn
    uvicorn.run(create_fixture(),host="127.0.0.1",port=18766,log_level="warning")
