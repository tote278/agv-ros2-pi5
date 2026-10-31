"""MIT Web-component connections in the existing API connection registry.

No ROS node, publisher, signer or alternative motion policy. PIN authentication
and all existing source/ARM/Bridge gates remain authoritative.
"""
import secrets
import time
import json
from typing import Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field


class ConnectionRequest(BaseModel):
    action: Literal['open','ping','close']
    client_id: str = Field(default='mit-app', min_length=1,max_length=64)
    connection_id: str | None = Field(default=None,max_length=64)
    sequence: int = Field(default=0,ge=0)


def expire_http_connections(runtime):
    with runtime.command_lock:
        for ident,link in list(runtime.control_connections.items()):
            if link.get('kind')=='HTTP_APP' and (not runtime.auth.valid(link['token']) or not runtime.connection_live(link)):
                runtime.connection_lost(ident)


def validate_http_motion(runtime, request, token):
    """Reject late/reordered motion after release, STOP or a previous connection."""
    links=[(i,c) for i,c in runtime.control_connections.items()
           if c.get('token')==token and c.get('kind')=='HTTP_APP']
    browser=runtime.control_connections.get(request.connection_id or '',{})
    if (not links and browser and browser.get('kind') is None
            and browser.get('token')==token and runtime.auth.valid(token)
            and runtime.connection_live(browser)):
        return  # authenticated existing WebSocket; WEB sequence/owner validated by route
    if not links and request.connection_id is None:
        return  # existing browser/LOCAL_KEYBOARD path, unchanged
    if (len(links)!=1 or links[0][0]!=request.connection_id
            or not runtime.auth.valid(token) or not runtime.connection_live(links[0][1])):
        raise HTTPException(409,detail={'code':'APP_CONNECTION_INVALID'})
    link=links[0][1]
    if request.command_epoch!=runtime.command_epoch:
        raise HTTPException(409,detail={'code':'STALE_COMMAND_EPOCH'})
    if request.sequence is None or request.sequence<=link['motion_sequence']:
        raise HTTPException(409,detail={'code':'STALE_MOTION_SEQUENCE'})
    link['motion_sequence']=request.sequence


def attach(app,runtime):
    @app.post('/api/v1/control/connection')
    def connection(request:ConnectionRequest,x_agv_token:str|None=Header(default=None)):
        if not runtime.auth.valid(x_agv_token):
            raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
        with runtime.command_lock:
            if request.action=='open':
                expire_http_connections(runtime)
                if any(c.get('token')==x_agv_token for c in runtime.control_connections.values()):
                    raise HTTPException(409,detail={'code':'CONNECTION_ALREADY_OPEN'})
                if len(runtime.control_connections)>=64:
                    raise HTTPException(429,detail={'code':'CONNECTION_LIMIT'})
                ident=secrets.token_hex(16)
                runtime.control_connections[ident]={'token':x_agv_token,'ping':time.monotonic(),
                    'kind':'HTTP_APP','client_id':request.client_id,'sequence':0,'motion_sequence':-1}
            else:
                ident=request.connection_id;link=runtime.control_connections.get(ident,{})
                if link.get('kind')!='HTTP_APP' or link.get('token')!=x_agv_token:
                    raise HTTPException(403,detail={'code':'CONNECTION_NOT_OWNED'})
                if not runtime.connection_live(link):
                    runtime.connection_lost(ident)
                    raise HTTPException(409,detail={'code':'CONNECTION_EXPIRED'})
                if request.sequence<=link['sequence']:
                    raise HTTPException(409,detail={'code':'STALE_CONNECTION_SEQUENCE'})
                link['sequence']=request.sequence
                if request.action=='close':runtime.connection_lost(ident)
                else:link['ping']=time.monotonic()
            return {'ok':True,'connection_id':ident,'command_epoch':runtime.command_epoch,
                    'source_owner_self':runtime.source_owner==x_agv_token,
                    'grants_motion':False,'heartbeat_timeout_ms':500}


class AppLogin(BaseModel):
    username: str = Field(min_length=1,max_length=128)
    password: str = Field(min_length=1,max_length=256)


def attach_coursework(app):
    # Separate classroom UI login. NEVER grants PIN session, source or ARM.
    import hashlib,hmac,json,os,stat,threading
    from collections import deque
    from pathlib import Path
    attempts=deque(maxlen=12);lock=threading.Lock()
    @app.post('/api/v1/app/login')
    def login(request:AppLogin):
        now=time.monotonic()
        with lock:
            while attempts and now-attempts[0]>60:attempts.popleft()
            if len(attempts)>=12:raise HTTPException(429,detail={'code':'LOGIN_RATE_LIMIT'})
            attempts.append(now)
        path=Path(os.environ.get('TOTET_COURSEWORK_CONFIG',str(Path.home()/'.config/totet/coursework_login.json')))
        try:
            mode=path.stat()
            if mode.st_uid!=os.geteuid() or stat.S_IMODE(mode.st_mode)!=0o600:raise ValueError('permissions')
            config=json.loads(path.read_text())
            iterations=config['iterations']
            if not isinstance(iterations,int) or not 210000<=iterations<=1000000:raise ValueError('cost')
            salt=bytes.fromhex(config['salt'])
            if len(salt)<16:raise ValueError('salt')
            digest=hashlib.pbkdf2_hmac('sha256',request.password.encode(),salt,iterations).hex()
        except (OSError,ValueError,KeyError,TypeError):
            raise HTTPException(503,detail={'code':'COURSEWORK_NOT_CONFIGURED'})
        if not (hmac.compare_digest(digest,config['hash']) and hmac.compare_digest(request.username.encode(),config['username'].encode())):
            raise HTTPException(401,detail={'code':'APP_LOGIN_REJECTED'})
        return {'ok':True,'flavor':'COURSEWORK_PRIVATE','grants_motion':False,'requires_pi_pin':True}

# WEB ownership is in the existing registry; no new ROS publisher/controller.
WEB_SCOPE='WEB_MANUAL_SESSION'
WEB_IDLE_SEC=30.


def web_idle_age(runtime, grant, now):
    if grant.get('source')=='NAV2':
        if runtime.bridge.snapshot().get('nav_state')=='NAVIGATING':return 0.
        return max(0.,now-max(grant['activity'],grant.get('navigation_idle_since',grant['activity'])))
    return max(0.,now-grant['activity'])


def web_state(runtime, token=None):
    grant=getattr(runtime,'web_manual',None)
    if not grant:return {'phase':'NONE','owned':False,'ready':False,
                         'reason':getattr(runtime,'web_last_release',{}).get('reason')}
    state=runtime.bridge.command_mux.snapshot();s=runtime.bridge.snapshot()
    robot=s.get('robot_safety') or {};a=(robot.get('status') or {}).get('manual_approval') or {}
    ready=bool(grant['phase']=='READY' and grant['token']==token and runtime.auth.valid(token)
        and runtime.connection_live(runtime.control_connections.get(grant['ident'],{}))
        and s.get('ros_ready') and robot.get('fresh') is True
        and a.get('authorized') is True and a.get('scope')==grant.get('scope',WEB_SCOPE)
        and a.get('navigation_session_id' if grant.get('source')=='NAV2' else 'web_session_id')==grant['session'] and state.get('available')
        and not state.get('graph_errors') and state.get('phase')=='SELECTED' and state.get('active_source')==grant.get('source','WEB'))
    now=time.monotonic();link=runtime.control_connections.get(grant['ident'],{})
    return {'phase':grant['phase'],'owned':grant['token']==token,
            'source':grant.get('source','WEB'),'navigation_client':grant.get('navigation_client','RVIZ'),'requested_command_profile':grant.get('command_profile','WEB_MAPPING_010_V1'),'command_profile':a.get('command_profile'),'limits':a.get('limits'),'ready':ready,'armed':bool(ready and runtime.arm_owner==token and runtime.motion_enabled and state.get('armed') is True),
            'reason':grant.get('reason'),'expires_in_sec':max(0.,grant['expires']-time.monotonic()),
            'idle_timeout_sec':WEB_IDLE_SEC,'idle_remaining_sec':max(0.,WEB_IDLE_SEC-web_idle_age(runtime,grant,now)),
            'last_activity_kind':grant.get('activity_kind','ACQUIRE'),
            'heartbeat_age_sec':max(0.,now-link.get('ping',0)),
            'heartbeat_authenticated':bool(link.get('token')==grant['token'] and runtime.auth.valid(grant['token']) and runtime.connection_live(link)),
            'connection_id':grant['ident'] if grant['token']==token else None}


def navigation_operator_activity(runtime, token, kind):
    """Bounded NAV2 UI activity, not heartbeat, receipt renewal or authority grant.

    Policy 2026-10-24: valid Goal preview/passive readiness are operator activity.
    Never revive an already idle-expired lease; absolute receipt/PIN expiry stays.
    """
    with runtime.command_lock:
        g=runtime.web_manual
        if not g or g.get('source')!='NAV2' or g.get('phase')!='READY' or g.get('token')!=token:return False
        now=time.monotonic();link=runtime.control_connections.get(g['ident'],{})
        if (kind not in ('GOAL_PREVIEW','GOAL_READINESS','MAP_INTERACTION','GOAL_EDIT','CONFIRMATION') or not runtime.auth.valid(token)
                or link.get('token')!=token or not runtime.connection_live(link)
                or now>=g['expires'] or web_idle_age(runtime,g,now)>=WEB_IDLE_SEC
                or not runtime.navigation_motion_ready(runtime.bridge.snapshot())):return False
        g.update(activity=now,activity_kind=kind)
        return True


def web_release(runtime, reason):
    g=getattr(runtime,'web_manual',None)
    if not g or g['phase'] in ('RELEASING','WAIT_REVOKE'):return
    rs=(runtime.bridge.snapshot().get('robot_safety') or {}).get('status') or {}
    if g['phase']=='WAIT_AUTH':g['pending_authorize']=g.get('future')
    previous_phase=g['phase'];g['failed_phase']=previous_phase
    g.update(phase='RELEASING',reason=reason,stop_baseline=(rs.get('stop_transaction') or {}).get('last_stop_ack_mono'))
    now=time.monotonic();link=runtime.control_connections.get(g['ident'],{})
    mux=runtime.bridge.command_mux.snapshot()
    runtime.web_last_release={'reason':reason,'at_mono':now,'idle_age_sec':web_idle_age(runtime,g,now),
        'ttl_remaining_sec':max(0.,g['expires']-now),'heartbeat_age_sec':max(0.,now-link.get('ping',0)),
        'connection_id':g['ident'],'source':g.get('source','WEB'),'from_phase':previous_phase,
        'pin_valid':runtime.auth.valid(g['token']),'armed':runtime.motion_enabled,
        'lease_id':mux.get('lease_id'),'mux_phase':mux.get('phase'),'mux_reason':mux.get('reason'),
        'mux_generation':mux.get('generation'),'command_epoch':runtime.command_epoch,
        'stop_sent_mono':(rs.get('stop_transaction') or {}).get('last_stop_sent_mono'),
        'stop_ack_mono':(rs.get('stop_transaction') or {}).get('last_stop_ack_mono')}
    runtime.events.add('WARN','AUTH','WEB_RELEASE '+json.dumps(runtime.web_last_release))
    runtime.command_epoch+=1
    runtime.disarm(reason)
    runtime.bridge.teleop.stop()
    runtime.manual_owner=None
    runtime.bridge.command_mux.stop()
    if g.get('source')=='NAV2':
        runtime.cancel_sequence()
        ok,_=runtime.bridge.cancel()  # Existing Action cancel, after priority STOP.
        if not ok:g['reason']='NAVIGATION_CANCEL_NOT_CONFIRMED'
    # Keep source_owner reserved until NEW STOP proof, revoke and Nav cancel complete.


def web_stop_proof(runtime, grant):
    import math
    s=runtime.bridge.snapshot();robot=s.get('robot_safety') or {};rs=robot.get('status') or {}
    tx=rs.get('stop_transaction') or {};uart=rs.get('uart') or {}
    sent,ack=tx.get('last_stop_sent_mono'),tx.get('last_stop_ack_mono')
    mux=runtime.bridge.command_mux.snapshot()
    return bool(robot.get('fresh') is True and rs.get('core_telemetry_fresh') is True
        and mux.get('available') and not mux.get('graph_errors') and mux.get('last_output')==[0.,0.]
        and mux.get('armed') is False and s.get('safety_stop') is True
        and uart.get('command_protocol')=='R1' and uart.get('stop_confirmation_pending') is False
        and all(type(x) in (int,float) and math.isfinite(x) for x in (sent,ack))
        and 0<sent<=ack<=time.monotonic() and time.monotonic()-ack<=5.
        and (grant['stop_baseline'] is None or ack>grant['stop_baseline'])
        and all((s.get('esp32',{}).get('telemetry',{}).get(k) or {}).get('available') is True
            and s['esp32']['telemetry'][k].get('value')==0 for k in ('pwm_left','pwm_right')))


def web_trace(runtime, grant, event=None):
    """Phase transitions only; never log credentials, receipt or signed tokens."""
    if event is None and grant.get('trace_phase')==grant['phase']:return
    grant['trace_phase']=grant['phase']
    rs=(runtime.bridge.snapshot().get('robot_safety') or {}).get('status') or {}
    tx=rs.get('stop_transaction') or {};mux=runtime.bridge.command_mux.snapshot()
    now=time.monotonic();ack=tx.get('last_stop_ack_mono')
    runtime.events.add('INFO','AUTH','WEB_HANDSHAKE '+json.dumps({
        'at_mono':now,'event':event or 'PHASE','phase':grant['phase'],
        'connection_id':grant['ident'],'command_epoch':runtime.command_epoch,
        'deadline_mono':grant['deadline'],'expires_mono':grant['expires'],
        'context_matches':all((rs.get('context') or {}).get(k)==grant.get('context',{}).get(k)
            for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')) if grant.get('context') else None,
        'stop_baseline':grant.get('stop_baseline'),'stop_sent_mono':tx.get('last_stop_sent_mono'),
        'stop_ack_mono':ack,'ack_age_sec':now-ack if isinstance(ack,(int,float)) else None,
        'stop_pending':(rs.get('uart') or {}).get('stop_confirmation_pending'),
        'mux_phase':mux.get('phase'),'active_source':mux.get('active_source'),
        'requested_source':mux.get('requested_source'),'mux_generation':mux.get('generation'),
        'lease_id':mux.get('lease_id'),'mux_reason':mux.get('reason'),
        'heartbeat_age_sec':now-runtime.control_connections.get(grant['ident'],{}).get('ping',0),
        'armed':mux.get('armed'),'output':mux.get('last_output'),
        'service_reason':grant.get('service_reason')}))


def advance_web(runtime):
    """Existing STOP/authorize/revoke services; no ARM, no nonzero, no regrant."""
    from pathlib import Path
    import os
    from commissioning_operator_approval import web_session_payload,write_private_new
    from pi_esp32_bridge.commissioning_authorization import canonical,sign_payload
    with runtime.command_lock:
        g=getattr(runtime,'web_manual',None)
        if not g:return
        now=time.monotonic();link=runtime.control_connections.get(g['ident'],{})
        if g.get('source')=='NAV2':
            nav_state=runtime.bridge.snapshot().get('nav_state')
            if nav_state=='NAVIGATING':g['navigation_was_active']=True
            elif g.pop('navigation_was_active',False) and nav_state in ('SUCCEEDED','CANCELED','IDLE'):
                # Running a supervised Goal is not idle. Start the SAME30s idle
                # window at completion; don't fake input, heartbeat or renew TTL.
                g['navigation_idle_since']=now
        if g['phase'] not in ('RELEASING','WAIT_REVOKE'):
            reason=('WEB_PIN_EXPIRED' if not runtime.auth.valid(g['token']) else
                    'WEB_CONNECTION_NOT_OWNED' if link.get('token')!=g['token'] else
                    'WEB_HEARTBEAT_TIMEOUT' if not runtime.connection_live(link) else
                    'WEB_SESSION_EXPIRED' if now>=g['expires'] else
                    'WEB_IDLE_TIMEOUT' if web_idle_age(runtime,g,now)>=WEB_IDLE_SEC else None)
            if reason:web_release(runtime,reason)
        s=runtime.bridge.snapshot();rs=(s.get('robot_safety') or {}).get('status') or {}
        a=rs.get('manual_approval') or {};phase=g['phase']
        web_trace(runtime,g)
        if phase=='RELEASING':
            pending=g.get('pending_authorize')
            if pending is not None and not pending.done():return
            if not web_stop_proof(runtime,g):return
            client=runtime.bridge.web_revoke_client
            if not client.service_is_ready():g['reason']='REVOKE_SERVICE_UNAVAILABLE';return
            g['revoke_epoch']=(rs.get('context') or {}).get('epoch_nonce')
            g['future']=client.call_async(runtime.bridge.types['Trigger'].Request());g['phase']='WAIT_REVOKE';return
        if phase=='WAIT_REVOKE':
            if not g['future'].done():return
            try:success=g['future'].result().success
            except Exception:success=False
            # Response alone cannot release ownership; wait for fresh Bridge state.
            if not success:g['reason']='REVOKE_FAILED';return
            if (not web_stop_proof(runtime,g) or a.get('authorized') is not False
                    or not g.get('revoke_epoch') or (rs.get('context') or {}).get('epoch_nonce')==g['revoke_epoch']):return
            mux=runtime.bridge.command_mux.snapshot()
            if mux.get('active_source') is not None or mux.get('requested_source') is not None:return
            if g.get('source')=='NAV2' and (s.get('active_goal') or s.get('cancel_pending')
                    or s.get('nav_state') in ('NAVIGATING','UNKNOWN')):return
            runtime.source_owner=runtime.source_connection=None
            # Releasing driving authority does not log out an otherwise live
            # browser PIN/WebSocket. HTTP clients reopen their explicit link.
            link=runtime.control_connections.get(g['ident'],{})
            if link.get('kind')=='HTTP_APP' or link.get('token')!=g['token'] or not runtime.auth.valid(g['token']) or not runtime.connection_live(link):
                runtime.control_connections.pop(g['ident'],None)
            runtime.events.add('INFO','AUTH','WEB_RELEASED '+json.dumps({'at_mono':now,
                'reason':g.get('reason'),'phase':'NONE','connection_id':g['ident'],
                'stop_ack_mono':(rs.get('stop_transaction') or {}).get('last_stop_ack_mono')}))
            runtime.web_manual=None
            return
        if phase=='READY':
            if ((s.get('robot_safety') or {}).get('fresh') is not True
                    or a.get('scope')!=g.get('scope',WEB_SCOPE) or a.get('authorized') is not True
                    or a.get('navigation_session_id' if g.get('source')=='NAV2' else 'web_session_id')!=g['session']
                    or any((rs.get('context') or {}).get(k)!=g['context'].get(k) for k in
                        ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce'))):
                web_release(runtime,'WEB_AUTH_REVOKED')
            else:
                mux=runtime.bridge.command_mux.snapshot()
                if (not mux.get('available') or mux.get('graph_errors')
                        or mux.get('phase')!='SELECTED' or mux.get('active_source')!=g.get('source','WEB')):
                    web_release(runtime,'WEB_SOURCE_LEASE_LOST')
            return
        if g.get('context') and any((rs.get('context') or {}).get(k)!=g['context'].get(k) for k in
                ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')):
            web_release(runtime,'WEB_CONTEXT_CHANGED');return
        if now>g['deadline']:web_release(runtime,'WEB_HANDSHAKE_TIMEOUT');return
        if phase=='WAIT_NAV_CONFIG':
            if not g['config_future'].done():return
            try:configured=g['config_future'].result() is True
            except Exception:configured=False
            if not configured:web_release(runtime,'NAV_PROFILE_CONFIG_FAILED');return
            g['nav_configured']=True;g['phase']='WAIT_STOP';return
        if phase=='WAIT_STOP_REFRESH':
            mux=runtime.bridge.command_mux.snapshot()
            if (not web_stop_proof(runtime,g) or mux.get('phase')!='STOPPED'
                    or mux.get('active_source') is not None or mux.get('requested_source') is not None):return
            if g.get('refresh_reauthorize'):
                g['phase']='WAIT_STOP'  # Fresh admission, same session/expiry.
            else:
                ok,_=runtime.bridge.select_command_source(g.get('source','WEB'))
                if not ok:web_release(runtime,'WEB_SELECT_FAILED');return
                g['phase']='WAIT_SELECT'
            return
        if phase=='WAIT_STOP':
            mux=runtime.bridge.command_mux.snapshot()
            if (not web_stop_proof(runtime,g) or mux.get('active_source') is not None
                    or mux.get('requested_source') is not None):return
            if g.get('source')=='NAV2' and not g.get('nav_configured'):
                try:
                    g['config_future']=runtime.bridge.configure_navigation_profile(g['command_profile'])
                    g['phase']='WAIT_NAV_CONFIG'
                except Exception:web_release(runtime,'NAV_PROFILE_CONFIG_FAILED')
                return
            if g.get('source')=='NAV2' or g.get('reviewed_web'):
                client=runtime.bridge.local_authorize_client
                if not client.service_is_ready():web_release(runtime,'NAV2_AUTHORIZE_UNAVAILABLE');return
                g['future']=client.call_async(runtime.bridge.types['Trigger'].Request())
                g.update(phase='WAIT_AUTH',context=dict(rs['context']),authorize_ack_baseline=(rs.get('stop_transaction') or {}).get('last_stop_ack_mono'));return

            try:
                payload=web_session_payload(rs['context'],g['session'],ttl=min(300.,g['expires']-now))
                receipt=sign_payload(payload,runtime.local_keyboard_key)
                private=Path.home()/'.config/totet/ultrasonic_commissioning'
                target=private/'motion_approval.json';temporary=private/('web_'+g['session']+'.tmp')
                if target.is_symlink():raise ValueError('Motion token symlink forbidden')
                write_private_new(temporary,canonical(receipt)+b'\n')
                if target.exists():target.rename(private/('preserved_motion_'+str(time.time_ns())+'.json'))
                os.replace(temporary,target)
                client=runtime.bridge.local_authorize_client
                if not client.service_is_ready():raise ValueError('AUTHORIZE_SERVICE_UNAVAILABLE')
                g['future']=client.call_async(runtime.bridge.types['Trigger'].Request())
                g.update(phase='WAIT_AUTH',context=dict(rs['context']),authorize_ack_baseline=(rs.get('stop_transaction') or {}).get('last_stop_ack_mono'))
            except (OSError,ValueError,KeyError,RuntimeError):web_release(runtime,'WEB_ISSUE_FAILED')
        elif phase=='WAIT_AUTH':
            if not g['future'].done():return
            try:
                response=g['future'].result();success=response.success
                try:reason=json.loads(getattr(response,'message','{}')).get('reason_code')
                except (ValueError,TypeError):reason=None
            except Exception:success=False;reason='AUTHORIZE_SERVICE_ERROR'
            if not success:
                g['service_reason']=reason or 'WEB_AUTH_REJECTED'
                web_trace(runtime,g,'AUTHORIZE_REJECTED')
                # Only the explicit STOP precondition is retryable, ONCE, within
                # the original deadline/expiry. Invalid signatures/TTL never retry.
                if reason=='STOP_PROOF_NOT_READY' and not g.get('refresh_retry'):
                    g.update(phase='WAIT_STOP_REFRESH',refresh_retry=True,refresh_reauthorize=True,
                             stop_baseline=(rs.get('stop_transaction') or {}).get('last_stop_ack_mono'))
                    runtime.bridge.command_mux.stop();return
                g['failed_phase']=phase
                web_release(runtime,'WEB_AUTH_REJECTED: '+g['service_reason']);return
            # authorize_motion itself writes STOP. Wait for that transaction's
            # ACK before selecting, not just the earlier pre-authorization ACK.
            if (not web_stop_proof(runtime,g) or g.get('authorize_ack_baseline') is not None
                    and (rs.get('stop_transaction') or {}).get('last_stop_ack_mono',0)<=g['authorize_ack_baseline']):return
            if a.get('authorized') is not True or a.get('scope')!=g.get('scope',WEB_SCOPE) or a.get('navigation_session_id' if g.get('source')=='NAV2' else 'web_session_id')!=g['session']:return
            ok,_=runtime.bridge.select_command_source(g.get('source','WEB'))
            if not ok:web_release(runtime,'WEB_SELECT_FAILED');return
            g['phase']='WAIT_SELECT'
        elif phase=='WAIT_SELECT':
            mux=runtime.bridge.command_mux.snapshot()
            if (mux.get('phase')=='SELECTED' and mux.get('active_source')==g.get('source','WEB')
                    and mux.get('armed') is False and mux.get('last_output')==[0.,0.]
                    and a.get('authorized') is True and a.get('navigation_session_id' if g.get('source')=='NAV2' else 'web_session_id')==g['session']
                    and (rs.get('stop_transaction') or {}).get('navigation_start_ready' if g.get('source')=='NAV2' else 'manual_start_ready') is True):
                g['phase']='READY'  # client must explicitly use existing ARM endpoint
                runtime.events.add('INFO','AUTH','WEB_READY '+json.dumps({'at_mono':now,
                    'source':g.get('source','WEB'),'connection_id':g['ident'],'profile':a.get('command_profile'),
                    'expires_mono':g['expires'],'activity_mono':g['activity'],
                    'stop_sent_mono':(rs.get('stop_transaction') or {}).get('last_stop_sent_mono'),
                    'stop_ack_mono':(rs.get('stop_transaction') or {}).get('last_stop_ack_mono')}))


class WebAuthorityRequest(BaseModel):
    action: Literal['acquire','release','prepare']
    connection_id: str = Field(min_length=1,max_length=64)
    command_epoch: int = Field(ge=0)
    command_profile: Literal['WEB_MAPPING_010_V1','WEB_MAPPING_020_V1'] = 'WEB_MAPPING_010_V1'


class NavigationActivityRequest(BaseModel):
    connection_id: str = Field(min_length=1,max_length=64)
    command_epoch: int = Field(ge=0)
    sequence: int = Field(gt=0)
    kind: Literal['MAP_INTERACTION','GOAL_EDIT','CONFIRMATION']


def attach_web_authority(app,runtime):
    @app.post('/api/v1/navigation/activity')
    def navigation_activity(request:NavigationActivityRequest,x_agv_token:str|None=Header(default=None)):
        if not runtime.auth.valid(x_agv_token):
            raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
        with runtime.command_lock:
            g=runtime.web_manual;link=runtime.control_connections.get(request.connection_id,{})
            if (not g or g.get('source')!='NAV2' or g.get('phase')!='READY'
                    or g.get('ident')!=request.connection_id or g.get('token')!=x_agv_token
                    or runtime.source_owner!=x_agv_token or link.get('token')!=x_agv_token
                    or link.get('kind') is not None or not runtime.connection_live(link)
                    or request.command_epoch!=runtime.command_epoch
                    or request.sequence<=link.get('navigation_activity_sequence',0)):
                raise HTTPException(409,detail={'code':'NAVIGATION_ACTIVITY_REJECTED',
                    'message':'Quyền/connection/epoch đã thay đổi; activity không khôi phục quyền.'})
            if not navigation_operator_activity(runtime,x_agv_token,request.kind):
                raise HTTPException(409,detail={'code':'NAVIGATION_ACTIVITY_EXPIRED_OR_REVOKED',
                    'message':'Phiên đã idle/hết receipt hoặc không còn SELECTED; cần nhận quyền lại chủ động.'})
            link['navigation_activity_sequence']=request.sequence
            runtime.events.add('INFO','AUTH','NAVIGATION_ACTIVITY '+json.dumps({
                'source':'NAV2','connection_id':request.connection_id,'command_epoch':runtime.command_epoch,
                'kind':request.kind,'sequence':request.sequence,'expires_mono':g['expires']}))
            return {'ok':True,'grants_motion':False,'idle_remaining_sec':WEB_IDLE_SEC,
                    'expires_in_sec':max(0.,g['expires']-time.monotonic())}

    @app.post('/api/v1/control/web_authority')
    def web_authority(request:WebAuthorityRequest,x_agv_token:str|None=Header(default=None)):
        if not runtime.auth.valid(x_agv_token):raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
        if request.action=='prepare':
            with runtime.command_lock:
                g=runtime.web_manual;link=runtime.control_connections.get(request.connection_id,{})
                if (not g or g.get('source','WEB') not in ('WEB','NAV2') or g['phase']!='READY'
                        or g['token']!=x_agv_token or g['ident']!=request.connection_id
                        or runtime.source_owner!=x_agv_token
                        or link.get('token')!=x_agv_token or not runtime.connection_live(link)
                        or request.command_epoch!=runtime.command_epoch):
                    raise HTTPException(409,detail={'code':'START_PROOF_OWNER_OR_EPOCH_INVALID'})
            continuation=runtime.refresh_web_stop_for_arm(x_agv_token,request.connection_id,prepare_only=True)
            with runtime.command_lock:
                if runtime.web_manual is not g or not runtime.arm_gate()['ready'] or (runtime.arm_owner is not None and not continuation):
                    raise HTTPException(409,detail={'code':'START_PROOF_NOT_CONFIRMED'})
                return {**web_state(runtime,x_agv_token),'requires_arm':not continuation,'requires_new_input':True,
                        'command_epoch':runtime.command_epoch,'message':'ZERO/ACK mới đã xác nhận; quyền và ARM giữ nguyên. Nhấn lái lại, không phát lại lệnh cũ.' if continuation else 'STOP/ACK mới đã xác nhận; bấm ARM rồi nhấn lái lại. Không phát lại lệnh cũ.'}
        with runtime.command_lock:
            g=getattr(runtime,'web_manual',None)
            link=runtime.control_connections.get(request.connection_id,{})
            if link.get('token')!=x_agv_token:raise HTTPException(403,detail={'code':'CONNECTION_NOT_OWNED'})
            if request.action=='release':
                if g and g['token']==x_agv_token and g['ident']==request.connection_id:web_release(runtime,'OPERATOR_RELEASE')
                elif g:raise HTTPException(409,detail={'code':'SOURCE_OWNED_BY_ANOTHER_SESSION'})
                return web_state(runtime,x_agv_token)
            if request.command_profile=='WEB_MAPPING_020_V1':
                return begin_navigation(runtime,x_agv_token,request.command_epoch,source='WEB')
            mux=getattr(runtime.bridge,'command_mux',None);state=mux.snapshot() if mux else {}
            s=runtime.bridge.snapshot()
            if (g or runtime.source_owner is not None or runtime.arm_owner is not None
                    or getattr(runtime,'local_keyboard',None) or state.get('active_source') is not None
                    or state.get('requested_source') is not None):raise HTTPException(409,detail={'code':'SOURCE_BUSY'})
            if (request.command_epoch!=runtime.command_epoch or not runtime.connection_live(link)
                    or not runtime.commands_enabled or not state.get('available') or state.get('graph_errors')
                    or not state.get('key_available') or state.get('armed') is not False
                    or state.get('last_output')!=[0.,0.] or s.get('mode') not in ('MAPPING','NAVIGATION')
                    or not s.get('ros_ready') or s.get('active_goal') or s.get('cancel_pending')
                    or runtime.bridge.teleop.active or runtime.manual_owner is not None or runtime.sequence
                    or any(k in s and s[k] is not False for k in ('hardware_stop','safety_fault'))
                    or not isinstance(runtime.local_keyboard_key,bytes) or len(runtime.local_keyboard_key)!=32):
                raise HTTPException(409,detail={'code':'WEB_NOT_READY'})
            tx=((s.get('robot_safety') or {}).get('status') or {}).get('stop_transaction') or {}
            now=time.monotonic()
            runtime.web_manual={'token':x_agv_token,'ident':request.connection_id,'session':secrets.token_hex(16),
                'phase':'WAIT_STOP','command_profile':request.command_profile,'expires':now+300,'activity':now,'deadline':now+5,
                'stop_baseline':tx.get('last_stop_ack_mono')}
            runtime.source_owner=x_agv_token;runtime.source_connection=request.connection_id
            mux.stop()
            return web_state(runtime,x_agv_token)


def navigation_review_idle_reasons(runtime, command_epoch):
    """Read-only review gate, independent of receipt/lease/ARM/STOP admission.

    navigation_ready is derived by Runtime.status(); bridge.snapshot() contains
    raw ROS data only. A Goal preview is not an executing action.
    """
    m = runtime.bridge.command_mux.snapshot()
    s = runtime.status()
    checks = (
        ('STALE_COMMAND_EPOCH', command_epoch == runtime.command_epoch),
        ('WEB_AUTHORITY_ACTIVE', not runtime.web_manual),
        ('SOURCE_OWNER_ACTIVE', runtime.source_owner is None),
        ('ARM_OWNER_ACTIVE', runtime.arm_owner is None),
        ('LOCAL_KEYBOARD_ACTIVE', not runtime.local_keyboard),
        ('MUX_ARMED_OR_UNKNOWN', m.get('armed') is False),
        ('MUX_OUTPUT_NOT_ZERO', m.get('last_output') == [0., 0.]),
        ('MUX_SOURCE_ACTIVE', m.get('active_source') is None),
        ('MUX_SOURCE_PENDING', m.get('requested_source') is None),
        ('MUX_UNAVAILABLE', bool(m.get('available'))),
        ('MUX_GRAPH_ERROR', not m.get('graph_errors')),
        ('NAVIGATION_NOT_READY', bool(s.get('navigation_ready'))),
        ('GOAL_ACTIVE', not s.get('active_goal')),
        ('CANCEL_PENDING', not s.get('cancel_pending')),
        ('TELEOP_ACTIVE', not runtime.bridge.teleop.active),
    )
    return [code for code, passed in checks if not passed]


def navigation_review_context(runtime, token, source='NAV2'):
    import hashlib,json,os
    from pathlib import Path
    from pi_esp32_bridge.commissioning_authorization import selected_navigation_map_sha
    if not runtime.auth.valid(token):raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
    links=[(i,c) for i,c in runtime.control_connections.items() if c['token']==token and runtime.connection_live(c)]
    if len(links)!=1:raise HTTPException(409,detail={'code':'ONE_LIVE_PIN_CONNECTION_REQUIRED'})
    ident,link=links[0];s=runtime.bridge.snapshot();rs=(s.get('robot_safety') or {}).get('status') or {}
    if (s.get('mode')!='NAVIGATION' if source=='NAV2' else s.get('mode') not in ('MAPPING','NAVIGATION')) or not rs.get('core_telemetry_fresh'):raise HTTPException(409,detail={'code':'NAVIGATION_CORE_NOT_READY'})
    session_key='navigation_session_id' if source=='NAV2' else 'web_session_id'
    sid=link.setdefault(session_key,secrets.token_hex(16))
    doc={'context':rs.get('context'),session_key:sid,
         'client_sha256':hashlib.sha256(token.encode()).hexdigest(),'map_sha256':selected_navigation_map_sha()}
    if not doc['map_sha256']:raise HTTPException(409,detail={'code':'MAP_IDENTITY_UNKNOWN'})
    directory=Path.home()/'.config/totet/ultrasonic_commissioning'
    target=directory/(source.lower()+'_review_context_'+sid+'.json')
    if target.is_symlink():raise HTTPException(409,detail={'code':'UNSAFE_CONTEXT_PATH'})
    # No PIN, receipt or key is written; this is unsigned context only.
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'w') as stream:json.dump(doc,stream,indent=2)
    from commissioning_operator_approval import navigation_reusable_evidence
    from pi_esp32_bridge.commissioning_authorization import NAV_CHECKS
    reused=navigation_reusable_evidence(doc) if source=='NAV2' else {}
    idle_reasons = navigation_review_idle_reasons(runtime, runtime.command_epoch) if source == 'NAV2' else []
    return {**doc,'context_file':str(target),'grants_arm':False,'grants_motion':False,
            'review_idle':{'ready':not idle_reasons,'reasons':idle_reasons},
            'reusable_evidence':reused,'required_operator_checks':[k for k in NAV_CHECKS if k not in reused] if source=='NAV2' else []}


def issue_navigation_review(runtime, token, request):
    """Explicit PIN operator review via the OFFICIAL issuer, never ARM/Goal.

    No telemetry is promoted to physical evidence. Files/hashes and every
    schema check must be supplied and attested by the operator on the Web.
    """
    import hashlib,hmac,os
    from pathlib import Path
    from commissioning_operator_approval import (navigation_review_payload,normalize_navigation_review,write_private_new,
        ensure_distinct_operator_key,configured_mux_key_path)
    from pi_esp32_bridge.commissioning_authorization import canonical,sign_payload,read_private_file
    if not runtime.auth.valid(token):raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
    if request.get('operator_confirmed') is not True:
        raise HTTPException(409,detail={'code':'NAVIGATION_OPERATOR_CONFIRMATION_REQUIRED'})
    if len(canonical(request))>32768:raise HTTPException(413,detail={'code':'REVIEW_TOO_LARGE'})
    with runtime.command_lock:
        idle_reasons = navigation_review_idle_reasons(runtime, request.get('command_epoch'))
        if idle_reasons:
            raise HTTPException(409,detail={'code':'NAVIGATION_REVIEW_REQUIRES_IDLE','reasons':idle_reasons})
        current=navigation_review_context(runtime,token,'NAV2')
        if request.get('context')!={k:current[k] for k in ('context','navigation_session_id','client_sha256','map_sha256')}:
            raise HTTPException(409,detail={'code':'NAVIGATION_REVIEW_CONTEXT_CHANGED'})
        review=request.get('review')
        from pi_esp32_bridge.commissioning_authorization import NAV_PROFILES
        if not isinstance(review,dict) or review.get('command_profile') not in NAV_PROFILES:
            raise HTTPException(409,detail={'code':'NAVIGATION_REVIEW_PROFILE_INVALID'})
        try:
            review=normalize_navigation_review(review,current)
            payload=navigation_review_payload(review,current)
            private=Path.home()/'.config/totet/ultrasonic_commissioning'
            key_path=private/'operator.key'
            ensure_distinct_operator_key(key_path,configured_mux_key_path())
            key=read_private_file(key_path,32)
            if len(key)!=32 or not isinstance(runtime.local_keyboard_key,bytes) or not hmac.compare_digest(key,runtime.local_keyboard_key):
                raise ValueError('Operator key unavailable/mismatch')
            receipt=sign_payload(payload,key)
            if (runtime.bridge.snapshot().get('robot_safety') or {}).get('status',{}).get('context')!=current['context']:
                raise ValueError('UART context changed during review')
            stamp=str(time.time_ns());record=private/('navigation_review_'+stamp+'.json')
            output=private/('navigation_receipt_'+stamp+'.json');target=private/'motion_approval.json'
            if target.is_symlink():raise ValueError('Motion approval symlink forbidden')
            write_private_new(record,canonical(review)+b'\n');write_private_new(output,canonical(receipt)+b'\n')
            temporary=private/('navigation_load_'+stamp+'.tmp')
            write_private_new(temporary,canonical(receipt)+b'\n')
            if target.exists():target.rename(private/('preserved_motion_'+stamp+'.json'))
            os.replace(temporary,target)
        except (OSError,ValueError,KeyError,TypeError) as error:
            raise HTTPException(409,detail={'code':'NAVIGATION_EVIDENCE_REJECTED','message':str(error),
                'pending_checks':[k for k in ('odometry_validated','stop_under_load_verified','physical_cutoff_verified','costmap_obstacle_verified','map_environment_verified','supervised_navigation_trial') if not isinstance(review.get('checks'),dict) or review['checks'].get(k) is not True]})
        runtime.events.add('INFO','AUTH','NAVIGATION operator review signed/installed; not authorized, not ARM, no Goal')
        return {'ok':True,'scope':'NAVIGATION_SUPERVISED','command_profile':payload['command_profile'],
            'receipt_saved':True,'grants_motion':False,'requires_select':True,'requires_arm':True,
            'message':'Review NAV2 đã ký/nạp bằng issuer chính thức. Chọn NAV2 để STOP/ACK và xác minh Bridge; chưa ARM/Goal.'}


def begin_navigation(runtime, token, command_epoch, source='NAV2'):
    import time,hashlib,hmac
    from pathlib import Path
    from pi_esp32_bridge.commissioning_authorization import NAV_SCOPE,read_token,canonical
    if runtime.web_manual or runtime.source_owner is not None or runtime.arm_owner is not None or runtime.local_keyboard:
        raise HTTPException(409,detail={'code':'SOURCE_BUSY'})
    if command_epoch!=runtime.command_epoch:raise HTTPException(409,detail={'code':'STALE_COMMAND_EPOCH'})
    review=navigation_review_context(runtime,token,source)
    scope=NAV_SCOPE if source=='NAV2' else WEB_SCOPE
    session_key='navigation_session_id' if source=='NAV2' else 'web_session_id'
    s=runtime.status();mux=runtime.bridge.command_mux.snapshot()
    if ((not s.get('navigation_ready') if source=='NAV2' else not s.get('ros_ready')) or mux.get('armed') is not False or mux.get('last_output')!=[0.,0.]
            or mux.get('active_source') is not None or mux.get('requested_source') is not None
            or s.get('active_goal') or s.get('cancel_pending') or not runtime.commands_enabled
            or s.get('hardware_stop') or s.get('safety_fault')):
        raise HTTPException(409,detail={'code':'NAVIGATION_NOT_READY','hint':'Đặt AMCL initial pose thật, chờ localization/lifecycle và STOP trước.'})
    try:
        token_file=Path.home()/'.config/totet/ultrasonic_commissioning/motion_approval.json'
        receipt=read_token(token_file);p=receipt['payload']
        if not isinstance(runtime.local_keyboard_key,bytes) or len(runtime.local_keyboard_key)!=32:raise ValueError('operator key')
        if not hmac.compare_digest(receipt['signature'],hmac.new(runtime.local_keyboard_key,canonical(p),hashlib.sha256).hexdigest()):raise ValueError('signature')
        if p.get('scope')!=scope or (source=='WEB' and p.get('command_profile')!='WEB_MAPPING_020_V1') or any(p.get(k)!=review[k] for k in (session_key,'client_sha256','map_sha256')):raise ValueError('scope/map/session')
        if any(p.get('context',{}).get(k)!=review['context'][k] for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')):raise ValueError('connection context')
        expiry=p['expires_at_unix'];now=time.monotonic()
        if not 0<expiry-time.time()<=300:raise ValueError('expiry')
    except (OSError,ValueError,TypeError,KeyError):
        raise HTTPException(409,detail={'code':'NAVIGATION_REVIEW_REQUIRED' if source=='NAV2' else 'SPEED020_REVIEW_REQUIRED',
            'hint':('Cần review NAV2: odometry/STOP/costmap. ' if source=='NAV2' else 'Cần review WEB020: STOP dưới tải/cutoff/mất lệnh/giám sát. ')+'Context: '+review['context_file']})
    links=[i for i,c in runtime.control_connections.items() if c['token']==token and runtime.connection_live(c)]
    ident=links[0];rs=s['robot_safety']['status'];tx=rs['stop_transaction']
    runtime.web_manual={'token':token,'ident':ident,'session':review[session_key],
        'source':source,'scope':scope,'reviewed_web':source=='WEB','command_profile':p.get('command_profile'),**{k:review[k] for k in (session_key,'client_sha256','map_sha256')},
        'phase':'WAIT_STOP','expires':now+expiry-time.time(),'activity':now,'deadline':now+5,
        'stop_baseline':tx.get('last_stop_ack_mono')}
    runtime.source_owner=token;runtime.source_connection=ident;runtime.bridge.command_mux.stop()
    return {'ok':True,'armed':False,'requested_source':source,'phase':'WAIT_STOP','grants_motion':False}
