"""LIVE_ROS passive source/STOP trace. Never publishes or accesses encoder/serial."""
import sys,json,time
from pathlib import Path
import rclpy
from rclpy.node import Node
from std_msgs.msg import String,Bool
from std_srvs.srv import Trigger
from geometry_msgs.msg import Twist
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/totet_command_arbiter'))
from totet_command_arbiter.protocol import decode_control,private_key
base=Path(__file__).resolve().parent/'reboot_resume';key=private_key('/home/nhomtote/.config/totet/command_arbiter.key')
rclpy.init();n=Node('totet_live_source_trace_reboot');assert n.context.get_domain_id()==7
state={'data_mode':'LIVE_ROS','events':[],'commands':0,'nonzero':[]};last_status=None;last_guard=None;pending=None

def save():
    (base/'source_trace_live.json').write_text(json.dumps(state,indent=2))

def event(kind,**fields):
    if len(state['events'])<1500:state['events'].append({'at':time.time(),'kind':kind,**fields})

def control(m):
    d=decode_control(m.data,key,time.time())
    if d:event('control',action=d['action'],source=d['source'],sequence=d['sequence'],generation=d['generation'],epoch_nonce=d['context'].get('epoch_nonce'),armed=d['armed'],valid_signature=True)
    else:event('invalid_control')

def status(m):
    global last_status
    d=json.loads(m.data);sig=tuple(d.get(k) for k in ('phase','active_source','requested_source','armed','generation'))
    if sig!=last_status:event('status',**{k:d.get(k) for k in ('phase','active_source','requested_source','armed','reason','generation')});last_status=sig;save()

def command(m):
    state['commands']+=1
    if any(v!=0 for v in (m.linear.x,m.linear.y,m.linear.z,m.angular.x,m.angular.y,m.angular.z)):state['nonzero'].append(time.time())

n.create_subscription(String,'/command/control',control,1);n.create_subscription(String,'/command/status',status,1)
n.create_subscription(Bool,'/command/stop',lambda m:event('priority_stop',value=m.data),1);n.create_subscription(Twist,'/cmd_vel',command,1)
client=n.create_client(Trigger,'/ultrasonic/status')
def poll():
    global pending
    if pending or not client.service_is_ready():return
    pending=client.call_async(Trigger.Request())
    def done(f):
        global pending,last_guard
        pending=None
        try:
            g=json.loads(f.result().message);c=g.get('commissioning',{}).get('context',{});tx=g.get('stop_transaction',{})
            sig=(c.get('epoch_nonce'),tx.get('stationary_verified'))
            if sig!=last_guard:
                event('guard',epoch_nonce=sig[0],stationary=sig[1],stop_ack_mono=tx.get('last_stop_ack_mono'),channels={k:v.get('state') for k,v in g.get('channels',{}).items()});last_guard=sig;save()
        except Exception:pass
    pending.add_done_callback(done)
n.create_timer(.15,poll);n.create_timer(1.,save)
try:
    until=time.monotonic()+300
    while time.monotonic()<until:rclpy.spin_once(n,timeout_sec=.05)
finally:save();n.destroy_node();rclpy.shutdown()
