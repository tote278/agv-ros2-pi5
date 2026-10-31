import json,math,csv,hashlib,sys
from pathlib import Path
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message
sys.path.insert(0,str(Path('tools').resolve()))
from analyze_motion_test import odom_result
out=Path(__file__).parent
base=Path('logs/mit_web_authority_20261020/nav2_acceptance/evidence')
results={}
for name in ['20261024T073433_582109Z_straight','20261023T092740_814074Z_obstacle']:
 p=base/name; r=rosbag2_py.SequentialReader(); r.open(rosbag2_py.StorageOptions(uri=str(p/'rosbag'),storage_id='mcap'),rosbag2_py.ConverterOptions('',''))
 types={x.name:get_message(x.type) for x in r.get_all_topics_and_types()}; rows={}; grids={}; scans=[]
 while r.has_next():
  topic,b,t=r.read_next(); t=t/1e9
  if topic in ['/odom','/odometry/filtered','/cmd_vel','/motor_pwm_left','/motor_pwm_right']:
   rows.setdefault(topic,[]).append((t,deserialize_message(b,types[topic])))
  elif topic in ['/local_costmap/costmap','/global_costmap/costmap']:
   m=deserialize_message(b,types[topic]); grids.setdefault(topic,[]).append((t,bytes((v+1) for v in m.data)))
  elif topic=='/scan':
   m=deserialize_message(b,types[topic]); scans.append((t,list(m.ranges)))
 d={'bag':str((p/'rosbag').resolve()),'sha256_mcap':hashlib.sha256((p/'rosbag/rosbag_0.mcap').read_bytes()).hexdigest(),'topics':list(types),'odom':{k:odom_result([m for t,m in v]) for k,v in rows.items() if k in ['/odom','/odometry/filtered']}}
 cmd=rows.get('/cmd_vel',[]); trans=[]; prev=None
 for t,m in cmd:
  v=(m.linear.x,m.angular.z)
  if v!=prev:trans.append({'unix':t,'linear':v[0],'angular':v[1]});prev=v
 d['command_transitions']=trans; stops=[]
 for i,c in enumerate(trans):
  if i and c['linear']==0 and c['angular']==0 and (trans[i-1]['linear'] or trans[i-1]['angular']):
   z=c['unix']; next_motion=next((v['unix'] for v in trans[i+1:] if v['linear'] or v['angular']),float('inf')); stop={'zero_unix':z,'next_nonzero_unix':None if math.isinf(next_motion) else next_motion,'time_basis':'bag receipt time, NOT physical key release'}
   for topic in ['/odom','/odometry/filtered','/motor_pwm_left','/motor_pwm_right']:
    arr=rows.get(topic,[]); isodom=topic.startswith('/odom')
    def val(m):return m.twist.twist.linear.x if isodom else m.data
    before=[(t,m) for t,m in arr if t<z]; after=[(t,m) for t,m in arr if z<=t<next_motion]
    first=next(((t,m) for t,m in after if abs(val(m))<= (0.001 if isodom else 0) and (not isodom or abs(m.twist.twist.angular.z)<=0.001)),None)
    stop[topic]={'last_pre_zero':{'unix':before[-1][0],'value':val(before[-1][1])} if before else None,'first_zero_or_below_0_001':{'unix':first[0],'delay_s':first[0]-z,'value':val(first[1])} if first else None}
    if isodom and before and first:
     subset=[before[-1][1]]+[m for t,m in after if t<=first[0]]
     stop[topic]['telemetry_path_until_threshold_m']=odom_result(subset)['path_length'] if len(subset)>1 else 0
   stops.append(stop)
 d['stops']=stops
 d['velocity']={topic:{'min':min(m.twist.twist.linear.x for t,m in a),'max':max(m.twist.twist.linear.x for t,m in a),'mean_moving_gt_0_01':sum(m.twist.twist.linear.x for t,m in a if abs(m.twist.twist.linear.x)>.01)/max(1,sum(abs(m.twist.twist.linear.x)>.01 for t,m in a))} for topic,a in rows.items() if topic in ['/odom','/odometry/filtered']}
 d['costmap']={k:{'samples':len(a),'distinct_grids':len(set(v for t,v in a)),'changed_cells_between_first_last':sum(x!=y for x,y in zip(a[0][1],a[-1][1])),'max_changed_cells_adjacent':max([sum(x!=y for x,y in zip(a0[1],a1[1])) for a0,a1 in zip(a,a[1:])],default=0)} for k,a in grids.items()}
 d['scan']={'samples':len(scans),'finite_range_min':min((x for t,a in scans for x in a if math.isfinite(x)),default=None)}
 results[name]=d
 with (out/(name+'_timeseries.csv')).open('w') as f:
  w=csv.writer(f);w.writerow(['bag_unix_s','topic','x_or_pwm','y','yaw_rad','linear_m_s','angular_rad_s'])
  for topic,a in rows.items():
   for t,m in a:
    if topic in ['/odom','/odometry/filtered']:
     q=m.pose.pose.orientation;w.writerow([t,topic,m.pose.pose.position.x,m.pose.pose.position.y,math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z)),m.twist.twist.linear.x,m.twist.twist.angular.z])
    elif topic=='/cmd_vel':w.writerow([t,topic,'','','',m.linear.x,m.angular.z])
    else:w.writerow([t,topic,m.data])
(out/'bag_analysis.json').write_text(json.dumps(results,indent=2,allow_nan=False))
print(json.dumps(results,indent=2))
