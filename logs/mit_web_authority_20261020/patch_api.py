from pathlib import Path
p=Path(__file__).parent/'staging/mobile_app/backend/agv_mobile_api.py';s=p.read_text()
s=s.replace("self.local_authorize_client = self.node.create_client(Trigger, '/robot/authorize_motion')", "self.local_authorize_client = self.node.create_client(Trigger, '/robot/authorize_motion')\n            self.web_revoke_client = self.node.create_client(Trigger, '/robot/revoke_motion')")
s=s.replace('self.local_keyboard = None','self.local_keyboard = None\n        self.web_manual = None',1)
s=s.replace("        mux.heartbeat(bool(fresh and self.motion_allowed()), binding)", "        web_session=getattr(self,'web_session_binding',lambda:None)()\n        if web_session:binding['web_session_id']=web_session\n        mux.heartbeat(bool(fresh and self.motion_allowed()), binding)")
s=s.replace("        self.battery = BatterySampler", "        if not mock:\n            self.bridge.web_session_binding = lambda: (self.web_manual['session'] if self.web_manual\n                and self.source_owner==self.web_manual['token'] else None)\n        self.battery = BatterySampler",1)
s=s.replace("if p['nonce'] in self.local_open_nonces or self.local_keyboard:", "if p['nonce'] in self.local_open_nonces or self.local_keyboard or self.web_manual:")
s=s.replace("        if approval.get('scope')=='LOCAL_KEYBOARD':\n            local=self.local_keyboard", "        if approval.get('scope')=='WEB_MANUAL_SESSION':\n            web=self.web_manual\n            if not (web and web['phase']=='READY' and self.source_owner==web['token']\n                    and web['session']==approval.get('web_session_id') and self.source_selection_live()):return False\n        if approval.get('scope')=='LOCAL_KEYBOARD':\n            local=self.local_keyboard")
s=s.replace("            owned=self.source_connection==ident or self.arm_connection==ident", "            if self.web_manual and self.web_manual['ident']==ident:\n                from mit_sessions import web_release\n                web_release(self,'WEB_CONNECTION_LOST')\n                return True\n            owned=self.source_connection==ident or self.arm_connection==ident")
s=s.replace("            link=self.control_connections.get(self.source_connection)", "            if self.web_manual and self.web_manual['phase'] in ('RELEASING','WAIT_REVOKE'):return False\n            link=self.control_connections.get(self.source_connection)")
s=s.replace("            from mit_sessions import expire_http_connections\n            expire_http_connections(self)", "            from mit_sessions import expire_http_connections,advance_web\n            expire_http_connections(self)\n            advance_web(self)")
s=s.replace("        runtime.auth.revoke(x_agv_token)", "        if runtime.web_manual and runtime.web_manual['token']==x_agv_token:\n            from mit_sessions import web_release\n            with runtime.command_lock:web_release(runtime,'PIN_LOGOUT')\n        runtime.auth.revoke(x_agv_token)",1)
s=s.replace("        return {'session_valid':valid, 'armed':runtime.motion_enabled,", "        from mit_sessions import web_state\n        return {'web_authority':web_state(runtime,x_agv_token),'session_valid':valid, 'armed':runtime.motion_enabled,")
needle="            if runtime.source_owner is not None and runtime.source_owner!=x_agv_token:"
pos=s.index(needle,s.index("@app.post('/api/v1/control/source')"))
s=s[:pos]+"""            if runtime.web_manual or request.source=='WEB' and runtime.bridge.snapshot().get('mode')=='MAPPING':
                raise HTTPException(409,detail={'code':'USE_WEB_AUTHORITY_ACQUIRE_RELEASE'})
"""+s[pos:]
needle='        snapshot = runtime.bridge.snapshot()\n        if abs(request.linear)'
s=s.replace(needle,"""        web=runtime.web_manual
        if web:
            if (web['token']!=x_agv_token or web['ident']!=request.connection_id
                    or web['phase']!='READY' or request.command_epoch!=runtime.command_epoch):
                raise HTTPException(409,detail={'code':'WEB_NOT_OWNER_OR_RELEASING'})
            link=runtime.control_connections.get(web['ident'],{})
            if not runtime.connection_live(link):
                raise HTTPException(409,detail={'code':'WEB_CONNECTION_EXPIRED'})
            if link.get('kind')!='HTTP_APP':
                if request.sequence is None or request.sequence<=link.get('motion_sequence',-1):
                    raise HTTPException(409,detail={'code':'STALE_MOTION_SEQUENCE'})
                link['motion_sequence']=request.sequence
            if request.linear or request.angular:web['activity']=time.monotonic()
        snapshot = runtime.bridge.snapshot()
        if abs(request.linear)""")
# Existing global STOP remains highest priority, also starts safe ownership release.
needle='    def stop('
pos=s.index(needle,s.index('@app.post("/api/v1/stop")'));end=s.index('\n',s.index(' -> ',pos)) if ' -> ' in s[pos:s.index('\n',pos)] else s.index('\n',pos)
# Function signature is single line in this source.
s=s[:end+1]+"        if runtime.web_manual:\n            from mit_sessions import web_release\n            with runtime.command_lock:web_release(runtime,'OPERATOR_STOP')\n"+s[end+1:]
s=s.replace('    attach_mit_sessions(app,runtime)', '    attach_mit_sessions(app,runtime)\n    from mit_sessions import attach_web_authority\n    attach_web_authority(app,runtime)')
p.write_text(s)
