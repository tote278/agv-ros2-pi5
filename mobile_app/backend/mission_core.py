"""Sequential mission state machine. No ROS imports, credentials on disk or timers.
The API's existing command lock, safety gates and NavigateToPose handler own motion.
"""
import copy
import json
import math
import os
import secrets
import threading
import time
from pathlib import Path
from dataclasses import dataclass

ACTIVE={'AUTHORIZED','RUNNING_WAYPOINT','BETWEEN_WAYPOINTS','RETURNING_HOME'}

def yaw_error(a,b):return abs((a-b+180)%360-180)
def distance(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
def point(value):
    if not all(type(value.get(k)) in (int,float) and math.isfinite(value[k]) for k in ('x','y','yaw_deg')):
        raise ValueError('INVALID_POINT')
    return {'x':float(value['x']),'y':float(value['y']),'yaw_deg':(float(value['yaw_deg'])+180)%360-180}

@dataclass(frozen=True)
class MissionConfig:
    home_position_m:float=.20
    home_yaw_deg:float=15.
    preview_budget_sec:float=20.
    between_budget_sec:float=25.
    leg_budget_sec:float=900.
    def __post_init__(self):
        values=(self.home_position_m,self.home_yaw_deg,self.preview_budget_sec,self.between_budget_sec,self.leg_budget_sec)
        if not all(math.isfinite(v) for v in values) or not (.05<=self.home_position_m<=.5 and 1<=self.home_yaw_deg<=45
            and 1<=self.preview_budget_sec<=20 and 1<=self.between_budget_sec<=25 and 1<=self.leg_budget_sec<=900):
            raise ValueError('MISSION_CONFIG_INVALID')

class HistoryWriter:
    """Bounded, coalescing daemon writer. Never acquires the motion lock during I/O.
    fsync may stall at OS level: it must never stall STOP or interpreter shutdown.
    """
    def __init__(self,write,failed):
        self.write=write;self.failed=failed;self.cv=threading.Condition()
        self.pending={};self.writing=False;self.started=0.;self.error=None;self.closed=False
        self.thread=threading.Thread(target=self._run,name='mission-history',daemon=True)
        self.thread.start()
    def submit(self,data,directory):
        with self.cv:
            if self.closed or self.error:raise OSError('MISSION_HISTORY_UNAVAILABLE')
            key=data['mission_id']
            if key not in self.pending and len(self.pending)>=16:raise OSError('MISSION_HISTORY_QUEUE_FULL')
            self.pending[key]=(data,directory);self.cv.notify_all()
    def _run(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda:self.pending or self.closed)
                if not self.pending:return
                key=next(iter(self.pending));data,directory=self.pending.pop(key)
                self.writing=True;self.started=time.monotonic()
            try:self.write(data,directory)
            except Exception as error:
                with self.cv:self.error=type(error).__name__;self.pending.clear();self.closed=True
                self.failed(error)
            finally:
                with self.cv:self.writing=False;self.started=0.;self.cv.notify_all()
    def stalled(self):
        with self.cv:return bool(self.writing and time.monotonic()-self.started>2.)
    def flush(self,timeout):
        with self.cv:
            return bool(self.cv.wait_for(lambda:not self.writing and not self.pending,timeout) and not self.error)
    def close(self):
        # No join: even a blocked kernel fsync cannot delay official STOP/shutdown.
        with self.cv:self.closed=True;self.cv.notify_all()

class Mission:
    def __init__(self,ports,history_dir=None,config=None):
        self.config=config or MissionConfig()
        self.ports=ports;self.lock=ports.lock;self.history_dir=Path(history_dir) if history_dir else None
        self.data={'state':'IDLE','waypoints':[]};self.plan=None;self.version=0;self._token=None
        self.dispatching=False;self.active=None;self.deadline=0.;self.last_request=None;self._history=None

    def view(self):
        with self.lock:return copy.deepcopy(self.data)

    def _guard(self,armed=False):
        b=self.ports.binding(self._token,armed=armed)
        if b!=self.data['binding']:raise ValueError('MISSION_BINDING_CHANGED')
        return b

    def preview(self,points,return_mode,token):
        if return_mode not in ('NONE','POSITION','POSE') or not 1<=len(points)<=30:raise ValueError('MISSION_SHAPE_INVALID')
        pts=[point(p) for p in points]
        with self.lock:
            if self.data['state'] in ACTIVE:raise ValueError('MISSION_ACTIVE')
            b=self.ports.binding(token);home=self.ports.pose()
            if not self.ports.idle():raise ValueError('COMMAND_CONFLICT')
            self.version+=1;version=self.version;self.plan=None;self.data={'state':'EDITING','waypoints':[]}
        targets=copy.deepcopy(pts)
        if return_mode!='NONE':
            end=point(home)
            if return_mode=='POSITION':end['yaw_deg']=math.degrees(math.atan2(home['y']-pts[-1]['y'],home['x']-pts[-1]['x']))
            targets.append(end)
        path_points=0;segments=[];start=home;deadline=self.ports.now()+self.config.preview_budget_sec
        # No command lock while waiting for planner: concurrent STOP must win.
        for end in targets:
            self.ports.validate(end)
            result=self.ports.plan(start,end)
            if not result.get('ready') or not result.get('path'):raise ValueError('PLANNER_REJECTED')
            path=result['path'];path_points+=len(path)
            if not 2<=len(path)<=20000 or path_points>60000:raise ValueError('PLANNER_PATH_RESOURCE_LIMIT')
            if any(not all(type(q.get(k)) in (int,float) and math.isfinite(q[k]) for k in ('x','y')) for q in path):raise ValueError('PLANNER_PATH_INVALID')
            if not math.isfinite(result.get('length_m',float('nan'))) or result['length_m']<0:raise ValueError('PLANNER_PATH_INVALID')
            segments.append({'path':result['path'],'length_m':result['length_m']});start=end
            with self.lock:
                if self.ports.now()>deadline:raise ValueError('MISSION_PREVIEW_BUDGET_EXCEEDED')
                if version!=self.version or b!=self.ports.binding(token):raise ValueError('PREVIEW_CONTEXT_CHANGED')
        with self.lock:
            if version!=self.version or b!=self.ports.binding(token):raise ValueError('PREVIEW_CONTEXT_CHANGED')
            ident=secrets.token_hex(16)
            self.plan={'preview_id':ident,'points':pts,'targets':targets,'return_mode':return_mode,'binding':b,
                       'start':home,'segments':segments,'length_m':sum(s['length_m'] for s in segments),'expires':self.ports.now()+60.}
            budget=self.ports.authority_budget() if hasattr(self.ports,'authority_budget') else None
            if budget is not None:
                minimum=self.plan['length_m']/.10 # Optimistic bound: no turn, acceleration or obstruction.
                self.plan['authority_budget']={**budget,'optimistic_min_travel_sec':minimum,
                    'whole_mission_guaranteed':False,
                    'warning':'AUTHORITY_BUDGET_INSUFFICIENT' if minimum>=budget['web_grant_remaining_sec'] else 'AUTHORITY_MAY_EXPIRE_BEFORE_COMPLETION'}
            self._token=token;self.data={'state':'PREVIEWED','waypoints':[dict(p,status='PENDING') for p in pts],
                'preview':copy.deepcopy(self.plan),'binding':b,'return_mode':return_mode,'home_error':None}
            return copy.deepcopy(self.plan)

    def start(self,preview_id,token,confirmed,request_id):
        with self.lock:
            if not confirmed or not isinstance(request_id,str) or not 1<=len(request_id)<=64:raise ValueError('EXPLICIT_CONFIRMATION_REQUIRED')
            if self.last_request==request_id and self._token==token:
                self._guard(armed=True);return self.view()
            p=self.plan
            if not p or p['preview_id']!=preview_id or p['expires']<=self.ports.now() or self.data['state']!='PREVIEWED':raise ValueError('MISSION_PREVIEW_STALE')
            if token!=self._token or p['binding']!=self.ports.binding(token,armed=True):raise ValueError('MISSION_BINDING_CHANGED')
            home=self.ports.pose() # Capture NOW, not when the page opened or preview began.
            if distance(home,p['start'])>.05 or yaw_error(home['yaw_deg'],p['start']['yaw_deg'])>5:raise ValueError('START_POSE_CHANGED_REPREVIEW')
            if not self.ports.idle():raise ValueError('COMMAND_CONFLICT')
            targets=copy.deepcopy(p['targets'])
            if p['return_mode']!='NONE':
                targets[-1]=point(home)
                if p['return_mode']=='POSITION':targets[-1]['yaw_deg']=math.degrees(math.atan2(home['y']-targets[-2]['y'],home['x']-targets[-2]['x']))
            self.version+=1;self.last_request=request_id
            self.data={'state':'AUTHORIZED','mission_id':secrets.token_hex(16),'binding':p['binding'],
                'home':dict(home,binding=p['binding'],captured_mono=self.ports.now()),'return_mode':p['return_mode'],
                'home_tolerances':{'position_m':self.config.home_position_m,'yaw_deg':self.config.home_yaw_deg,'status':'PROPOSED_NOT_PHYSICALLY_VERIFIED'},
                'waypoints':[dict(q,id=secrets.token_hex(8),sequence=i,status='PENDING',is_home=i==len(p['points'])) for i,q in enumerate(targets)],
                'index':0,'completed':0,'home_error':None,'reason':None}
            self.plan=None;self.active=None;self._persist()
        self._dispatch()
        return self.view()

    def _permit(self,version,index):
        # Called again inside the existing command lock immediately before dispatch.
        if not (version==self.version and self.data['state'] in ACTIVE and self.data['index']==index):return False
        if self.data['state']=='BETWEEN_WAYPOINTS' and self.ports.now()>self.deadline:return False
        if self._history and self._history.error:raise ValueError('MISSION_HISTORY_WRITE_FAILED')
        if self._history and self._history.stalled():raise ValueError('MISSION_HISTORY_WRITE_TIMEOUT')
        try:self._guard(armed=True)
        except Exception:return False
        return True

    def _dispatch(self):
        with self.lock:
            if self.dispatching or self.data['state'] not in ('AUTHORIZED','BETWEEN_WAYPOINTS'):return
            try:self._guard(armed=True)
            except Exception as error:self.interrupt(str(error));return
            if not self.ports.idle():return
            self.dispatching=True;v=self.version;i=self.data['index'];wp=copy.deepcopy(self.data['waypoints'][i])
        try:
            sent=self.ports.dispatch(wp,self._token,lambda:self._permit(v,i))
            with self.lock:
                if not self._permit(v,i):return
                self.active=sent;self.deadline=self.ports.now()+self.config.leg_budget_sec
                self.data['waypoints'][i]['status']='RUNNING'
                self.data['state']='RETURNING_HOME' if wp['is_home'] else 'RUNNING_WAYPOINT'
                self.data['active']=dict(sent,waypoint_id=wp['id'],sequence=i);self._persist()
        except Exception as error:self.interrupt('DISPATCH_REJECTED: '+str(error))
        finally:
            with self.lock:self.dispatching=False

    def tick(self):
        advance=False
        try:
            with self.lock:
                if self.data['state']=='PREVIEWED':
                    self._guard(armed=False)
                    if not self.plan or self.plan['expires']<=self.ports.now():raise ValueError('MISSION_PREVIEW_STALE')
                    return
                if self.data['state'] not in ACTIVE:return
                self._guard(armed=True)
                if self._history and self._history.stalled():raise ValueError('MISSION_HISTORY_WRITE_TIMEOUT')
                if self.data['state'] in ('AUTHORIZED','BETWEEN_WAYPOINTS'):
                    if self.deadline and self.ports.now()>self.deadline:raise ValueError('STATIONARY_WAIT_TIMEOUT')
                    advance=True
                else:
                    s=self.ports.observe();a=self.active
                    if s.get('generation')!=a['generation']:raise ValueError('FOREIGN_GOAL_GENERATION')
                    if a.get('goal_id') is None and s.get('goal_id'):
                        a['goal_id']=s['goal_id'];self.data['active']['goal_id']=s['goal_id']
                    r=s.get('result')
                    if s.get('phase') in ('REJECTED','FAILED') and not r:raise ValueError('NAV2_GOAL_REJECTED')
                    if self.ports.now()>self.deadline:raise ValueError('MISSION_LEG_TIMEOUT')
                    if not r or not a.get('goal_id') or r.get('goal_id')!=a['goal_id'] or r.get('generation')!=a['generation']:return
                    i=self.data['index'];wp=self.data['waypoints'][i]
                    wp['result']=copy.deepcopy(r);self.data['last_nav2_result']=copy.deepcopy(r)
                    if r['state']!='SUCCEEDED' or r.get('error_code') not in (0,None):
                        wp['status']='CANCELED' if r['state']=='CANCELED' else 'FAILED'
                        self.interrupt('NAV2_'+r['state'],state='CANCELED' if r['state']=='CANCELED' else 'FAILED');return
                    actual=self.ports.pose();err={'position_m':distance(actual,wp),'yaw_deg':yaw_error(actual['yaw_deg'],wp['yaw_deg']),'source':'TF_ESTIMATE_NOT_INDEPENDENT_PHYSICAL_MEASUREMENT'}
                    if wp['is_home']:
                        err['yaw_deg']=yaw_error(actual['yaw_deg'],self.data['home']['yaw_deg'])
                        self.data['home_error']=err;t=self.data['home_tolerances']
                        if err['position_m']>t['position_m'] or self.data['return_mode']=='POSE' and err['yaw_deg']>t['yaw_deg']:
                            wp['status']='FAILED';self.interrupt('HOME_TOLERANCE_NOT_MET',state='FAILED');return
                    wp.update(status='SUCCEEDED',arrival_error=err);self.data['completed']+=1
                    if i+1==len(self.data['waypoints']):self.data['state']='SUCCEEDED';self.active=None;self._persist();return
                    self.data['index']+=1;self.data['state']='BETWEEN_WAYPOINTS';self.active=None
                    self.deadline=self.ports.now()+self.config.between_budget_sec;self._persist()
        except Exception as error:self.interrupt(str(error));return
        if advance:self._dispatch()

    def interrupt(self,reason,state='PAUSED_NEEDS_OPERATOR',halt=True,persist=True):
        with self.lock:
            was_active=self.data['state'] in ACTIVE;self.version+=1;self.plan=None
            if self.data['state']=='PREVIEWED' or was_active:
                self.data['state']=state;self.data['reason']=reason
                for w in self.data['waypoints']:
                    if w['status'] in ('PENDING','RUNNING'):w['status']='CANCELED'
                self.active=None
            if was_active and halt:self.ports.halt(reason) # STOP before best-effort disk I/O.
            if persist:self._persist(fail_stop=False)

    def _persist(self,fail_stop=True):
        # Callers hold command_lock; only copy/enqueue here, never disk I/O/wait.
        if not self.history_dir or not self.data.get('mission_id'):return True
        try:
            if self._history is None:self._history=HistoryWriter(self._write_history,self._history_failed)
            self._history.submit(copy.deepcopy(self.data),self.history_dir);return True
        except OSError as error:
            self.data['history_warning']='History unavailable: '+type(error).__name__
            if fail_stop:self.interrupt('MISSION_HISTORY_WRITE_FAILED',persist=False)
            return False

    def _history_failed(self,error):
        # Writer callback is outside its private lock and all I/O, never safety pulse.
        with self.lock:
            self.data['history_warning']='History unavailable: '+type(error).__name__
            self.interrupt('MISSION_HISTORY_WRITE_FAILED',persist=False)

    @staticmethod
    def _write_history(data,directory):
        directory.mkdir(parents=True,exist_ok=True)
        dest=directory/(data['mission_id']+'.json')
        tmp=directory/(data['mission_id']+'.'+secrets.token_hex(8)+'.tmp')
        try:
            with tmp.open('w') as f:json.dump(data,f,allow_nan=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,dest)
        finally:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass

    def flush_history(self,timeout=1.):
        # CPython RLock guard: fail fast if a future caller tries waiting under motion lock.
        if getattr(self.lock,'_is_owned',lambda:False)():raise RuntimeError('HISTORY_FLUSH_UNDER_COMMAND_LOCK')
        # Only administrative/test use OUTSIDE command_lock; bounded, never on STOP.
        return self._history is None or self._history.flush(timeout)

    def close_history(self):
        if self._history:self._history.close()

    def persist(self):
        # Explicit bounded durability barrier for offline callers, not control path.
        with self.lock:self._persist()
        if not self.flush_history(1.):raise OSError('MISSION_HISTORY_FLUSH_TIMEOUT')

    def history(self):
        if not self.history_dir or not self.history_dir.exists():return []
        result=[]
        for p in sorted(self.history_dir.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:100]:
            try:
                value=json.loads(p.read_text());value['history_only']=True;value['auto_resume']=False;result.append(value)
            except (ValueError,OSError):continue
        return result
