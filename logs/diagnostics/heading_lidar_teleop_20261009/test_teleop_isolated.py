#!/usr/bin/env python3
"""PTY/ROS integration test on disconnected diagnostic topics only."""
import json
import os
import pty
import signal
import subprocess
import time
from pathlib import Path
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist

ROOT = Path('/home/nhomtote/robot_ws')
OUT = Path(__file__).resolve().parent
records = []


def main():
    rclpy.init()
    node = Node('teleop_isolated_test')
    def record(msg):
        records.append((time.monotonic(), msg.linear.x, msg.angular.z))
    subscriptions = [node.create_subscription(Twist, '/diagnostics/keyboard_stock', record, 100),
                     node.create_subscription(Twist, '/diagnostics/keyboard_safe', record, 100)]
    def wait(seconds):
        end = time.monotonic()+seconds
        while time.monotonic()<end:
            rclpy.spin_once(node, timeout_sec=.01)
    def start(command):
        master, slave = pty.openpty()
        child = subprocess.Popen(command, stdin=slave, stdout=slave, stderr=slave,
                                 start_new_session=True, cwd=ROOT)
        os.close(slave)
        return child, master
    def finish(child, master):
        if child.poll() is not None:
            return
        # Stock teleop uses raw mode: pass Ctrl-C as a key, not only a signal
        # to the ros2 CLI parent. Always clean this test's own process group.
        os.write(master, b'\x03')
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGTERM)
            child.wait(timeout=3)
    result = {'robot_commands': 'NONE', 'topics': ['/diagnostics/keyboard_stock', '/diagnostics/keyboard_safe']}
    processes = []
    try:
        stock, master = start(['ros2','run','teleop_twist_keyboard','teleop_twist_keyboard',
            '--ros-args','-p','speed:=0.10','-p','turn:=0.30','-r','cmd_vel:=/diagnostics/keyboard_stock'])
        processes.append((stock,master))
        wait(2)
        assert node.count_publishers('/cmd_vel') == 0, 'unexpected real command publisher'
        records.clear()
        os.write(master,b'i')
        wait(.85)
        positives = [r for r in records if r[1]>0]
        assert len(positives)==1, positives
        result['stock_single_key_messages_in_850ms'] = len(positives)
        os.write(master,b'k')
        wait(.2)
        assert records[-1][1:] == (0.0,0.0)
        finish(stock, master)
        os.close(master)
        processes.clear()
        records.clear()
        safe, master = start(['python3',str(ROOT/'tools/safe_keyboard_teleop.py'),
            '--isolated-test','--topic','/diagnostics/keyboard_safe'])
        processes.append((safe,master))
        wait(2)
        assert safe.poll() is None
        assert node.count_publishers('/cmd_vel')==0
        positive_start=time.monotonic()
        for _ in range(6):
            os.write(master,b'i')
            wait(.1)
        positives=[r for r in records if r[1]>0 and r[0]>=positive_start]
        assert len(positives)>=8, positives
        rate=(len(positives)-1)/(positives[-1][0]-positives[0][0])
        assert 15 < rate < 25, rate
        wait(.4)
        assert records[-1][1:]==(0.0,0.0)
        result['safe_heartbeat_hz']=rate
        result['key_expiry_stop']='PASS'
        os.write(master,b'j')
        wait(.1)
        assert any(r[2]>.0 for r in records[-4:])
        os.write(master,b' ')
        wait(.1)
        assert records[-1][1:]==(0.0,0.0)
        result['space_stop']='PASS'
        competing=node.create_publisher(Twist,'/diagnostics/keyboard_safe',10)
        wait(1.8)
        assert safe.poll() is not None, 'duplicate publisher did not exit'
        assert records[-1][1:]==(0.0,0.0)
        result['duplicate_publisher_stop']='PASS'
        assert node.count_publishers('/cmd_vel')==0
        result['result']='PASS'
        (OUT/'teleop_isolated_result.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
    finally:
        for child,master in processes:
            if child.poll() is None:
                finish(child, master)
            os.close(master)
        node.destroy_node()
        rclpy.shutdown()


if __name__=='__main__':
    main()
