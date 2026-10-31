#!/usr/bin/env python3
"""Offline scan/body/map comparison; no ROS publishers or control."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from analyze_robot_direction import at, stamp, tf_pose, orientation, existing


def analyze(folder):
    scans = []
    series = {'map': [], 'odom': []}
    laser = None
    for line in (folder / 'samples.jsonl').open():
        row = json.loads(line)
        m = row['message']
        if row['topic'] == '/scan_filtered':
            scans.append(m)
        elif row['topic'] in ('/tf', '/tf_static'):
            for t in m['transforms']:
                pair = (t['header']['frame_id'], t['child_frame_id'])
                if pair == ('base_link', 'laser'):
                    laser = tf_pose(t['transform'])
                elif pair in (('map', 'odom'), ('odom', 'base_link')):
                    series[pair[0]].append((stamp(t['header']), tf_pose(t['transform'])))
    if laser is None or not scans:
        raise ValueError('Missing scan/extrinsics')
    series = {k: sorted(dict(v).items()) for k, v in series.items()}
    grid = json.loads((folder / 'full_map.json').read_text())
    meta = grid['info']
    oyaw = orientation(meta['origin']['orientation'])
    origin = meta['origin']['position']
    data = np.array(grid['data']).reshape(meta['height'], meta['width'])
    iy, ix = np.where(data >= 65)
    gx = (ix + .5) * meta['resolution']
    gy = (iy + .5) * meta['resolution']
    occupied = np.column_stack((origin['x'] + gx*math.cos(oyaw)-gy*math.sin(oyaw),
                               origin['y'] + gx*math.sin(oyaw)+gy*math.cos(oyaw)))
    sectors = {str(d): [] for d in (0, 90, -90, 180)}
    rear = []
    nearest = []
    poses = []
    for scan in scans:
        try:
            t = stamp(scan['header'])
            mb = existing.compose(at(series['map'], t), at(series['odom'], t))
        except ValueError:
            continue
        poses.append(mb)
        points = []
        for i, r in enumerate(scan['ranges']):
            if not math.isfinite(r) or not scan['range_min'] <= r <= scan['range_max']:
                continue
            a = scan['angle_min'] + i*scan['angle_increment'] + laser[2]
            x, y = laser[0]+r*math.cos(a), laser[1]+r*math.sin(a)
            angle = math.atan2(y, x)
            for d in sectors:
                delta = math.atan2(math.sin(angle-math.radians(int(d))), math.cos(angle-math.radians(int(d))))
                if abs(delta) <= math.radians(10):
                    sectors[d].append(math.hypot(x, y))
            if x < 0 and abs(y) <= .30 and abs(math.atan2(y, -x)) <= math.radians(30):
                rear.append((x, y))
            points.append((mb[0]+x*math.cos(mb[2])-y*math.sin(mb[2]),
                           mb[1]+x*math.sin(mb[2])+y*math.cos(mb[2])))
        if len(occupied):
            # Bounded chunks, no DOM/ROS replay or unbounded distance matrix.
            for p in np.array(points)[::4]:
                nearest.append(float(np.sqrt(((occupied-p)**2).sum(axis=1).min())))
    rear = np.array(rear)
    result = {'matched_scan_count': len(poses), 'laser_yaw_deg': math.degrees(laser[2]),
              'body_sector_range_m': {d: {'samples': len(v), 'median': float(np.median(v)) if v else None,
                                         'p10': float(np.percentile(v, 10)) if v else None} for d,v in sectors.items()},
              'map_metadata': meta, 'known_ratio': float(np.mean(data >= 0)),
              'scan_to_occupied_median_m': float(np.median(nearest)) if nearest else None,
              'scan_within_0_10m_occupied_fraction': float(np.mean(np.array(nearest) <= .10)) if nearest else None,
              'physical_wall_identity': 'rear cluster candidate; identity inferred from operator placement, not independently measured'}
    if poses:
        result['map_base_first'] = poses[0]
        result['front_vector_map'] = [math.cos(poses[0][2]), math.sin(poses[0][2])]
    if len(rear) >= 10:
        center = np.median(rear, axis=0)
        _, _, vh = np.linalg.svd(rear-center, full_matrices=False)
        normal = vh[-1]
        result['rear_cluster'] = {'samples': len(rear), 'median_body_xy_m': center.tolist(),
            'line_normal_body': normal.tolist(), 'line_distance_m': float(abs(center@normal)),
            'line_residual_median_m': float(np.median(abs((rear-center)@normal)))}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    print(json.dumps(analyze(parser.parse_args().folder), indent=2))
