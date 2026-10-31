#!/usr/bin/env python3
"""Read a bag offline; separate body motion from SLAM correction. No publishers."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message


def yaw(q):
    return math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))


def pose(p):
    return p.position.x, p.position.y, yaw(p.orientation)


def tfpose(t):
    return t.translation.x, t.translation.y, yaw(t.rotation)


def compose(a, b):
    x,y,h = a; u,v,k = b
    return x+math.cos(h)*u-math.sin(h)*v, y+math.sin(h)*u+math.cos(h)*v, h+k


def project(delta, heading):
    return delta[0]*math.cos(heading)+delta[1]*math.sin(heading)


def summarize(values):
    if not values:
        return {'count': 0}
    return {'count':len(values),'sum':sum(values),'mean':sum(values)/len(values),
        'min':min(values),'max':max(values),'positive':sum(v>1e-6 for v in values),
        'negative':sum(v< -1e-6 for v in values)}


def analyze(path):
    reader=rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=str(path),storage_id=''),
                rosbag2_py.ConverterOptions('',''))
    types={t.name:get_message(t.type) for t in reader.get_all_topics_and_types()}
    measurements=defaultdict(list); previous={}; mo=None; ob=None; command=None; command_time=0
    total_forward_commands=0; total_map_pairs=0; covariances=[]
    for_next=set(('/cmd_vel','/odom','/odometry/filtered','/tf'))
    while reader.has_next():
        topic,blob,time_ns=reader.read_next()
        if topic not in for_next: continue
        m=deserialize_message(blob,types[topic])
        if topic=='/cmd_vel':
            command=m; command_time=time_ns
            if m.linear.x>0 and abs(m.angular.z)<.01:
                total_forward_commands+=1
                measurements['positive_straight_command_mps'].append(m.linear.x)
            continue
        forward=(command is not None and command.linear.x>0 and abs(command.angular.z)<.01
                 and 0<=time_ns-command_time<500_000_000)
        if topic in ('/odom','/odometry/filtered'):
            p=pose(m.pose.pose)
            if forward:
                measurements[topic+' vx_mps'].append(m.twist.twist.linear.x)
                if topic in previous:
                    old,old_time=previous[topic]
                    if 0<time_ns-old_time<300_000_000:
                        delta=(p[0]-old[0],p[1]-old[1])
                        heading=old[2]+math.atan2(math.sin(p[2]-old[2]),math.cos(p[2]-old[2]))/2
                        raw=project(delta,heading)
                        measurements[topic+' forward_raw_m'].append(raw)
                        measurements[topic+' forward_visual_pi_m'].append(-raw)
                if topic=='/odometry/filtered': covariances.append([m.pose.covariance[i] for i in (0,7,35)])
            previous[topic]=(p,time_ns)
        if topic=='/tf':
            old_mo,old_ob=mo,ob
            changed=False
            for t in m.transforms:
                if t.header.frame_id=='map' and t.child_frame_id=='odom':
                    mo=tfpose(t.transform); changed=True
                elif t.header.frame_id=='odom' and t.child_frame_id=='base_link':
                    ob=tfpose(t.transform); changed=True
            if changed and forward and all(p is not None for p in (old_mo,old_ob,mo,ob)):
                old=compose(old_mo,old_ob); from_odom=compose(old_mo,ob); new=compose(mo,ob)
                body=project((from_odom[0]-old[0],from_odom[1]-old[1]),old[2])
                correction=project((new[0]-from_odom[0],new[1]-from_odom[1]),old[2])
                measurements['map forward_from_odom_m'].append(body)
                measurements['map forward_from_slam_correction_m'].append(correction)
                measurements['map forward_raw_m'].append(body+correction)
                measurements['map forward_visual_pi_m'].append(-body-correction)
                total_map_pairs+=1
    return {'bag':str(path),'offline_read_only':True,
        'positive_straight_command_count':total_forward_commands,'map_pair_updates':total_map_pairs,
        'projection_convention':'positive=motion along heading; visual_pi=-raw by geometry',
        'metrics':{name:summarize(v) for name,v in measurements.items()},
        'forward_filtered_pose_covariance_x_y_yaw_last':covariances[-1] if covariances else None,
        'warning':'Historic shadow-mode bag TF may be bridge-owned, not current EKF-owned. This analyzer never supplies physical ground truth.'}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('bag',type=Path)
    args=parser.parse_args()
    print(json.dumps(analyze(args.bag.resolve()),indent=2))


if __name__=='__main__':
    main()
