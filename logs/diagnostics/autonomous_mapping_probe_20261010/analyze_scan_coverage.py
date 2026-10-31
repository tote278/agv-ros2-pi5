#!/usr/bin/env python3
"""Read captured raw/filtered scans and apply unchanged probe coverage gate."""
import argparse
from collections import defaultdict
import importlib.util
import json
import math
from pathlib import Path
import statistics

from geometry_msgs.msg import Transform
from rosidl_runtime_py.set_message import set_message_fields
from sensor_msgs.msg import LaserScan


def analyze(directory, probe_path):
    by_stamp = defaultdict(dict)
    static = None
    for line in (directory/'samples.jsonl').open():
        row = json.loads(line)
        if row['topic'] in ('/scan', '/scan_filtered'):
            m = row['message']; s = m['header']['stamp']
            by_stamp[(s['sec'],s['nanosec'])][row['topic']] = m
        if row['topic'] == '/tf_static':
            for t in row['message']['transforms']:
                if t['header']['frame_id']=='base_link' and t['child_frame_id']=='laser':
                    static = t['transform']
    if static is None:
        raise ValueError('no recorded laser extrinsics')
    q = static['rotation']
    h = math.atan2(2*(q['w']*q['z']+q['x']*q['y']),1-2*(q['y']**2+q['z']**2))
    transform = Transform(); set_message_fields(transform,static)
    spec = importlib.util.spec_from_file_location('short_probe_coverage',probe_path)
    probe = importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
    ray_stats = defaultdict(lambda: {'samples':0,'invalid':0,'finite_ranges':[],'intensities':[]})
    longest_runs=[]; gate=[]; raw_filtered_changes=0; invalid_raw=0; invalid_filtered=0
    intervals=[]; previous_stamp=None
    for stamp, pair in sorted(by_stamp.items()):
        if len(pair)!=2:
            continue
        raw,filtered = pair['/scan'],pair['/scan_filtered']
        if previous_stamp:
            intervals.append(stamp[0]+stamp[1]/1e9-previous_stamp)
        previous_stamp=stamp[0]+stamp[1]/1e9
        forward=[]
        for i,r in enumerate(raw['ranges']):
            a=probe.wrap(raw['angle_min']+i*raw['angle_increment']+h)
            if abs(a)>math.radians(25):
                continue
            f=filtered['ranges'][i]
            rv=math.isfinite(r) and raw['range_min']<=r<=raw['range_max']
            fv=math.isfinite(f) and filtered['range_min']<=f<=filtered['range_max']
            raw_filtered_changes+=int(rv!=fv or (rv and fv and abs(r-f)>1e-6))
            invalid_raw+=int(not rv);invalid_filtered+=int(not fv)
            forward.append((math.degrees(a),not rv))
            s=ray_stats[round(math.degrees(a),3)];s['samples']+=1;s['invalid']+=int(not rv)
            if rv:s['finite_ranges'].append(r)
            if i<len(raw['intensities']):s['intensities'].append(raw['intensities'][i])
        run=[];best=[]
        for angle,missing in sorted(forward):
            run=run+[angle] if missing else []
            if len(run)>len(best):best=run
        longest_runs.append({'stamp':stamp,'rays':len(best),
            'beam_cell_width_deg':len(best)*math.degrees(raw['angle_increment']),
            'first_last_span_deg':best[-1]-best[0] if best else 0,
            'angle_start_deg':best[0] if best else None,'angle_end_deg':best[-1] if best else None})
        m=LaserScan();set_message_fields(m,{k:v for k,v in filtered.items() if k!='sectors_degrees'})
        try:
            result=probe.clearance(m,transform)
            gate.append({'stamp':stamp,'result':'PASS',**result})
        except probe.Unsafe as exc:
            gate.append({'stamp':stamp,'result':'FAIL','reason':str(exc)})
    rays=[]
    for angle,s in sorted(ray_stats.items()):
        if not -22<=angle<=-12 and s['invalid']==0:
            continue
        values=s.pop('finite_ranges');intensities=s.pop('intensities')
        rays.append({'body_angle_deg':angle,**s,'invalid_fraction':s['invalid']/s['samples'],
            'finite_range_min_m':min(values) if values else None,
            'finite_range_median_m':statistics.median(values) if values else None,
            'finite_range_max_m':max(values) if values else None,
            'intensity_min':min(intensities) if intensities else None,
            'intensity_max':max(intensities) if intensities else None})
    return {'source':str(directory),'laser_yaw_deg':math.degrees(h),
        'paired_scans':len(gate),'matched_raw_filtered_forward_difference_count':raw_filtered_changes,
        'forward_invalid_raw_observations':invalid_raw,'forward_invalid_filtered_observations':invalid_filtered,
        'header_interval_min_s':min(intervals),'header_interval_max_s':max(intervals),
        'gate_pass_scans':sum(v['result']=='PASS' for v in gate),
        'gate_fail_scans':sum(v['result']=='FAIL' for v in gate),
        'longest_missing_run':max(longest_runs,key=lambda v:v['rays']),
        'rays':rays,'per_scan_gate':gate,'per_scan_missing_run':longest_runs,
        'raw_sdk_measurements_available':False,
        'note':'/scan is post-driver angular compensation; a zero bin may be zero return or unfilled bin. Physical occlusion not proven.'}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path)
    p.add_argument('--probe',type=Path,default=Path('/home/nhomtote/robot_ws/tools/short_mapping_probe.py'))
    args=p.parse_args();print(json.dumps(analyze(args.directory,args.probe),indent=2))
