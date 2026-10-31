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

rows=[];turns={}
for p in sorted((ROOT/'benchmark_v1/trajectories').glob('*.json')):
 d=json.loads(p.read_text());r=d['result'];tail=d['tail'];key=r['policy']
 for f in tail:
  o=f['input_observation'];near_goal=math.dist(f['pose'][:2],r['goal'])<1
  ranges=np.array(o[:36])*4;valid=np.array(o[36:72])>.5;near_obstacle=bool(np.any(ranges[valid]<.35))
  if abs(f['velocity_after'][1])>.1 and (near_goal or near_obstacle):turns.setdefault(key,[]).append(f['velocity_after'][0])
 if not r['collision']:continue
 support=sensor_support(d)
 rows.append({'policy':key,'seed':r['seed'],'support':support,'classification':r['classification'],'v':r['linear_mps'],'w':r['angular_radps'],'reward_totals':r['reward_totals'],'return':r['return'],'plot':str(p.with_suffix('.png').relative_to(ROOT))})
(ROOT/'collision_analysis.json').write_text(json.dumps(rows,indent=2))
(ROOT/'turn_analysis.json').write_text(json.dumps({k:{'sample_count':len(v),'mean_linear_mps':float(np.mean(v)),'fraction_above_009':float(np.mean(np.array(v)>.09)),'scope':'last150steps per episode; overlapping samples, descriptive not independent trials'} for k,v in turns.items()},indent=2))
lines=['# Classroom frozen test — every collision','', 'Tall static geometry intersects lidar plane; individual rays can miss thin legs or be occluded.', '| Policy | Seed | Object | Input rays consistent | v / w | Near Goal |','|---|---|---|---|---|---|']
for r in rows:
 c=r['classification'];lines.append(f"|{r['policy']}|{r['seed']}|{','.join(x['kind'] for x in c['objects'])}|{sum(s['valid_range_consistent_beams'] for s in r['support'])}|{r['v']:.3f}/{r['w']:.3f}|{c['near_goal_within1m']}|")
lines+=['','Range agreement within3cm is supporting evidence, not semantic detection. Zero agreeing rays is insufficient-observation at final input; not proof object never visible earlier. No outside-height/dynamic objects in this benchmark.']
for r in rows:lines += [f"## {r['policy']} {r['seed']}",f"![trajectory]({r['plot']})"]
(ROOT/'COLLISIONS.md').write_text('\n'.join(lines))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
s=json.loads((ROOT/'benchmark_v1/summary.json').read_text())['results'];labels=list(s);x=np.arange(len(labels));fig,ax=plt.subplots(figsize=(8,4))
for i,key in enumerate(['success','collision','timeout']):ax.bar(x+(i-1)*.25,[s[k][key] for k in labels],.25,label=key)
ax.set_xticks(x,labels);ax.set_ylim(0,1);ax.set_ylabel('Fraction of50 frozen scenarios');ax.legend();fig.tight_layout();fig.savefig(ROOT/'rates.png',dpi=140)
print(json.dumps(s,indent=2))
