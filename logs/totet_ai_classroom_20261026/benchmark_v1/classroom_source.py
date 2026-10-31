"""Frozen classroom_v1 synthetic test distribution; not a measured classroom."""
import hashlib,json,math
import numpy as np
from environments.world import Box,route_astar
from environments.phase2 import route_budget
from evaluation.level6_debug import ReplayEnv

class ClassroomEnv(ReplayEnv):
 def reset(self,seed=None,options=None):
  if seed is None or not 28000<=seed<28050:raise ValueError('Frozen test seeds 28000..28049 only')
  self.capture=False
  super().reset(seed=seed,options=options)
  rng=np.random.default_rng(seed+900000)
  self.width=float(rng.uniform(18,24));self.boxes=[]
  # Six desks, four tall legs each; chair backs represented at scan height.
  # Desk tops are not invented as laser-visible solid rectangles.
  for x in [-self.width/4,0,self.width/4]:
   for y in [-self.width/5,self.width/5]:
    x+=float(rng.uniform(-.3,.3));y+=float(rng.uniform(-.3,.3))
    for dx in [-.65,.65]:
     for dy in [-.4,.4]:self.boxes.append(Box(x+dx,y+dy,.065,.065,z1=.75))
    self.boxes.append(Box(x,y+.85,.25,.08,z1=.85))
  # One tall partition creates a different aisle on each layout.
  self.boxes.append(Box(float(rng.uniform(-2,2)),0,.12,float(rng.uniform(1,2))))
  self.pose=np.array([-self.width/2+.7,float(rng.uniform(-self.width/3,self.width/3)),float(rng.uniform(-math.pi,math.pi))])
  self.goal=np.array([self.width/2-.7,float(rng.uniform(-self.width/3,self.width/3))])
  self.path=route_astar(self.width,self.boxes,self.pose[:2],self.goal,float(np.linalg.norm(self.half)))
  if len(self.path)<2:raise ValueError('infeasible frozen scenario; do not silently replace')
  self.arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(self.path,axis=0),axis=1))]
  self.dynamic_origins={};self.budget=route_budget(self.path,self.pose[2],self.cfg);self.cfg['max_steps']=self.budget['steps']
  from dataclasses import asdict
  self.scenario_sha=hashlib.sha256(json.dumps({'version':'classroom_v1','seed':seed,'width':self.width,'boxes':[asdict(b) for b in self.boxes],'pose':self.pose.tolist(),'goal':self.goal.tolist(),'half':self.half.tolist()},sort_keys=True).encode()).hexdigest()
  self.contact_event=None;self.capture=True
  return self._obs(),self._info(False,False,False,{})
 def clearance(self,pose):
  # Algebraically identical SAT to original, vectorized over static objects.
  x,y,a=pose;c,s=math.cos(a),math.sin(a);axes=np.array([[1.,0.],[0.,1.],[c,s],[-s,c]])
  R=axes[2:].T;corners=np.array([[u,v] for u in [-self.half[0],self.half[0]] for v in [-self.half[1],self.half[1]]])@R.T+[x,y]
  value=float(np.min(self.width/2-np.abs(corners)))
  if self.boxes:
   centers=np.array([[b.x-x,b.y-y] for b in self.boxes]);sizes=np.array([[b.hx,b.hy] for b in self.boxes])
   radius=np.abs(axes@R)@self.half
   gaps=np.abs(centers@axes.T)-(sizes@np.abs(axes.T)+radius)
   value=min(value,float(np.max(gaps,axis=1).min()))
  if getattr(self,'capture',False) and value<=0:
   from evaluation.level6_debug import contacts
   self.contact_event={'candidate_pose':np.asarray(pose).tolist(),'time_sec':self.time,'objects':contacts(self,pose)}
  return value
 def scan(self):
  angles=np.linspace(-math.pi,math.pi,self.cfg['beams'],endpoint=False)+self.pose[2];dirs=np.c_[np.cos(angles),np.sin(angles)];r=np.full(len(angles),self.cfg['lidar_range_m'])
  with np.errstate(divide='ignore',invalid='ignore'):
   for axis in [0,1]:
    for wall in [-self.width/2,self.width/2]:
     t=(wall-self.pose[axis])/dirs[:,axis];r=np.minimum(r,np.where(t>0,t,np.inf))
   boxes=[b for b in self.boxes if b.z0<=self.cfg['lidar_height_m']<=b.z1]
   if boxes:
    lo=np.array([[b.x-b.hx,b.y-b.hy] for b in boxes]);hi=np.array([[b.x+b.hx,b.y+b.hy] for b in boxes])
    t1=(lo[:,None,:]-self.pose[:2])/dirs[None,:,:];t2=(hi[:,None,:]-self.pose[:2])/dirs[None,:,:]
    near=np.minimum(t1,t2).max(axis=2);far=np.maximum(t1,t2).min(axis=2)
    r=np.minimum(r,np.where((far>=near)&(far>=0),np.maximum(near,0),np.inf).min(axis=0))
  r=np.clip(r+self.np_random.normal(0,self.cfg['noise']['lidar_std_m'],len(r)),0,self.cfg['lidar_range_m']);valid=self.np_random.random(len(r))>=self.cfg['noise']['dropout_probability']
  return r,valid
