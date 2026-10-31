"""Optional mission routes in the EXISTING API process; no second action client.
All movement calls the unchanged one-goal admission handler passed by create_app.
"""
import math
import time
import threading
from contextvars import ContextVar
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi import HTTPException,Header
from pydantic import BaseModel,Field
from mission_core import Mission,ACTIVE

# Not HTTP input or a runtime boolean. Exact request identity + synchronous context.
_internal_goal=ContextVar('totet_mission_internal_goal',default=None)
def internal_goal_allowed(runtime,request,token):
    scope=_internal_goal.get()
    return bool(scope and scope[0] is runtime and scope[1] is request and scope[2]==token and scope[3]())

def _pick(value,keys):
    # Fields explicitly listed as scalar cannot carry a nested private object.
    return {k:value[k] for k in keys if k in value and type(value[k]) in (str,int,float,bool,type(None))}

def public_preview(value):
    out=_pick(value,('preview_id','return_mode','length_m','expires','grants_motion','planner','optimized_order'))
    for key in ('points','targets'):
        if key in value:out[key]=[_pick(p,('x','y','yaw_deg')) for p in value[key]]
    if 'start' in value:out['start']=_pick(value['start'],('x','y','yaw_deg','frame','source','timestamp'))
    if 'segments' in value:
        out['segments']=[{'path':[_pick(p,('x','y')) for p in seg.get('path',[])],**_pick(seg,('length_m',))} for seg in value['segments']]
    if 'authority_budget' in value:
        out['authority_budget']=_pick(value['authority_budget'],('web_grant_remaining_sec','receipt_max_sec','idle_timeout_sec',
            'motion_authorized_by_this_info','optimistic_min_travel_sec','whole_mission_guaranteed','warning'))
    return out

def public_mission(value):
    # Positive schema only: no binding, receipt, token, lease credentials or epoch IDs.
    out=_pick(value,('state','mission_id','index','completed','return_mode','reason','history_warning','history_only','auto_resume'))
    for key,keys in [('home',('x','y','yaw_deg','frame','source','timestamp')),
        ('home_error',('position_m','yaw_deg','source')),('home_tolerances',('position_m','yaw_deg','status')),
        ('active',('goal_id','waypoint_id','sequence')),('last_nav2_result',('state','error_code','error_message'))]:
        if isinstance(value.get(key),dict):out[key]=_pick(value[key],keys)
    if isinstance(value.get('preview'),dict):out['preview']=public_preview(value['preview'])
    out['waypoints']=[]
    for wp in value.get('waypoints',[]):
        item=_pick(wp,('id','sequence','x','y','yaw_deg','status','is_home'))
        if isinstance(wp.get('arrival_error'),dict):item['arrival_error']=_pick(wp['arrival_error'],('position_m','yaw_deg','source'))
        if isinstance(wp.get('result'),dict):item['result']=_pick(wp['result'],('state','error_code','error_message'))
        out['waypoints'].append(item)
    return out

class MissionPreview(BaseModel):
    points:list[dict]=Field(min_length=1,max_length=30)
    return_mode:str='NONE'
class MissionStart(BaseModel):
    preview_id:str=Field(min_length=1,max_length=64)
    confirmed:bool=False
    client_request_id:str=Field(min_length=1,max_length=64)

class RuntimePorts:
    def __init__(self,runtime,require_auth,goal_handler,stop_handler,goal_type):
        self.r=runtime;self.auth=require_auth;self.goal=goal_handler;self.stop=stop_handler
        self.goal_type=goal_type;self.lock=runtime.command_lock
    def now(self):return time.monotonic()
    def binding(self,token,armed=False):
        r=self.r;self.auth(token)
        grant=r.web_manual or {}
        if 'expires' in grant and self.now()>=grant['expires']:raise ValueError('WEB_SESSION_EXPIRED')
        r.require_navigation_client('WEB',token)
        if armed:r.require_motion(token)
        g=r.web_manual or {};m=r.bridge.command_mux.snapshot()
        if armed and (m.get('armed') is not True or m.get('healthy') is not True):raise ValueError('MUX_ARM_OR_HEALTH_LOST')
        from rviz_goal_proposals import map_sha
        return {'backend':r.backend_id,'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                'map_sha':map_sha(),'revision':(r.map_cache.snapshot()[0] or {}).get('revision'),
                'epoch':r.command_epoch,'connection':r.source_connection,'session':g['session'],
                'lease':m['lease_id'],'generation':m['generation'],'client':g['navigation_client']}
    def authority_budget(self):
        # Informational only: never renew or grant motion; binding remains authoritative.
        grant=self.r.web_manual or {}
        remaining=max(0.,float(grant.get('expires',0.))-self.now())
        return {'web_grant_remaining_sec':remaining,'receipt_max_sec':300.,
                'idle_timeout_sec':30.,'motion_authorized_by_this_info':False}
    def pose(self):
        r=self.r;s=r.status();p=s.get('pose') or {};error='HOME_TF_AMCL_FRESH_CONFIDENCE_REQUIRED'
        now=r.bridge.node.get_clock().now().nanoseconds*1e-9
        finite=lambda v:type(v) in (int,float) and math.isfinite(v)
        if (s.get('localization_state')!='LOCALIZED' or p.get('available') is not True or p.get('frame')!='map'
            or p.get('source')!='TF map->base_link' or not all(finite(p.get(k)) for k in ('x','y','yaw_deg','timestamp'))
            or not finite(now) or not 0<=now-p['timestamp']<=.5):raise ValueError(error)
        amcl=s.get('amcl_pose') or {};cached=amcl.get('available') is not True
        if cached:amcl=s.get('amcl_diagnostics') or {}
        cov=amcl.get('covariance') or {}
        # Only variances must be nonnegative; finite cross-covariances may be negative.
        if (amcl.get('available') is not True or amcl.get('frame')!='map' or amcl.get('source')!='/amcl_pose'
            or not all(finite(amcl.get(k)) for k in ('x','y','yaw_deg','timestamp'))
            or not isinstance(cov,dict) or not cov or any(not finite(v) for v in cov.values())
            or any(not finite(cov.get(k)) or not 0<=cov[k]<=.25 for k in ('x_variance','y_variance','yaw_variance'))):raise ValueError(error)
        age=now-amcl['timestamp']
        if age<-.25 or not cached and age>1.:raise ValueError(error)
        if cached:
            # AMCL pose publication is motion-triggered. Reuse CONFIRMED belief only
            # in its unchanged local neighborhood, never call the old sample fresh.
            confirmation=s.get('localization_confirmation') or {}
            if (s.get('amcl_observed') is not True or s.get('localization_required') is not False
                or (s.get('lifecycle_states') or {}).get('amcl')!='active'
                or confirmation.get('state')!='CONFIRMED'
                or not all(finite(confirmation.get(k)) for k in ('requested_at','amcl_timestamp','tf_timestamp'))
                or not 0<confirmation['requested_at']<=now
                or not confirmation['requested_at']-1.<=confirmation['amcl_timestamp']<=amcl['timestamp']
                or not confirmation['requested_at']<=confirmation['tf_timestamp']<=now):raise ValueError(error)
            # Current verified AMCL update_min_d=.05m / update_min_a=.10rad.
            # Beyond either bound a new AMCL measurement is mandatory.
            yaw=abs((p['yaw_deg']-amcl['yaw_deg']+180)%360-180)
            if math.hypot(p['x']-amcl['x'],p['y']-amcl['y'])>.05 or yaw>math.degrees(.10):raise ValueError(error)
            for key in ('map_to_odom','odom_to_base_link'):
                tf=(s.get('tf_health') or {}).get(key) or {}
                if (tf.get('available') is not True or tf.get('status')!='OK' or not finite(tf.get('timestamp'))
                    or not -1.25<=now-tf['timestamp']<=1.):raise ValueError(error)
        return {k:p[k] for k in ('x','y','yaw_deg','timestamp')} | {'frame':'map','source':'TF map->base_link','amcl_covariance':dict(cov),
            'amcl_evidence':{'mode':'CONFIRMED_CACHED' if cached else 'FRESH_TOPIC','timestamp':amcl['timestamp'],'age_sec':age}}
    def idle(self):
        s=self.r.bridge.snapshot();m=self.r.bridge.command_mux.snapshot();t=s.get('esp32',{}).get('telemetry',{})
        return bool(not s.get('active_goal') and not s.get('cancel_pending') and s.get('nav_state') not in ('NAVIGATING','UNKNOWN')
                    and not self.r.sequence and not self.r.bridge.teleop.active and m.get('last_output')==[0.,0.]
                    and all(t.get(k,{}).get('available') and type(t[k].get('value')) in (int,float) and math.isfinite(t[k]['value'])
                        and abs(t[k]['value'])<=.1 and 0<=t[k].get('age_sec',99)<=.5 for k in ('rpm_left','rpm_right','pwm_left','pwm_right')))
    def validate(self,p):
        errors=self.r.validate_points([p])
        if errors:raise ValueError('INVALID_GOAL: '+'; '.join(errors))
    def plan(self,start,end):return self.r.bridge.plan_rviz_path(end,start=start)
    def dispatch(self,point,token,permit):
        r=self.r
        # Existing passive gate may block; do NOT hold command lock during it.
        gate=r.goal_gate()
        if not gate['ready']:raise ValueError('READINESS_REJECTED: '+str(gate.get('reasons')))
        self.validate(point)
        with self.lock:
            if not permit():raise ValueError('MISSION_STOP_OR_CONTEXT_CHANGED')
            self.binding(token,armed=True)
            from secrets import token_hex
            ident=token_hex(24);p={k:point[k] for k in ('x','y','yaw_deg')};p['wait_sec']=0.
            r.previews[ident]={'points':[p],'kind':'goal','token':token,'expires':time.monotonic()+5.,
                'revision':(r.map_cache.snapshot()[0] or {}).get('revision'),
                'session_binding':{'command_epoch':r.command_epoch,'connection_id':r.source_connection,
                                   'navigation_client':'WEB'}}
            request=self.goal_type(x=p['x'],y=p['y'],yaw_deg=p['yaw_deg'],confirmed=True,preview_id=ident)
            scope=_internal_goal.set((r,request,token,permit))
            try:self.goal(request,token)
            finally:_internal_goal.reset(scope);r.previews.pop(ident,None)
            b=r.bridge
            return {'generation':b.goal_generation,'goal_id':b.goal_id}
    def observe(self):
        s=self.r.bridge.snapshot()
        return {'generation':s.get('goal_generation'),'goal_id':s.get('goal_id'),'result':s.get('goal_terminal'),'phase':s.get('action_phase')}
    def halt(self,reason):
        self.r.events.add('WARN','MISSION',str(reason)[:240]);self.stop() # Official STOP/release/ACK path.

class MissionPulse:
    """One bounded pending mission task, never block the existing 50ms safety worker."""
    def __init__(self,mission):
        self.mission=mission;self.lock=threading.Lock();self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='mission-readiness')
        self.future=None;self.closed=False
    def _run(self):
        try:self.mission.tick()
        except Exception as error:self.mission.interrupt('MISSION_WORKER_ERROR: '+str(error))
    def pulse(self):
        with self.lock:
            if self.closed or self.future and not self.future.done():return
            self.future=self.pool.submit(self._run)
    def close(self):
        with self.lock:self.closed=True
        self.pool.shutdown(wait=False,cancel_futures=True)
        if hasattr(self.mission,'close_history'):self.mission.close_history()

def attach(app,runtime,require_auth,goal_handler,stop_handler,goal_type):
    ports=RuntimePorts(runtime,require_auth,goal_handler,stop_handler,goal_type)
    # Server-owned directory only, no client-supplied paths; restore history never queues motion.
    directory=Path(__file__).resolve().parents[1]/'data/missions'
    mission=Mission(ports,history_dir=directory);runtime.mission=mission
    runtime.mission_pulse=MissionPulse(mission)
    def checked(function,*args):
        try:return function(*args)
        except HTTPException:raise
        except (ValueError,KeyError) as e:raise HTTPException(409,detail={'code':str(e)[:200],'message':'Nhiệm vụ bị chặn; kiểm tra phiên/quyền/preview. Không tự ARM hoặc chạy lại.'})
    @app.get('/api/v1/nav/mission')
    def state(x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        return {'mission':public_mission(mission.view()),'grants_motion':False}
    @app.get('/api/v1/nav/mission/history')
    def history(x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        return {'missions':[public_mission(m) for m in mission.history()],'auto_resume':False}
    @app.post('/api/v1/nav/mission/preview')
    def preview(request:MissionPreview,x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        # One actual preview intent; NOT synthetic activity per timer or waypoint.
        from mit_sessions import navigation_operator_activity
        if not navigation_operator_activity(runtime,x_agv_token,'GOAL_PREVIEW'):raise HTTPException(409,detail={'code':'MISSION_AUTHORITY_REQUIRED'})
        result=checked(mission.preview,request.points,request.return_mode,x_agv_token)
        return {**public_preview(result),'grants_motion':False,'planner':'GridBased / ComputePathToPose','optimized_order':False}
    @app.post('/api/v1/nav/mission/start',status_code=202)
    def start(request:MissionStart,x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        return public_mission(checked(mission.start,request.preview_id,x_agv_token,request.confirmed,request.client_request_id))
    @app.post('/api/v1/nav/mission/cancel')
    def cancel(x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        with runtime.command_lock:
            if runtime.source_owner!=x_agv_token:raise HTTPException(403,detail={'code':'MISSION_OWNER_REQUIRED'})
            mission.interrupt('OPERATOR_CANCEL',state='CANCELED')
            return public_mission(mission.view())
