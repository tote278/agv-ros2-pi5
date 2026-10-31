#!/usr/bin/env python3
"""Supervised, bounded mapping probe. Default dry-run NEVER publishes /cmd_vel.

Live requires --operator-safe-confirmed AFTER a fresh operator confirmation.
This is not Nav2, exploration, motor calibration, or an obstacle-avoid planner.
2D LiDAR cannot certify floor/drop-offs or detect every person/object: supervise.
"""
import argparse
from collections import deque
from datetime import datetime, timezone
import importlib.util
import json
import math
from pathlib import Path
import queue
import random
import signal
import subprocess
import threading
import time
import unittest

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from lifecycle_msgs.srv import GetState
from nav_msgs.msg import OccupancyGrid, Odometry
from rcl_interfaces.msg import Log
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions
from rclpy.time import Time
from rosidl_runtime_py.convert import message_to_ordereddict
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import Bool, Float32, Int32
from tf2_ros import Buffer, TransformException, TransformListener
from tf2_msgs.msg import TFMessage

WS = Path(__file__).resolve().parents[1]
ROOT = WS / 'logs/diagnostics/autonomous_mapping_probe_20261010'
PERIOD = .05
MAX_PATH = .30
# Reserve braking/detection distance; do not rely on requested speed == real speed.
PATH_TRIP = .20
PULSE_PATH_TRIP = .08


class Unsafe(RuntimeError):
    pass


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def yaw(q):
    return math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))


def pose(p):
    return (p.position.x, p.position.y, yaw(p.orientation))


def tf_pose(t):
    return (t.translation.x, t.translation.y, yaw(t.rotation))


def delta(a, b):
    x, y = b[0]-a[0], b[1]-a[1]
    return {'forward_m': x*math.cos(a[2])+y*math.sin(a[2]),
            'left_m': -x*math.sin(a[2])+y*math.cos(a[2]),
            'yaw_rad': wrap(b[2]-a[2])}


def command_valid(v, w, duration):
    if not all(math.isfinite(x) for x in (v, w, duration)):
        raise Unsafe('nonfinite command')
    if not (0 <= v <= .08 and abs(w) <= .18 and 0 < duration <= .7):
        raise Unsafe('command outside bounded envelope')
    if v and w:
        raise Unsafe('combined arc command not implemented')


def clearance(scan, laser_transform, rotating=False):
    """Transform every beam to BODY frame; invalid/unknown returns fail closed."""
    if scan.header.frame_id != 'laser' or len(scan.ranges) < 180:
        raise Unsafe('scan frame/count unexpected')
    if not (scan.angle_increment > 0 and scan.range_max > scan.range_min):
        raise Unsafe('invalid scan metadata')
    tx, ty, theta = tf_pose(laser_transform)
    q = laser_transform.rotation
    if (abs(abs(wrap(theta))-math.pi) > .01 or abs(laser_transform.translation.z-.15) > .001
            or abs(tx) > .001 or abs(ty) > .001 or abs(q.x) > 1e-6 or abs(q.y) > 1e-6):
        raise Unsafe('laser extrinsics not the confirmed yaw pi / z .15')
    points = []
    forward_valid = forward_total = 0
    forward_observation = []
    invalid_ring = []
    for i, r in enumerate(scan.ranges):
        body_angle = wrap(scan.angle_min+i*scan.angle_increment+theta)
        valid = math.isfinite(r) and scan.range_min <= r <= scan.range_max
        invalid_ring.append(not valid)
        if abs(body_angle) <= math.radians(25):
            forward_total += 1
            forward_valid += int(valid)
            forward_observation.append((body_angle,valid))
        if valid:
            points.append((tx+r*math.cos(body_angle), ty+r*math.sin(body_angle)))
    if not forward_total or forward_valid/forward_total < .9:
        raise Unsafe('forward corridor insufficient observed beams')
    run = longest = 0
    for _, valid in sorted(forward_observation):
        run = 0 if valid else run+1
        longest = max(longest,run)
    if longest*scan.angle_increment > math.radians(2):
        raise Unsafe('forward corridor has unobserved angular gap >2 deg')
    if not points:
        raise Unsafe('scan contains no usable points')
    # X half-length .07, Y half-width .13; .17 m lateral buffer on either side.
    corridor = [x for x, y in points if x >= 0 and abs(y) <= .30]
    ahead = min(corridor, default=math.inf)
    if ahead < .8:
        raise Unsafe(f'front swept corridor blocked: {ahead:.3f} m < .8 m')
    minimum_radius = min(math.hypot(x, y) for x, y in points)
    if rotating:
        # Turning sweeps the entire .148 m chassis radius, plus >.30 m buffer.
        if minimum_radius < .45:
            raise Unsafe(f'rotation ring blocked: {minimum_radius:.3f} m')
        if sum(not x for x in invalid_ring)/len(invalid_ring) < .9:
            raise Unsafe('rotation ring insufficient scan coverage')
        run = longest = 0
        for bad in invalid_ring+invalid_ring:
            run = run+1 if bad else 0
            longest = max(longest, run)
        if min(longest, len(invalid_ring))*scan.angle_increment > math.radians(10):
            raise Unsafe('rotation ring has unobserved angular gap >10 deg')
    return {'corridor_min_x_m': ahead if math.isfinite(ahead) else None,
            'minimum_radius_m': minimum_radius,
            'forward_observed_fraction': forward_valid/forward_total,
            'rotating': rotating, 'frame': 'base_link'}


def fresh(arrivals, now):
    limits = {'/scan_filtered': .30, '/odom': .25, '/odometry/filtered': .25,
              '/encoder_left_raw': .30, '/encoder_right_raw': .30,
              '/wheel_rpm_left': .30, '/wheel_rpm_right': .30,
              '/esp32_safety': .30, '/imu/data_raw': .30, '/map': 3.0}
    for topic, maximum in limits.items():
        if now-arrivals.get(topic, -math.inf) > maximum:
            raise Unsafe(f'stale/missing {topic}')


def graph_gate(graph, live):
    expected = 1 if live else 0
    if graph['cmd_publishers'] != expected:
        raise Unsafe(f'competing command publisher: {graph["cmd_publishers"]}, expected {expected}')
    if graph['bridge_subscribers'] != 1 or graph['bridge_nodes'] != 1:
        raise Unsafe('bridge ownership mismatch')
    if any(graph[t] != 1 for t in ('/odom', '/odometry/filtered', '/scan_filtered', '/map')):
        raise Unsafe('missing/duplicate required topic owner')
    if graph['dynamic_nodes'] != ['/ekf_filter_node', '/slam_toolbox'] or graph['static_publishers'] != 1:
        raise Unsafe('unexpected TF owners')
    if graph['navigation_nodes']:
        raise Unsafe('Nav2/AMCL conflicts with mapping probe')


class Evidence:
    """Bounded queue keeps disk work off the 20 Hz STOP/lease thread."""
    def __init__(self, directory):
        self.directory = directory
        self.queue = queue.Queue(maxsize=4096)
        self.error = None
        self.thread = threading.Thread(target=self.write, daemon=True)
        self.thread.start()

    def add(self, kind, **fields):
        row = {'utc_ns': time.time_ns(), 'monotonic': time.monotonic(), 'kind': kind, **fields}
        try:
            self.queue.put_nowait(row)
        except queue.Full:
            self.error = 'evidence queue full'

    def write(self):
        try:
            with (self.directory/'samples.jsonl').open('x') as stream:
                while True:
                    row = self.queue.get()
                    if row is None:
                        return
                    stream.write(json.dumps(row, allow_nan=True)+'\n')
        except Exception as exc:
            self.error = f'evidence write error: {exc}'

    def close(self):
        try:
            self.queue.put(None, timeout=1)
        except queue.Full:
            self.error = 'evidence writer blocked; bounded shutdown'
            return
        self.thread.join(timeout=2)
        if self.thread.is_alive():
            self.error = 'evidence writer did not flush'


class Channel:
    """Independent 20 Hz heartbeat; a stalled main loop cannot renew its lease."""
    def __init__(self, publisher, evidence, live):
        self.publisher, self.evidence, self.live = publisher, evidence, live
        self.lock = threading.Lock()
        self.velocity = (0., 0.)
        self.lease = self.end = 0.
        self.fault = None
        self.running = False
        self.thread = None

    def arm(self, v, w, duration, now):
        command_valid(v, w, duration)
        with self.lock:
            if self.fault:
                raise Unsafe(self.fault)
            self.velocity, self.end, self.lease = (v, w), now+duration, now+.12

    def renew(self, now):
        with self.lock:
            if self.fault:
                raise Unsafe(self.fault)
            self.lease = now+.12

    def stop(self):
        with self.lock:
            self.velocity, self.end, self.lease = (0., 0.), 0., 0.

    def tick(self, now):
        with self.lock:
            active = self.velocity != (0., 0.) and now < self.end
            if active and now > self.lease:
                self.fault = 'main-loop lease expired; STOP latched'
            cmd = self.velocity if active and not self.fault else (0., 0.)
        if self.evidence.error:
            self.fault = self.evidence.error
            cmd = (0., 0.)
        sent = cmd if self.live else (0., 0.)
        if self.publisher is not None:
            msg = Twist(); msg.linear.x, msg.angular.z = sent
            self.publisher.publish(msg)
        self.evidence.add('command', requested_v=cmd[0], requested_w=cmd[1],
                          published_v=sent[0], published_w=sent[1],
                          ros_published=self.publisher is not None)
        return sent

    def start(self):
        self.running = True
        def worker():
            try:
                while self.running:
                    before = time.monotonic()
                    self.tick(before)
                    time.sleep(max(0, PERIOD-(time.monotonic()-before)))
            except Exception as exc:
                self.fault = f'heartbeat error: {exc}; ESP32 watchdog remains enabled'
        self.thread = threading.Thread(target=worker, daemon=True)
        self.thread.start()

    def finish(self,spin_callback=None):
        self.stop()
        # >=1 second of repeated zero in live mode, including on Ctrl+C/fault.
        deadline=time.monotonic()+1.10
        while time.monotonic()<deadline:
            if spin_callback is not None:
                try:
                    spin_callback()
                except Exception as exc:
                    self.fault=f'cleanup telemetry error: {exc}'
            else:
                time.sleep(.01)
        self.running = False
        if self.thread:
            self.thread.join(timeout=.2)


class Probe(Node):
    def __init__(self, evidence, live):
        super().__init__('agv_short_mapping_probe')
        self.evidence, self.live = evidence, live
        self.started = time.monotonic()
        self.arrivals, self.messages, self.previous = {}, {}, {}
        self.path = {'/odom': 0., '/odometry/filtered': 0.}
        self.pulse_path = {'/odom': 0., '/odometry/filtered': 0.}
        self.fault = None
        self.pulse_kind = None
        self.pulse_start_poses = None
        self.command_publisher = None  # Dry-run creates NO motion publisher.
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, self)
        self.scans = deque(maxlen=150)
        self.graph_previous = None
        self.correction_previous = None
        self.slam_client = self.create_client(GetState, '/slam_toolbox/get_state')
        self.slam_active, self.slam_check = False, 0.
        self.slam_future = None
        best = QoSProfile(depth=100, reliability=ReliabilityPolicy.BEST_EFFORT)
        latched = QoSProfile(depth=2, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        topics = {'/scan_filtered': LaserScan, '/odom': Odometry,
                  '/odometry/filtered': Odometry, '/imu/data_raw': Imu,
                  '/cmd_vel': Twist, '/map': OccupancyGrid, '/tf': TFMessage,
                  '/tf_static': TFMessage, '/rosout': Log, '/esp32_safety': Bool}
        for side in ('left', 'right'):
            topics[f'/encoder_{side}_raw'] = Int32
            topics[f'/wheel_rpm_{side}'] = Float32
            topics[f'/motor_pwm_{side}'] = Int32
        for topic, cls in topics.items():
            self.create_subscription(cls, topic, lambda m, t=topic: self.record(t, m),
                                     latched if topic in ('/map','/tf_static') else best)

    def record(self, topic, m):
        now = time.monotonic()
        self.arrivals[topic], self.messages[topic] = now, m
        self.evidence.add('ros', topic=topic, message=message_to_ordereddict(m))
        if topic == '/scan_filtered':
            self.scans.append(m)
        if topic in self.path:
            p = pose(m.pose.pose)
            if not all(math.isfinite(v) for v in (*p, m.twist.twist.linear.x, m.twist.twist.angular.z)):
                self.fault = 'nonfinite odometry'
            q = m.pose.pose.orientation
            if abs(q.x*q.x+q.y*q.y+q.z*q.z+q.w*q.w-1) > .01:
                self.fault = 'odometry quaternion not unit norm'
            if topic in self.previous:
                old, stamp = self.previous[topic]
                current = m.header.stamp.sec+m.header.stamp.nanosec/1e9
                if current <= stamp:
                    self.fault = 'nonincreasing odometry timestamp'
                step = math.hypot(p[0]-old[0], p[1]-old[1])
                self.path[topic] += step
                self.pulse_path[topic] += step
                if step > .035:
                    self.fault = 'odometry pose step >.035 m'
                if self.pulse_kind == 'forward' and delta(old,p)['forward_m'] < -.003:
                    self.fault = 'odometry moved backward during forward pulse'
            if self.pulse_kind == 'turn' and self.pulse_start_poses is not None:
                if abs(delta(self.pulse_start_poses[topic],p)['yaw_rad']) > .15:
                    self.fault = 'actual pulse yaw exceeded .15 rad small-turn bound'
            self.previous[topic] = (p, m.header.stamp.sec+m.header.stamp.nanosec/1e9)
        if topic.endswith('_raw') and hasattr(m,'data'):
            if topic in self.previous and abs(m.data-self.previous[topic]) > 100:
                self.fault = 'raw encoder sample step >100; no encoder threshold modified'
            self.previous[topic] = m.data
        if topic == '/rosout' and m.level >= 30:
            if any(s in m.msg for s in ('Encoder counter discontinuity detected', 'UART write error',
                  'UART read error', 'Failed to compute odom pose', 'TF_OLD_DATA', 'Lookup would require extrapolation')):
                self.fault = f'{m.name}: {m.msg}'

    def graph(self):
        nodes = ['/'+name for name, ns in self.get_node_names_and_namespaces() if ns == '/']
        tf_nodes = sorted({'/'+e.node_name for e in self.get_publishers_info_by_topic('/tf')})
        result = {'cmd_publishers': self.count_publishers('/cmd_vel'),
                  'bridge_subscribers': sum(e.node_name == 'cmd_vel_usb' for e in self.get_subscriptions_info_by_topic('/cmd_vel')),
                  'bridge_nodes': nodes.count('/cmd_vel_usb'), 'dynamic_nodes': tf_nodes,
                  'static_publishers': self.count_publishers('/tf_static'),
                  'navigation_nodes': [n for n in nodes if n in ('/amcl','/map_server','/controller_server','/bt_navigator')]}
        for t in ('/odom','/odometry/filtered','/scan_filtered','/map'):
            result[t] = self.count_publishers(t)
        if result != self.graph_previous:
            self.evidence.add('graph', **result)
            self.graph_previous = result
        return result

    def lifecycle(self):
        now = time.monotonic()
        if self.slam_future is not None and self.slam_future.done():
            reply = self.slam_future.result()
            self.slam_active = reply is not None and reply.current_state.id == 3
            self.slam_future = None
        if now-self.slam_check > 2 and self.slam_future is None:
            if not self.slam_client.service_is_ready():
                raise Unsafe('SLAM lifecycle service unavailable')
            self.slam_future = self.slam_client.call_async(GetState.Request())
            self.slam_check = now
        if self.slam_future is not None and now-self.slam_check > .5:
            raise Unsafe('SLAM lifecycle read timeout')
        if not self.slam_active:
            raise Unsafe('SLAM not confirmed ACTIVE')

    def transforms(self):
        now = self.get_clock().now().nanoseconds/1e9
        ts = {}
        for target, source in (('map','odom'),('odom','base_link'),('map','base_link'),('base_link','laser')):
            try:
                tf = self.buffer.lookup_transform(target, source, Time())
            except TransformException as exc:
                raise Unsafe(f'TF {target}->{source}: {exc}') from exc
            if source != 'laser':
                age = now-(tf.header.stamp.sec+tf.header.stamp.nanosec/1e9)
                if not -.25 <= age <= .3:
                    raise Unsafe(f'TF timestamp {target}->{source} age={age:.3f}')
            ts[target+'->'+source] = tf
        correction = tf_pose(ts['map->odom'].transform)
        if self.correction_previous:
            change = delta(self.correction_previous,correction)
            if math.hypot(change['forward_m'],change['left_m']) > .07 or abs(change['yaw_rad']) > .12:
                raise Unsafe('map->odom correction jump >.07 m or .12 rad')
        self.correction_previous = correction
        return ts

    def guard(self, rotating=False):
        now = time.monotonic()
        if now-self.started > 28.0:
            raise Unsafe('30 s total budget: reserve repeated STOP before exit')
        if self.fault or self.evidence.error:
            raise Unsafe(self.fault or self.evidence.error)
        if max(self.path.values()) >= PATH_TRIP:
            raise Unsafe('path reserve .20 m reached (hard limit .30 m)')
        if max(self.pulse_path.values()) >= PULSE_PATH_TRIP and self.pulse_kind:
            raise Unsafe('pulse travel .08 m reached; STOP before .30 m total')
        fresh(self.arrivals,now)
        for topic in ('/scan_filtered','/odom','/odometry/filtered'):
            m = self.messages[topic]; stamp = m.header.stamp.sec+m.header.stamp.nanosec/1e9
            age = self.get_clock().now().nanoseconds/1e9-stamp
            if not -.05 <= age <= .30:
                raise Unsafe(f'{topic} bad timestamp age {age:.3f}')
        graph_gate(self.graph(), self.live and self.command_publisher is not None)
        self.lifecycle()
        ts = self.transforms()
        clear = clearance(self.messages['/scan_filtered'],ts['base_link->laser'].transform,rotating)
        self.evidence.add('guard', clearance=clear, path=dict(self.path),
            map_base=tf_pose(ts['map->base_link'].transform),
            map_odom=tf_pose(ts['map->odom'].transform))
        return ts, clear

    def snapshot(self):
        ts, clear = self.guard()
        odom = self.messages['/odom']; ekf = self.messages['/odometry/filtered']
        return {'odom': pose(odom.pose.pose), 'ekf': pose(ekf.pose.pose),
                'map': tf_pose(ts['map->base_link'].transform),
                'map_odom': tf_pose(ts['map->odom'].transform),
                'ekf_covariance': list(ekf.pose.covariance), 'path': dict(self.path),
                'scan_stamp': self.messages['/scan_filtered'].header.stamp.sec+self.messages['/scan_filtered'].header.stamp.nanosec/1e9,
                'clearance': clear}

    def stopped(self):
        for side in ('left','right'):
            if abs(self.messages[f'/wheel_rpm_{side}'].data) >= .1:
                return False
            topic = f'/motor_pwm_{side}'
            if topic in self.messages and self.messages[topic].data != 0:
                return False
        return True


def service(node, duration, channel=None, rotating=False):
    end = time.monotonic()+duration
    while time.monotonic()<end:
        rclpy.spin_once(node,timeout_sec=.005)
        node.guard(rotating)
        if channel is not None:
            channel.renew(time.monotonic())
            if channel.fault:
                raise Unsafe(channel.fault)


def evaluate(before,after,kind):
    metrics = {name: delta(before[name],after[name]) for name in ('odom','ekf','map','map_odom')}
    if kind == 'forward':
        for name in ('odom','ekf','map'):
            if metrics[name]['forward_m'] <= .003:
                raise Unsafe(f'{name} forward displacement not positive >3 mm')
        if abs(metrics['map']['forward_m']-metrics['ekf']['forward_m']) > .07:
            raise Unsafe('map vs EKF forward disagreement >.07 m')
    else:
        for name in ('odom','ekf','map'):
            if metrics[name]['yaw_rad'] <= .002:
                raise Unsafe(f'{name} positive turn not confirmed')
    return metrics


def map_snapshot(node,path):
    m = node.messages['/map']
    data = np.asarray(m.data)
    counts = {'cells':len(data), 'known':int((data>=0).sum()),
              'occupied':int((data>=65).sum()),'free':int(((data>=0)&(data<=25)).sum())}
    counts['known_ratio'] = counts['known']/counts['cells']
    # Reuse existing map-quality connected component implementation.
    from map_quality_report import occupied_components
    classes = np.where(data>=65,2,np.where((data>=0)&(data<=25),0,1)).tolist()
    components = occupied_components(classes,m.info.width,m.info.height)
    counts.update(occupied_components=len(components), tiny_components_le5=sum(v['size']<=5 for v in components),
        known_area_m2=counts['known']*m.info.resolution**2,
        width=m.info.width,height=m.info.height,resolution=m.info.resolution,
        origin=message_to_ordereddict(m.info.origin))
    path.write_text(json.dumps({'message':message_to_ordereddict(m),'metrics':counts},indent=2)+'\n')
    return counts


def save_probe_map(directory):
    """Same map_saver_cli used by project helpers, but unique probe-only location."""
    destination=directory/'saved_map'
    destination.mkdir(exist_ok=False)
    base=destination/('probe_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f'))
    result=subprocess.run(['ros2','run','nav2_map_server','map_saver_cli','-f',str(base)],
                          timeout=20,capture_output=True,text=True)
    (destination/'save_console.txt').write_text(result.stdout+result.stderr)
    if result.returncode or not base.with_suffix('.yaml').is_file() or not base.with_suffix('.pgm').is_file():
        raise Unsafe('probe map save failed; existing maps untouched')
    report=subprocess.run(['python3',str(WS/'tools/map_quality_report.py'),str(base.with_suffix('.yaml'))],
                          timeout=20,capture_output=True,text=True)
    (destination/'quality.txt').write_text(report.stdout+report.stderr)
    return {'yaml':str(base.with_suffix('.yaml')),'pgm':str(base.with_suffix('.pgm')),
            'quality_tool_exit':report.returncode,'final_map_selected':False}


def offline_scan_analysis(directory, phases):
    """Reuse the earlier diagnostic registration without ROS replay or retuning."""
    source = WS/'logs/diagnostics/rviz_forward_mapping_20261010/analyze_scan_motion.py'
    spec = importlib.util.spec_from_file_location('probe_scan_registration',source)
    registration = importlib.util.module_from_spec(spec); spec.loader.exec_module(registration)
    scans = []
    for line in (directory/'samples.jsonl').open():
        row = json.loads(line)
        if row['kind']=='ros' and row.get('topic')=='/scan_filtered':
            scans.append(row['message'])
    def stamp(m):
        return m['header']['stamp']['sec']+m['header']['stamp']['nanosec']/1e9
    def points(m):
        r = np.asarray(m['ranges']); a=m['angle_min']+np.arange(len(r))*m['angle_increment']
        valid=np.isfinite(r)&(r>.12)&(r<6)
        return np.column_stack((r[valid]*np.cos(a[valid]),r[valid]*np.sin(a[valid])))[::2]
    results=[]
    for phase in phases:
        a=min(scans,key=lambda m:abs(stamp(m)-phase['before']['scan_stamp']))
        b=min(scans,key=lambda m:abs(stamp(m)-phase['after']['scan_stamp']))
        body=phase['metrics']['ekf']; seed=(-body['forward_m'],-body['left_m'],body['yaw_rad'])
        results.append({'phase':phase['name'], 'registration':registration.register(points(a),points(b),seed),
            'ekf_predicted_residual':registration.fixed_residual(points(a),points(b),*seed),
            'note':'ICP diagnostic, not laboratory ground truth; body->laser yaw pi applied to prediction'})
    return results


def execute(args):
    ROOT.mkdir(parents=True,exist_ok=True)
    directory=ROOT/(datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')+'_'+args.mode)
    directory.mkdir(exist_ok=False)
    evidence=Evidence(directory)
    # Keep ROS alive on Python Ctrl+C so finally can publish repeated STOP.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node=Probe(evidence,args.mode=='live')
    def operator_stop(_signum,_frame):
        raise KeyboardInterrupt()
    previous_sigterm=signal.signal(signal.SIGTERM,operator_stop)
    channel=None; phases=[]; result='FAIL'; reason=None
    map_before=map_after=None
    try:
        deadline=time.monotonic()+4
        while time.monotonic()<deadline:
            rclpy.spin_once(node,timeout_sec=.01)
            try:
                node.guard()
                break
            except Unsafe as exc:
                reason=str(exc)
        else:
            raise Unsafe(reason or 'initial inputs not ready')
        if not node.stopped():
            raise Unsafe('initial wheel RPM not zero')
        # Graph gate above verifies zero command sources BEFORE creating ours.
        if args.mode=='live':
            node.command_publisher=node.create_publisher(Twist,'/cmd_vel',10)
        channel=Channel(node.command_publisher,evidence,args.mode=='live'); channel.start()
        if args.mode=='live':
            deadline=time.monotonic()+2
            while node.count_publishers('/cmd_vel') != 1 and time.monotonic()<deadline:
                rclpy.spin_once(node,timeout_sec=.01)
            if node.count_publishers('/cmd_vel') != 1:
                raise Unsafe('own command publisher discovery failed')
        service(node,5)
        if not node.stopped():
            raise Unsafe('wheel RPM changed during stationary baseline')
        map_before=map_snapshot(node,directory/'map_before.json')
        rng=random.Random(1009)
        # Fixed, reproducible, deliberately below all operator maximum limits.
        sequence=[('forward_1',.04,0.,.30),('turn_left',0.,.12,.15),('forward_2',.04,0.,.30)]
        evidence.add('plan',seed=1009,sequence=sequence,seed_check=rng.randrange(100000),mode=args.mode)
        for name,v,w,duration in sequence:
            node.guard(rotating=w!=0)
            before=node.snapshot()
            if not node.stopped():
                raise Unsafe('RPM not zero before next pulse')
            evidence.add('phase_start',name=name,snapshot=before)
            node.pulse_kind='forward' if v else 'turn'
            node.pulse_start_poses={'/odom':before['odom'],'/odometry/filtered':before['ekf']}
            node.pulse_path={t:0. for t in node.path}
            channel.arm(v,w,duration,time.monotonic())
            service(node,duration,channel,rotating=w!=0)
            channel.stop(); node.pulse_kind=None
            evidence.add('STOP',reason='pulse ended',phase=name)
            service(node,3)
            if not node.stopped():
                raise Unsafe('RPM not zero after 3 s STOP')
            after=node.snapshot()
            metrics=evaluate(before,after,'forward' if v else 'turn') if args.mode=='live' else {
                n:delta(before[n],after[n]) for n in ('odom','ekf','map','map_odom')}
            phases.append({'name':name,'command':[v,w,duration],'before':before,'after':after,'metrics':metrics,
                           'motion_result':'PASS' if args.mode=='live' else 'NOT_RUN'})
            evidence.add('phase_end',**phases[-1])
        map_after=map_snapshot(node,directory/'map_after.json')
        result='PASS' if args.mode=='live' else 'DRY_RUN_PASS'
        reason=None
    except (Unsafe,KeyboardInterrupt) as exc:
        reason='Ctrl+C/operator STOP' if isinstance(exc,KeyboardInterrupt) else str(exc)
        evidence.add('STOP',reason=reason)
        if channel:
            channel.stop()
        print('PROBE STOP:',reason,flush=True)
    except Exception as exc:
        reason=f'unexpected error: {type(exc).__name__}: {exc}'
        evidence.add('STOP',reason=reason)
        if channel:
            channel.stop()
    finally:
        old_sigint = signal.signal(signal.SIGINT,signal.SIG_IGN)
        signal.signal(signal.SIGTERM,signal.SIG_IGN)
        if channel:
            channel.finish(lambda:rclpy.spin_once(node,timeout_sec=.01))
        final_rpm={s:node.messages[f'/wheel_rpm_{s}'].data if f'/wheel_rpm_{s}' in node.messages else None for s in ('left','right')}
        final_pwm={s:node.messages[f'/motor_pwm_{s}'].data if f'/motor_pwm_{s}' in node.messages else None for s in ('left','right')}
        if args.mode=='live' and channel:
            if (node.fault or channel.fault or not node.stopped()
                    or any(time.monotonic()-node.arrivals.get(f'/wheel_rpm_{s}',-math.inf)>.3 for s in ('left','right'))):
                result,reason='FAIL',node.fault or channel.fault or 'final RPM/PWM STOP not confirmed with fresh telemetry'
        if '/map' in node.messages and map_after is None:
            try:
                map_after=map_snapshot(node,directory/'map_at_stop.json')
            except Exception as exc:
                evidence.add('map_snapshot_error',error=str(exc))
        evidence.add('final',result=result,reason=reason,path=dict(node.path),elapsed_s=time.monotonic()-node.started)
        elapsed=time.monotonic()-node.started
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        evidence.close()
        signal.signal(signal.SIGINT,old_sigint)
        signal.signal(signal.SIGTERM,previous_sigterm)
    if evidence.error:
        result,reason='FAIL',evidence.error
    summary={'mode':args.mode,'result':result,'reason':reason,'output':str(directory),
        'elapsed_s':elapsed,'seed':1009,'phases':phases,'path_m':node.path,
        'final_rpm':final_rpm,'final_pwm':final_pwm,
        'map_before':map_before,'map_after':map_after,'map_quality':'UNVERIFIED: tiny supervised probe is not a final-map quality approval',
        'physical_direction_external_observation':'UNVERIFIED unless operator provides observation',
        'covariance':'WARNING: not retuned; large uncertainty alone does not establish pose error'}
    if args.mode=='live' and phases:
        try:
            summary['scan_registration']=offline_scan_analysis(directory,phases)
        except Exception as exc:
            summary['scan_registration']={'status':'UNVERIFIED','error':str(exc)}
    if args.mode=='live' and result=='PASS':
        try:
            summary['saved_map']=save_probe_map(directory)
        except Exception as exc:
            summary['saved_map']={'status':'FAIL','error':str(exc)}
    (directory/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2),flush=True)
    return 0 if result in ('PASS','DRY_RUN_PASS') else 1


class LogicTests(unittest.TestCase):
    def scan(self):
        m=LaserScan();m.header.frame_id='laser';m.angle_min=-math.pi;m.angle_increment=2*math.pi/720
        m.range_min=.05;m.range_max=16.;m.ranges=[2.]*720
        from geometry_msgs.msg import Transform
        t=Transform();t.translation.z=.15;t.rotation.z=1.;t.rotation.w=0.
        return m,t

    def test_body_forward_uses_pi(self):
        m,t=self.scan();m.ranges[0]=.3
        with self.assertRaisesRegex(Unsafe,'corridor blocked'):clearance(m,t)
    def test_rear_object_not_forward(self):
        m,t=self.scan();m.ranges[360]=.6
        self.assertGreater(clearance(m,t)['corridor_min_x_m'],.8)
    def test_scan_timeout(self):
        with self.assertRaisesRegex(Unsafe,'scan_filtered'):fresh({},100)
    def test_unknown_forward(self):
        m,t=self.scan();m.ranges=[float('inf')]*720
        with self.assertRaises(Unsafe):clearance(m,t)
    def test_rotation_gap(self):
        m,t=self.scan()
        for i in range(200,225):m.ranges[i]=float('inf')
        with self.assertRaisesRegex(Unsafe,'angular gap'):clearance(m,t,True)
    def test_forward_gap(self):
        m,t=self.scan()
        for i in range(8):m.ranges[i]=float('nan')
        with self.assertRaisesRegex(Unsafe,'angular gap'):clearance(m,t)
    def test_wrong_laser_tf(self):
        m,t=self.scan();t.rotation.z=0.;t.rotation.w=1.
        with self.assertRaisesRegex(Unsafe,'extrinsics'):clearance(m,t)
    def test_command_limits(self):
        for values in [(-.01,0,.2),(.09,0,.2),(0,.19,.2),(.04,0,.71),(.04,.1,.2),(float('nan'),0,.2)]:
            with self.assertRaises(Unsafe):command_valid(*values)
    def test_competing_publisher(self):
        with self.assertRaisesRegex(Unsafe,'competing'):graph_gate({'cmd_publishers':2},True)
    def test_yaw_wrap(self):
        self.assertAlmostEqual(delta((0,0,math.radians(179)),(0,0,math.radians(-179)))['yaw_rad'],math.radians(2))
    def test_forward_projection(self):
        for a in (0,math.pi/2,math.pi,-math.pi/2):
            self.assertAlmostEqual(delta((0,0,a),(.1*math.cos(a),.1*math.sin(a),a))['forward_m'],.1)
    def channel(self,live):
        class FakePublisher:
            def __init__(self):self.commands=[]
            def publish(self,m):self.commands.append((m.linear.x,m.angular.z))
        class MockEvidence:
            error=None
            def add(self,*a,**kw):pass
        p=FakePublisher();return Channel(p,MockEvidence(),live),p
    def test_deadman_latches_stop(self):
        c,p=self.channel(True);c.arm(.04,0,.3,1);self.assertEqual(c.tick(1.05),(.04,0))
        self.assertEqual(c.tick(1.13),(0,0))
        with self.assertRaises(Unsafe):c.renew(1.14)
    def test_pulse_hard_end(self):
        c,p=self.channel(True);c.arm(.04,0,.3,1);c.renew(1.25);self.assertEqual(c.tick(1.30),(0,0))
    def test_dry_never_nonzero(self):
        c,p=self.channel(False);c.arm(.04,0,.3,1);c.tick(1.05)
        self.assertEqual(p.commands,[(0,0)])
    def test_ctrl_c_stop_finally(self):
        c,p=self.channel(True);c.start()
        try:
            c.arm(.04,0,.3,time.monotonic());raise KeyboardInterrupt()
        except KeyboardInterrupt:
            pass
        finally:
            started=time.monotonic();c.finish()
        self.assertGreaterEqual(time.monotonic()-started,1)
        self.assertGreaterEqual(len(p.commands),20)
        self.assertEqual(p.commands[-1],(0,0))
    def test_forward_mismatch_abort(self):
        before={n:(0,0,0) for n in ('odom','ekf','map','map_odom')}
        after={n:(.04,0,0) for n in before};after['map']=(-.04,0,0)
        with self.assertRaisesRegex(Unsafe,'map forward'):evaluate(before,after,'forward')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=('dry-run','live'),default='dry-run')
    p.add_argument('--operator-safe-confirmed',action='store_true')
    p.add_argument('--self-test',action='store_true')
    args=p.parse_args()
    if args.self_test:
        suite=unittest.defaultTestLoader.loadTestsFromTestCase(LogicTests)
        return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1
    if args.mode=='live' and not args.operator_safe_confirmed:
        p.error('LIVE REFUSED: fresh operator floor/clear-area/supervisor/power-stop confirmation required')
    return execute(args)


if __name__=='__main__':
    raise SystemExit(main())
