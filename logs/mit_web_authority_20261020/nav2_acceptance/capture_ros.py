#!/usr/bin/env python3
"""Passive ROS bag + redacted HTTP state. Never ARM, Goal, STOP or write an API."""
import argparse,datetime,hashlib,json,os,re,signal,subprocess,time,urllib.request
from pathlib import Path

ROOT=Path('/home/nhomtote/robot_ws')
HERE=Path(__file__).resolve().parent
TOPICS=('/cmd_vel','/command/status','/odom','/odometry/filtered','/imu/data_raw',
        '/tf','/tf_static','/scan','/scan_filtered','/map','/esp32_safety',
        '/motor_pwm_left','/motor_pwm_right','/global_costmap/costmap',
        '/local_costmap/costmap','/plan','/local_plan','/navigate_to_pose/_action/status')
REQUIRED={'/cmd_vel','/odom','/odometry/filtered','/imu/data_raw','/tf','/scan_filtered'}

def status():
    with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=.8) as response:
        s=json.load(response)
    c=s.get('control') or {};rs=(s.get('robot_safety') or {}).get('status') or {};m=c.get('command_mux') or {};w=c.get('web_authority') or {}
    return {'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'monotonic':time.monotonic(),
            'ros_ready':s.get('ros_ready'),'mode':s.get('mode'),'map':s.get('selected_map'),
            'pose':s.get('pose'),'localization':s.get('localization_state'),'navigation_ready':s.get('navigation_ready'),
            'nav_state':s.get('nav_state'),'active_goal':s.get('active_goal'),'feedback':s.get('nav_feedback'),
            'safety_fresh':(s.get('robot_safety') or {}).get('fresh'),
            'context':rs.get('context'),'stop_transaction':rs.get('stop_transaction'),
            'uart':rs.get('uart'),'core_telemetry_fresh':rs.get('core_telemetry_fresh'),
            'grant':{k:(rs.get('manual_approval') or {}).get(k) for k in ('scope','authorized','command_profile','reason','expires_at_unix','odometry_trusted')},
            'mux':{k:m.get(k) for k in ('phase','active_source','requested_source','armed','lease_id','generation','reason','last_output','graph_errors','motion_authorized')},
            'client_authority':{k:w.get(k) for k in ('phase','source','owned','ready','reason')},
            'command_epoch':c.get('command_epoch'),'physical_result':'NOT_VERIFIED'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('label',help='straight | turn | stop_load | cutoff | obstacle | STATIC_ONLY')
    p.add_argument('--seconds',type=float,default=180)
    a=p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,48}',a.label) or not 0<a.seconds<=600:p.error('label invalid or duration outside (0,600]')
    import rclpy
    rclpy.init();n=rclpy.create_node('totet_acceptance_readonly_discovery')
    until=time.monotonic()+2
    while time.monotonic()<until:rclpy.spin_once(n,timeout_sec=.1)
    available=dict(n.get_topic_names_and_types());nodes=n.get_node_names()
    pubs=[x.node_name for x in n.get_publishers_info_by_topic('/cmd_vel')]
    subscribers=[x.node_name for x in n.get_subscriptions_info_by_topic('/cmd_vel')]
    n.destroy_node();rclpy.shutdown()
    if any('rosbag2_recorder' in x for x in nodes):raise SystemExit('Recorder already exists; do not start a duplicate.')
    if pubs!=['totet_command_arbiter'] or subscribers!=['cmd_vel_usb']:raise SystemExit('Unexpected command topology; no capture started.')
    if REQUIRED-set(available):raise SystemExit('Missing required topics: '+str(sorted(REQUIRED-set(available))))
    before=status()
    if not before['ros_ready']:raise SystemExit('API ROS is not ready; no capture started.')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    run=HERE/'evidence'/(stamp+'_'+a.label);run.mkdir(parents=True,exist_ok=False)
    selected=[x for x in TOPICS if x in available]
    metadata={'label':a.label,'duration_limit_sec':a.seconds,'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'topics':selected,'missing_optional_topics':[x for x in TOPICS if x not in available],
              'command_publishers':pubs,'command_subscribers':subscribers,'before':before,
              'physical_result':'NOT_VERIFIED','operator_measurements_required':True}
    if (ROOT/'logs/mit_web_authority_20261020/web_nav2_only/unchanged_sha.json').exists():
        metadata['source_sha256']={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in json.loads((ROOT/'logs/mit_web_authority_20261020/web_nav2_only/unchanged_sha.json').read_text())}
    (run/'context.json').write_text(json.dumps(metadata,indent=2))
    print('PASSIVE CAPTURE:',run,flush=True)
    print('No robot commands. Operator controls motion separately. Ctrl+C ends logging ONLY; STOP robot separately.',flush=True)
    cmd=['ros2','bag','record','--include-hidden-topics','--storage','mcap','--output',str(run/'rosbag'),
         '--qos-profile-overrides-path',str(HERE/'record_qos.yaml'),'--topics',*selected]
    interrupted=False
    def finish(*_):
        nonlocal interrupted
        interrupted=True
    signal.signal(signal.SIGINT,finish);signal.signal(signal.SIGTERM,finish)
    with (run/'recorder.log').open('w') as log,(run/'status.jsonl').open('w') as states:
        child=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        deadline=time.monotonic()+20
        ready=False
        try:
            while not interrupted and time.monotonic()<deadline and child.poll() is None:
                if not ready and 'Recording...' in (run/'recorder.log').read_text(errors='replace'):
                    ready=True;deadline=time.monotonic()+a.seconds
                    print('READY: ghi log thụ động. Chỉ operator điều khiển ở terminal/app khác.',flush=True)
                try:item=status()
                except Exception as e:item={'monotonic':time.monotonic(),'http_error':type(e).__name__}
                states.write(json.dumps(item,allow_nan=False)+'\n');states.flush();time.sleep(.2)
        finally:
            if child.poll() is None:os.killpg(child.pid,signal.SIGINT)
            try:code=child.wait(timeout=20)
            except subprocess.TimeoutExpired:raise SystemExit('Recorder did not close; inspect OWNED PID '+str(child.pid)+'; no stack process touched.')
    bag=run/'rosbag';closed=(bag/'metadata.yaml').exists()
    (run/'capture_result.json').write_text(json.dumps({'exit_code':code,'bag_closed':closed,'recording_ready':ready,'physical_result':'NOT_VERIFIED','stop_robot_separately':True},indent=2))
    print('BAG_CLOSED',closed,'physical result NOT_VERIFIED; measurements/operator approval still required.')
    if not closed or not ready:raise SystemExit(1)
if __name__=='__main__':main()
