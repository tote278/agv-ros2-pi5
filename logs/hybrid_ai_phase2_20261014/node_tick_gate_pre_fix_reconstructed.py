"""Observer-only ROS adapter. It has no velocity publisher or navigation client."""
from collections import deque
import json
import math
import signal
import threading
import time
import numpy as np
import rclpy
from rclpy.duration import Duration
from rclpy.time import Time
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, qos_check_compatible, QoSCompatibility
from sensor_msgs.msg import LaserScan, Imu
from nav_msgs.msg import Odometry, Path, OccupancyGrid
from geometry_msgs.msg import TwistStamped, Point
from diagnostic_msgs.msg import DiagnosticArray
from visualization_msgs.msg import Marker, MarkerArray
from std_srvs.srv import Trigger
from tf2_ros import Buffer, TransformListener
from .interfaces import GuardedNode, ALLOWED, diagnostic
from .sensors import SensorStore, sonar_measurements, finite, planar_yaw
from .geometry import scan_features, geometry_risk
from .models import load_manifest, model_state
from .observations import ModelRunner, rl_observation, gate_model_inputs
from .supervisor import Supervisor


def stamp_seconds(stamp):return stamp.sec+stamp.nanosec*1e-9


def quaternion(q):return [q.x,q.y,q.z,q.w]


class HybridNode(GuardedNode):
    def __init__(self,**kwargs):
        super().__init__('hybrid_observer',**kwargs)
        self.declare_parameter('dashboard_port',8787)
        self.declare_parameter('run_duration_sec',0.)
        self.declare_parameter('dl_manifest','')
        self.declare_parameter('rl_manifest','')
        self.declare_parameter('inference_deadline_sec',.08)
        self.declare_parameter('provenance','LIVE')
        self.provenance=self.get_parameter('provenance').value
        if self.provenance not in ('LIVE','OFFLINE_RECORDED','SYNTHETIC_TEST_ONLY'):
            raise ValueError('INVALID_DATA_PROVENANCE')
        if self.context.get_domain_id()==7 and self.provenance!='LIVE':
            raise ValueError('OFFLINE_FIXTURE_REFUSED_ON_PRODUCTION_DOMAIN')
        self.start_mono=time.monotonic();self.duration=float(self.get_parameter('run_duration_sec').value)
        if not 0<=self.duration<=86400:raise ValueError('INVALID_RUN_DURATION')
        self.store=SensorStore();self.supervisor=Supervisor();self.lock=threading.Lock()
        self._snapshot={'state':'INITIALIZING','motion_permission':False,'provenance':self.provenance,'generated_mono':time.monotonic()}
        self.tf_buffer=Buffer(node=self);self.tf_listener=TransformListener(self.tf_buffer,self,spin_thread=False)
        self.scan_cache=None;self.scan_key=None;self.tf_reason='NO_SCAN';self.tf_valid=False
        self.model_errors={};specs={}
        for kind in ('dl','rl'):
            path=self.get_parameter(kind+'_manifest').value
            if path:
                try:
                    spec=load_manifest(path)
                    if spec.metadata['kind']!=kind:raise ValueError('MANIFEST_KIND_MISMATCH')
                    specs[kind]=spec
                except Exception as error:self.model_errors[kind]=str(error)[:400]
        self.runner=ModelRunner(specs,deadline=float(self.get_parameter('inference_deadline_sec').value))
        self.last_offered={};self.history=deque(maxlen=300);self._resources={};self.resource_at=0.
        self.publishers_ai={topic:self.create_publisher(MarkerArray if topic.endswith('visualization_marker')
            else DiagnosticArray,topic,10) for topic in ALLOWED}
        self.qos=QoSProfile(depth=1,reliability=ReliabilityPolicy.BEST_EFFORT,durability=DurabilityPolicy.VOLATILE)
        self.inputs={'scan':('/scan',LaserScan),'odom':('/odom',Odometry),'imu':('/imu/data_raw',Imu),
                     'plan':('/plan',Path),'nav2_proposal':('/cmd_vel_nav',TwistStamped),
                     'local_costmap':('/local_costmap/costmap',OccupancyGrid)}
        self.subscriptions_ai=[]
        callbacks={'scan':self.scan,'odom':self.odom,'imu':self.imu,'plan':self.plan,
                   'nav2_proposal':self.nav,'local_costmap':self.costmap}
        for name,(topic,typ) in self.inputs.items():
            subscription=self.create_subscription(typ,topic,callbacks[name],self.qos)
            self.subscriptions_ai.append(subscription)
        self.sonar_client=self.create_client(Trigger,'/ultrasonic/status')
        self.rpc=None;self.rpc_sent=0.;self.rpc_timeouts=0
        self.graph_timer=self.create_timer(1.,self.graph_health)
        self.sonar_timer=self.create_timer(.1,self.sonar_poll)
        self.tick_timer=self.create_timer(.2,self.tick)
        self.dashboard=None
        port=int(self.get_parameter('dashboard_port').value)
        if port:
            from .dashboard import Dashboard
            self.dashboard=Dashboard(self.snapshot,port=port).start()
        self.graph_health()

    def snapshot(self):
        with self.lock:return dict(self._snapshot)

    def record(self,name,data,msg,valid=True,reason=''):
        stamp=stamp_seconds(msg.header.stamp);frame=msg.header.frame_id
        self.store.update(name,data,stamp,frame,time.monotonic(),valid,reason,
                          ros_now=self.get_clock().now().nanoseconds*1e-9)

    def scan(self,msg):
        valid=0<len(msg.ranges)<=8192 and bool(msg.header.frame_id)
        self.record('scan',msg if valid else None,msg,valid,'INVALID_SCAN_SIZE_OR_FRAME' if not valid else '')

    def odom(self,msg):
        values=[msg.twist.twist.linear.x,msg.twist.twist.angular.z]
        valid=all(finite(v) for v in values) and msg.header.frame_id=='odom' and msg.child_frame_id=='base_link'
        try:planar_yaw(quaternion(msg.pose.pose.orientation))
        except ValueError:valid=False
        self.record('odom',{'vx':values[0],'wz':values[1]},msg,valid,'INVALID_ODOM_FRAME_OR_VALUE' if not valid else '')

    def imu(self,msg):
        valid=bool(msg.header.frame_id) and finite(msg.angular_velocity.z) and msg.angular_velocity_covariance[0]!=-1
        self.record('imu',msg,msg,valid,'INVALID_IMU_FRAME_OR_GYRO' if not valid else '')

    def plan(self,msg):
        valid=(0<len(msg.poses)<=4096 and bool(msg.header.frame_id) and
            all(p.header.frame_id in ('',msg.header.frame_id) and
                (stamp_seconds(p.header.stamp)==0 or abs(stamp_seconds(p.header.stamp)-stamp_seconds(msg.header.stamp))<=.2)
                for p in msg.poses))
        self.record('plan',msg,msg,valid,'INVALID_PLAN_SIZE_OR_FRAME' if not valid else '')

    def nav(self,msg):
        valid=msg.header.frame_id=='base_link' and all(finite(v) for v in (msg.twist.linear.x,msg.twist.angular.z))
        self.record('nav2_proposal',{'linear':msg.twist.linear.x,'angular':msg.twist.angular.z},msg,valid,
                    'UNVERIFIED_NAV2_FRAME_OR_VALUE' if not valid else '')

    def costmap(self,msg):
        n=msg.info.width*msg.info.height
        valid=0<n<=1000000 and n==len(msg.data) and finite(msg.info.resolution) and msg.info.resolution>0
        summary={'width':msg.info.width,'height':msg.info.height,'resolution_m':msg.info.resolution,
                 'cells':n,'interpretation':'OBSERVED_SUMMARY_NOT_GROUND_TRUTH'}
        self.record('local_costmap',summary,msg,valid,'INVALID_COSTMAP_SHAPE' if not valid else '')

    def graph_health(self):
        for name,(topic,typ) in self.inputs.items():
            # Jazzy _get_info_by_topic applies remapping despite its old docstring.
            endpoints=self.get_publishers_info_by_topic(topic)
            expected=typ.__module__.split('.')[0]+'/msg/'+typ.__name__
            matches=[e for e in endpoints if e.topic_type==expected]
            compatible=bool(matches) and any(qos_check_compatible(e.qos_profile,self.qos)[0]!=QoSCompatibility.ERROR for e in matches)
            self.store.set_graph(name,len(endpoints),bool(matches) if endpoints else True,compatible if endpoints else True)
        count=1 if self.sonar_client.service_is_ready() else 0
        for k in ('left','center','right'):self.store.set_graph('sonar_'+k,count)

    def sonar_poll(self):
        now=time.monotonic()
        if self.rpc is not None:
            if self.rpc.done():
                try:
                    response=self.rpc.result()
                    if not response.success:raise ValueError('SONAR_SERVICE_FAILURE')
                    if len(response.message)>65536:raise ValueError('SONAR_RESPONSE_TOO_LARGE')
                    packet=json.loads(response.message)
                    for name,value in sonar_measurements(packet,now-self.rpc_sent).items():
                        self.store.update('sonar_'+name,value,None,'UNVERIFIED_SONAR_MOUNTING',now,
                            value['valid'],value['reason'],value['age_sec'])
                except Exception as error:
                    for k in ('left','center','right'):
                        self.store.update('sonar_'+k,None,None,'',now,False,str(error)[:300])
                self.rpc=None
            elif now-self.rpc_sent>.3:
                self.sonar_client.remove_pending_request(self.rpc);self.rpc.cancel();self.rpc=None;self.rpc_timeouts+=1
        if self.rpc is None and now-self.rpc_sent>=.5 and self.sonar_client.service_is_ready():
            self.rpc_sent=now;self.rpc=self.sonar_client.call_async(Trigger.Request())

    def transform(self,frame,stamp):
        if not frame:raise ValueError('MISSING_SENSOR_FRAME')
        if frame=='base_link':return 0.,(0.,0.)
        t=self.tf_buffer.lookup_transform('base_link',frame,Time(seconds=stamp),timeout=Duration(seconds=0))
        age=self.get_clock().now().nanoseconds*1e-9-stamp_seconds(t.header.stamp)
        if stamp_seconds(t.header.stamp)!=0 and not -.05<=age<=.5:raise ValueError('STALE_OR_FUTURE_TF')
        yaw=planar_yaw(quaternion(t.transform.rotation));xy=(t.transform.translation.x,t.transform.translation.y)
        if not all(finite(v) for v in xy) or not finite(t.transform.translation.z):raise ValueError('INVALID_TF_TRANSLATION')
        return yaw,xy

    def prepare(self,health):
        self.tf_valid=False;geometry=None;observations={n:s.data for n,s in self.store.samples.items()}
        sample=self.store.samples.get('scan')
        if sample and health['scan']['valid']:
            try:
                if sample.received!=self.scan_key:
                    msg=sample.data;yaw,xy=self.transform(sample.frame,sample.stamp)
                    self.scan_cache=scan_features(msg.ranges,msg.angle_min,msg.angle_increment,msg.range_min,msg.range_max,yaw,xy)
                    self.scan_key=sample.received
                self.tf_valid=True;self.tf_reason='';geometry=geometry_risk(self.scan_cache['points'],self.scan_cache['coverage'])
            except Exception as error:self.tf_reason=str(error)[:300];self.scan_cache=None;self.scan_key=None
        for name in ('imu','plan'):
            if health[name]['valid']:
                sample_aux=self.store.samples[name]
                try:
                    yaw,xy=self.transform(sample_aux.frame,sample_aux.stamp)
                    if name=='imu':observations[name]={'gyro_z':sample_aux.data.angular_velocity.z}
                    else:
                        pp=sample_aux.data.poses
                        # Plan points are transformed at the plan timestamp; choose a
                        # nearby subgoal, never publish/modify Nav2's path or goal.
                        coords=np.array([[p.pose.position.x,p.pose.position.y] for p in pp],dtype=np.float32)
                        if not np.isfinite(coords).all():raise ValueError('INVALID_PLAN_POINTS')
                        c,s=math.cos(yaw),math.sin(yaw)
                        coords=coords@np.array([[c,s],[-s,c]],np.float32)+xy
                        closest=int(np.linalg.norm(coords,axis=1).argmin())
                        ahead=coords[closest:];target=int(np.abs(np.linalg.norm(ahead,axis=1)-.5).argmin())
                        observations[name]={'x':float(ahead[target,0]),'y':float(ahead[target,1])}
                except Exception as error:health[name].update(valid=False,state='INVALID',reason='TF_OR_GEOMETRY: '+str(error)[:200])
        return geometry,observations

    def tick(self):
        started=time.monotonic();ros_now=self.get_clock().now().nanoseconds*1e-9
        try:
            names=(*self.inputs, 'sonar_left','sonar_center','sonar_right')
            health={n:self.store.health(n,now=started,ros_now=ros_now) for n in names}
            geometry,observations=self.prepare(health)
            synced=self.store.synchronized(('scan','odom'),started,ros_now)['valid']
            if self.tf_valid and synced:
                sample=self.store.samples['scan'];age=health['scan']['age_sec']
                # Input receipt is conservative acquisition time, including backlog/header age.
                acquired=started-age
                for kind in self.runner.specs:
                    if self.last_offered.get(kind)==sample.received:continue
                    try:
                        array=(self.scan_cache['features'][None,:] if kind=='dl' else
                            rl_observation(self.scan_cache['features'],observations,health))
                        requirement_ages=[health[n]['age_sec'] for n in self.runner.specs[kind].metadata['required_sensors']]
                        self.runner.offer(kind,array,started-max(requirement_ages),sample.stamp);self.last_offered[kind]=sample.received
                        self.model_errors.pop(kind,None)
                    except (ValueError,KeyError,TypeError) as error:
                        self.model_errors[kind]=str(error)[:300]
            models=self.runner.results()
            for kind in ('dl','rl'):
                if kind not in self.runner.specs:models[kind]={**model_state(None),'reason':self.model_errors.get(kind,'NO_COMPATIBLE_PRETRAINED_MANIFEST')}
                elif kind in self.model_errors:models[kind]={'state':'DEGRADED','valid':False,'reason':self.model_errors[kind]}
            navsample=self.store.samples.get('nav2_proposal');nav=None
            if navsample and health['nav2_proposal']['valid']:
                nav={**navsample.data,'valid':True,'frame':navsample.frame,
                     'received_mono':started-health['nav2_proposal']['age_sec']}
            models=gate_model_inputs(models,
                {k:v.metadata['required_sensors'] for k,v in self.runner.specs.items()},health)
            evaluated=time.monotonic()
            elapsed=evaluated-started
            for h in health.values():
                if h.get('valid') and h.get('age_sec') is not None:
                    h['age_sec']+=elapsed;h['header_age_sec']+=elapsed
                    if h['age_sec']>self.store.max_age:h.update(valid=False,state='STALE',reason='AGE_EXCEEDED_DURING_TICK')
            snap=self.supervisor.evaluate(health,self.tf_valid,models,evaluated,synced,geometry,nav)
            metrics=self.runner.metrics();metrics.update(sensor_replaced=self.store.replaced,sonar_rpc_timeouts=self.rpc_timeouts,
                ros_callback_tick_ms=(time.monotonic()-started)*1000,deadline_budget_ms=200.)
            if started-self.resource_at>=1:
                from .tools import resource_snapshot
                self._resources=resource_snapshot();self.resource_at=started
            self.history.append({'monotonic':started,'tick_ms':metrics['ros_callback_tick_ms'],
                'dl_ms':models.get('dl',{}).get('latency_ms'),'rl_ms':models.get('rl',{}).get('latency_ms')})
            snap.update(provenance=self.provenance,generated_mono=time.monotonic(),metrics=metrics,resources=self._resources,
                        tf_reason=self.tf_reason,history=list(self.history),
                        scan_points=self.scan_cache['points'][::max(1,len(self.scan_cache['points'])//720)].tolist() if self.tf_valid else [])
        except Exception as error:
            snap={'state':'DEGRADED','reasons':['OBSERVER_FAILURE: '+str(error)[:400]],'motion_permission':False,
                  'provenance':self.provenance,'generated_mono':time.monotonic(),'sensors':{},'models':{},'tf_valid':False,'scan_points':[]}
        with self.lock:self._snapshot=snap
        payloads={'status':{'state':snap['state'],'motion_permission':False,'provenance':self.provenance,'reasons':snap.get('reasons',[])},
            'sensor_health':snap.get('sensors',{}),'model_health':snap.get('models',{}),
            'dl/risk':snap.get('models',{}).get('dl',model_state(None)),
            'rl/proposal':snap.get('models',{}).get('rl',model_state(None)),
            'supervisor':{k:snap.get(k) for k in ('state','fallback','disagreement','geometry','motion_permission')},
            'metrics':snap.get('metrics',{})}
        for name,payload in payloads.items():self.publishers_ai['/ai/'+name].publish(diagnostic(name,payload,ros_now))
        marker=Marker();marker.header.frame_id='base_link';marker.header.stamp=self.get_clock().now().to_msg()
        marker.ns='observed_scan';marker.id=0;marker.type=Marker.POINTS;marker.action=Marker.ADD if self.tf_valid else Marker.DELETE
        marker.pose.orientation.w=1.;marker.scale.x=marker.scale.y=.015
        marker.color.g=1.;marker.color.a=.7;marker.lifetime=Duration(seconds=.5).to_msg()
        marker.points=[Point(x=float(p[0]),y=float(p[1]),z=0.) for p in snap.get('scan_points',[])]
        self.publishers_ai['/ai/visualization_marker'].publish(MarkerArray(markers=[marker]))

    def destroy_node(self):
        if getattr(self,'rpc',None) is not None:self.rpc.cancel()
        if getattr(self,'dashboard',None):self.dashboard.close()
        if getattr(self,'runner',None):self.runner.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args);node=None;stopping=False
    def stop_handler(*_args):
        nonlocal stopping
        stopping=True
    previous=signal.signal(signal.SIGTERM,stop_handler)
    try:
        node=HybridNode()
        while rclpy.ok() and not stopping and (not node.duration or time.monotonic()-node.start_mono<node.duration):
            rclpy.spin_once(node,timeout_sec=.05)
    except KeyboardInterrupt:pass
    finally:
        if node is not None:node.destroy_node()
        if rclpy.ok():rclpy.shutdown()
        signal.signal(signal.SIGTERM,previous)


if __name__=='__main__':main()
