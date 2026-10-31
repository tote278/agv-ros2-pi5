"""Read-only deterministic replay/attribution. No learning or environment edits.
The instrumentation never calls scan() or RNG outside the original env.step().
"""
import argparse,collections,dataclasses,json,math,time
from pathlib import Path
import numpy as np
from environments.phase2 import CurriculumEnv
from training.auto_curriculum import load_model,sha,atomic_json,validation_summary
from evaluation.evaluate import reference_action

def contacts(env,pose):
 x,y,a=pose;c,s=math.cos(a),math.sin(a);R=np.array([[c,-s],[s,c]])
 corners=np.array([[u,v] for u in [-env.half[0],env.half[0]] for v in [-env.half[1],env.half[1]]])@R.T+[x,y];result=[]
 if np.min(env.width/2-np.abs(corners))<=0:
  result.append({'kind':'boundary','id':'room_boundary','intersects_lidar_plane':True,'width':env.width})
 for i,b in enumerate(env.boxes):
  center=np.array([b.x-x,b.y-y]);gaps=[]
  for axis in [np.array([1.,0]),np.array([0.,1]),R[:,0],R[:,1]]:
   rad=env.half[0]*abs(axis@R[:,0])+env.half[1]*abs(axis@R[:,1])+b.hx*abs(axis[0])+b.hy*abs(axis[1]);gaps.append(abs(center@axis)-rad)
  if max(gaps)<=0:
   visible=b.z0<=env.cfg['lidar_height_m']<=b.z1
   result.append({'kind':'dynamic' if b.dynamic else 'static' if visible else 'low_static','id':i,'intersects_lidar_plane':visible,'box':dataclasses.asdict(b),'sat_max_separation_m':float(max(gaps))})
 return result

class ReplayEnv(CurriculumEnv):
 def reset(self,*args,**kw):
  self.capture=False;self.contact_event=None
  obs,info=super().reset(*args,**kw);self.capture=True;return obs,info
 def clearance(self,pose):
  value=super().clearance(pose)
  if getattr(self,'capture',False) and value<=0:
   self.contact_event={'candidate_pose':np.asarray(pose).tolist(),'time_sec':self.time,'objects':contacts(self,pose)}
  return value

def rollout(model,label,seed,out,deadline,split='validation',record=True):
 env=ReplayEnv(level=6,split=split);obs,reset=env.reset(seed=seed);initial_boxes=[dataclasses.asdict(b) for b in env.boxes];coarse=[];tail=collections.deque(maxlen=150);lat=[];rewards=0.;terminal=False
 initial_pose=env.pose.copy();path=env.path.copy()
 while time.monotonic()<deadline:
  pre=env.pose.copy();before=env.twist.copy();pending=[a.tolist() for a in env.pending];input_obs=obs.copy()
  tick=time.perf_counter();action=reference_action(env) if model is None else model.predict(obs,deterministic=True)[0];lat.append((time.perf_counter()-tick)*1000)
  obs,r,t,tr,info=env.step(action);rewards+=r
  frame={'step':env.steps,'time':env.time,'pre_pose':pre.tolist(),'pose':env.pose.tolist(),'input_observation':input_obs.tolist(),'raw_action':np.asarray(action).tolist(),'pending_before':pending,'velocity_before':before.tolist(),'velocity_after':env.twist.tolist(),'path_index':env.index,'progress_m':env.progress,'reward':r,'reward_breakdown':info['reward_breakdown'],'dynamic_boxes':[{'id':i,'x':b.x,'y':b.y} for i,b in enumerate(env.boxes) if b.dynamic]}
  tail.append(frame)
  if env.steps%10==0:coarse.append({k:v for k,v in frame.items() if k not in ['input_observation','reward_breakdown','pending_before']})
  if t or tr:terminal=True;break
 if not terminal:return {'policy':label,'seed':seed,'complete':False,'reason':'RESOURCE_WALL_LIMIT'}
 event=env.contact_event;classification=None
 if event:
  minscan=float(np.min(input_obs[:env.cfg['beams']][input_obs[env.cfg['beams']:2*env.cfg['beams']]>0]))*env.cfg['lidar_range_m'] if np.any(input_obs[env.cfg['beams']:2*env.cfg['beams']]>0) else None
  classification={'objects':event['objects'],'observability':'OUTSIDE_LIDAR_HEIGHT' if any(not x['intersects_lidar_plane'] for x in event['objects']) else 'INTERSECTS_LIDAR_HEIGHT_VISIBILITY_NOT_GUARANTEED','turning':bool(abs(env.twist[1])>.1),'forward_while_turning':bool(env.twist[0]>.03 and abs(env.twist[1])>.1),'remaining_global_goal_m':info['remaining_m'],'input_local_target_distance_m':float(input_obs[2*env.cfg['beams']]*3),'input_local_heading_rad':math.atan2(input_obs[2*env.cfg['beams']+2],input_obs[2*env.cfg['beams']+1]),'minimum_valid_input_range_m':minscan,'near_goal_within1m':info['remaining_m']<1,'path_deviation_mean_m':info['mean_path_deviation_m'],'causal_limit':'Input is previous sampled noisy scan, not contact-time ground truth. Height intersection alone does not prove beam visibility; policy sees36discrete rays.'}
 result={**info,'policy':label,'complete':True,'timeout':bool(tr),'return':rewards,'horizon':env.budget,'inference_p95_ms':float(np.percentile(lat,95)),'contact_event':event,'classification':classification}
 if record:
  tracefile=out/'trajectories'/f'{label}_{seed}.json';atomic_json(tracefile,{'result':result,'initial_pose':initial_pose.tolist(),'initial_boxes':initial_boxes,'width':env.width,'path':path.tolist(),'coarse':coarse,'tail':list(tail),'geometry_uncertainty':'sampled simulator extents, not physical calibration'})
  result['trace_path']=str(tracefile)
  if info['collision']:plot_failure(tracefile)
 return result

def plot_failure(path):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.patches import Rectangle,Polygon
 d=json.loads(path.read_text());r=d['result'];fig,axes=plt.subplots(1,3,figsize=(15,4.5),layout='constrained');full,local,signals=axes
 boxes=d['initial_boxes'];coarse=d['coarse'];tail=d['tail'];pose=np.array(r['contact_event']['candidate_pose']);width=d['width'];half=np.array(r['sampled_half_extents_m']);c,s=math.cos(pose[2]),math.sin(pose[2]);corners=np.array([[half[0],half[1]],[half[0],-half[1]],[-half[0],-half[1]],[-half[0],half[1]]])@np.array([[c,s],[-s,c]])+pose[:2]
 for ax in [full,local]:
  ax.add_patch(Rectangle((-width/2,-width/2),width,width,fill=False,color='k'))
  for b in boxes:
   if b['dynamic']:continue
   ax.add_patch(Rectangle((b['x']-b['hx'],b['y']-b['hy']),2*b['hx'],2*b['hy'],color='orange' if b['z1']<.15 else 'gray',alpha=.7))
  for contact in r['contact_event']['objects']:
   if contact['kind']=='dynamic':
    b=contact['box'];ax.add_patch(Rectangle((b['x']-b['hx'],b['y']-b['hy']),2*b['hx'],2*b['hy'],color='purple',alpha=.7))
  p=np.array(d['path']);ax.plot(p[:,0],p[:,1],'b--',lw=.8,label='global reference')
  p=np.array([x['pose'][:2] for x in coarse]+[tail[-1]['pose'][:2]]);ax.plot(p[:,0],p[:,1],color='green',label='executed')
  ax.add_patch(Polygon(corners,fill=False,edgecolor='red',linewidth=2));ax.scatter(*r['goal'],marker='*',color='blue');ax.set_aspect('equal')
 full.set_title(f"{r['policy']} seed{r['seed']}: collision");full.legend(fontsize=7)
 local.set_xlim(pose[0]-1,pose[0]+1);local.set_ylim(pose[1]-1,pose[1]+1);local.set_title('Contact candidate (red); low objects orange')
 # Actual last input scan, rendered at PRE-ACTION truepose; position noise affects
 # path features, not scan origin. No invented extra beam or sensor height.
 last=tail[-1];pre=np.array(last['pre_pose']);o=np.array(last['input_observation']);beams=(len(o)-13)//2;ang=np.linspace(-math.pi,math.pi,beams,endpoint=False)+pre[2];valid=o[beams:2*beams]>0;dist=o[:beams]*4
 local.scatter(pre[0]+dist[valid]*np.cos(ang[valid]),pre[1]+dist[valid]*np.sin(ang[valid]),s=9,color='cyan',label='actual input beams');local.legend(fontsize=7)
 ts=[f['time'] for f in tail];signals.plot(ts,[f['velocity_after'][0] for f in tail],label='v m/s');signals.plot(ts,[f['velocity_after'][1] for f in tail],label='w rad/s');signals.plot(ts,[f['reward_breakdown'].get('clearance',0) for f in tail],label='clearance reward');signals.legend(fontsize=7);signals.set_title('Last150steps actual motion/reward');signals.set_xlabel('Simulation sec')
 fig.savefig(path.with_suffix('.png'),dpi=140);plt.close(fig)

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--run',type=Path,required=True);p.add_argument('--wall-sec',type=float,default=900);p.add_argument('--seeds',type=int,default=20);p.add_argument('--split',choices=['validation','test'],default='validation');p.add_argument('--seed-start',type=int,default=11000);p.add_argument('--seed-list',default=None);p.add_argument('--policy',choices=['all','latest400k','best330k','reference_NOT_NAV2'],default='all');a=p.parse_args()
 if not 1<=a.seeds<=100 or not 1<=a.wall_sec<=1800:raise ValueError('finite research budgets required')
 import os,torch
 os.nice(max(0,19-os.nice(0)));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});torch.set_num_threads(1)
 a.out.mkdir(parents=True,exist_ok=False);deadline=time.monotonic()+a.wall_sec
 paths={'latest400k':Path(json.loads((a.run/'latest.json').read_text())['checkpoint']),'best330k':Path(json.loads((a.run/'best_level_6.json').read_text())['checkpoint'])};models={k:load_model(v,'cpu')[0] for k,v in paths.items() if a.policy in ['all',k]};models['reference_NOT_NAV2']=None
 if a.policy!='all':models={a.policy:models[a.policy]}
 meta={'models':{k:{'path':str(v),'sha256':sha(v)} for k,v in paths.items()},'split':a.split,'seed_start':a.seed_start,'seeds':a.seeds,'scope':'SYNTHETIC_REPLAY_NO_TRAINING','dataset_source_sha':{str(f):sha(f) for f in [Path(__file__),Path(__file__).resolve().parents[1]/'environments/totet_env.py',Path(__file__).resolve().parents[1]/'environments/phase2.py']}}
 atomic_json(a.out/'metadata.json',meta);results=[]
 # Check allpolicies shareexactscenario hashes; onlycompletepairedgroups aggregate.
 seeds=[int(x) for x in a.seed_list.split(',')] if a.seed_list else list(range(a.seed_start,a.seed_start+a.seeds))
 for seed in seeds:
  group=[]
  for label,model in models.items():
   result=rollout(model,label,seed,a.out,deadline,a.split);group.append(result)
   with (a.out/'episodes.jsonl').open('a') as f:f.write(json.dumps(result)+'\n')
   print(label,seed,'success',result.get('success'),'collision',result.get('collision'),flush=True)
   if not result['complete']:break
  if len(group)!=len(models) or not all(x['complete'] for x in group):break
  assert len({x['scenario_sha256'] for x in group})==1;results+=group
  atomic_json(a.out/'progress.json',{'paired_episodes':len(results)//len(models),'rows':results})
 summaries={label:validation_summary([r for r in results if r['policy']==label],a.seeds) for label in models}
 # Testsplitneverpromotes/selectsbest: summaryfunctionforcesfalse; ratesdescriptive.
 atomic_json(a.out/'summary.json',{'complete_pairs':len(results)//len(models),'required_pairs':len(seeds),'summaries':summaries,'rows':results,'limits':['NoNav2benchmark','No model selection using test results','height intersection is not beam visibility','no physical collision or robotmotion test']})
 print(json.dumps(summaries,indent=2))
if __name__=='__main__':main()
