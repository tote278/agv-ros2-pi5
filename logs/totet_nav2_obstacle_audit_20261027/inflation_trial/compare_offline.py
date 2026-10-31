"""Finite memory-only comparison. No ROS Python imports, network or motor access."""
import json,math,hashlib,subprocess,os
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
P=Path(__file__).parent
params=json.loads((P/'live_parameters.json').read_text());baseline=json.loads((P/'live_baseline.json').read_text())
local=params['local_costmap/local_costmap'];glob=params['global_costmap/global_costmap']
assert local['inflation_layer.inflation_radius']==glob['inflation_layer.inflation_radius']==.15
assert local['resolution']==glob['resolution']==.05
assert json.loads(glob['footprint'])==[[.07,.13],[.07,-.13],[-.07,-.13],[-.07,.13]]
assert glob['footprint_padding']==.02
assert local['inflation_layer.cost_scaling_factor']==glob['inflation_layer.cost_scaling_factor']==4.
old=glob['inflation_layer.inflation_radius'];new=round(old*.9,9);res=glob['resolution']
# Map from immutable backup; trinary thresholds are read from that YAML.
import yaml
meta=yaml.safe_load((P/'backup/maps/totet_20261010_102243.yaml').read_text())
a=np.flipud(np.asarray(Image.open(P/'backup/maps'/meta['image']).convert('L')))
occ=(255-a.astype(float))/255 if not meta['negate'] else a.astype(float)/255
raw=np.full(a.shape,255,dtype=np.uint8);raw[occ<meta['free_thresh']]=0;raw[occ>meta['occupied_thresh']]=254
h,w=raw.shape;raw.tofile(P/'map10_static.raw')
# Exact point-to-occupied-cell-square distance on this small map; no scipy dependency.
yy,xx=np.indices(raw.shape);dist=np.full(raw.shape,np.inf)
for oy,ox in np.argwhere(raw==254):
 dist=np.minimum(dist,np.hypot(np.maximum(abs(xx-ox)-.5,0),np.maximum(abs(yy-oy)-.5,0))*res)
free=np.argwhere((raw==0)&(dist>.25));rng=np.random.default_rng(271027)
pairs=[]
while len(pairs)<16:
 s,g=free[rng.integers(len(free),size=2)]
 if np.linalg.norm(s-g)*res>=1.0:pairs.append([int(s[1]),int(s[0]),int(g[1]),int(g[0])])
(P/'pairs.txt').write_text(''.join(' '.join(map(str,p))+'\n' for p in pairs))
# Probe critic poses close to occupied cells and across all headings, independent of route extraction.
near=np.argwhere((raw==0)&(dist>.09)&(dist<.21))[::12][:60]
poses=[((x+.5)*res,(y+.5)*res,math.radians(d)) for y,x in near for d in range(0,360,15)]
(P/'critic_poses.txt').write_text(''.join(f'{x} {y} {a}\n' for x,y,a in poses))
exe=P/'native_probe/build/inflation_probe'
result={}
for label,r in [('baseline',old),('candidate',new)]:
 cmd=[str(exe),str(w),str(h),str(res),str(r),'4','.09',str(P/'map10_static.raw'),str(P/(label+'.raw')),str(P/'pairs.txt'),str(P/'critic_poses.txt')]
 x=subprocess.run(cmd,capture_output=True,text=True,timeout=15,env={**os.environ,'ROS_DOMAIN_ID':'181'},check=True)
 (P/(label+'_native.json')).write_text(x.stdout);result[label]=json.loads(x.stdout)
b=np.fromfile(P/'baseline.raw',dtype=np.uint8).reshape(raw.shape);c=np.fromfile(P/'candidate.raw',dtype=np.uint8).reshape(raw.shape)
# Independent filled-rectangle / square-cell overlap test using separating axes.
# Unknown is checked separately; no claim that the unmeasured bracket is covered.
from geometry import overlap_grid
def collide(x,y,theta,hx,hy):
 return overlap_grid(raw,res,x,y,theta,hx,hy)
summary={'scope':'OFFLINE static map10; installed Nav2 libraries, not live action/controller benchmark','radius_before_m':old,'radius_candidate_m':new,'scale_unchanged':4.,'resolution_m':res,'map_shape':list(raw.shape),'changed_cells':int((b!=c).sum()),'bit_identical':bool(np.array_equal(b,c)),'native_radius_cells':{k:v['radius_cells'] for k,v in result.items()},'paths':[],'critic_pose_count':len(poses),'geometry_unknown':'Full physical bracket envelope UNKNOWN; +20mm all-sides is a sensitivity assumption only.'}
for label,grid in [('baseline',b),('candidate',c)]:
 summary[label+'_grid']={'soft_cells':int(((grid>0)&(grid<253)).sum()),'hard_cells':int(((grid==253)|(grid==254)).sum()),'raw_sha256':hashlib.sha256(grid.tobytes()).hexdigest()}
for j,(base,cand) in enumerate(zip(result['baseline']['paths'],result['candidate']['paths'])):
 row={'id':j+1,'start_goal_cells':pairs[j],'baseline_found':base['found'],'candidate_found':cand['found'],'same_path':base==cand}
 points=base['points'];metrics={}
 if base['found']:
  pts=np.asarray(points)*res
  angles=np.arctan2(np.diff(pts[:,1]),np.diff(pts[:,0]));angles=np.r_[angles,angles[-1]]
  metrics['length_m']=float(np.linalg.norm(np.diff(pts,axis=0),axis=1).sum())
  metrics['sample_count']=len(pts)
  metrics['min_centre_to_lethal_cell_square_m']=min(float(dist[min(h-1,max(0,int(y/res))),min(w-1,max(0,int(x/res)))]) for x,y in pts)
  for name,hx,hy in [('configured',.07,.13),('padded',.09,.15),('assumed_extra20mm',.11,.17)]:
   hits=[collide(x,y,t,hx,hy) for (x,y),t in zip(pts,angles)]
   metrics[name]={'collision_samples':sum(z[0] for z in hits),'unknown_samples':sum(z[1] for z in hits)}
 row['same_metrics_before_after_if_same_path']=metrics;summary['paths'].append(row)
# Rotate at all selected route endpoints, every5deg, no actuation or dynamic simulation.
rot={};centres={tuple(q[:2]) for q in pairs}|{tuple(q[2:]) for q in pairs}
for name,hx,hy in [('configured',.07,.13),('padded',.09,.15),('assumed_extra20mm',.11,.17)]:
 hits=[collide((x+.5)*res,(y+.5)*res,math.radians(t),hx,hy) for x,y in centres for t in range(0,360,5)]
 rot[name]={'poses':len(hits),'collision_samples':sum(v[0] for v in hits),'unknown_samples':sum(v[1] for v in hits)}
summary['rotation_geometry']=rot
summary['critic_comparison']={'identical':result['baseline']['critic_poses']==result['candidate']['critic_poses'],'base_accept_full_reject':sum(not z['base_rejected'] and z['footprint_rejected'] for z in result['baseline']['critic_poses']),'not_full_DWB_selection':True}
summary['acceptance']='NOT_ACCEPTED: no visible narrowing at current resolution; full physical envelope UNKNOWN and full DWB dynamics not replayed'
(P/'results.json').write_text(json.dumps(summary,indent=2))
# Before/after costmaps using identical colors, overlay native Navfn paths.
images=[]
for label,grid in [('baseline',b),('candidate',c)]:
 rgb=np.full((*grid.shape,3),255,dtype=np.uint8);rgb[grid==255]=[150,150,150];rgb[grid>=253]=[30,30,30];rgb[grid==255]=[150,150,150]
 for v in np.unique(grid[(grid>0)&(grid<253)]):rgb[grid==v]=[255,190-int(v*.35),90-int(v*.2)]
 im=Image.fromarray(np.flipud(rgb)).resize((w*6,h*6),Image.Resampling.NEAREST);draw=ImageDraw.Draw(im)
 for z in result[label]['paths'][:4]:
  if z['found']:draw.line([(x*6,(h-y)*6) for x,y in z['points']],fill=(20,90,220),width=2)
 canvas=Image.new('RGB',(w*6,h*6+35),'white');canvas.paste(im,(0,35));ImageDraw.Draw(canvas).text((8,9),f'{label}: {old if label=="baseline" else new:.3f} m; offline map10',fill='black');images.append(canvas)
combined=Image.new('RGB',(w*12,h*6+35),'white');combined.paste(images[0]);combined.paste(images[1],(w*6,0));combined.save(P/'inflation_before_after.png')
print(json.dumps({k:v for k,v in summary.items() if k!='paths'},indent=2))
print('routes_found',sum(v['baseline_found'] for v in summary['paths']),'of',len(pairs),'all_identical',all(v['same_path'] for v in summary['paths']))
