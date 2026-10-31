"""LIVE_ROS read-only observer. No command publishers, serial, ARM or approvals."""
import argparse,json,time,datetime
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data,QoSProfile,ReliabilityPolicy,DurabilityPolicy
from std_msgs.msg import Float32,String
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan,Imu
from nav_msgs.msg import Odometry,OccupancyGrid
from tf2_msgs.msg import TFMessage
from std_srvs.srv import Trigger
from rcl_interfaces.srv import GetParameters

p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=25);p.add_argument('--output',default='logs/ultrasonic_live_20261016');args=p.parse_args()
out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
rclpy.init();node=Node('totet_ultrasonic_stationary_observer')
start=time.monotonic();counts={};latest={};first={};last={};raw={};guards=[];mux={};nonzero=[];tf={};subs=[];parameters={};pending=None;sent=0.
f=(out/'samples.jsonl').open('w')
def event(topic,value):
 now=time.monotonic();counts[topic]=counts.get(topic,0)+1;first.setdefault(topic,now);last[topic]=now;latest[topic]=value
 f.write(json.dumps({'monotonic':now,'elapsed_sec':now-start,'topic':topic,'value':value},allow_nan=False)+'\n')
def scalar(topic):
 def got(msg):
  value=float(msg.data);raw[topic]={'raw_mm':value,'received_mono':time.monotonic()};event(topic,{'raw_mm':value})
 return got
for name in ('left','center','right'):
 t='/ultrasonic_'+name;subs.append(node.create_subscription(Float32,t,scalar(t),qos_profile_sensor_data))
def stamp(msg):return msg.header.stamp.sec+msg.header.stamp.nanosec/1e9
def sensor(t):
 def got(msg):
  value={'stamp':stamp(msg),'frame':msg.header.frame_id}
  if isinstance(msg,LaserScan):value['beams']=len(msg.ranges)
  if isinstance(msg,OccupancyGrid):value.update(width=msg.info.width,height=msg.info.height)
  event(t,value)
 return got
for t,typ in [('/odom',Odometry),('/odometry/filtered',Odometry),('/imu/data_raw',Imu),('/scan',LaserScan),('/scan_filtered',LaserScan)]:
 subs.append(node.create_subscription(typ,t,sensor(t),qos_profile_sensor_data))
mapq=QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.TRANSIENT_LOCAL)
subs.append(node.create_subscription(OccupancyGrid,'/map',sensor('/map'),mapq))
def got_tf(msg):
 for t in msg.transforms:tf[t.header.frame_id+'->'+t.child_frame_id]={'received_mono':time.monotonic(),'stamp':stamp(t)}
subs.append(node.create_subscription(TFMessage,'/tf',got_tf,qos_profile_sensor_data))
subs.append(node.create_subscription(TFMessage,'/tf_static',got_tf,mapq))
def got_cmd(msg):
 v=[msg.linear.x,msg.angular.z];event('/cmd_vel',v)
 if any(v):nonzero.append({'elapsed_sec':time.monotonic()-start,'value':v})
subs.append(node.create_subscription(Twist,'/cmd_vel',got_cmd,qos_profile_sensor_data))
def got_mux(msg):
 global mux
 try:mux=json.loads(msg.data)
 except (ValueError,TypeError):return
 counts['/command/status']=counts.get('/command/status',0)+1
subs.append(node.create_subscription(String,'/command/status',got_mux,qos_profile_sensor_data))
client=node.create_client(Trigger,'/ultrasonic/status');pc=node.create_client(GetParameters,'/cmd_vel_usb/get_parameters');pf=None
try:
 while time.monotonic()-start<args.seconds:
  rclpy.spin_once(node,timeout_sec=.04);now=time.monotonic()
  if pending is not None:
   if pending.done():
    try:
     response=pending.result()
     if response.success:
      g=json.loads(response.message);guards.append(g);event('/ultrasonic/status',g)
    except (ValueError,AttributeError,RuntimeError):pass
    pending=None
   elif now-sent>1:pending.cancel();pending=None
  if pending is None and now-sent>=.2 and client.service_is_ready():pending=client.call_async(Trigger.Request());sent=now
  if not parameters and pf is None and pc.service_is_ready():
   req=GetParameters.Request();req.names=['port','publish_odom_tf','require_command_arbiter','ultrasonic_hardware_verified','commissioning_key_path','commissioning_certificate_path','motion_certificate_path'];pf=pc.call_async(req)
  if pf is not None and pf.done():
   response=pf.result()
   for name,v in zip(req.names,response.values):parameters[name]=v.bool_value if v.type==1 else v.string_value if v.type==4 else v.integer_value
   pf=None
 now=time.monotonic()
 topics=['/cmd_vel','/ultrasonic_left','/ultrasonic_center','/ultrasonic_right','/odom','/odometry/filtered','/scan','/scan_filtered','/map','/tf','/tf_static']
 owners={t:[e.node_namespace.rstrip('/')+'/'+e.node_name for e in node.get_publishers_info_by_topic(t)] for t in topics}
 summary={'data_mode':'LIVE_ROS','host_boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'observed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'duration_sec':now-start,'counts':counts,'last_receive_age_sec':{t:now-v for t,v in last.items()},'rates_hz':{t:(counts[t]-1)/(last[t]-first[t]) if counts[t]>1 and last[t]>first[t] else None for t in last},'raw_latest':{t:{'raw_mm':x['raw_mm'],'receive_age_sec':now-x['received_mono']} for t,x in raw.items()},'publisher_owners':owners,'tf':{t:{'receive_age_sec':now-x['received_mono'],'stamp':x['stamp']} for t,x in tf.items()},'nonzero_observed':nonzero,'mux_latest':mux,'guard_latest':guards[-1] if guards else None,'guard_sample_count':len(guards),'bridge_parameters':parameters,'motion_permission_granted':False,'commissioning_requested':False}
 (out/'runtime_live.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'counts':counts,'guard_samples':len(guards),'nonzero_observed':len(nonzero),'raw_latest':summary['raw_latest']},ensure_ascii=False))
finally:
 f.close();node.destroy_node();rclpy.shutdown()
