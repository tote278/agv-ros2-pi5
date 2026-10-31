#!/usr/bin/env python3
"""Offline scan registration against recorded odometry; never publishes ROS data.

Registration convention: p_before = R @ p_after + t. Therefore t is the
sensor displacement in the BEFORE laser frame, not the opposite map shift.
Uses only installed numpy and rosbag2_py. ICP is diagnostic, not ground truth.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message


def yaw(q):
    return math.atan2(2 * (q.w*q.z + q.x*q.y), 1 - 2 * (q.y*q.y + q.z*q.z))


def rotation(a):
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


def cloud(m):
    ranges = np.asarray(m.ranges)
    a = m.angle_min + np.arange(len(ranges))*m.angle_increment
    valid = np.isfinite(ranges) & (ranges > max(m.range_min, .12)) & (ranges < min(m.range_max, 6))
    return np.column_stack((ranges[valid]*np.cos(a[valid]), ranges[valid]*np.sin(a[valid])))[::2]


def register(before, after, start=(0, 0, 0), iterations=60):
    t = np.array(start[:2], dtype=float)
    r = rotation(start[2])
    for _ in range(iterations):
        moved = after @ r.T + t
        d2 = ((moved[:, None, :] - before[None, :, :])**2).sum(axis=2)
        indices = d2.argmin(axis=1)
        distances = np.sqrt(d2[np.arange(len(moved)), indices])
        keep = distances <= min(.40, np.quantile(distances, .75))
        if keep.sum() < 20:
            return {'valid': False}
        src, dst = moved[keep], before[indices[keep]]
        sc, dc = src.mean(axis=0), dst.mean(axis=0)
        u, _, vt = np.linalg.svd((src-sc).T @ (dst-dc))
        dr = vt.T @ u.T
        if np.linalg.det(dr) < 0:
            vt[-1] *= -1
            dr = vt.T @ u.T
        dt = dc - dr @ sc
        r, t = dr @ r, dr @ t + dt
        if np.linalg.norm(dt) < 1e-7 and abs(math.atan2(dr[1, 0], dr[0, 0])) < 1e-7:
            break
    moved = after @ r.T + t
    distances = np.sqrt(((moved[:, None, :] - before[None, :, :])**2).sum(axis=2).min(axis=1))
    inliers = distances < .08
    return {'valid': True, 'x_m': float(t[0]), 'y_m': float(t[1]),
            'yaw_deg': math.degrees(math.atan2(r[1, 0], r[0, 0])),
            'median_residual_m': float(np.median(distances)),
            'inlier_ratio_8cm': float(inliers.mean()),
            'inlier_rmse_m': float(np.sqrt((distances[inliers]**2).mean())) if inliers.any() else None}


def fixed_residual(before, after, x, y, theta):
    moved = after @ rotation(theta).T + np.array([x, y])
    distances = np.sqrt(((moved[:, None, :] - before[None, :, :])**2).sum(axis=2).min(axis=1))
    return {'median_m': float(np.median(distances)), 'within_8cm_ratio': float((distances < .08).mean())}


def sectors(scans):
    rows = []
    for _, m, _ in scans:
        a = m.angle_min + np.arange(len(m.ranges))*m.angle_increment
        ranges = np.asarray(m.ranges)
        row = {}
        for deg in (0, 90, -90, 180):
            difference = (a-math.radians(deg)+math.pi) % (2*math.pi)-math.pi
            values = ranges[(np.abs(difference) < math.radians(10)) & np.isfinite(ranges)]
            row[str(deg)] = float(np.median(values)) if len(values) else None
        rows.append(row)
    return {str(deg): float(np.median([v[str(deg)] for v in rows if v[str(deg)] is not None])) for deg in (0,90,-90,180)}


def self_test():
    rng = np.random.default_rng(103)
    before = rng.uniform(-2, 2, (160, 2))
    t = np.array([.12, -.03]); r = rotation(.025)
    after = (before-t) @ r
    result = register(before, after, (.10, -.02, .02))
    assert abs(result['x_m']-.12) < 1e-6, result
    assert abs(result['y_m']+.03) < 1e-6, result
    assert abs(result['yaw_deg']-math.degrees(.025)) < 1e-6, result
    print('Registration displacement/sign test PASS')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('bag', nargs='?', type=Path)
    p.add_argument('--self-test', action='store_true')
    args = p.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.bag:
        p.error('bag required')
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(args.bag), storage_id=''), rosbag2_py.ConverterOptions('', ''))
    types = {v.name: get_message(v.type) for v in reader.get_all_topics_and_types()}
    samples = {t: [] for t in ('/cmd_vel', '/scan', '/scan_filtered', '/odom', '/odometry/filtered', '/tf_static')}
    while reader.has_next():
        topic, raw, receive_ns = reader.read_next()
        if topic not in samples:
            continue
        m = deserialize_message(raw, types[topic])
        stamp = (m.header.stamp.sec + m.header.stamp.nanosec/1e9) if hasattr(m, 'header') else receive_ns/1e9
        samples[topic].append((stamp, m, receive_ns/1e9))
    commands = [stamp for stamp, m, _ in samples['/cmd_vel'] if m.linear.x > 0 and abs(m.angular.z) < .01]
    if not commands:
        p.error('no positive straight command window in bag')
    start, end = min(commands), max(commands)
    out = {'bag': str(args.bag), 'command_window_receive_time': [start, end],
           'registration_convention': 'p_before = R*p_after+t; t is laser displacement in before laser axes',
           'limitations': 'Trimmed nearest-neighbor ICP; correspondence ambiguity/dynamic objects possible. Not physical mounting ground truth.',
           'scans': {}, 'odometry': {}, 'static_tf': []}
    for _, msg, _ in samples['/tf_static']:
        for t in msg.transforms:
            out['static_tf'].append({'parent': t.header.frame_id, 'child': t.child_frame_id,
                                    'yaw_deg': math.degrees(yaw(t.transform.rotation))})
    for topic in ('/scan', '/scan_filtered'):
        pre = [v for v in samples[topic] if start-1.5 < v[2] < start-.2]
        post = [v for v in samples[topic] if end+1 < v[2] < end+3]
        if not pre or not post:
            continue
        reference, target = pre[len(pre)//2], post[len(post)//2]
        before, after = cloud(reference[1]), cloud(target[1])
        registrations = []
        for x in (-.6, -.3, 0, .3, .6):
            for theta in (-.15, 0, .15):
                value = register(before, after, (x, 0, theta))
                value['seed_x_m'] = x; value['seed_yaw_rad'] = theta
                registrations.append(value)
        valid = [v for v in registrations if v['valid']]
        best = min(valid, key=lambda v: v['median_residual_m'])
        repeats = [register(cloud(a[1]), cloud(b[1]), (best['x_m'], best['y_m'], math.radians(best['yaw_deg'])))
                   for a, b in zip(pre[::max(1,len(pre)//5)], post[::max(1,len(post)//5)])]
        out['scans'][topic] = {'pre_stamp': reference[0], 'post_stamp': target[0],
            'frame': reference[1].header.frame_id, 'best': best, 'all_seeds': registrations, 'repeat_pairs': repeats,
            'pre_sector_median_m': sectors(pre), 'post_sector_median_m': sectors(post)}
        for odom_topic in ('/odom', '/odometry/filtered'):
            a = min(samples[odom_topic], key=lambda v: abs(v[0]-reference[0]))
            b = min(samples[odom_topic], key=lambda v: abs(v[0]-target[0]))
            pa, pb = a[1].pose.pose, b[1].pose.pose
            displacement = rotation(yaw(pa.orientation)).T @ np.array([pb.position.x-pa.position.x, pb.position.y-pa.position.y])
            da = math.atan2(math.sin(yaw(pb.orientation)-yaw(pa.orientation)),math.cos(yaw(pb.orientation)-yaw(pa.orientation)))
            out['odometry'][topic+' '+odom_topic] = {'forward_m': float(displacement[0]), 'left_m': float(displacement[1]),
                'yaw_delta_deg': math.degrees(da), 'pre_stamp_error_s': a[0]-reference[0], 'post_stamp_error_s': b[0]-target[0]}
            if odom_topic == '/odometry/filtered':
                out['scans'][topic]['fixed_ekf_prediction_zero_laser_yaw'] = fixed_residual(before, after, *displacement, da)
                out['scans'][topic]['fixed_ekf_prediction_pi_laser_yaw'] = fixed_residual(before, after, *(-displacement), da)
                out['scans'][topic]['estimated_laser_to_body_yaw_deg'] = math.degrees(math.atan2(
                    math.sin(math.atan2(displacement[1],displacement[0])-math.atan2(best['y_m'],best['x_m'])),
                    math.cos(math.atan2(displacement[1],displacement[0])-math.atan2(best['y_m'],best['x_m']))))
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
