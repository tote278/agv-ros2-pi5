"""Identical fixed normalization for simulation and offline/shadow inference."""
import math
import numpy as np

def encode(scan,valid,pose,velocity,previous,path,index,cfg):
 b=cfg['beams'];scan=np.asarray(scan,float);valid=np.asarray(valid,bool);pose=np.asarray(pose,float)
 if scan.shape!=(b,) or valid.shape!=(b,) or not np.isfinite(pose).all():raise ValueError('invalid sensor shape/pose')
 if len(path)<2 or not np.isfinite(path).all():raise ValueError('invalid global path')
 if not np.isfinite(velocity).all() or not np.isfinite(previous).all():raise ValueError('invalid velocity/action')
 index=int(np.clip(index,0,len(path)-1));d=np.linalg.norm(np.diff(path,axis=0),axis=1);arc=np.r_[0,np.cumsum(d)]
 targets=[path[min(np.searchsorted(arc,arc[index]+look),len(path)-1)] for look in cfg['lookahead_m']]
 c,s=math.cos(pose[2]),math.sin(pose[2]);rot=np.array([[c,-s],[s,c]])
 local=(np.asarray(targets)-pose[:2])@rot;dist=np.linalg.norm(local[0]);heading=math.atan2(local[0,1],local[0,0])
 good=valid & np.isfinite(scan) & (scan>=0);safe=np.where(good,scan,0)
 lim=cfg['limits'];features=[min(dist/3,1),math.cos(heading),math.sin(heading),velocity[0]/lim['linear'],velocity[1]/lim['angular'],*np.clip(previous,-1,1)]
 obs=np.r_[np.clip(safe/cfg['lidar_range_m'],0,1),good.astype(float),features,np.clip(local.ravel()/3,-1,1)]
 return np.clip(obs,-1,1).astype(np.float32)
