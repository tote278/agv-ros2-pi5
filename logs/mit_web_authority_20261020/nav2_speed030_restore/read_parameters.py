import rclpy,json
from rcl_interfaces.srv import GetParameters
from rclpy.parameter import parameter_value_to_python
from pathlib import Path
rclpy.init();n=rclpy.create_node('totet_speed_restore_readonly')
o={}
for node,keys in {'controller_server':['FollowPath.max_vel_x','FollowPath.max_speed_xy','FollowPath.max_vel_theta','FollowPath.acc_lim_x','FollowPath.acc_lim_theta','FollowPath.decel_lim_x','FollowPath.decel_lim_theta'],'velocity_smoother':['max_velocity','min_velocity','max_accel','max_decel','velocity_timeout'],'local_costmap/local_costmap':['plugins','resolution','footprint'],'global_costmap/global_costmap':['plugins','resolution']}.items():
 c=n.create_client(GetParameters,'/'+node+'/get_parameters')
 if not c.wait_for_service(timeout_sec=3):o[node]={'error':'service unavailable'};continue
 q=GetParameters.Request();q.names=keys;f=c.call_async(q);rclpy.spin_until_future_complete(n,f,timeout_sec=4)
 o[node]=dict(zip(keys,map(parameter_value_to_python,f.result().values))) if f.done() and f.result() else {'error':'timeout'}
for topic in ['/cmd_vel','/command/control']:
 o[topic]={'publishers':[x.node_name for x in n.get_publishers_info_by_topic(topic)],'subscribers':[x.node_name for x in n.get_subscriptions_info_by_topic(topic)]}
Path('logs/mit_web_authority_20261020/nav2_speed030_restore/live_parameters_topology.json').write_text(json.dumps(o,indent=2));print(json.dumps(o,indent=2));n.destroy_node();rclpy.shutdown()
