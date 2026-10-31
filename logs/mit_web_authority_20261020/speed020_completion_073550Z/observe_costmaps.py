"""Passive current costmap samples; not obstacle stopping acceptance."""
import rclpy,time,json
from rclpy.node import Node
from nav_msgs.msg import OccupancyGrid
from rclpy.qos import qos_profile_sensor_data
from pathlib import Path
rclpy.init();n=Node('totet_costmap_readonly');samples={}
def receive(topic,m):samples[topic]={'frame':m.header.frame_id,'width':m.info.width,'height':m.info.height,'resolution':m.info.resolution,'occupied_cells':sum(v>=65 for v in m.data),'unknown_cells':sum(v<0 for v in m.data),'stamp':m.header.stamp.sec+m.header.stamp.nanosec/1e9,'received':time.monotonic()}
for topic in ('/global_costmap/costmap','/local_costmap/costmap'):n.create_subscription(OccupancyGrid,topic,lambda m,t=topic:receive(t,m),qos_profile_sensor_data)
end=time.monotonic()+4
while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.05)
for v in samples.values():v['arrival_age_sec']=time.monotonic()-v.pop('received')
out={'samples':samples,'obstacle_handling_under_load':'NOT_VERIFIED','automatic_recovery_executed':'NO_GOAL_SENT'}
Path(__file__).with_name('costmap_readonly.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));n.destroy_node();rclpy.shutdown()
