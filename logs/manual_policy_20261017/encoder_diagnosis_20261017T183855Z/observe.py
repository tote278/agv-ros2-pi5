"""Passive ROS-only evidence. No control publishers, service calls or serial access."""
import json,time,urllib.request
from pathlib import Path
from datetime import datetime,timezone
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32,Float32,Bool,String
from rcl_interfaces.msg import Log
out=Path(__file__).parent
start=time.monotonic();events=[]
rclpy.init();n=Node('totet_encoder_diagnosis_observer',enable_rosout=False,start_parameter_services=False)
def record(topic,value):
 events.append({'t_mono':time.monotonic(),'utc':datetime.now(timezone.utc).isoformat(),'topic':topic,'value':value})
for topic,kind in [('/encoder_left_raw',Int32),('/encoder_right_raw',Int32),('/wheel_rpm_left',Float32),('/wheel_rpm_right',Float32),('/motor_pwm_left',Int32),('/motor_pwm_right',Int32),('/esp32_safety',Bool)]:
 n.create_subscription(kind,topic,lambda msg,t=topic:record(t,msg.data),20)
def log(msg):
 if msg.name=='cmd_vel_usb': record('/rosout',{'level':msg.level,'msg':msg.msg,'stamp':{'sec':msg.stamp.sec,'nanosec':msg.stamp.nanosec}})
n.create_subscription(Log,'/rosout',log,50)
def safety(msg):
 try:record('/robot/safety_status',json.loads(msg.data))
 except ValueError:record('/robot/safety_status','INVALID_JSON')
n.create_subscription(String,'/robot/safety_status',safety,1)
try:
 with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=5) as f: (out/'api_before.json').write_bytes(f.read())
 while time.monotonic()-start<35: rclpy.spin_once(n,timeout_sec=.01)
 with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=5) as f: (out/'api_after.json').write_bytes(f.read())
finally:
 n.destroy_node();rclpy.shutdown()
 with (out/'live_events.jsonl').open('x') as f:
  for row in events:f.write(json.dumps(row)+'\n')
 print('Read-only events:',len(events),'duration:',time.monotonic()-start)
