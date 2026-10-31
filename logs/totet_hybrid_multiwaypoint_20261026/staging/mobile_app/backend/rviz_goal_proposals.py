"""Passive RViz target proposals. No signer, lease, ARM or motor publisher."""
import math
import secrets
import threading
import time
from fastapi import HTTPException, Header
from pydantic import BaseModel, Field


def map_sha():
    from pi_esp32_bridge.commissioning_authorization import selected_navigation_map_sha
    return selected_navigation_map_sha()


def context(runtime):
    with runtime.command_lock:
        return {'backend_id':runtime.backend_id,'command_epoch':runtime.command_epoch,
                'connection_id':runtime.source_connection,
                'map_revision':(runtime.map_cache.snapshot()[0] or {}).get('revision')}


class ProposalBuffer:
    def __init__(self, clock=time.monotonic):
        self.clock=clock;self.lock=threading.RLock();self.current=None;self.generation=0;self.last_source_stamp=None

    def offer(self,x,y,yaw,map_hash,source_stamp=None,context=None,source_age=0.):
        if (not all(type(v) in (int,float) and math.isfinite(v) for v in (x,y,yaw))
                or not isinstance(map_hash,str) or len(map_hash)!=64
                or not math.isfinite(source_age) or not 0<=source_age<60.):
            raise ValueError('RVIZ_PROPOSAL_INVALID')
        with self.lock:
            if source_stamp is not None:
                if (not math.isfinite(source_stamp) or self.last_source_stamp is not None
                        and source_stamp<=self.last_source_stamp):raise ValueError('RVIZ_PROPOSAL_REORDERED')
                self.last_source_stamp=source_stamp
            self.generation+=1
            self.current={'proposal_id':secrets.token_urlsafe(18),'generation':self.generation,
                'x':float(x),'y':float(y),'yaw_deg':(float(yaw)+180)%360-180,
                'map_sha256':map_hash,'expires':self.clock()+60.-source_age,'consumed':False,
                'context':dict(context) if context is not None else None}
            return dict(self.current)

    def require(self,ident,map_hash,context=None):
        with self.lock:
            p=self.current
            if (not p or p['proposal_id']!=ident or p['map_sha256']!=map_hash
                    or p['expires']<=self.clock() or p['consumed']
                    or p.get('context') is not None and p['context']!=context):
                if p and (p['map_sha256']!=map_hash or p.get('context') is not None and p['context']!=context):self.current=None
                raise ValueError('RVIZ_PROPOSAL_STALE')
            return dict(p)

    def view(self,map_hash,context=None):
        with self.lock:
            if self.current:
                try:
                    p=self.require(self.current['proposal_id'],map_hash,context)
                    p['expires_in_sec']=max(0.,p['expires']-self.clock())
                    return p
                except ValueError:pass
            return None

    def consume(self,ident,generation,map_hash,context=None):
        with self.lock:
            p=self.require(ident,map_hash,context)
            if p['generation']!=generation:raise ValueError('RVIZ_PROPOSAL_CHANGED')
            self.current['consumed']=True


def owner_ready(runtime,token):
    s=runtime.bridge.snapshot();m=runtime.bridge.command_mux.snapshot()
    if (runtime.source_owner!=token or not runtime.navigation_motion_ready(s)
            or not getattr(runtime.bridge,'rviz_goal_isolated',lambda:False)()):
        raise HTTPException(409,detail={'code':'RVIZ_AUTHORITY_OR_ISOLATION_REQUIRED',
            'message':'Cần quyền NAV2 SELECTED và cô lập /goal_pose khỏi BT trước preview.'})
    if (s.get('active_goal') or s.get('cancel_pending') or s.get('nav_state') in ('NAVIGATING','UNKNOWN')
            or runtime.sequence or runtime.bridge.teleop.active or m.get('last_output')!=[0.,0.]):
        raise HTTPException(409,detail={'code':'COMMAND_CONFLICT','message':'Dừng/cancel Goal hiện tại trước preview mới.'})


def consume_binding(runtime,plan,token):
    b=plan.get('rviz_binding')
    if not b:return
    owner_ready(runtime,token)
    if b['connection_id']!=runtime.source_connection or b['command_epoch']!=runtime.command_epoch:
        raise HTTPException(409,detail={'code':'RVIZ_PREVIEW_CONTEXT_CHANGED'})
    try:runtime.rviz_proposals.consume(b['proposal_id'],b['generation'],map_sha(),context(runtime))
    except ValueError as error:raise HTTPException(409,detail={'code':str(error)})


class PreviewRequest(BaseModel):
    proposal_id:str=Field(min_length=1,max_length=64)


def attach(app,runtime,require_auth):
    @app.get('/api/v1/nav/rviz/proposal')
    def proposal():
        return {'proposal':runtime.rviz_proposals.view(map_sha(),context(runtime)),'grants_motion':False,
            'direct_route_available':getattr(runtime.bridge,'rviz_goal_direct',lambda:False)(),
            'admitted_route_available':getattr(runtime.bridge,'rviz_goal_gated',lambda:False)(),
            'initialpose_route_safe':getattr(runtime.bridge,'initial_pose_input_safe',lambda:False)(),
            'direct_route_isolated':getattr(runtime.bridge,'rviz_goal_isolated',lambda:False)()}

    @app.post('/api/v1/nav/rviz/preview')
    def preview(request:PreviewRequest,x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        with runtime.command_lock:
            owner_ready(runtime,x_agv_token)
            try:p=runtime.rviz_proposals.require(request.proposal_id,map_sha(),context(runtime))
            except ValueError as error:raise HTTPException(409,detail={'code':str(error)})
            epoch=runtime.command_epoch;connection=runtime.source_connection
            point={k:p[k] for k in ('x','y','yaw_deg')};point['wait_sec']=0.
            runtime.ensure_saved_map()
            errors=runtime.validate_points([point])
            if errors:raise HTTPException(422,detail={'code':'INVALID_GOAL','message':'; '.join(errors)})
            revision=(runtime.map_cache.snapshot()[0] or {}).get('revision')
            from mit_sessions import navigation_operator_activity
            navigation_operator_activity(runtime,x_agv_token,'GOAL_READINESS')
        # Planning-only action, never hold command_lock while waiting; STOP wins.
        result=runtime.bridge.plan_rviz_path(point)
        if not result.get('ready'):raise HTTPException(409,detail={'code':'RVIZ_PLANNER_REJECTED','message':result.get('reason','Planner chưa PASS')})
        with runtime.command_lock:
            require_auth(x_agv_token);owner_ready(runtime,x_agv_token)
            try:runtime.rviz_proposals.require(request.proposal_id,map_sha(),context(runtime))
            except ValueError as error:raise HTTPException(409,detail={'code':str(error)})
            if (epoch!=runtime.command_epoch or connection!=runtime.source_connection
                    or revision!=(runtime.map_cache.snapshot()[0] or {}).get('revision')):
                raise HTTPException(409,detail={'code':'RVIZ_PREVIEW_CONTEXT_CHANGED'})
            ident=secrets.token_urlsafe(24)
            runtime.previews={k:v for k,v in runtime.previews.items() if v['expires']>time.monotonic()}
            if len(runtime.previews)>=32:runtime.previews.pop(next(iter(runtime.previews)))
            runtime.previews[ident]={'points':[point],'kind':'goal','token':x_agv_token,
                'expires':p['expires'],'revision':revision,'rviz_binding':{
                    'proposal_id':p['proposal_id'],'generation':p['generation'],
                    'connection_id':connection,'command_epoch':epoch}}
            publish=getattr(runtime.bridge,'publish_rviz_preview',None)
            if publish:publish(result)
            return {'valid':True,'preview_id':ident,'points':[point],'proposal_id':p['proposal_id'],
                'path':result.get('path',[]),'length_m':result.get('length_m'),
                'expires_in_sec':max(0.,p['expires']-time.monotonic()),'grants_motion':False,
                'message':'Đường dự kiến PASS; chưa ARM/chạy. Operator ARM và GO riêng.'}


def web_preview(runtime,request,token,require_auth):
    """Existing Web preview route: real planner, no NavigateToPose or ARM.

    An asynchronous planner result is bound to the exact owner/epoch/map and
    cannot override a later STOP or a changed client mode.
    """
    runtime.ensure_saved_map()
    if request.kind not in ('goal','initial_pose'):raise HTTPException(422,detail='Invalid preview kind')
    points=[p.model_dump() for p in request.points]
    errors=runtime.validate_points(points)
    is_goal=request.kind=='goal'
    result={}
    def check_owner():
        runtime.require_navigation_client('WEB',token)
        s=runtime.bridge.snapshot();m=runtime.bridge.command_mux.snapshot()
        if (s.get('active_goal') or s.get('cancel_pending') or s.get('nav_state') in ('NAVIGATING','UNKNOWN')
                or runtime.sequence or runtime.bridge.teleop.active or m.get('last_output')!=[0.,0.]):
            raise HTTPException(409,detail={'code':'COMMAND_CONFLICT','message':'Hủy/đợi Goal hiện tại trước Goal Web mới.'})
    with runtime.command_lock:
        if is_goal and not runtime.mock:
            check_owner()
            if len(points)!=1:raise HTTPException(422,detail={'code':'PLANNER_PREVIEW_SINGLE_GOAL_ONLY'})
        epoch=runtime.command_epoch;connection=runtime.source_connection
        revision=(runtime.map_cache.snapshot()[0] or {}).get('revision')
    if not errors and is_goal and not runtime.mock:
        from mit_sessions import navigation_operator_activity
        navigation_operator_activity(runtime,token,'GOAL_PREVIEW')
        result=runtime.bridge.plan_rviz_path(points[0])
        if not result.get('ready'):raise HTTPException(409,detail={'code':'PLANNER_REJECTED','message':result.get('reason','Planner không có đường hợp lệ')})
    with runtime.command_lock:
        require_auth(token)
        if is_goal and not runtime.mock:check_owner()
        if (runtime.command_epoch!=epoch or runtime.source_connection!=connection
                or revision!=(runtime.map_cache.snapshot()[0] or {}).get('revision')):
            raise HTTPException(409,detail={'code':'PREVIEW_CONTEXT_CHANGED'})
        ident=secrets.token_urlsafe(24);now=time.monotonic()
        runtime.previews={k:v for k,v in runtime.previews.items() if v['expires']>now}
        if len(runtime.previews)>=32:runtime.previews.pop(next(iter(runtime.previews)))
        if not errors:
            runtime.previews[ident]={'points':points,'kind':request.kind,'token':token,'expires':now+60.,'revision':revision,
                'session_binding':{'command_epoch':epoch,'connection_id':connection,
                    'navigation_client':(runtime.web_manual or {}).get('navigation_client','RVIZ')}}
        return {'valid':not errors,'errors':errors,'points':points,'preview_id':ident if not errors else None,
            'expires_sec':60,'planner_checked':is_goal and not errors and result.get('ready',False),'path':result.get('path',[]),
            'length_m':result.get('length_m'),'grants_motion':False,
            'warning':'Đường dự kiến từ planner; vật cản có thể thay đổi. Chưa gửi NavigateToPose.' if is_goal else 'Chỉ preview Initial Pose, chưa định vị.',
            'live_locked':not runtime.mock and not runtime.commands_enabled}
