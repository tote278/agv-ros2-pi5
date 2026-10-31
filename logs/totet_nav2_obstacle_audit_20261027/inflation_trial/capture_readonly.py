"""Read-only parameter clients and topic subscribers; no control publishers."""
import json,time,hashlib,urllib.request,os
from pathlib import Path
import rclpy
from rcl_interfaces.srv import ListParameters,GetParameters
from rosidl_runtime_py.convert import message_to_ordereddict
from nav_msgs.msg import OccupancyGrid
from sensor_msgs.msg import LaserScan
from rclpy.qos import qos_profile_sensor_data
OUT=Path(__file__).parent
rclpy.init(); n=rclpy.create_node('totet_inflation_readonly_audit',enable_rosout=False,start_parameter_services=False)
def call(typ,path,req):
 c=n.create_client(typ,path)
 if not c.wait_for_service(timeout_sec=1):return None
 f=c.call_async(req);rclpy.spin_until_future_complete(n,f,timeout_sec=3)
 return f.result() if f.done() else None
r={'time_unix':time.time(),'parameters':{},'routing':{},'nodes':[],'processes':[],'http':{}}
for node in ['controller_server','planner_server','bt_navigator','local_costmap/local_costmap','global_costmap/global_costmap','velocity_smoother','map_server','amcl']:
 req=ListParameters.Request();req.depth=0;resp=call(ListParameters,'/'+node+'/list_parameters',req)
 if resp:
  req2=GetParameters.Request();req2.names=resp.result.names;v=call(GetParameters,'/'+node+'/get_parameters',req2)
  if v:r['parameters'][node]={k:message_to_ordereddict(x) for k,x in zip(req2.names,v.values)}
for topic in ['/cmd_vel','/cmd_vel_nav','/command/nav2_raw','/goal_pose','/navigation/rviz_goal_admitted','/initialpose']:
 r['routing'][topic]={side:[{'node':x.node_name,'namespace':x.node_namespace} for x in fn(topic)] for side,fn in [('publishers',n.get_publishers_info_by_topic),('subscribers',n.get_subscriptions_info_by_topic)]}
r['nodes']=n.get_node_names_and_namespaces()
for p in Path('/proc').glob('[0-9]*'):
 try:
  argv=(p/'cmdline').read_bytes().decode().split('\0')
  if any(s in ' '.join(argv) for s in ['/opt/ros/jazzy/lib/','totet_command_arbiter','cmd_vel_usb','agv_mobile_api:app','totet_nav2_command_input']):
   if argv and not any(x in argv[0] for x in ['bash','timeout']):r['processes'].append({'pid':int(p.name),'argv':argv})
 except (OSError,UnicodeError):pass
# Do not persist arbitrary auth payloads: redact secrets recursively.
def clean(x):
 if isinstance(x,dict):return {k:clean(v) for k,v in x.items() if not any(s in k.lower() for s in ['token','signature','secret','pin','receipt'])}
 if isinstance(x,list):return [clean(v) for v in x]
 return x
for path in ['health','status','nav/status','control/state']:
 try:
  with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/'+path,timeout=4) as f:r['http'][path]=clean(json.load(f))
 except Exception as e:r['http'][path]={'error':str(e)}
received={}
counts={}
stamps={}
from nav_msgs.msg import Odometry, Path as RosPath
from geometry_msgs.msg import Twist
from tf2_ros import Buffer,TransformListener
buf=Buffer(); listener=TransformListener(buf,n,spin_thread=False)
def cb(topic,msg):
 counts[topic]=counts.get(topic,0)+1
 stamps.setdefault(topic,[]).append(time.time())
 received[topic]=message_to_ordereddict(msg)
subs=[n.create_subscription(OccupancyGrid,t,lambda m,t=t:cb(t,m),qos_profile_sensor_data) for t in ['/local_costmap/costmap','/global_costmap/costmap']]
subs.append(n.create_subscription(LaserScan,'/scan',lambda m:cb('/scan',m),qos_profile_sensor_data))
for t in ['/odom','/odometry/filtered']:
 subs.append(n.create_subscription(Odometry,t,lambda m,t=t:cb(t,m),qos_profile_sensor_data))
for t in ['/cmd_vel','/cmd_vel_nav','/command/nav2_raw']:
 subs.append(n.create_subscription(Twist,t,lambda m,t=t:cb(t,m),qos_profile_sensor_data))
for t in ['/plan','/local_plan']:
 subs.append(n.create_subscription(RosPath,t,lambda m,t=t:cb(t,m),qos_profile_sensor_data))
end=time.monotonic()+8
while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.1)
r['sample_counts']=counts; r['sample_receive_times']=stamps; r['tf']={}
for target,source in [('map','base_link'),('map','laser'),('odom','laser')]:
 try:r['tf'][target+'<-'+source]=message_to_ordereddict(buf.lookup_transform(target,source,rclpy.time.Time()))
 except Exception as e:r['tf'][target+'<-'+source]={'error':str(e)}
r['sample_end_unix']=time.time()
(OUT/'live_baseline.json').write_text(json.dumps(r,indent=2));(OUT/'costmap_scan_snapshot.json').write_text(json.dumps(received))
print(json.dumps({'nodes':len(r['nodes']),'parameter_nodes':list(r['parameters']),'snapshots':list(received),'health':r['http']['health'],'nav':r['http']['nav/status']},default=str)[:6500])
n.destroy_node();rclpy.shutdown()
