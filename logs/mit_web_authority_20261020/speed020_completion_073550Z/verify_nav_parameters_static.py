"""Real ROS services; write BACK IDENTICAL .10 values only, no motion interface."""
import rclpy,json,time
from rclpy.node import Node
from rclpy.parameter import Parameter
from rcl_interfaces.srv import GetParameters,SetParameters
from pathlib import Path
rclpy.init();node=Node('totet_nav_parameter_static_verify');out={}
def call(kind,path,req):
 c=node.create_client(kind,path)
 assert c.wait_for_service(timeout_sec=2),path
 f=c.call_async(req);rclpy.spin_until_future_complete(node,f,timeout_sec=2);assert f.done(),path
 result=f.result();node.destroy_client(c);return result
try:
 for name,keys,expected in [('controller_server',['FollowPath.max_vel_x','FollowPath.max_speed_xy'],[.10,.10]),('velocity_smoother',['max_velocity'],[[.10,0.,.30]])]:
  q=GetParameters.Request();q.names=keys;before=call(GetParameters,'/'+name+'/get_parameters',q)
  vals=[v.double_value if v.type==3 else list(v.double_array_value) if v.type==8 else None for v in before.values]
  assert vals==expected,('Unexpected active limits; do not alter',name,vals)
  req=SetParameters.Request();req.parameters=[Parameter(k,value=v).to_parameter_msg() for k,v in zip(keys,vals)]
  result=call(SetParameters,'/'+name+'/set_parameters',req);assert len(result.results)==len(keys) and all(x.successful for x in result.results),(name,result)
  after=call(GetParameters,'/'+name+'/get_parameters',q);new=[v.double_value if v.type==3 else list(v.double_array_value) for v in after.values];assert new==vals
  out[name]={'get_set_same_get':'PASS','values':new,'speed_020_activated':False}
 print(json.dumps(out,indent=2));Path(__file__).with_name('real_nav_parameter_check.json').write_text(json.dumps(out,indent=2))
finally:node.destroy_node();rclpy.shutdown()
