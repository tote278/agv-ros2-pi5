"""Passive odometry/frame/topology observation; never motion accuracy evidence."""
import json,time,math
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from nav_msgs.msg import Odometry
from tf2_msgs.msg import TFMessage
rclpy.init();n=Node('totet_nav_static_observer');data={};pairs=set()
def odom(topic,m):
 data.setdefault(topic,[]).append((m.header.stamp.sec+m.header.stamp.nanosec/1e9,m.header.frame_id,m.child_frame_id,m.pose.pose.position.x,m.pose.pose.position.y))
for topic in ('/odom','/odometry/filtered'):n.create_subscription(Odometry,topic,lambda m,t=topic:odom(t,m),qos_profile_sensor_data)
n.create_subscription(TFMessage,'/tf',lambda m:pairs.update((t.header.frame_id,t.child_frame_id) for t in m.transforms),50)
end=time.monotonic()+6
while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.05)
out={'physical_speed_accuracy':'NOT_VERIFIED','odom':{},'tf_pairs':sorted(pairs),'topology':{}}
for k,values in data.items():
 out['odom'][k]={'samples':len(values),'frames':sorted(set((v[1],v[2]) for v in values)), 'timestamps_increasing':all(b[0]>a[0] for a,b in zip(values,values[1:])), 'max_xy_displacement_m':max(math.hypot(v[3]-values[0][3],v[4]-values[0][4]) for v in values)}
for topic in ('/cmd_vel','/command/control','/command/nav2_raw','/tf'):
 out['topology'][topic]={'publishers':[p.node_name for p in n.get_publishers_info_by_topic(topic)],'subscribers':[p.node_name for p in n.get_subscriptions_info_by_topic(topic)]}
Path(__file__).with_name('static_observation.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));n.destroy_node();rclpy.shutdown()
