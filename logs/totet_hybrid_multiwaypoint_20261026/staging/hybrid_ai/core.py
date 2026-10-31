"""Passive 85D contract and independent finite-horizon collision CHECK, not safety certification."""
import json
import math
import time
from pathlib import Path
import numpy as np
from .observation import encode
CFG=json.loads(Path(__file__).with_name('model_config.json').read_text())

def fresh(age,limit):
    if not isinstance(age,(int,float)) or not math.isfinite(age) or not 0<=age<=limit:raise ValueError('STALE_OR_FUTURE_INPUT')

def scan_to_rays(scan,laser_tf,contract_verified=False):
    if not contract_verified:raise ValueError('REAL_SCAN_RAY_EQUIVALENCE_NOT_VERIFIED')
    x,y,yaw=laser_tf
    if not all(math.isfinite(t) for t in laser_tf) or abs(x)>.001 or abs(y)>.001:
        raise ValueError('TRANSLATED_LASER_REPROJECTION_NOT_VERIFIED')
    # Training uses rays at -pi + k*2pi/36, NOT arbitrary sector minima.
    rays=np.zeros(36);mask=np.zeros(36,bool);ranges=np.asarray(scan['ranges'],float)
    inc=scan['angle_increment']
    if not math.isfinite(inc) or not 0<abs(inc)<=math.radians(2):raise ValueError('SCAN_ANGULAR_RESOLUTION_INVALID')
    angles=scan['angle_min']+np.arange(len(ranges))*inc+yaw
    for k,a in enumerate(np.linspace(-math.pi,math.pi,36,endpoint=False)):
        delta=np.abs((angles-a+math.pi)%(2*math.pi)-math.pi);i=int(np.argmin(delta))
        if delta[i]>abs(inc)*.55:continue
        r=ranges[i]
        # NaN/+Inf and below minimum remain UNKNOWN, never free space.
        if np.isfinite(r) and scan['range_min']<=r<=scan['range_max']:
            rays[k]=min(float(r),CFG['lidar_range_m']);mask[k]=True
    return rays,mask

def observation(ranges,mask,pose,velocity,previous,path):
    if sum(mask)/36<.9:raise ValueError('SCAN_COVERAGE_INSUFFICIENT')
    p=np.asarray(path,float)
    if p.ndim!=2 or p.shape[1]!=2 or len(p)<2:raise ValueError('PATH_INVALID')
    # Local nearest waypoint; caller maintains monotonic path progress, no global planning here.
    index=int(np.argmin(np.linalg.norm(p-np.asarray(pose)[:2],axis=1)))
    obs=encode(ranges,mask,pose,velocity,previous,p,index,CFG)
    if obs.shape!=(85,) or not np.isfinite(obs).all():raise ValueError('OBSERVATION_INVALID')
    return obs

def project(pose,velocity,action,horizon=1.,dt=.05):
    if not np.isfinite([*pose,*velocity,*action]).all() or len(action)!=2 or any(abs(a)>1 for a in action):raise ValueError('INVALID_AI_ACTION')
    if not 0<horizon<=2 or not 0<dt<=.05:raise ValueError('PROJECTION_BUDGET_INVALID')
    lim=CFG['limits'];v,w=map(float,velocity);x,y,yaw=map(float,pose)
    if not 0<=v<=lim['linear'] or abs(w)>lim['angular']:raise ValueError('OBSERVED_VELOCITY_OUTSIDE_MODEL')
    target_v=(float(action[0])+1)*lim['linear']/2;target_w=float(action[1])*lim['angular']
    result=[[x,y,yaw,v,w]]
    for _ in range(math.ceil(horizon/dt)):
        dv=target_v-v;dw=target_w-w
        # Magnitude reduction uses deceleration, including angular sign reversal.
        av=lim['accel_linear'] if dv>=0 else lim['decel_linear']
        aw=lim['accel_angular'] if abs(target_w)>abs(w) and target_w*w>=0 else lim['decel_angular']
        v+=float(np.clip(dv,-av*dt,av*dt));w+=float(np.clip(dw,-aw*dt,aw*dt))
        mid=yaw+w*dt/2;x+=v*math.cos(mid)*dt;y+=v*math.sin(mid)*dt;yaw+=w*dt
        result.append([x,y,yaw,v,w])
    return result

def overlap(poly,x0,y0,res):
    square=np.array([[x0,y0],[x0+res,y0],[x0+res,y0+res],[x0,y0+res]])
    axes=[np.array([1.,0.]),np.array([0.,1.])]
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        d=b-a;axes.append(np.array([-d[1],d[0]]))
    return all(not ((poly@a).max()<(square@a).min()-1e-10 or (square@a).max()<(poly@a).min()-1e-10) for a in axes)

def check_trajectory(trajectory,grid,map_to_grid,uncertainty_m):
    try:
        deadline=time.monotonic()+.075
        fresh(grid['age'],2. if grid['frame']=='map' else 1.)
        if grid['frame'] not in ('map','odom'):raise ValueError('COSTMAP_FRAME_UNKNOWN')
        if not math.isfinite(uncertainty_m) or not 0<=uncertainty_m<=.25:raise ValueError('LOCALIZATION_UNCERTAINTY_UNKNOWN')
        res=grid['resolution'];width=grid['width'];height=grid['height'];values=grid['data']
        if not .005<=res<=.2 or len(values)!=width*height or not 0<width*height<=4000000:raise ValueError('GRID_INVALID')
        if any(type(v) not in (int,float) or not math.isfinite(v) or v<-1 or v>100 for v in values):raise ValueError('NOT_OCCUPANCY_GRID_ENCODING')
        if not np.isfinite(trajectory).all() or not len(trajectory):raise ValueError('TRAJECTORY_INVALID')
        tx,ty,tyaw=map_to_grid;ox,oy,oyaw=grid['origin'];margin=.02+uncertainty_m
        hx=.07+margin;hy=.13+margin;foot=np.array([[hx,hy],[hx,-hy],[-hx,-hy],[-hx,hy]])
        max_cost=0;min_distance=float('inf');samples=[]
        # Interpolate for grid resolution; include rotational corner sweep to avoid tunneling.
        for a,b in zip(trajectory,trajectory[1:]):
            n=max(1,math.ceil((math.hypot(b[0]-a[0],b[1]-a[1])+math.hypot(hx,hy)*abs(b[2]-a[2]))/(res/2)))
            if n>1000:raise ValueError('TRAJECTORY_STEP_INVALID')
            samples.extend([np.asarray(a[:3])+(np.asarray(b[:3])-a[:3])*i/n for i in range(n)])
        samples.append(np.asarray(trajectory[-1][:3]));solid=[]
        # Distances below are estimator diagnostics, not physical braking clearance.
        for j,cost in enumerate(values):
            if j%1024==0 and time.monotonic()>deadline:raise ValueError('COSTMAP_CHECK_TIMEOUT')
            if cost<0 or cost>=99:solid.append((j%width*res+res/2,j//width*res+res/2))
        for x,y,yaw in samples:
            if time.monotonic()>deadline:raise ValueError('COSTMAP_CHECK_TIMEOUT')
            gx=tx+math.cos(tyaw)*x-math.sin(tyaw)*y;gy=ty+math.sin(tyaw)*x+math.cos(tyaw)*y
            px=math.cos(oyaw)*(gx-ox)+math.sin(oyaw)*(gy-oy);py=-math.sin(oyaw)*(gx-ox)+math.cos(oyaw)*(gy-oy)
            angle=yaw+tyaw-oyaw;c=math.cos(angle);s=math.sin(angle);poly=foot@np.array([[c,s],[-s,c]])+np.array([px,py])
            lo=np.floor(poly.min(axis=0)/res).astype(int);hi=np.floor(poly.max(axis=0)/res).astype(int)
            if lo.min()<0 or hi[0]>=width or hi[1]>=height:raise ValueError('OUTSIDE_COSTMAP')
            for iy in range(lo[1],hi[1]+1):
                for ix in range(lo[0],hi[0]+1):
                    if not overlap(poly,ix*res,iy*res,res):continue
                    cost=values[iy*width+ix];max_cost=max(max_cost,cost)
                    if cost<0:raise ValueError('UNKNOWN_CELL')
                    if cost>=99:raise ValueError('LETHAL_OR_INSCRIBED_CELL')
                    if cost>=50:raise ValueError('INFLATION_RESEARCH_REJECTION')
            if solid:
                d=min(math.hypot(qx-px,qy-py) for qx,qy in solid)-math.hypot(hx,hy)-res/math.sqrt(2)
                min_distance=min(min_distance,d)
        return {'state':'CHECKED_CLEAR_ESTIMATE','max_cost':max_cost,'minimum_clearance_lower_bound_m':None if math.isinf(min_distance) else min_distance,'physical_safety_certified':False}
    except Exception as e:return {'state':'REJECTED','reason':str(e),'physical_safety_certified':False}
