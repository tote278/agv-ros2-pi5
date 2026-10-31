"""Stationary KEYBOARD transport monitor. Emits only zero, never reads keys/encoder.
Stop this owner before real safe_keyboard_teleop. This is not motion acceptance.
"""
import sys,time
from pathlib import Path
import rclpy
from rclpy.node import Node
from std_msgs.msg import String,Bool
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/totet_command_arbiter'))
from totet_command_arbiter.client import LeaseInput

rclpy.init();n=Node('agv_safe_keyboard');assert n.context.get_domain_id()==7
publisher=n.create_publisher(String,'/command/input/keyboard',1)
stop=n.create_publisher(Bool,'/command/stop',1)
client=LeaseInput('KEYBOARD',lambda raw:publisher.publish(String(data=raw)))
def observe(msg):client.update(msg.data)
n.create_subscription(String,'/command/status',observe,1)
def tick():
    if client.state.get('armed') is True:
        stop.publish(Bool(data=True));return
    client.send(0.,0.)
n.create_timer(.05,tick)
try:rclpy.spin(n)
finally:stop.publish(Bool(data=True));n.destroy_node();rclpy.shutdown()
