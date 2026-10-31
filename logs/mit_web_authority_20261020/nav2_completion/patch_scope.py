from pathlib import Path
p=Path('src/pi_esp32_bridge/pi_esp32_bridge/commissioning_authorization.py');s=p.read_text();needle='MAX_TOKEN_BYTES = 8192';s=s.replace(needle,needle+'''
NAV_SCOPE='NAVIGATION_SUPERVISED'
NAV_PROFILE='NAV2_EXISTING_V1'
NAV_LIMITS={'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30}
NAV_CHECKS=('odometry_validated','stop_under_load_verified','physical_cutoff_verified',
            'costmap_obstacle_verified','map_environment_verified','supervised_navigation_trial')
''')
s=s.replace("SCOPES = ('ULTRASONIC_COMMISSIONING', 'MOTION_TEST', 'MANUAL_SUPERVISED')","SCOPES = ('ULTRASONIC_COMMISSIONING', 'MOTION_TEST', 'MANUAL_SUPERVISED', NAV_SCOPE)")
# Additive signed profile; do not change existing limits.
pos=s.index('\ndef finite(');s=s[:pos]+"\nCOMMAND_PROFILES[NAV_PROFILE]=dict(NAV_LIMITS)\n"+s[pos:]
s=s.replace('        self.local_session_id = None','        self.local_session_id = None\n        self.navigation_identity = None')
s=s.replace('        if scope == WEB_SCOPE:',"        if scope == NAV_SCOPE:\n            return self.accept_navigation(token, stationary=stationary, independent_stop_ready=independent_stop_ready)\n        if scope == WEB_SCOPE:")
needle='    def manual_permission(self, source=None):'
method='''    def accept_navigation(self, token, *, stationary, independent_stop_ready):
        now=self._time()
        try:
            if now is None or not stationary or not independent_stop_ready:raise ValueError('STOP/stationary')
            if not isinstance(self.key,bytes) or len(self.key)!=32:raise ValueError('key')
            if not isinstance(token,dict) or set(token)!={'payload','signature'}:raise ValueError('envelope')
            p=token['payload'];wall=self.wall()
            fields={'version','scope','operator','context','issued_at_unix','expires_at_unix','operation_mode',
                    'allowed_sources','navigation_session_id','client_sha256','map_sha256','evidence_sha256',
                    'control_mode','command_profile','limits','acceptance'}
            if not isinstance(p,dict) or set(p)!=fields:raise ValueError('fields')
            if not isinstance(token['signature'],str) or not hmac.compare_digest(token['signature'],hmac.new(self.key,canonical(p),hashlib.sha256).hexdigest()):raise ValueError('signature')
            if (type(p['version']) is not int or p['version']!=1 or p['scope']!=NAV_SCOPE
                    or p['operation_mode']!='NAVIGATION_AUTO' or p['allowed_sources']!=['NAV2']
                    or p['control_mode']!='NAVIGATION_SUPERVISED' or p['command_profile']!=NAV_PROFILE
                    or p['limits']!=NAV_LIMITS or not isinstance(p['operator'],str) or not p['operator'].strip()):raise ValueError('scope')
            if (not isinstance(p['context'],dict) or any(p['context'].get(k)!=self.context()[k]
                    for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce'))):raise ValueError('binding')
            if (not isinstance(p['navigation_session_id'],str) or not re.fullmatch('[0-9a-f]{32}',p['navigation_session_id'])
                    or any(not isinstance(p[k],str) or not SHA.fullmatch(p[k]) for k in ('map_sha256','client_sha256','evidence_sha256'))):raise ValueError('identity')
            if not isinstance(p['acceptance'],dict) or set(p['acceptance'])!=set(NAV_CHECKS) or any(p['acceptance'][k] is not True for k in NAV_CHECKS):raise ValueError('physical evidence')
            issued,expiry=p['issued_at_unix'],p['expires_at_unix']
            if not all(finite(v) for v in (issued,expiry,wall)) or not self.epoch_wall<=issued<=wall+.1 or not -.1<=wall-issued<=5 or not 0<expiry-wall<=300 or expiry-issued>300:raise ValueError('TTL')
            digest=hashlib.sha256(canonical(token)).hexdigest()
            if digest in self.used_tokens:raise ValueError('replay')
        except (ValueError,TypeError,KeyError,RecursionError):
            self.reason='NAVIGATION signature/binding/map/evidence/TTL/STOP rejected';return False
        self.used_tokens.add(digest);self.deadlines.clear();self.deadlines[NAV_SCOPE]=(now+expiry-wall,expiry)
        self.manual_scope=NAV_SCOPE;self.manual_sources=('NAV2',);self.manual_stage='NAVIGATION_ACCEPTANCE'
        self.manual_profile=NAV_PROFILE;self.manual_control_mode='NAVIGATION_SUPERVISED';self.manual_stationary_observed=True
        self.navigation_identity={k:copy.deepcopy(p[k]) for k in ('navigation_session_id','client_sha256','map_sha256','evidence_sha256','acceptance')}
        self.motion_authorized=True;self.reason='Signed navigation review accepted; explicit source/ARM required'
        return True

'''
s=s.replace(needle,method+needle)
s=s.replace("return {'scope':self.manual_scope, 'operation_mode':'MAPPING_MANUAL',","return {'scope':self.manual_scope, 'operation_mode':'NAVIGATION_AUTO' if self.manual_scope==NAV_SCOPE else 'MAPPING_MANUAL',")
s=s.replace("'odometry_trusted':False if self.manual_control_mode == MANUAL_OPEN_LOOP else None,","'odometry_trusted':True if authorized and self.manual_scope==NAV_SCOPE else False if self.manual_control_mode == MANUAL_OPEN_LOOP else None,")
s=s.replace("'expires_at_unix':self.deadlines.get(self.manual_scope, (None, None))[1]}","'expires_at_unix':self.deadlines.get(self.manual_scope, (None, None))[1],\n                **(copy.deepcopy(self.navigation_identity) if self.manual_scope==NAV_SCOPE and self.navigation_identity else {})}")
# Shared read-only identity of the map selected on this host. No sensor/ROS action.
s+='''

def selected_navigation_map_sha(selection=None):
    from pathlib import Path
    import yaml
    selection=Path(selection) if selection else Path.home()/'robot_ws/config/final_map_path.txt'
    try:
        path=Path(selection.read_text().strip()).resolve();raw=path.read_bytes()
        meta=yaml.safe_load(raw);image=Path(meta['image'])
        if not image.is_absolute():image=path.parent/image
        digest=hashlib.sha256();digest.update(raw)
        with image.open('rb') as stream:
            for chunk in iter(lambda:stream.read(65536),b''):digest.update(chunk)
        return digest.hexdigest()
    except (OSError,ValueError,TypeError,KeyError,yaml.YAMLError):return None
'''
p.write_text(s)
