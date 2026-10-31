"""Bounded live evidence only: no publishers, serial opens or activation calls."""
import json
import math
import sys
import time
from pathlib import Path

import rclpy
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, Int32
from std_srvs.srv import Trigger
from tf2_msgs.msg import TFMessage

duration = float(sys.argv[1])
assert 2 <= duration <= 30
ctx = Context()
rclpy.init(context=ctx)
n = Node('totet_stationary_readonly', context=ctx, enable_rosout=False,
         start_parameter_services=False)
executor = SingleThreadedExecutor(context=ctx)
executor.add_node(n)
result = {'provenance': 'LIVE_READONLY_ROS', 'at_unix': time.time(),
          'operator_approval_id': 'TOTET_STANDING_STATIONARY_20261015',
          'motor_power_off': 'OPERATOR_CONFIRMED', 'encoder': 'DEFERRED_NOT_INSPECTED',
          'serial_opened': False, 'command_publishers_created': 0,
          'cmd_count': 0, 'nonzero_or_invalid_cmd_count': 0, 'status_records': [],
          'tf_owners': {}, 'diagnostics': {}}


def command(message):
    result['cmd_count'] += 1
    values = [getattr(getattr(message, k), a) for k in ('linear', 'angular')
              for a in ('x', 'y', 'z')]
    if any(not math.isfinite(v) or abs(v) > 1e-9 for v in values):
        result['nonzero_or_invalid_cmd_count'] += 1


def transforms(message, info):
    raw_gid = info.get('publisher_gid') if isinstance(info, dict) else getattr(info, 'publisher_gid', None)
    if raw_gid is None:
        result['tf_info_keys'] = list(info) if isinstance(info, dict) else str(type(info))
        for t in message.transforms:
            key = t.header.frame_id + '->' + t.child_frame_id
            if key in ('map->odom', 'odom->base_link'):
                result['tf_owners'].setdefault(key, {})['GID_UNAVAILABLE'] = 'NOT_VERIFIED_FROM_MESSAGE_METADATA'
        return
    gid = bytes(raw_gid).hex()
    endpoints = n.get_publishers_info_by_topic('/tf')
    owner = next((p.node_name for p in endpoints if bytes(p.endpoint_gid).hex() == gid), 'UNKNOWN')
    for t in message.transforms:
        key = t.header.frame_id + '->' + t.child_frame_id
        if key in ('map->odom', 'odom->base_link'):
            result['tf_owners'].setdefault(key, {})[gid] = owner


def diagnostic(topic, message):
    row = result['diagnostics'].setdefault(topic, {'count': 0, 'values': []})
    row['count'] += 1
    if message.data not in row['values'] and len(row['values']) < 32:
        row['values'].append(message.data)


n.create_subscription(Twist, '/cmd_vel', command, qos_profile_sensor_data)
n.create_subscription(TFMessage, '/tf', transforms, qos_profile_sensor_data)
def diagnostic_callback(topic):
    def receive(message):
        diagnostic(topic, message)
    return receive


for topic, kind in (('/esp32_safety', Bool), ('/motor_pwm_left', Int32), ('/motor_pwm_right', Int32)):
    n.create_subscription(kind, topic, diagnostic_callback(topic), qos_profile_sensor_data)
client = n.create_client(Trigger, '/ultrasonic/status')
future = None
rpc_at = next_rpc = 0.
started = time.monotonic()
try:
    while time.monotonic() - started < duration:
        executor.spin_once(timeout_sec=.03)
        now = time.monotonic()
        if future is not None and future.done():
            response = future.result()
            if response and response.success and len(result['status_records']) < 150:
                result['status_records'].append({'received_mono': now, 'rpc_latency_sec': now-rpc_at,
                                                 'status': json.loads(response.message)})
            future = None
        if future is None and now >= next_rpc and client.service_is_ready():
            future = client.call_async(Trigger.Request())
            rpc_at = now
            next_rpc = now+.2
    result['duration_sec'] = time.monotonic()-started
    result['publishers'] = {topic: [p.node_name for p in n.get_publishers_info_by_topic(topic)]
                            for topic in ('/cmd_vel', '/odom', '/imu/data_raw', '/scan', '/scan_filtered')}
finally:
    executor.remove_node(n)
    n.destroy_node()
    executor.shutdown()
    ctx.shutdown()
Path(sys.argv[2]).write_text(json.dumps(result, indent=2, allow_nan=False))
last = result['status_records'][-1]['status'] if result['status_records'] else {}
print(json.dumps({'duration': result['duration_sec'], 'cmd_count': result['cmd_count'],
                  'nonzero': result['nonzero_or_invalid_cmd_count'], 'publishers': result['publishers'],
                  'status_records': len(result['status_records']), 'uart': last.get('uart'),
                  'commissioning': {k: last.get('commissioning', {}).get(k) for k in ('commissioned', 'motion_authorized', 'reason', 'context')}, 'channels': last.get('channels'),
                  'diagnostics': result['diagnostics'], 'tf_owners': result['tf_owners']}, indent=2))
