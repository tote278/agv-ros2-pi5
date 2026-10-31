"""Bounded read-only ROS audit: subscriptions and GetParameters ONLY.

Never creates a publisher/action client or executes any robot command. Outputs
timestamped evidence for the Web report; native ROS topics remain untouched.
"""
import argparse
import json
import math
import hashlib
import subprocess
import time
import urllib.request
from collections import Counter
from pathlib import Path

import rclpy
from rcl_interfaces.srv import GetParameters
from nav_msgs.msg import OccupancyGrid
from sensor_msgs.msg import LaserScan
from rclpy.qos import qos_profile_sensor_data, QoSProfile, ReliabilityPolicy, DurabilityPolicy


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--http-only',action='store_true')
    args=parser.parse_args()
    before=time.monotonic()
    status=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3))
    http={'GET_status_ms':round((time.monotonic()-before)*1000,3),
        'observed_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        'status':{key:status.get(key) for key in ('mode','nav_state','active_goal','pose','raw_tf_pose','amcl_diagnostics',
        'localization_required','localization_confirmation','localization_timing','navigation_ready','nav2_active',
        'rates','tf_health','lifecycle_states','esp32','safety_stop','velocity','control','selected_map')}}
    processes=subprocess.check_output(['ps','-eo','pid,ppid,args'],text=True).splitlines()
    http['core_processes']=[line for line in processes if any(x in line for x in
        ('/lib/pi_esp32_bridge/','/lib/nav2_','/lib/slam_toolbox/','/lib/robot_localization/','/lib/sllidar_ros2/','static_transform_publisher'))]
    root=Path(__file__).resolve().parents[2]
    files=['src/pi_esp32_bridge/config/nav2_conservative.yaml','start_mapping_tmux.sh','start_nav2_tmux.sh',
        'maps/totet_20261010_102243.yaml','maps/totet_20261010_102243.pgm','mobile_app/config/control_pin.json']
    http['protected_sha256']={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in files if (root/name).is_file()}
    if args.http_only:
        args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(http,indent=2))
        print(json.dumps({key:http['status'][key] for key in ('nav_state','active_goal','velocity','safety_stop','localization_confirmation','navigation_ready')},indent=2));return
    rclpy.init()
    node=rclpy.create_node('totet_web_readonly_audit_'+str(int(time.time())))
    data={'observed_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'method':'GET parameters + subscribe only','parameters':{},'topics':{},'http':http}
    qos=QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.TRANSIENT_LOCAL)
    def grid(msg,topic):
        counts=Counter(msg.data)
        data['topics'][topic]={'type':'OccupancyGrid','frame':msg.header.frame_id,
            'width':msg.info.width,'height':msg.info.height,'resolution':msg.info.resolution,
            'stamp':msg.header.stamp.sec+msg.header.stamp.nanosec/1e9,
            'occupied_100':counts[100],'inscribed_99':counts[99],
            'inflation_1_98':sum(n for v,n in counts.items() if 0<v<99),'free_0':counts[0],'unknown':counts[-1]}
    topics=['/map','/local_costmap/costmap','/global_costmap/costmap','/local_costmap/obstacle_layer','/global_costmap/obstacle_layer']
    subscriptions=[node.create_subscription(OccupancyGrid,t,lambda m,t=t:grid(m,t),qos) for t in topics]
    def scan(msg):
        data['topics']['/scan']={'frame':msg.header.frame_id,'samples':len(msg.ranges),
            'valid':sum(math.isfinite(x) and msg.range_min<=x<=msg.range_max for x in msg.ranges),
            'zero':sum(x==0 for x in msg.ranges),'inf':sum(math.isinf(x) for x in msg.ranges),
            'nan':sum(math.isnan(x) for x in msg.ranges),'range_min':msg.range_min,'range_max':msg.range_max}
    subscriptions.append(node.create_subscription(LaserScan,'/scan',scan,qos_profile_sensor_data))
    common=['plugins','footprint','footprint_padding','resolution','inflation_layer.inflation_radius','inflation_layer.cost_scaling_factor',
        'obstacle_layer.enabled','obstacle_layer.observation_sources','obstacle_layer.scan.marking','obstacle_layer.scan.clearing',
        'obstacle_layer.scan.topic','obstacle_layer.scan.observation_persistence','obstacle_layer.scan.expected_update_rate',
        'obstacle_layer.scan.inf_is_valid','obstacle_layer.scan.obstacle_min_range','obstacle_layer.scan.obstacle_max_range',
        'obstacle_layer.scan.raytrace_min_range','obstacle_layer.scan.raytrace_max_range']
    queries={'/local_costmap/local_costmap':common,'/global_costmap/global_costmap':common,
        '/controller_server':['controller_plugins','FollowPath.plugin','FollowPath.critics','FollowPath.PathAlign.scale',
        'FollowPath.GoalAlign.scale','FollowPath.PathDist.scale','FollowPath.GoalDist.scale',
        'FollowPath.Oscillation.scale','FollowPath.Oscillation.oscillation_reset_dist','FollowPath.Oscillation.oscillation_reset_angle',
        'FollowPath.min_vel_x','FollowPath.max_vel_x','FollowPath.min_speed_xy','FollowPath.max_speed_xy',
        'FollowPath.min_speed_theta','FollowPath.max_vel_theta','FollowPath.sim_time','FollowPath.vx_samples','FollowPath.vtheta_samples'],
        '/bt_navigator':['default_nav_to_pose_bt_xml'], '/velocity_smoother':['feedback','max_velocity']}
    try:
        for owner,names in queries.items():
            client=node.create_client(GetParameters,owner+'/get_parameters')
            if not client.wait_for_service(timeout_sec=1.):
                data['parameters'][owner]={'unavailable':True};continue
            req=GetParameters.Request();req.names=names;future=client.call_async(req)
            rclpy.spin_until_future_complete(node,future,timeout_sec=2.)
            if not future.done():data['parameters'][owner]={'timeout':True};continue
            values={}
            for key,v in zip(names,future.result().values):
                attrs={1:'bool_value',2:'integer_value',3:'double_value',4:'string_value',
                    6:'bool_array_value',7:'integer_array_value',8:'double_array_value',9:'string_array_value'}
                value=getattr(v,attrs[v.type]) if v.type in attrs else None
                values[key]=list(value) if v.type>=6 else value
            data['parameters'][owner]=values
        deadline=time.monotonic()+3
        while time.monotonic()<deadline:rclpy.spin_once(node,timeout_sec=.1)
        data['topic_publishers']={t:node.count_publishers(t) for t in topics+['/cmd_vel','/odom','/scan']}
        data['nodes']=sorted(node.get_node_names())
        # Analytical comparison only: no live SetParameters request.
        inscribed=.07+.02
        data['inflation_offline_comparison']={'radius_m':.18,'padded_inscribed_radius_m':inscribed,
            'raw_costs':[{'distance_m':d,'factor_4':int(252*math.exp(-4*(d-inscribed))),
                'factor_7':int(252*math.exp(-7*(d-inscribed)))} for d in [.10,.12,.15,.18]],
            'status':'NOT APPLIED; dynamics/clearance must be operator-validated'}
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(data,indent=2))
        print(json.dumps({'output':str(args.output),'parameters_nodes':len(data['parameters']),'topics':data['topics'],'inflation':data['inflation_offline_comparison']},indent=2))
    finally:
        node.destroy_node();rclpy.shutdown()


if __name__=='__main__':main()
