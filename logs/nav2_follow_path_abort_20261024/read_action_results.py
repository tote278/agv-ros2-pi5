"""Read-only status/result queries. Never sends or cancels any Goal."""
import json,time
from pathlib import Path
import rclpy
from action_msgs.msg import GoalStatusArray
from nav2_msgs.action import FollowPath,NavigateToPose
from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy
rclpy.init();n=rclpy.create_node('totet_abort_result_readonly')
q=QoSProfile(depth=10,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.TRANSIENT_LOCAL)
seen={};subs=[]
for name in ['follow_path','navigate_to_pose']:
 subs.append(n.create_subscription(GoalStatusArray,'/'+name+'/_action/status',lambda m,name=name:seen.update({name:[{'uuid':[int(x) for x in v.goal_info.goal_id.uuid],'status':v.status,'stamp':v.goal_info.stamp.sec+v.goal_info.stamp.nanosec*1e-9} for v in m.status_list]}),q))
end=time.monotonic()+3
while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.1)
results=[]
for name,typ in [('follow_path',FollowPath),('navigate_to_pose',NavigateToPose)]:
 client=n.create_client(typ.Impl.GetResultService,'/'+name+'/_action/get_result')
 for status in seen.get(name,[]):
  req=typ.Impl.GetResultService.Request();req.goal_id.uuid=status['uuid']
  f=client.call_async(req);rclpy.spin_until_future_complete(n,f,timeout_sec=2.)
  if f.done():
   v=f.result();result={'name':name,**status,'result_status':v.status,'error_code':getattr(v.result,'error_code',None),'error_msg':getattr(v.result,'error_msg',None)}
   results.append(result)
constants={k:getattr(FollowPath.Result,k) for k in dir(FollowPath.Result) if k.isupper() and not k.startswith('_') and isinstance(getattr(FollowPath.Result,k),int)}
d={'status_arrays':seen,'results':results,'FollowPath_constants':constants,'provenance':'READ_ONLY_RESULT_QUERY_NO_GOAL'}
Path('logs/nav2_follow_path_abort_20261024/action_results.json').write_text(json.dumps(d,indent=2));print(json.dumps(d,indent=2));n.destroy_node();rclpy.shutdown()
