"""Read-only receive cadence reproduction; creates NO publishers/services/serial."""
import json, sys, time
from pathlib import Path
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int32, String
from rcl_interfaces.msg import Log
sys.path.insert(0, '/home/nhomtote/robot_ws/src/totet_command_arbiter')
from totet_command_arbiter.client import LeaseInput

rclpy.init()
n = Node('agv_teleop_receive_probe', enable_rosout=False)
client = LeaseInput('KEYBOARD', lambda _: None)
last = {'left': 0., 'right': 0.}
counts = {'left': 0, 'right': 0, 'status': 0, 'rejected': 0}
faults, samples = [], []
def seen(side):
    last[side] = time.monotonic()
    counts[side] += 1
def status(msg):
    counts['status'] += 1
    if not client.update(msg.data): counts['rejected'] += 1
def log(msg):
    if msg.name == 'cmd_vel_usb' and any(s in msg.msg for s in (
        'Encoder counter discontinuity detected', 'UART write error', 'UART read error')):
        if len(faults) < 12: faults.append({'time': time.monotonic(), 'message': msg.msg})
n.create_subscription(String, '/command/status', status, 1)
for side in last:
    n.create_subscription(Int32, '/encoder_' + side + '_raw', lambda msg, s=side: seen(s), 20)
n.create_subscription(Log, '/rosout', log, 50)
try:
    for mode, duration in [('discovery', 2.), ('old_one_callback', 8.), ('bounded_drain', 5.)]:
        end = time.monotonic() + duration
        while time.monotonic() < end:
            start = time.monotonic()
            if mode == 'discovery': rclpy.spin_once(n, timeout_sec=.01)
            elif mode == 'old_one_callback': rclpy.spin_once(n, timeout_sec=0)
            else:
                for _ in range(32):
                    rclpy.spin_once(n, timeout_sec=0)
                    if time.monotonic() - start >= .005: break
            now = time.monotonic()
            samples.append({'mode': mode, 'time': now, 'ages': {s: now-t for s,t in last.items()},
                'status_age': None if client.seen is None else now-client.seen,
                'counts': counts.copy(), 'received_status': bool(client.state)})
            if mode != 'discovery': time.sleep(max(0., .05-(time.monotonic()-start)))
finally:
    n.destroy_node(); rclpy.shutdown()
    Path(__file__).with_name('receive_probe.json').write_text(json.dumps({'faults': faults, 'samples': samples}, indent=2))
    for mode in ('old_one_callback', 'bounded_drain'):
        rows=[r for r in samples if r['mode']==mode]
        print(json.dumps({'mode': mode, 'samples': len(rows), 'stale_input_samples': sum(any(a>=.4 for a in r['ages'].values()) for r in rows),
            'stale_status_samples': sum(r['status_age'] is None or r['status_age']>.3 for r in rows),
            'last': rows[-1]}))
    print(json.dumps({'matched_faults': faults}))
