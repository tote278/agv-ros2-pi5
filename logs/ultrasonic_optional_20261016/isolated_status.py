"""SYNTHETIC_TEST_ONLY: domain181/loopback; fake serial, no motor/approvals."""
import json,time,os
from pathlib import Path
from types import SimpleNamespace as NS
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from std_srvs.srv import Trigger
from pi_esp32_bridge.cmd_vel_uart import CmdVelUART
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from totet_command_arbiter.node import CommandArbiter
assert os.environ.get('ROS_DOMAIN_ID')=='181'
class FakeSerial:
 in_waiting=0
 def __init__(self):self.writes=[]
 def write(self,b):self.writes.append(b);return len(b)
 def close(self):pass
fake=FakeSerial();original=CmdVelUART.open_serial
CmdVelUART.open_serial=lambda n:setattr(n,'ser',fake)
rclpy.init();bridge=mux=observer=None;executor=SingleThreadedExecutor()
try:
 bridge=CmdVelUSB();executor.add_node(bridge)
 bridge.ultrasonic_guard=NS(snapshot=lambda:(_ for _ in ()).throw(RuntimeError('SYNTHETIC optional module unavailable')))
 mux=CommandArbiter();executor.add_node(mux)
 observer=Node('optional_transport_observer');executor.add_node(observer)
 client=observer.create_client(Trigger,'/robot/safety_status');future=None;deadline=time.monotonic()+10
 while time.monotonic()<deadline:
  executor.spin_once(timeout_sec=.03)
  if future is None and client.service_is_ready():future=client.call_async(Trigger.Request())
  if future is not None and future.done() and mux.guard is not None:break
 assert future is not None and future.done()
 response=future.result();s=json.loads(response.message)
 assert response.success and s['ultrasonic_role']=='OPTIONAL_TELEMETRY'
 assert s['motion_permitted'] is False and s['motion_blocker']=='INDEPENDENT_STOP_NOT_VALIDATED'
 assert mux.guard['ultrasonic_role']=='OPTIONAL_TELEMETRY' and mux.health()[0] is False
 assert len(observer.get_publishers_info_by_topic('/cmd_vel'))==1
 assert all(b',0.0000,0.0000,' in b for b in fake.writes)
 result={'data_mode':'SYNTHETIC_TEST_ONLY','domain':181,'loopback_only':True,'serial':'FAKE_ONLY','result':'PASS','optional_module':'UNAVAILABLE','robot_safety_service':'RESPONDS','mux_reads_independent_status':True,'cmd_vel_publishers':1,'motion_permitted':False,'nonzero_serial_writes':0,'commissioning_grants':0}
 Path('logs/ultrasonic_optional_20261016/isolated_result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
finally:
 for n in [observer,mux,bridge]:
  if n is not None:executor.remove_node(n);n.destroy_node()
 executor.shutdown();rclpy.shutdown();CmdVelUART.open_serial=original
