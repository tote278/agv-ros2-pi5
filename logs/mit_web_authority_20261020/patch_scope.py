from pathlib import Path
R=Path(__file__).parent/'staging'
p=R/'src/pi_esp32_bridge/pi_esp32_bridge/commissioning_authorization.py'
s=p.read_text();s=s.replace("MANUAL_OPEN_LOOP = 'MANUAL_OPEN_LOOP'", "MANUAL_OPEN_LOOP = 'MANUAL_OPEN_LOOP'\nWEB_SCOPE = 'WEB_MANUAL_SESSION'\nWEB_PROFILE = 'WEB_MAPPING_010_V1'\nWEB_LIMITS = {'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15}\nCOMMAND_PROFILES[WEB_PROFILE] = WEB_LIMITS")
s=s.replace("if scope == 'LOCAL_KEYBOARD':", "if scope == WEB_SCOPE:\n            return self.accept_web_session(token, independent_stop_ready=independent_stop_ready)\n        if scope == 'LOCAL_KEYBOARD':",1)
start=s.index('    def manual_permission(')
method='''    def accept_web_session(self, token, *, independent_stop_ready):
        """Server-issued PIN client capability; never physical acceptance or ARM."""
        now=self._time();wall=self.wall()
        try:
            if not isinstance(token,dict) or set(token)!={'payload','signature'}:raise ValueError()
            p=token['payload'];signature=token['signature']
            fields={'version','scope','provenance','operator','context','issued_at_unix','expires_at_unix',
                    'web_session_id','operation_mode','allowed_sources','control_mode','command_profile','limits'}
            if not isinstance(p,dict) or set(p)!=fields:raise ValueError()
            if not isinstance(self.key,bytes) or len(self.key)!=32 or not isinstance(signature,str):raise ValueError()
            if not hmac.compare_digest(signature,hmac.new(self.key,canonical(p),hashlib.sha256).hexdigest()):raise ValueError()
            session=p['web_session_id']
            if (type(p['version']) is not int or p['version']!=1 or p['scope']!=WEB_SCOPE
                    or p['provenance']!='AUTHENTICATED_PIN_CLIENT' or p['operator']!='PIN_SESSION'
                    or not isinstance(session,str) or not re.fullmatch(r'[0-9a-f]{32}',session)
                    or p['operation_mode']!='MAPPING_MANUAL' or p['allowed_sources']!=['WEB']
                    or p['control_mode']!=MANUAL_OPEN_LOOP or p['command_profile']!=WEB_PROFILE
                    or p['limits']!=WEB_LIMITS):raise ValueError()
            context=p['context'];issued=p['issued_at_unix'];expiry=p['expires_at_unix']
            if (not isinstance(context,dict) or any(context.get(k)!=self.context()[k]
                    for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce'))
                    or not finite(issued) or not finite(expiry) or not finite(wall)
                    or not self.epoch_wall-5<=issued<=wall+5 or wall-issued>5
                    or not 0<expiry-issued<=300 or not wall<expiry
                    or now is None or independent_stop_ready is not True):raise ValueError()
            digest=hashlib.sha256(canonical(p)).hexdigest()
            if digest in self.used_tokens or len(self.used_tokens)>=64:raise ValueError()
        except (ValueError,KeyError,TypeError,OverflowError,RecursionError):
            self.reason='WEB signature/binding/scope/TTL/STOP rejected';return False
        self.used_tokens.add(digest)
        self.deadlines.clear();self.deadlines[WEB_SCOPE]=(now+expiry-wall,expiry)
        self.manual_scope=WEB_SCOPE;self.local_session_id=session
        self.manual_sources=('WEB',);self.manual_stage='WEB_SESSION'
        self.manual_profile=WEB_PROFILE;self.manual_control_mode=MANUAL_OPEN_LOOP
        self.manual_stationary_observed=False;self.motion_authorized=True
        self.reason='Authenticated WEB client; fresh STOP/lease and explicit ARM still required'
        self.audit.append({'event':WEB_SCOPE,'token_sha256':digest})
        return True

'''
s=s[:start]+method+s[start:]
s=s.replace("'physical_verification':'NOT_ASSERTED_BY_LOCAL_AUTH' if self.manual_scope=='LOCAL_KEYBOARD' else 'SIGNED_OPERATOR_REVIEW',", "'web_session_id':self.local_session_id if authorized and self.manual_scope==WEB_SCOPE else None,\n                'physical_verification':'NOT_ASSERTED_BY_WEB_AUTH' if self.manual_scope==WEB_SCOPE else 'NOT_ASSERTED_BY_LOCAL_AUTH' if self.manual_scope=='LOCAL_KEYBOARD' else 'SIGNED_OPERATOR_REVIEW',")
p.write_text(s)
p=R/'tools/commissioning_operator_approval.py';s=p.read_text();pos=s.index('REFS =')
s=s[:pos]+'''def web_session_payload(context, session_id, ttl=300, now=None):
    """Existing issuer: caller must authenticate PIN client and reserve ownership.

    No physical assertions, KEYBOARD identity or automatic ARM. TTL never renewed.
    """
    from pi_esp32_bridge.commissioning_authorization import WEB_SCOPE,WEB_PROFILE,WEB_LIMITS
    import re
    now=time.time() if now is None else now
    if (not finite(now) or not finite(ttl) or not 0<ttl<=300
            or not isinstance(session_id,str) or not re.fullmatch(r'[0-9a-f]{32}',session_id)):
        raise ValueError('Invalid WEB session or bounded TTL')
    return {'version':1,'scope':WEB_SCOPE,'provenance':'AUTHENTICATED_PIN_CLIENT','operator':'PIN_SESSION',
        'context':dict(context),'issued_at_unix':now,'expires_at_unix':now+ttl,
        'web_session_id':session_id,'operation_mode':'MAPPING_MANUAL','allowed_sources':['WEB'],
        'control_mode':'MANUAL_OPEN_LOOP','command_profile':WEB_PROFILE,'limits':dict(WEB_LIMITS)}

'''+s[pos:];p.write_text(s)
