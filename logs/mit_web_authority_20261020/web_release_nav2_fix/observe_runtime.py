"""Read-only ROS graph/status observation. No publisher, ARM, Goal or serial."""
import json,time,datetime,asyncio,urllib.request,hashlib,subprocess
from pathlib import Path
import rclpy
from std_msgs.msg import String
P=Path(__file__).parent
rclpy.init();node=rclpy.create_node('totet_web_lease_readonly_trace');rows=[];last={}
def callback(msg):
 d=json.loads(msg.data);row={'at_mono':time.monotonic(),'phase':d.get('phase'),'source':d.get('active_source'),'lease_id':d.get('lease_id'),'generation':d.get('generation'),'reason':d.get('reason'),'armed':d.get('armed'),'output':d.get('last_output')}
 identity={k:v for k,v in row.items() if k!='at_mono'}
 if identity!=last:
  last.clear();last.update(identity);rows.append(row)
sub=node.create_subscription(String,'/command/status',callback,20)
end=time.monotonic()+20;api_rows=[];next_api=0
while time.monotonic()<end:
 rclpy.spin_once(node,timeout_sec=.05)
 if time.monotonic()>=next_api:
  next_api=time.monotonic()+1
  try:
   s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=1))
   control=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/control/state',timeout=1))
   api_rows.append({'at_mono':time.monotonic(),'command_epoch':control.get('command_epoch'),'web_authority':control.get('web_authority'),'ros_ready':s['ros_ready'],'armed':s['control']['armed'],'stop':s['robot_safety']['status'].get('stop_transaction')})
  except Exception as error:api_rows.append({'error':str(error)})
graph={topic:{'pub':[x.node_name for x in node.get_publishers_info_by_topic(topic)],'sub':[x.node_name for x in node.get_subscriptions_info_by_topic(topic)]} for topic in ('/cmd_vel','/command/control','/command/nav2_raw')}
assert graph['/cmd_vel']['pub']==['totet_command_arbiter'] and graph['/cmd_vel']['sub']==['cmd_vel_usb'] and graph['/command/control']['pub']==['agv_mobile_api']
(P/'live_trace.json').write_text(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'ros_transitions':rows,'api':api_rows,'graph':graph,'operator_pin':'NOT_READ_OR_IMPERSONATED'},indent=2))
s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=2));health=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/health',timeout=2))
assert s['ros_ready'] and not s['mock']
(P/'runtime_final.json').write_text(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':s,'health':health,'graph':graph,'owners':subprocess.getoutput('fuser /dev/ttyUSB0 /dev/ttyUSB1'),'api':subprocess.getoutput('systemctl show agv-mobile-api.service -p MainPID')},indent=2))
print(json.dumps({'ros_transitions':rows,'ros_ready':s['ros_ready'],'nav_ready':s['navigation_ready'],'amcl':s['localization_state'],'armed':s['control']['armed'],'source':s['control']['command_mux'].get('active_source'),'graph':graph},indent=2));node.destroy_node();rclpy.shutdown()
