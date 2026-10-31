"""LIVE_ROS passive stationary evidence, no publishers/serial/ARM/encoder access."""
import argparse,json,time,urllib.request
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from std_srvs.srv import Trigger
from nav_msgs.msg import OccupancyGrid
from sensor_msgs.msg import LaserScan
from tf2_msgs.msg import TFMessage

p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=12);p.add_argument('--out',required=True);args=p.parse_args()
rclpy.init();n=Node('totet_stationary_migration_observer')
assert n.context.get_domain_id()==7
state={'data_mode':'LIVE_ROS','started_unix':time.time(),'commands':0,'nonzero':[],'phases':[],
       'scan_messages':0,'map_messages':0,'tf':{},'guard_samples':0,'guard':None,'status':None}
last=None;pending=None;sent_at=0.

def command(m):
    values=[m.linear.x,m.linear.y,m.linear.z,m.angular.x,m.angular.y,m.angular.z]
    state['commands']+=1
    if any(v!=0 for v in values) and len(state['nonzero'])<10:state['nonzero'].append({'at':time.time(),'value':values})

def status(m):
    global last
    try:d=json.loads(m.data)
    except Exception:return
    state['status']=d
    sig=tuple(d.get(k) for k in ('phase','active_source','requested_source','armed','generation'))
    if sig!=last and len(state['phases'])<128:
        state['phases'].append({'at':time.time(),**{k:d.get(k) for k in ('phase','active_source','requested_source','armed','reason','generation')}});last=sig

def scan(m):
    state['scan_messages']+=1;state['scan']={'frame':m.header.frame_id,'beams':len(m.ranges),'stamp':m.header.stamp.sec+m.header.stamp.nanosec*1e-9}

def map_cb(m):
    state['map_messages']+=1;state['map']={'frame':m.header.frame_id,'width':m.info.width,'height':m.info.height,'resolution':m.info.resolution}

def tf_cb(m):
    for t in m.transforms:
        key=t.header.frame_id+'->'+t.child_frame_id
        if len(state['tf'])<20 or key in state['tf']:state['tf'][key]={'stamp':t.header.stamp.sec+t.header.stamp.nanosec*1e-9}

n.create_subscription(Twist,'/cmd_vel',command,1);n.create_subscription(String,'/command/status',status,1)
n.create_subscription(LaserScan,'/scan_filtered',scan,QoSProfile(depth=1,reliability=ReliabilityPolicy.BEST_EFFORT))
n.create_subscription(OccupancyGrid,'/map',map_cb,QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.TRANSIENT_LOCAL))
n.create_subscription(TFMessage,'/tf',tf_cb,10)
client=n.create_client(Trigger,'/ultrasonic/status')

def poll():
    global pending,sent_at
    if pending:
        if time.monotonic()-sent_at>.5:pending.cancel();pending=None
        else:return
    if not client.service_is_ready():return
    pending=client.call_async(Trigger.Request());sent_at=time.monotonic()
    def done(f):
        global pending
        if f is not pending:return
        pending=None
        try:
            result=f.result()
            if result.success:
                g=json.loads(result.message);state['guard_samples']+=1
                state['guard']={k:g.get(k) for k in ('blocked','latched','hardware_verified','measurement_age_verified','commissioning','stop_transaction','command_boundary','channels','reason','reasons','uart')}
        except Exception:pass
    pending.add_done_callback(done)
n.create_timer(.15,poll)
try:
    until=time.monotonic()+args.seconds
    while time.monotonic()<until:rclpy.spin_once(n,timeout_sec=.05)
    topics=['/cmd_vel','/command/input/web','/command/input/keyboard','/command/input/nav2','/command/control']
    state['publishers']={t:[e.node_namespace.rstrip('/')+'/'+e.node_name for e in n.get_publishers_info_by_topic(t)] for t in topics}
    state['nodes']=n.get_node_names()
    for url in ('status','control/state'):
        try:
            d=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/'+url,timeout=3))
            state['api_'+url.replace('/','_')]={k:d.get(k) for k in ('armed','commands_enabled','mock','mode','pose','map','safety_stop','safety_available','health','rates','tf_health','control')}
        except Exception as e:state['api_error']=type(e).__name__
    state['completed_unix']=time.time();Path(args.out).write_text(json.dumps(state,indent=2,allow_nan=False))
    print(json.dumps({k:state.get(k) for k in ('commands','nonzero','scan_messages','map_messages','guard_samples','publishers')}))
finally:n.destroy_node();rclpy.shutdown()
