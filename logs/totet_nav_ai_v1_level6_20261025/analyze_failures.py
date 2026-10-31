"""Postprocess captured inputs only; never advance simulation or sample RNG."""
import json,math
from pathlib import Path
import numpy as np
ROOT=Path(__file__).parent

def ray_box(origin,dirs,b):
 with np.errstate(divide='ignore',invalid='ignore'):
  lo=np.array([b['x']-b['hx'],b['y']-b['hy']]);hi=np.array([b['x']+b['hx'],b['y']+b['hy']]);a=(lo-origin)/dirs;c=(hi-origin)/dirs
  near=np.max(np.minimum(a,c),axis=1);far=np.min(np.maximum(a,c),axis=1)
 return np.where((far>=near)&(far>=0),np.maximum(near,0),np.inf)

def sensor_support(d):
 f=d['tail'][-1];prev=d['tail'][-2] if len(d['tail'])>1 else None;o=np.array(f['input_observation']);pose=np.array(f['pre_pose']);ang=np.linspace(-math.pi,math.pi,36,endpoint=False)+pose[2];dirs=np.c_[np.cos(ang),np.sin(ang)];ranges=o[:36]*4;valid=o[36:72]>.5;result=[]
 for obj in d['result']['classification']['objects']:
  if not obj['intersects_lidar_plane']:
   result.append({'id':obj['id'],'kind':obj['kind'],'geometric_input_beams':0,'valid_range_consistent_beams':0,'reason':'outside_lidar_height'});continue
  if obj['kind']=='boundary':
   width=d['width'];dist=np.full(36,np.inf)
   with np.errstate(divide='ignore',invalid='ignore'):
    for axis in [0,1]:
     for edge in [-width/2,width/2]:
      t=(edge-pose[axis])/dirs[:,axis];dist=np.minimum(dist,np.where(t>0,t,np.inf))
  else:
   b=dict(obj['box'])
   if obj['kind']=='dynamic' and prev:
    for bb in prev['dynamic_boxes']:
     if bb['id']==obj['id']:b.update(x=bb['x'],y=bb['y'])
   dist=ray_box(pose[:2],dirs,b)
  geo=np.isfinite(dist)&(dist<=4);agree=geo&valid&(np.abs(dist-ranges)<=.03)
  result.append({'id':obj['id'],'kind':obj['kind'],'geometric_input_beams':int(geo.sum()),'valid_range_consistent_beams':int(agree.sum()),'reason':'No semanticidentity inferred; range consistency<=3cm, other objects mayocclude'})
 return result
rows=[]
for p in sorted((ROOT/'latest_failures/trajectories').glob('*.json')):
 d=json.loads(p.read_text());r=d['result'];tail=d['tail'];row={'seed':r['seed'],'objects':r['classification']['objects'],'sensor_support':sensor_support(d),'turning':r['classification']['turning'],'v':r['linear_mps'],'w':r['angular_radps'],'remaining_goal_m':r['remaining_m'],'last_input_heading_rad':r['classification']['input_local_heading_rad'],'last10_rewards':[f['reward'] for f in tail[-10:]],'last10_clearance_reward':[f['reward_breakdown'].get('clearance') for f in tail[-10:]],'episode_reward':r['return'],'reward_totals':r['reward_totals'],'plot':str(p.with_suffix('.png'))}
 rows.append(row)
(ROOT/'failure_analysis.json').write_text(json.dumps(rows,indent=2))
lines=['# Latest400k — all9exactlyreplayed collisions','', '| Seed | Object | Plane0.15m | Input beams consistent | v / w | DistanceGoal | EpisodeReward |','|---|---|---|---|---|---|---|']
for r in rows:
 obj=r['objects'][0];sup=r['sensor_support'][0];lines.append(f"|{r['seed']}|{obj['kind']}|{obj['intersects_lidar_plane']}|{sup['valid_range_consistent_beams']}/{sup['geometric_input_beams']}|{r['v']:.3f}/{r['w']:.3f}|{r['remaining_goal_m']:.2f}m|{r['episode_reward']:.2f}|")
lines+=['','All9episode totalspositive doesnotprovecollisionwasrewarded. Finalcollisionpenalty-60andclearance-0.15 present; examine last10perstep rewards inJSON. Nearboundary finalstepsalreadynegative. Keep quality/collision gates, neverselectbyrawrewardonly.','Heightintersection is necessary, notsufficient forobservation. Beam/rangeagreement fromactualpreviousinput, notnewscan/reconstructedsemanticdetection. Lowobjectalwaysunseenbyheight.','']
for r in rows:lines += [f"## Seed{r['seed']}",f"![trajectory]({Path(r['plot']).relative_to(ROOT)})",'']
(ROOT/'FAILURES.md').write_text('\n'.join(lines));print('\n'.join(lines[:15]))
