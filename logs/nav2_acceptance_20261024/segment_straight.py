"""Offline partition of existing CSV; no ROS, interpolation explicitly labelled."""
import bisect,csv,json,math,hashlib
from pathlib import Path
from datetime import datetime,timezone
P=Path(__file__).resolve().parent
rows=list(csv.DictReader((P/'20261024T073433_582109Z_straight_timeseries.csv').open()))
a=json.loads((P/'bag_analysis.json').read_text())['20261024T073433_582109Z_straight']
trans=a['command_transitions'];windows=[]
for i,v in enumerate(trans):
 if v['linear'] or v['angular']:
  windows.append((v['unix'],trans[i+1]['unix']))
assert len(windows)==3
streams={}
for topic in ['/odom','/odometry/filtered']:
 s=[];last=None;unwrapped=0
 for r in rows:
  if r['topic']!=topic:continue
  yaw=float(r['yaw_rad'])
  unwrapped=yaw if last is None else unwrapped+math.atan2(math.sin(yaw-last),math.cos(yaw-last));last=yaw
  s.append([float(r['bag_unix_s']),float(r['x_or_pwm']),float(r['y']),unwrapped,float(r['linear_m_s']),float(r['angular_rad_s'])])
 streams[topic]=s

def interp(s,t):
 ts=[r[0] for r in s];i=bisect.bisect_right(ts,t)-1
 assert 0<=i<len(s)-1,(t,ts[0],ts[-1])
 l,r=s[i:i+2];u=(t-l[0])/(r[0]-l[0])
 return [t]+[l[k]+u*(r[k]-l[k]) for k in range(1,6)],{'before_unix':l[0],'after_unix':r[0],'bracket_ms':1000*(r[0]-l[0])}
def metrics(s,start,end):
 l,lb=interp(s,start);r,rb=interp(s,end);v=[l]+[x for x in s if start<x[0]<end]+[r]
 return {'path_m':sum(math.hypot(y[1]-x[1],y[2]-x[2]) for x,y in zip(v,v[1:])), 'displacement_m':math.hypot(r[1]-l[1],r[2]-l[2]),'yaw_deg':math.degrees(r[3]-l[3]),'integrated_linear_twist_m':sum((y[0]-x[0])*(x[4]+y[4])/2 for x,y in zip(v,v[1:])),'start_bracket':lb,'end_bracket':rb,'samples_inside':len(v)-2}
segments=[]
for i,(start,end) in enumerate(windows):
 segments.append({'label':f'NONZERO_{i+1}','start_unix':start,'end_unix':end})
 if i<2:segments.append({'label':f'ZERO_GAP_{i+1}','start_unix':end,'end_unix':windows[i+1][0]})
last=min(s[-2][0] for s in streams.values())
segments.append({'label':'AFTER_FINAL_ZERO_TO_COMMON_BAG_END','start_unix':windows[-1][1],'end_unix':last})
for x in segments:
 x['duration_s']=x['end_unix']-x['start_unix']
 for k in ['start','end']:x[k+'_utc']=datetime.fromtimestamp(x[k+'_unix'],timezone.utc).isoformat()
 x['telemetry']={k:metrics(s,x['start_unix'],x['end_unix']) for k,s in streams.items()}
totals={k:metrics(s,windows[0][0],windows[-1][1]) for k,s in streams.items()}
for topic in streams:
 for key in ['path_m','integrated_linear_twist_m','yaw_deg']:
  assert abs(sum(x['telemetry'][topic][key] for x in segments[:-1])-totals[topic][key])<1e-8
result={'source_csv_sha256':hashlib.sha256((P/'20261024T073433_582109Z_straight_timeseries.csv').read_bytes()).hexdigest(),'method':'Command boundaries are bag receive times, not physical key release. Linear interpolation of pose/unwrapped yaw/twist at boundaries; bracket widths retained. Disjoint nonzero and ZERO windows; physical measurements not assigned without time provenance.','segments':segments,'first_nonzero_to_final_zero_including_gaps':totals,'operator_distance':{'left_m':.58,'right_m':.65,'assigned_segment':None,'reason':'No timestamps of physical measurement endpoints or key release in supplied evidence. Do not equate 0.615m wheel average to body pose path or compare to individual command segment.'}}
(P/'segmented_straight.json').write_text(json.dumps(result,indent=2)+'\n')
for x in segments:print(x['label'],x['start_utc'],x['end_utc'],round(x['duration_s'],6),[(k,round(v['path_m']*100,3)) for k,v in x['telemetry'].items()])
print('TO FINAL ZERO',[(k,v['path_m']) for k,v in totals.items()])
