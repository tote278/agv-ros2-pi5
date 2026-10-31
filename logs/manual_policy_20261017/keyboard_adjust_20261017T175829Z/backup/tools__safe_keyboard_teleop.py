#!/usr/bin/env python3
"""Lease-based keyboard teleop. No key = STOP; no watchdog changes.

Keyboard has no key-up events: OS repeat renews a 250 ms lease. The first
keypress may expire before OS repeat begins. Hold the key; k/space stop.
"""
import argparse
import math
from pathlib import Path
import select
import sys
import termios
import time
import tty

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32, String, Bool

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src/totet_command_arbiter"))
from totet_command_arbiter.client import LeaseInput
from rcl_interfaces.msg import Log


KEYS = {'i': (1, 0), ',': (-1, 0), 'j': (0, 1), 'l': (0, -1),
        'u': (1, 1), 'o': (1, -1), 'm': (-1, -1), '.': (-1, 1)}


class KeyLease:
    def __init__(self, linear=0.10, angular=0.30, timeout=0.25, reverse=None):
        self.linear, self.angular, self.timeout = linear, angular, timeout
        self.reverse = min(linear, .08) if reverse is None else reverse
        self.key, self.deadline = '', 0.0

    def press(self, key, now):
        self.key = key if key in KEYS else ''
        self.deadline = now+self.timeout if self.key else 0.0

    def command(self, now, healthy=True):
        if not healthy or now >= self.deadline:
            self.key = ''
        x, z = KEYS.get(self.key, (0, 0))
        return (self.reverse * x if x < 0 else x*self.linear,
                z*self.angular)


class Keyboard(Node):
    def __init__(self, topic, timeout, require_bridge):
        super().__init__('agv_safe_keyboard')
        self.topic = topic
        self.require_bridge = require_bridge
        self.publisher = self.create_publisher(String if require_bridge else Twist, topic, 1)
        self.priority_stop = self.create_publisher(Bool, '/command/stop', 1) if require_bridge else None
        self.lease_input = LeaseInput('KEYBOARD',lambda raw:self.publisher.publish(String(data=raw)))
        if require_bridge:self.create_subscription(String,'/command/status',lambda msg:self.lease_input.update(msg.data),1)
        self.last_encoder = {'left': 0.0, 'right': 0.0}
        self.fault = None
        for side in ('left', 'right'):
            self.create_subscription(Int32, f'/encoder_{side}_raw',
                lambda msg, s=side: self.seen(s), 20)
        self.create_subscription(Log, '/rosout', self.log, 50)

    def seen(self, side):
        self.last_encoder[side] = time.monotonic()

    def log(self, msg):
        if msg.name == 'cmd_vel_usb' and ('Encoder counter discontinuity detected' in msg.msg
                or 'UART write error' in msg.msg or 'UART read error' in msg.msg):
            self.fault = msg.msg

    def healthy(self):
        if self.count_publishers(self.topic) != 1:
            return False
        if not self.require_bridge:
            return True
        endpoints = self.get_subscriptions_info_by_topic(self.topic)
        owners=self.get_publishers_info_by_topic('/cmd_vel')
        if len(owners)!=1 or owners[0].node_name!='totet_command_arbiter' or owners[0].node_namespace!='/':return False
        if self.lease_input.seen is None or not 0<=time.monotonic()-self.lease_input.seen<=.3:return False
        if len([e for e in endpoints if e.node_name == 'totet_command_arbiter' and e.node_namespace=='/']) != 1:
            return False
        return (not self.fault and all(time.monotonic()-t < 0.4 for t in self.last_encoder.values()))

    def stop(self):
        if self.priority_stop:self.priority_stop.publish(Bool(data=True))

    def send(self, linear, angular):
        if self.require_bridge:return self.lease_input.send(float(linear),float(angular))
        msg = Twist()
        msg.linear.x, msg.angular.z = float(linear), float(angular)
        self.publisher.publish(msg)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--linear', type=float, default=0.10)
    parser.add_argument('--angular', type=float, default=0.30)
    parser.add_argument('--reverse', type=float, default=None,
                        help='reverse <=0.08; forward>0.10 defaults to0.03')
    parser.add_argument('--topic', default='/command/input/keyboard')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--isolated-test', action='store_true', help='only allowed on /diagnostics/ topics')
    args = parser.parse_args()
    if args.self_test:
        lease = KeyLease()
        lease.press('i', 1.0)
        assert lease.command(1.1) == (0.1, 0.0)
        assert lease.command(1.25) == (0.0, 0.0)
        lease.press('j', 2.0)
        assert lease.command(2.1) == (0.0, 0.3)
        assert lease.command(2.11, healthy=False) == (0.0, 0.0)
        assert lease.command(2.12) == (0.0, 0.0)
        lease.press(',', 3)
        assert lease.command(3.1) == (-0.08, 0.0)
        lease.press(' ', 3.11)
        assert lease.command(3.12) == (0.0, 0.0)
        print('KEY_LEASE/STOP/FAULT_NO_RESUME: PASS')
        return
    if not (math.isfinite(args.linear) and 0 < args.linear <= .20
            and math.isfinite(args.angular) and 0 < args.angular <= .30
            and (args.reverse is None or math.isfinite(args.reverse) and 0 < args.reverse <= .08)):
        parser.error('limits: forward <=0.20 m/s; reverse <=0.08 m/s; angular <=0.30 rad/s; signed policy may be stricter')
    if not args.isolated_test and args.topic!='/command/input/keyboard':
        parser.error('Keyboard publishes only its private input; /cmd_vel is forbidden')
    if args.isolated_test and not args.topic.startswith('/diagnostics/'):
        parser.error('--isolated-test requires /diagnostics/ topic; real /cmd_vel forbidden')
    if not sys.stdin.isatty():
        parser.error('requires foreground terminal (tmux window 10)')
    rclpy.init()
    node = Keyboard(args.topic, .25, not args.isolated_test)
    reverse = args.reverse if args.reverse is not None else .03 if args.linear > .10 else None
    lease = KeyLease(args.linear, args.angular, reverse=reverse)
    old = termios.tcgetattr(sys.stdin)
    try:
        # No input is read until discovery and telemetry are healthy.
        deadline = time.monotonic()+5
        while time.monotonic()<deadline and not node.healthy():
            rclpy.spin_once(node, timeout_sec=.05)
        if not node.healthy():
            print('TELEOP REFUSED: duplicate publisher, missing bridge, or stale telemetry')
            return
        print(f'SAFE TELEOP {args.topic}: linear={args.linear:.2f} m/s angular={args.angular:.2f} rad/s', flush=True)
        print('HOLD i / , / j / l. Space or k: STOP. Ctrl-C: STOP and exit. Lease=250ms; rate=20Hz.', flush=True)
        tty.setcbreak(sys.stdin.fileno())
        last_authority=None
        next_publish = time.monotonic()
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0)
            authority=(node.lease_input.state.get('lease_id'),node.lease_input.state.get('armed_at_unix'),node.lease_input.state.get('active_source'))
            if authority!=last_authority:lease.press('',time.monotonic());last_authority=authority
            ready, _, _ = select.select([sys.stdin], [], [],
                max(0.0, min(.05, next_publish-time.monotonic())))
            if ready:
                key = sys.stdin.read(1)
                if not key or key == '\x03':
                    break
                if key in (' ','k'):node.stop()
                lease.press(key, time.monotonic())
            if time.monotonic() < next_publish:
                continue
            next_publish = time.monotonic()+.05
            healthy = node.healthy()
            node.send(*lease.command(time.monotonic(), healthy))
            if not healthy:
                print('TELEOP STOP: lost telemetry/bridge, competing publisher, or encoder fault', flush=True)
                break
    except KeyboardInterrupt:
        pass
    finally:
        node.stop()
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
        # Repeated STOP for one second, not a single exit packet.
        deadline = time.monotonic()+1.0
        while rclpy.ok() and time.monotonic()<deadline:
            node.send(0, 0)
            rclpy.spin_once(node, timeout_sec=.05)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
