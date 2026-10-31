from pathlib import Path
p=Path('mobile_app/backend/agv_mobile_api.py');s=p.read_text();needle='def manual_transport_ready(value, *, stationary=False):'
s=s.replace(needle,'''def navigation_transport_ready(value, *, stationary=False):
    from pi_esp32_bridge.commissioning_authorization import NAV_SCOPE,NAV_LIMITS
    robot=value.get('robot_safety') or {};rs=robot.get('status') or {};a=rs.get('manual_approval') or {}
    tx=rs.get('stop_transaction') or {};u=rs.get('uart') or {};b=rs.get('command_boundary') or {}
    ready=bool(value.get('mode')=='NAVIGATION' and robot.get('fresh') is True and rs.get('core_telemetry_fresh') is True
        and rs.get('motion_permitted') is True and a.get('authorized') is True and a.get('scope')==NAV_SCOPE
        and a.get('operation_mode')=='NAVIGATION_AUTO' and a.get('allowed_sources')==['NAV2']
        and a.get('odometry_trusted') is True and a.get('limits')==NAV_LIMITS
        and b.get('require_arbiter') is True and b.get('owner_fault') is False
        and u.get('command_protocol')=='R1' and u.get('stop_confirmation_pending') is False)
    return ready and (not stationary or tx.get('navigation_start_ready') is True)


'''+needle)
s=s.replace('return manual_transport_ready(value, stationary=True)',"return navigation_transport_ready(value,stationary=True) if value.get('mode')=='NAVIGATION' else manual_transport_ready(value, stationary=True)")
s=s.replace("        if web_session:binding['web_session_id']=web_session", "        if web_session:binding['web_session_id']=web_session\n        nav_binding=getattr(self,'navigation_session_binding',lambda:{})()\n        binding.update(nav_binding)")
s=s.replace("if self.web_manual\n                and self.source_owner==self.web_manual['token'] else None)","if self.web_manual\n                and self.web_manual.get('source','WEB')=='WEB' and self.source_owner==self.web_manual['token'] else None)\n            self.bridge.navigation_session_binding=lambda: ({k:self.web_manual[k] for k in ('navigation_session_id','client_sha256','map_sha256')}\n                if self.web_manual and self.web_manual.get('source')=='NAV2' and self.source_owner==self.web_manual['token'] else {})")
needle='    def manual_motion_ready(self, value):'
s=s.replace(needle,'''    def navigation_motion_ready(self, value):
        from pi_esp32_bridge.commissioning_authorization import selected_navigation_map_sha
        if not navigation_transport_ready(value):return False
        g=self.web_manual;rs=value['robot_safety']['status'];a=rs['manual_approval']
        mux=getattr(self.bridge,'command_mux',None);m=mux.snapshot() if mux else {}
        required=('map_server','amcl','planner_server','controller_server','smoother_server','behavior_server','bt_navigator','velocity_smoother')
        return bool(g and g.get('source')=='NAV2' and g['phase']=='READY' and self.source_owner==g['token']
            and self.source_selection_live() and a.get('navigation_session_id')==g['session']
            and a.get('client_sha256')==g['client_sha256'] and a.get('map_sha256')==selected_navigation_map_sha()
            and m.get('phase')=='SELECTED' and m.get('active_source')=='NAV2' and not m.get('graph_errors')
            and value.get('ros_ready') and value.get('pose',{}).get('available')
            and value.get('pose',{}).get('frame')=='map' and value.get('amcl_observed')
            and not value.get('localization_required') and value.get('action_server_available')
            and all(value.get('lifecycle_states',{}).get(k)=='active' for k in required)
            and not getattr(self,'map_loading',False))

'''+needle)
s=s.replace("    def manual_motion_ready(self, value):\n        if not manual_transport_ready", "    def manual_motion_ready(self, value):\n        if value.get('mode')=='NAVIGATION':return self.navigation_motion_ready(value)\n        if not manual_transport_ready")
s=s.replace("start_proof = tx.get('manual_start_ready') is True if open_loop else tx.get('stationary_verified') is True", "start_proof = tx.get('navigation_start_ready') is True if not mapping and optional_sonar else tx.get('manual_start_ready') is True if open_loop else tx.get('stationary_verified') is True")
s=s.replace("('NAVIGATION_AUTHORIZATION',False,\n                     'NAVIGATION_AUTHORIZATION_NOT_IMPLEMENTED: WEB/KEYBOARD mapping receipt không cấp quyền NAV2'),\n                    ('ODOMETRY_UNVERIFIED',rs.get('odometry_validation')=='VERIFIED',", "('NAVIGATION_AUTHORIZATION',self.navigation_motion_ready(s),\n                     'NAVIGATION_APPROVAL_PENDING: cần receipt NAVIGATION_SUPERVISED đúng map/session/boot và source NAV2'),\n                    ('ODOMETRY_UNVERIFIED',(rs.get('manual_approval') or {}).get('scope')=='NAVIGATION_SUPERVISED' and (rs.get('manual_approval') or {}).get('odometry_trusted') is True,")
s=s.replace("'control_mode':'MANUAL_OPEN_LOOP' if open_loop else 'ENCODER_REQUIRED'", "'control_mode':'NAVIGATION_SUPERVISED' if not mapping and optional_sonar else 'MANUAL_OPEN_LOOP' if open_loop else 'ENCODER_REQUIRED'")
# Shared ACK refresh requires real owner and still-valid scope. It never signs/ARM.
s=s.replace("failed!={'UART_STOP_PROOF'}", "failed!={'UART_STOP_PROOF'}")
s=s.replace("ok,_=self.bridge.select_command_source('WEB')", "ok,_=self.bridge.select_command_source(g.get('source','WEB'))")
needle="            if runtime.web_manual or request.source=='WEB' and runtime.bridge.snapshot().get('mode')=='MAPPING':"
s=s.replace(needle,"""            if request.source=='NAV2':
                from mit_sessions import begin_navigation
                return begin_navigation(runtime,x_agv_token,request.command_epoch)
"""+needle)
# No manual velocity injection into a navigation session, even from its PIN owner.
s=s.replace("        web=runtime.web_manual\n", "        web=runtime.web_manual\n        if web and web.get('source')=='NAV2' and (request.linear or request.angular):\n            raise HTTPException(409,detail={'code':'NAV2_USE_GOAL_NOT_TELEOP'})\n",1)
# Existing API exposes current review context under real authenticated client.
needle="    @app.get('/api/v1/control/state')"
s=s.replace(needle,"""    @app.get('/api/v1/navigation/review')
    def navigation_review(x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        from mit_sessions import navigation_review_context
        with runtime.command_lock:return navigation_review_context(runtime,x_agv_token)

"""+needle)
p.write_text(s)
p=Path('mobile_app/backend/mit_sessions.py');s=p.read_text()
s=s.replace("and a.get('authorized') is True and a.get('scope')==WEB_SCOPE\n        and a.get('web_session_id')==grant['session']", "and a.get('authorized') is True and a.get('scope')==grant.get('scope',WEB_SCOPE)\n        and a.get('navigation_session_id' if grant.get('source')=='NAV2' else 'web_session_id')==grant['session']")
s=s.replace("state.get('active_source')=='WEB')", "state.get('active_source')==grant.get('source','WEB'))")
s=s.replace("'ready':ready,'armed':", "'source':grant.get('source','WEB'),'ready':ready,'armed':")
s=s.replace("if (not runtime.auth.valid(g['token']) or not runtime.connection_live(link)\n                    or now>=g['expires'] or now-g['activity']>=WEB_IDLE_SEC):", "if (not runtime.auth.valid(g['token']) or not runtime.connection_live(link)\n                    or now>=g['expires'] or (now-g['activity']>=WEB_IDLE_SEC and not (g.get('source')=='NAV2' and runtime.bridge.snapshot().get('nav_state')=='NAVIGATING'))):")
s=s.replace("or a.get('scope')!=WEB_SCOPE or a.get('authorized') is not True\n                    or a.get('web_session_id')!=g['session']", "or a.get('scope')!=g.get('scope',WEB_SCOPE) or a.get('authorized') is not True\n                    or a.get('navigation_session_id' if g.get('source')=='NAV2' else 'web_session_id')!=g['session']")
needle="        if phase=='WAIT_STOP':\n            if not web_stop_proof(runtime,g):return"
s=s.replace(needle,needle+"""
            if g.get('source')=='NAV2':
                client=runtime.bridge.local_authorize_client
                if not client.service_is_ready():web_release(runtime,'NAV2_AUTHORIZE_UNAVAILABLE');return
                g['future']=client.call_async(runtime.bridge.types['Trigger'].Request())
                g.update(phase='WAIT_AUTH',context=dict(rs['context']));return
""")
s=s.replace("a.get('scope')!=WEB_SCOPE or a.get('web_session_id')!=g['session']", "a.get('scope')!=g.get('scope',WEB_SCOPE) or a.get('navigation_session_id' if g.get('source')=='NAV2' else 'web_session_id')!=g['session']")
s=s.replace("runtime.bridge.select_command_source('WEB')", "runtime.bridge.select_command_source(g.get('source','WEB'))")
s=s.replace("mux.get('active_source')=='WEB'", "mux.get('active_source')==g.get('source','WEB')")
s=s.replace("a.get('web_session_id')==g['session']", "a.get('navigation_session_id' if g.get('source')=='NAV2' else 'web_session_id')==g['session']")
s=s.replace("(rs.get('stop_transaction') or {}).get('manual_start_ready') is True", "(rs.get('stop_transaction') or {}).get('navigation_start_ready' if g.get('source')=='NAV2' else 'manual_start_ready') is True")
s+='''

def navigation_review_context(runtime, token):
    import hashlib,json,os
    from pathlib import Path
    from pi_esp32_bridge.commissioning_authorization import selected_navigation_map_sha
    if not runtime.auth.valid(token):raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
    links=[(i,c) for i,c in runtime.control_connections.items() if c['token']==token and runtime.connection_live(c)]
    if len(links)!=1:raise HTTPException(409,detail={'code':'ONE_LIVE_PIN_CONNECTION_REQUIRED'})
    ident,link=links[0];s=runtime.bridge.snapshot();rs=(s.get('robot_safety') or {}).get('status') or {}
    if s.get('mode')!='NAVIGATION' or not rs.get('core_telemetry_fresh'):raise HTTPException(409,detail={'code':'NAVIGATION_CORE_NOT_READY'})
    sid=link.setdefault('navigation_session_id',secrets.token_hex(16))
    doc={'context':rs.get('context'),'navigation_session_id':sid,
         'client_sha256':hashlib.sha256(token.encode()).hexdigest(),'map_sha256':selected_navigation_map_sha()}
    if not doc['map_sha256']:raise HTTPException(409,detail={'code':'MAP_IDENTITY_UNKNOWN'})
    directory=Path.home()/'.config/totet/ultrasonic_commissioning'
    target=directory/('navigation_context_'+sid+'.json')
    if target.is_symlink():raise HTTPException(409,detail={'code':'UNSAFE_CONTEXT_PATH'})
    # No PIN, receipt or key is written; this is unsigned context only.
    fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'w') as stream:json.dump(doc,stream,indent=2)
    return {**doc,'context_file':str(target),'grants_arm':False,'grants_motion':False}


def begin_navigation(runtime, token, command_epoch):
    import time,hashlib,hmac
    from pathlib import Path
    from pi_esp32_bridge.commissioning_authorization import NAV_SCOPE,read_token,canonical
    if runtime.web_manual or runtime.source_owner is not None or runtime.arm_owner is not None or runtime.local_keyboard:
        raise HTTPException(409,detail={'code':'SOURCE_BUSY'})
    if command_epoch!=runtime.command_epoch:raise HTTPException(409,detail={'code':'STALE_COMMAND_EPOCH'})
    review=navigation_review_context(runtime,token)
    s=runtime.status();mux=runtime.bridge.command_mux.snapshot()
    if (not s.get('navigation_ready') or mux.get('armed') is not False or mux.get('last_output')!=[0.,0.]
            or mux.get('active_source') is not None or mux.get('requested_source') is not None
            or s.get('active_goal') or s.get('cancel_pending') or not runtime.commands_enabled
            or s.get('hardware_stop') or s.get('safety_fault')):
        raise HTTPException(409,detail={'code':'NAVIGATION_NOT_READY','hint':'Đặt AMCL initial pose thật, chờ localization/lifecycle và STOP trước.'})
    try:
        token_file=Path.home()/'.config/totet/ultrasonic_commissioning/motion_approval.json'
        receipt=read_token(token_file);p=receipt['payload']
        if not isinstance(runtime.local_keyboard_key,bytes) or len(runtime.local_keyboard_key)!=32:raise ValueError('operator key')
        if not hmac.compare_digest(receipt['signature'],hmac.new(runtime.local_keyboard_key,canonical(p),hashlib.sha256).hexdigest()):raise ValueError('signature')
        if p.get('scope')!=NAV_SCOPE or any(p.get(k)!=review[k] for k in ('navigation_session_id','client_sha256','map_sha256')):raise ValueError('scope/map/session')
        if any(p.get('context',{}).get(k)!=review['context'][k] for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')):raise ValueError('connection context')
        expiry=p['expires_at_unix'];now=time.monotonic()
        if not 0<expiry-time.time()<=300:raise ValueError('expiry')
    except (OSError,ValueError,TypeError,KeyError):
        raise HTTPException(409,detail={'code':'NAVIGATION_REVIEW_REQUIRED',
            'hint':'Issuer chính thức phải ký NAVIGATION_SUPERVISED sau nghiệm thu odometry/STOP/costmap; context: '+review['context_file']})
    links=[i for i,c in runtime.control_connections.items() if c['token']==token and runtime.connection_live(c)]
    ident=links[0];rs=s['robot_safety']['status'];tx=rs['stop_transaction']
    runtime.web_manual={'token':token,'ident':ident,'session':review['navigation_session_id'],
        'source':'NAV2','scope':NAV_SCOPE,**{k:review[k] for k in ('navigation_session_id','client_sha256','map_sha256')},
        'phase':'WAIT_STOP','expires':now+expiry-time.time(),'activity':now,'deadline':now+5,
        'stop_baseline':tx.get('last_stop_ack_mono')}
    runtime.source_owner=token;runtime.source_connection=ident;runtime.bridge.command_mux.stop()
    return {'ok':True,'armed':False,'requested_source':'NAV2','phase':'WAIT_STOP','grants_motion':False}
'''
p.write_text(s)
