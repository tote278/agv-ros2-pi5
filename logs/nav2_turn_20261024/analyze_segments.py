import json,math,sys,hashlib
from pathlib import Path
from datetime import datetime,timezone
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message
sys.path.insert(0,str(Path('tools').resolve()))
from analyze_motion_test import odom_result,integrate_gyro
P=Path(__file__).parent;bag=Path('logs/mit_web_authority_20261020/nav2_acceptance/evidence/20261024T101052_774337Z_turn/rosbag')
r=rosbag2_py.SequentialReader();r.open(rosbag2_py.StorageOptions(uri=str(bag),storage_id='mcap'),rosbag2_py.ConverterOptions('',''))
types={x.name:get_message(x.type) for x in r.get_all_topics_and_types()};rows={k:[] for k in ['/odom','/odometry/filtered','/imu/data_raw']};trans=[];states=[];prev=None;prevstate=None
while r.has_next():
 k,b,t=r.read_next();t/=1e9
 if k in rows:rows[k].append((t,deserialize_message(b,types[k])))
 elif k=='/cmd_vel':
  m=deserialize_message(b,types[k]);v=[m.linear.x,m.angular.z]
  if v!=prev:trans.append({'unix':t,'utc':datetime.fromtimestamp(t,timezone.utc).isoformat(),'velocity':v});prev=v
 elif k=='/command/status':
  m=json.loads(deserialize_message(b,types[k]).data);v={x:m.get(x) for x in ['phase','active_source','armed','reason']}
  if v!=prevstate:states.append({'unix':t,'utc':datetime.fromtimestamp(t,timezone.utc).isoformat(),**v});prevstate=v
windows=[]
for i,v in enumerate(trans[:-1]):
 if any(v['velocity']):windows.append((v['unix'],trans[i+1]['unix'],'nonzero'))
if windows:windows.append((windows[0][0],min(a[-1][0] for a in rows.values()),'first_nonzero_to_common_end'))
result=[]
for start,end,label in windows:
 entry={'label':label,'start_utc':datetime.fromtimestamp(start,timezone.utc).isoformat(),'end_utc':datetime.fromtimestamp(end,timezone.utc).isoformat(),'duration_s':end-start,'metrics':{}}
 for k,a in rows.items():
  subset=[(t,m) for t,m in a if start<=t<=end];messages=[m for t,m in subset]
  metrics=integrate_gyro(messages) if k=='/imu/data_raw' else odom_result(messages)
  if metrics:
   metrics['angle_deg']=math.degrees(metrics['yaw'] if k=='/imu/data_raw' else metrics['delta_yaw']);metrics['first_bag_unix']=subset[0][0];metrics['last_bag_unix']=subset[-1][0]
  entry['metrics'][k]=metrics
 result.append(entry)
report={'bag':str(bag.resolve()),'mcap_sha256':hashlib.sha256((bag/'rosbag_0.mcap').read_bytes()).hexdigest(),'command_transitions':trans,'mux_transitions':states,'windows':result,'method':'Bag receive times select samples; angular deltas from unwrapped odom quaternion and trapezoidal IMU gyro/header times. No endpoint interpolation; actual first/last sample timestamps recorded. Nonzero window alone excludes stopping tail. No external angle assumed; gyro is EKF input, not independent groundtruth.'}
(P/'segmented_analysis.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'commands':trans,'windows':[{**{k:v for k,v in a.items() if k!='metrics'},'angles':{k:v['angle_deg'] if v else None for k,v in a['metrics'].items()}} for a in result],'mux':states[-6:]},indent=2))
