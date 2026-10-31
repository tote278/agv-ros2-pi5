import json,time
from pathlib import Path
import rclpy
from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
from nav_msgs.msg import OccupancyGrid
from std_msgs.msg import String
rclpy.init();n=rclpy.create_node('totet_restore_readonly_check')
data={};counts={}
def save(topic,msg):
 counts[topic]=counts.get(topic,0)+1
 if topic=='/map': data[topic]={'width':msg.info.width,'height':msg.info.height,'resolution':msg.info.resolution,'cells':len(msg.data)}
 else:
  try:data[topic]=json.loads(msg.data)
  except Exception:data[topic]={'invalid_json':True}
mapq=QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.TRANSIENT_LOCAL)
subs=[n.create_subscription(OccupancyGrid,'/map',lambda m:save('/map',m),mapq)]
for t in ['/command/status']:
 subs.append(n.create_subscription(String,t,lambda m,t=t:save(t,m),10))
deadline=time.monotonic()+6
while time.monotonic()<deadline:rclpy.spin_once(n,timeout_sec=.1)
graph={}
for t in ['/cmd_vel','/tf','/tf_static','/scan','/scan_filtered','/odom','/odometry/filtered','/map']:
 graph[t]={'publishers':[{'node':i.node_name,'namespace':i.node_namespace} for i in n.get_publishers_info_by_topic(t)],'subscribers':[{'node':i.node_name,'namespace':i.node_namespace} for i in n.get_subscriptions_info_by_topic(t)]}
result={'data':data,'counts':counts,'graph':graph,'nodes':n.get_node_names()}
Path(__file__).with_name('readonly_probe.json').write_text(json.dumps(result,indent=2))
print('map',data.get('/map'));print('cmd_vel',graph['/cmd_vel']);print('nodes',result['nodes'])
n.destroy_node();rclpy.shutdown()
