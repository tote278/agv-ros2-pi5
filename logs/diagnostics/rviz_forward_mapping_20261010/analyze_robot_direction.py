#!/usr/bin/env python3
"""Offline direction analysis of existing heading_lidar_snapshot JSONL.

Never publishes or replays ROS. Reuses the historical direction analyzer's
SE(2) composition/projection; interpolates dynamic TF at pose header times,
not message arrival order. Rejects extrapolation and old laser extrinsics.
"""
import argparse
from bisect import bisect_left
from collections import defaultdict
from datetime import datetime, timezone
import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace
import unittest

WS = Path(__file__).resolve().parents[3]
HELPER = WS/'logs/diagnostics/heading_lidar_teleop_20261009/analyze_forward_direction.py'
spec = importlib.util.spec_from_file_location('existing_forward_math', HELPER)
existing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(existing)


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def stamp(header):
    s = header['stamp']
    return s['sec'] + s['nanosec']/1e9


def orientation(q):
    return existing.yaw(SimpleNamespace(**q))


def pose(p):
    return (p['position']['x'], p['position']['y'], orientation(p['orientation']))


def tf_pose(t):
    return (t['translation']['x'], t['translation']['y'], orientation(t['rotation']))


def at(series, when):
    """Bounded interpolation, no extrapolation or matching stale last samples."""
    i = bisect_left(series, when, key=lambda row: row[0])
    if i < len(series) and abs(series[i][0]-when) < 1e-7:
        return series[i][1]
    if i == 0 or i == len(series):
        raise ValueError('timestamp outside recorded series')
    ta, a = series[i-1]; tb, b = series[i]
    if tb-ta > .25:
        raise ValueError('interpolation gap >250 ms')
    f = (when-ta)/(tb-ta)
    return (a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1]),
            wrap(a[2]+f*wrap(b[2]-a[2])))


def displacement(a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    return {'start': a, 'end': b, 'delta_x_m': dx, 'delta_y_m': dy,
            'forward_projection_m': existing.project((dx, dy), a[2]),
            'left_projection_m': existing.project((dx, dy), a[2]+math.pi/2),
            'yaw_delta_deg': math.degrees(wrap(b[2]-a[2]))}


def measure(series, start, end):
    poses0 = {k: at(v, start) for k, v in series.items()}
    poses1 = {k: at(v, end) for k, v in series.items()}
    mb0 = existing.compose(poses0['map_odom'], poses0['odom_base'])
    mb1 = existing.compose(poses1['map_odom'], poses1['odom_base'])
    intermediate = existing.compose(poses0['map_odom'], poses1['odom_base'])
    transform_change = displacement(poses0['map_odom'], poses1['map_odom'])
    return {'start_stamp_s': start, 'end_stamp_s': end,
            'start_utc': datetime.fromtimestamp(start, timezone.utc).isoformat(),
            'end_utc': datetime.fromtimestamp(end, timezone.utc).isoformat(),
            'ODOM_FORWARD_PROJECTION': displacement(poses0['odom'], poses1['odom']),
            'EKF_FORWARD_PROJECTION': displacement(poses0['ekf'], poses1['ekf']),
            'TF_ODOM_BASE_FORWARD_PROJECTION': displacement(poses0['odom_base'], poses1['odom_base']),
            'MAP_FORWARD_PROJECTION': displacement(mb0, mb1),
            'MAP_ODOM_TRANSFORM_DELTA': transform_change,
            'MAP_FORWARD_FROM_ODOM_M': existing.project((intermediate[0]-mb0[0], intermediate[1]-mb0[1]), mb0[2]),
            'MAP_FORWARD_FROM_CORRECTION_M': existing.project((mb1[0]-intermediate[0], mb1[1]-intermediate[1]), mb0[2])}


def analyze(path):
    streams = defaultdict(list); commands = []; markers = []; laser_yaws = []
    arrivals = []
    for line in path.open():
        row = json.loads(line); m = row.get('message'); topic = row.get('topic')
        if m is None:
            continue
        now = row['utc_ns']/1e9
        arrivals.append(now)
        if topic == '/cmd_vel':
            commands.append((now, m['linear']['x'], m['angular']['z']))
        elif topic in ('/odom', '/odometry/filtered'):
            streams['odom' if topic == '/odom' else 'ekf'].append((stamp(m['header']), pose(m['pose']['pose'])))
        elif topic in ('/tf', '/tf_static'):
            for t in m['transforms']:
                pair = (t['header']['frame_id'], t['child_frame_id'])
                if pair in (('map', 'odom'), ('odom', 'base_link')):
                    key = 'map_odom' if pair[0] == 'map' else 'odom_base'
                    streams[key].append((stamp(t['header']), tf_pose(t['transform'])))
                elif pair == ('base_link', 'laser'):
                    laser_yaws.append(tf_pose(t['transform'])[2])
        elif topic == '/agv_heading_markers':
            for marker in m['markers']:
                if marker['ns']=='agv_heading' and marker['id']==0 and marker['action']==0:
                    if marker['header']['frame_id']!='map' or marker['points']:
                        raise ValueError('unexpected front marker geometry/frame')
                    markers.append((stamp(marker['header']), pose(marker['pose'])))
    streams = {k: sorted(dict(v).items()) for k, v in streams.items()}
    required = {'odom', 'ekf', 'odom_base', 'map_odom'}
    post_fix = bool(laser_yaws) and all(abs(abs(wrap(h))-math.pi)<.01 for h in laser_yaws)
    result = {'source':str(path),'read_only':True,'post_laser_yaw_pi':post_fix,
              'positive_straight_command_count':sum(v>0 and abs(w)<.01 for _, v, w in commands),
              'sample_counts':{k:len(v) for k,v in streams.items()},
              'command_timestamps':'recorder receipt UTC; Twist has no header',
              'tf_sampling':'header-time interpolation, max gap250 ms; no extrapolation',
              'physical_forward':'operator confirmed; no independent physical measurement in file'}
    if not post_fix:
        result['status']='EXCLUDED: missing/mixed/pre-fix laser extrinsics'
        return result
    if set(streams)!=required or any(len(streams[k])<2 for k in required):
        result['status']='UNVERIFIED: insufficient synchronized TF/pose series'
        return result
    lo = max(v[0][0] for v in streams.values())
    hi = min(v[-1][0] for v in streams.values())
    if lo >= hi:
        result['status']='UNVERIFIED: no common timestamp interval'
        return result
    result['whole_recording'] = measure(streams,lo,hi)
    errors = []
    for t,p in markers:
        try:
            mb = existing.compose(at(streams['map_odom'],t),at(streams['odom_base'],t))
        except ValueError:
            continue
        errors.append({'yaw_error_deg':math.degrees(wrap(p[2]-mb[2])),
                       'position_error_m':math.hypot(p[0]-mb[0],p[1]-mb[1])})
    result['front_marker_alignment'] = {'matched':len(errors),
        'max_abs_yaw_error_deg':max((abs(v['yaw_error_deg']) for v in errors),default=None),
        'max_position_error_m':max((v['position_error_m'] for v in errors),default=None)}
    groups=[]
    for t,v,w in commands:
        if v>0 and abs(w)<.01:
            if not groups or t-groups[-1][-1][0]>.5:
                groups.append([])
            groups[-1].append((t,v,w))
    windows=[]
    for group in groups:
        # Include pre-command baseline and stopping/filter tail, without
        # crossing a later reverse/turn command. No second physical test.
        start,end=max(lo,group[0][0]-.25),min(hi,group[-1][0]+3)
        later=[t for t,v,w in commands if t>group[-1][0] and (v<0 or abs(w)>=.01)]
        if later:end=min(end,min(later))
        if start>=end:continue
        m=measure(streams,start,end)
        m['command_positive_start_s']=group[0][0];m['command_positive_end_s']=group[-1][0]
        m['baseline_before_command_available']=lo<=group[0][0]-.25
        wheel,ekf,map_forward=[m[k]['forward_projection_m'] for k in
            ('ODOM_FORWARD_PROJECTION','EKF_FORWARD_PROJECTION','MAP_FORWARD_PROJECTION')]
        if wheel>.003 and ekf>.003 and map_forward<-.003:m['case']='A: map correction opposes forward odometry'
        elif wheel<-.003 and ekf<-.003:m['case']='B: odometry and EKF forward projections negative'
        elif wheel>.003 and ekf>.003 and map_forward>.003:m['case']='C: ROS projections positive; RViz/physical wall correspondence needs confirmation'
        else:m['case']='UNVERIFIED/MIXED: insufficient displacement or differing source signs'
        windows.append(m)
    result['positive_command_windows']=windows
    result['status']='POST_FIX_MOTION_RECORDED' if windows else 'NO_POST_FIX_FORWARD_COMMAND_SAMPLE'
    return result


class MathTests(unittest.TestCase):
    def test_projection(self):
        for h in (0,math.pi/2,math.pi,-math.pi/2):
            self.assertAlmostEqual(displacement((0,0,h),(math.cos(h),math.sin(h),h))['forward_projection_m'],1)

    def test_wrap_interpolation(self):
        series=[(0,(0,0,math.radians(179))),(0.1,(0,0,math.radians(-179)))]
        self.assertAlmostEqual(abs(math.degrees(at(series,.05)[2])),180)
        self.assertAlmostEqual(displacement(series[0][1],series[1][1])['yaw_delta_deg'],2)

    def test_no_extrapolation(self):
        with self.assertRaises(ValueError):at([(0,(0,0,0)),(.1,(1,0,0))],.2)
        with self.assertRaises(ValueError):at([(0,(0,0,0)),(1,(1,0,0))],.5)

    def test_map_backward_correction(self):
        streams={k:[(0,(0,0,0)),(.1,(.1,0,0))] for k in ('odom','ekf','odom_base')}
        streams['map_odom']=[(0,(0,0,0)),(.1,(-.2,0,0))]
        m=measure(streams,0,.1)
        self.assertAlmostEqual(m['EKF_FORWARD_PROJECTION']['forward_projection_m'],.1)
        self.assertAlmostEqual(m['MAP_FORWARD_PROJECTION']['forward_projection_m'],-.1)
        self.assertAlmostEqual(m['MAP_FORWARD_FROM_CORRECTION_M'],-.2)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('samples',nargs='*',type=Path)
    p.add_argument('--self-test',action='store_true');args=p.parse_args()
    if args.self_test:
        unittest.main(argv=['direction_math'],exit=True)
    if not args.samples:p.error('provide captured samples.jsonl')
    print(json.dumps([analyze(v) for v in args.samples],indent=2))
