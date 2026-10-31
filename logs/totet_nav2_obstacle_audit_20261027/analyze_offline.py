"""Analyze captured evidence only; no ROS/network/control interfaces."""
import json,math,collections,datetime,hashlib
from pathlib import Path
P=Path(__file__).parent
b=json.loads((P/'live_baseline.json').read_text());s=json.loads((P/'costmap_scan_snapshot.json').read_text());p=json.loads((P/'live_parameters.json').read_text())
r={'scope':'Stationary passive snapshot, not a dynamic obstacle test','rates':{},'grids':{},'scan':{}}
for t,v in b['sample_receive_times'].items():r['rates'][t]={'messages':len(v),'receive_hz':(len(v)-1)/(v[-1]-v[0]) if len(v)>1 else None,'largest_gap_sec':max((y-x for x,y in zip(v,v[1:])),default=None)}
def yaw(q):return math.atan2(2*(q['w']*q['z']+q['x']*q['y']),1-2*(q['y']**2+q['z']**2))
def cell(g,x,y):
 i=g['info'];o=i['origin'];a=yaw(o['orientation']);dx=x-o['position']['x'];dy=y-o['position']['y'];ix=math.floor((dx*math.cos(a)+dy*math.sin(a))/i['resolution']);iy=math.floor((-dx*math.sin(a)+dy*math.cos(a))/i['resolution'])
 return (ix,iy) if 0<=ix<i['width'] and 0<=iy<i['height'] else None
scan=s['/scan'];rr=scan['ranges'];valid=[x for x in rr if math.isfinite(x) and scan['range_min']<=x<=scan['range_max']]
r['scan']={'frame':scan['header']['frame_id'],'beams':len(rr),'valid':len(valid),'nan':sum(math.isnan(x) for x in rr),'inf':sum(math.isinf(x) for x in rr),'zero':rr.count(0),'min_valid_m':min(valid),'max_valid_m':max(valid),'range_min':scan['range_min'],'range_max':scan['range_max'],'angle_min':scan['angle_min'],'angle_max':scan['angle_max'],'scan_time':scan['scan_time']}
for name,frame in [('/local_costmap/costmap','odom'),('/global_costmap/costmap','map')]:
 g=s[name];i=g['info'];h=collections.Counter(g['data']);z={'frame':g['header']['frame_id'],'width':i['width'],'height':i['height'],'resolution':i['resolution'],'histogram':dict(sorted(h.items())),'goal_cells_current_only':{}}
 for label,x,y in [('earlier_goal',2.32,.36),('latest_goal',2.876,.040),('earlier_plan_start',.72,.52)]:
  if frame=='map':
   c=cell(g,x,y);z['goal_cells_current_only'][label]={'xy':[x,y],'cell':c,'occupancy':g['data'][c[1]*i['width']+c[0]] if c else None}
 tf=b['tf'][frame+'<-laser']['transform'];a=yaw(tf['rotation']);x0=tf['translation']['x'];y0=tf['translation']['y'];cnt=near=0
 for j,d in enumerate(rr):
  if not math.isfinite(d) or not max(scan['range_min'],.05)<=d<=2.5:continue
  aa=a+scan['angle_min']+j*scan['angle_increment'];c=cell(g,x0+d*math.cos(aa),y0+d*math.sin(aa))
  if c is None:continue
  cnt+=1;ix,iy=c
  near+=any(g['data'][y*i['width']+x]>=99 for x in range(max(0,ix-1),min(i['width'],ix+2)) for y in range(max(0,iy-1),min(i['height'],iy+2)))
 z['approx_static_scan_association']={'in_grid_returns_under_2_5m':cnt,'near_occupied_3x3':near,'caveat':'Latest TF and latest grid/scan are not exactly synchronized; no claim of detection recall or dynamic clearing.'}
 r['grids'][name]=z
 # actual captured OccupancyGrid, not synthetic planner output
 scale=3 if frame=='map' else 10
 svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{i["width"]*scale}" height="{i["height"]*scale}" viewBox="0 0 {i["width"]} {i["height"]}"><title>Captured {name}; stationary, no historical trajectory</title>']
 for yy in range(i['height']):
  for xx in range(i['width']):
   v=g['data'][yy*i['width']+xx]
   if v==0:continue
   color='#aaa' if v<0 else ('#111' if v>=99 else f'rgb(255,{255-int(v*2.4)},{255-int(v*2.4)})')
   svg.append(f'<rect x="{xx}" y="{i["height"]-1-yy}" width="1" height="1" fill="{color}"/>')
 svg.append('</svg>');(P/(frame+'_costmap_snapshot.svg')).write_text(''.join(svg))
cov=b['http']['status']['amcl_diagnostics']['covariance'];r['amcl_sigma']={'x_m':math.sqrt(cov['x_variance']),'y_m':math.sqrt(cov['y_variance']),'yaw_deg':math.degrees(math.sqrt(cov['yaw_variance'])),'not_ground_truth':True}
(P/'snapshot_analysis.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2)[:10000])
# Complete live parameter tables, all listed DWB and costmap defaults included.
lines=['# Tham số Nav2 thực đọc ngày 27/10/2026','', 'Nguồn: GetParameters read-only, `live_baseline.json` và `live_parameters.json`. Không param set. BT thực dùng `totet_nav_direct.xml`: replan 1 Hz; expected_planner_frequency=5 chỉ là kỳ vọng kiểm tra thời gian planner.','']
for n,values in p.items():
 lines.extend(['## '+n,'','| Tham số | Giá trị live |','|---|---|'])
 lines.extend('| '+k+' | `'+json.dumps(v,ensure_ascii=False)+'` |' for k,v in sorted(values.items()));lines.append('')
lines+=['## Diễn giải giới hạn','', '- DWB 10 Hz, sim_time 1,2 s: ở 0,10 m/s chân trời tịnh tiến tối đa khoảng 0,12 m, không chứng minh tuning sai.', '- Goal checker xy=0,10 m, yaw=0,70 rad (~40,1°); không đồng nghĩa nghiệm thu hướng 15°.', '- 12 × 16 mẫu vận tốc không phải chứng minh quỹ đạo đã thực thi. Không có recorded DWB evaluation của lượt chạy để chấm critic.', '- Không sửa planner/controller, footprint, inflation hoặc timeout.']
(P/'NAV2_PARAMETERS.md').write_text('\n'.join(lines)+'\n')
