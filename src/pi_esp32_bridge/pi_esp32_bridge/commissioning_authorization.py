"""Local operator authorization, bound to one observed connection epoch.

No ROS/serial/actions. HMAC authenticates a local operator's evidence review;
it cannot infer physical truth. Default key=None denies every grant. Hardware
commissioning and a separate motion-test approval never perform ARM or ACK.
"""
from collections import deque
import copy
import hashlib
import hmac
import json
import math
import os
import re
import stat
import time
import uuid

SHA = re.compile(r'^[0-9a-f]{64}$')
MAX_TOKEN_BYTES = 8192
NAV_SCOPE='NAVIGATION_SUPERVISED'
NAV_PROFILE='NAV2_EXISTING_V1'
NAV_LIMITS={'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30}
NAV_CHECKS=('odometry_validated','stop_under_load_verified','physical_cutoff_verified',
            'costmap_obstacle_verified','map_environment_verified','supervised_navigation_trial')

SCOPES = ('ULTRASONIC_COMMISSIONING', 'MOTION_TEST', 'MANUAL_SUPERVISED', NAV_SCOPE)
MANUAL_STAGES = ('FULL_ACCEPTANCE', 'INITIAL_TRIAL')
INITIAL_TRIAL_LIMITS = {'linear_m_s': .05, 'angular_rad_s': .05}
MAPPING_020_PROFILE = 'MAPPING_020_V1'
MAPPING_020_LIMITS = {'linear_m_s': .20, 'reverse_m_s': .03, 'angular_rad_s': .05}
LOCAL_MAPPING_PROFILE = 'MAPPING_020_V2'
LOCAL_MAPPING_LIMITS = {'linear_m_s': .20, 'reverse_m_s': .03, 'angular_rad_s': .15}
COMMAND_PROFILES = {MAPPING_020_PROFILE: MAPPING_020_LIMITS, LOCAL_MAPPING_PROFILE: LOCAL_MAPPING_LIMITS}
MANUAL_OPEN_LOOP = 'MANUAL_OPEN_LOOP'
WEB_SCOPE = 'WEB_MANUAL_SESSION'
WEB_PROFILE = 'WEB_MAPPING_010_V1'
WEB_LIMITS = {'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15}
COMMAND_PROFILES[WEB_PROFILE] = WEB_LIMITS


COMMAND_PROFILES[NAV_PROFILE]=dict(NAV_LIMITS)
NAV_020_PROFILE='NAV2_020_V2'
WEB_020_PROFILE='WEB_MAPPING_020_V1'
NAV_PROFILES={NAV_PROFILE:dict(NAV_LIMITS),NAV_020_PROFILE:{**NAV_LIMITS,'linear_m_s':.20}}
WEB_PROFILES={WEB_PROFILE:dict(WEB_LIMITS),WEB_020_PROFILE:{**WEB_LIMITS,'linear_m_s':.20}}
WEB_020_CHECKS=('stop_under_load_verified','physical_cutoff_verified','command_loss_stop_verified',
                'stationary_observed','odometry_untrusted_accepted','supervised_manual_trial','speed_020_verified')
COMMAND_PROFILES.update(NAV_PROFILES);COMMAND_PROFILES.update(WEB_PROFILES)

def finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sign_payload(payload, key):
    if not isinstance(key, bytes) or len(key) != 32:
        raise ValueError('Operator key must be exactly32bytes')
    raw = canonical(payload)
    if len(raw) > MAX_TOKEN_BYTES:
        raise ValueError('Approval exceeds bounded token size')
    return {'payload': copy.deepcopy(payload), 'signature': hmac.new(key, raw, hashlib.sha256).hexdigest()}


def read_private_file(path, limit):
    """No serial; bounded regular file, owning UID, no group/other access."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) & 0o077 or info.st_size > limit):
            raise ValueError('Approval/key must be private bounded regular file owned by this UID')
        raw = stream.read(limit+1)
        if len(raw) > limit:
            raise ValueError('Approval file exceeds size bound')
        return raw


def approval_file_status(path, limit, exact_size=None):
    """Diagnostic only: private-file presence never proves approval or grants it."""
    if not path:return {'state':'PATH_UNCONFIGURED','path':''}
    try:
        raw=read_private_file(path,limit)
        if exact_size is not None and len(raw)!=exact_size:raise ValueError('Wrong size')
        state='PRESENT_PRIVATE_UNVERIFIED'
    except FileNotFoundError:state='NOT_PROVISIONED'
    except (OSError,ValueError,TypeError):state='INVALID_PRIVATE_FILE'
    return {'state':state,'path':str(path)}


def read_token(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate approval JSON field')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Nonfinite approval JSON')
    return json.loads(read_private_file(path, MAX_TOKEN_BYTES),
                      object_pairs_hook=pairs, parse_constant=invalid)


class AuthorizationGate:
    def __init__(self, host_boot_id, source_sha256, key=None, clock=time.monotonic, wall=time.time):
        self.host_boot_id, self.source_sha256 = host_boot_id, source_sha256
        self.key, self.clock, self.wall = key, clock, wall
        self.commissioned = self.motion_authorized = False
        self.commissioning_digest = None
        self.manual_sources = ()
        self.manual_stage = 'FULL_ACCEPTANCE'
        self.manual_profile = None
        self.manual_control_mode = None
        self.manual_stationary_observed = False
        self.manual_scope = 'MANUAL_SUPERVISED'
        self.local_session_id = None
        self.navigation_identity = None
        self.deadlines = {}
        self.previous = None
        self.fresh_until = self.clear_since = None
        self.relative_lag = 0.
        self.last_now = None
        self.reason = 'No operator-approved current-epoch evidence'
        self.audit = deque(maxlen=64)
        self.used_tokens = set()
        self.epoch_nonce = uuid.uuid4().hex
        self.connection_epoch_nonce = uuid.uuid4().hex
        self.epoch_wall = wall()

    def context(self):
        return {'host_boot_id': self.host_boot_id, 'source_sha256': self.source_sha256,
                'epoch_nonce': self.epoch_nonce, 'connection_epoch_nonce': self.connection_epoch_nonce,
                'measurement_sequence': None if self.previous is None else self.previous[0],
                'esp32_uptime_ms': None if self.previous is None else self.previous[1]}

    def revoke(self, reason, *, invalidate_connection=False):
        self.commissioned = self.motion_authorized = False
        self.commissioning_digest = None
        self.manual_sources = ()
        self.manual_stage = 'FULL_ACCEPTANCE'
        self.manual_profile = None
        self.manual_control_mode = None
        self.manual_stationary_observed = False
        self.manual_scope = 'MANUAL_SUPERVISED'
        self.local_session_id = None
        self.navigation_identity = None
        self.deadlines.clear()
        self.used_tokens.clear()
        self.previous = None
        self.fresh_until = self.clear_since = None
        self.relative_lag = 0.
        self.epoch_nonce = uuid.uuid4().hex
        if invalidate_connection:
            self.connection_epoch_nonce = uuid.uuid4().hex
        self.epoch_wall = self.wall()
        self.reason = str(reason)[:160]
        self.audit.append({'event': 'REVOKED', 'reason': self.reason})

    def _time(self):
        now = self.clock()
        wall = self.wall()
        if (not finite(now) or now < 0 or not finite(wall)
                or self.last_now is not None and now < self.last_now):
            self.revoke('Invalid/backward clock')
            return None
        self.last_now = now
        for scope, (deadline, expiry) in list(self.deadlines.items()):
            if now >= deadline or wall >= expiry:
                if scope == 'ULTRASONIC_COMMISSIONING':
                    self.revoke('Commissioning expired')
                    break
                self.motion_authorized = False
                self.deadlines.pop(scope)
                self.reason = 'Motion approval expired; new operator approval required'
        return now

    def observe(self, status):
        now = self._time()
        was_healthy = self.fresh_until is not None
        valid = now is not None
        new_frame = True
        clear = True
        budget = .5
        try:
            seq, uptime = status['measurement_sequence'], status['esp32_uptime_ms']
            valid = valid and status['measurement_age_verified'] is True
            valid = valid and type(seq) is int and 0 <= seq <= 65535 and type(uptime) is int and 0 <= uptime <= 0xffffffff
            if self.previous is not None:
                old_seq, old_up, old_at = self.previous
                ds, du = (seq-old_seq)&0xffff, (uptime-old_up)&0xffffffff
                new_frame = not (ds == du == 0)
                if new_frame:
                    valid = valid and 0 < ds < 0x8000 and 0 < du < 0x80000000
                    self.relative_lag = max(0., self.relative_lag+now-old_at-du/1000.)
                valid = valid and now <= self.fresh_until
            for name in ('left', 'center', 'right'):
                c = status['channels'][name]
                age, lag = c['age_sec'], c.get('transport_delay_sec', 0.)
                distance = c['distance_m']
                good = (c['state'] == c['source_state'] == 'VALID'
                        and finite(distance) and .20 <= distance <= 4.2875
                        and finite(age) and finite(lag) and 0 <= lag <= age)
                effective = age-lag+max(lag, self.relative_lag) if good else .501
                valid = valid and good and effective <= .5
                budget = min(budget, .5-effective)
                clear = clear and good and distance >= .22
        except (KeyError, TypeError, ValueError, OverflowError):
            valid = False
        if not valid:
            if was_healthy or self.commissioned or self.motion_authorized:
                self.revoke('Sensor freshness/order/validity lost')
            self.fresh_until = self.clear_since = None
            self.reason = 'Waiting for three valid fresh channels'
            return False
        expiry = now+budget
        self.fresh_until = expiry if new_frame or self.fresh_until is None else min(self.fresh_until, expiry)
        if new_frame:
            self.previous = (seq, uptime, now)
        self.clear_since = (now if self.clear_since is None else self.clear_since) if clear else None
        return True

    def maintain(self, status):
        self.observe(status)
        return self.commissioned and self.motion_authorized

    def accept(self, token, *, scope, stationary, independent_stop_ready=False):
        if scope == NAV_SCOPE:
            return self.accept_navigation(token, stationary=stationary, independent_stop_ready=independent_stop_ready)
        if scope == WEB_SCOPE:
            return self.accept_web_session(token, independent_stop_ready=independent_stop_ready)
        if scope == 'LOCAL_KEYBOARD':
            return self.accept_local_keyboard(token, independent_stop_ready=independent_stop_ready)
        now = self._time()
        try:
            if not isinstance(token, dict) or set(token) != {'payload', 'signature'}:
                raise ValueError('Approval envelope must contain only signed payload and signature')
            p = token['payload']; signature = token['signature']; wall = self.wall()
            key_valid = isinstance(self.key, bytes) and len(self.key) == 32
            valid = key_valid and isinstance(signature, str) and SHA.fullmatch(signature)
            valid = valid and hmac.compare_digest(signature, hmac.new(self.key, canonical(p), hashlib.sha256).hexdigest())
            context = p['context']
            valid = valid and scope in SCOPES and p['scope'] == scope and type(p['version']) is int and p['version'] == 1
            valid = valid and p['provenance'] == 'LIVE_PHYSICAL_OPERATOR_REVIEW'
            valid = valid and isinstance(p['operator'], str) and 0 < len(p['operator'].strip()) <= 128
            valid = valid and isinstance(context, dict) and all(context.get(k) == self.context()[k]
                for k in ('host_boot_id', 'source_sha256', 'epoch_nonce', 'connection_epoch_nonce'))
            for k in ('firmware_sha256', 'hardware_sha256', 'evidence_review_sha256'):
                valid = valid and isinstance(p[k], str) and SHA.fullmatch(p[k])
            manual = scope == 'MANUAL_SUPERVISED'
            control_mode = p.get('control_mode')
            valid = valid and (control_mode is None or manual and control_mode == MANUAL_OPEN_LOOP)
            open_loop = manual and control_mode == MANUAL_OPEN_LOOP
            if manual:
                sources = p['allowed_sources']
                valid = valid and p['operation_mode'] == 'MAPPING_MANUAL'
                valid = valid and isinstance(sources, list) and 1 <= len(sources) <= 2
                valid = valid and all(isinstance(x, str) and x in ('WEB', 'KEYBOARD') for x in sources)
                valid = valid and len(set(sources)) == len(sources)
                stage = p.get('acceptance_stage', 'FULL_ACCEPTANCE')
                valid = valid and isinstance(stage, str) and stage in MANUAL_STAGES
                profile = p.get('command_profile')
                valid = valid and (profile is None or profile == MAPPING_020_PROFILE)
                if profile == MAPPING_020_PROFILE:
                    valid = valid and sources == ['KEYBOARD'] and p.get('limits') == MAPPING_020_LIMITS
                physical = p['physical_checks']
                valid = valid and isinstance(physical, dict) and all(physical.get(k) is True
                    for k in ('physical_cutoff', 'supervised_trial'))
                if stage == 'INITIAL_TRIAL':
                    limits = p.get('limits')
                    valid = valid and physical.get('command_loss_stop') is False and sources == ['KEYBOARD']
                    expected_limits = MAPPING_020_LIMITS if profile == MAPPING_020_PROFILE else INITIAL_TRIAL_LIMITS
                    valid = valid and isinstance(limits, dict) and limits == expected_limits
                else:
                    valid = valid and physical.get('command_loss_stop') is True
                if open_loop:
                    observed = p.get('stationary_observed_at_unix')
                    issued = p.get('issued_at_unix')
                    valid = valid and profile == MAPPING_020_PROFILE
                    valid = valid and physical.get('stationary_observed') is True
                    valid = valid and physical.get('odometry_untrusted_accepted') is True
                    valid = valid and finite(observed) and finite(issued) and finite(wall)
                    valid = valid and 0 <= issued-observed <= 30 and 0 <= wall-issued <= 30
                valid = valid and all(isinstance(context.get(k), str) and context[k].strip()
                    for k in ('host_boot_id', 'source_sha256', 'epoch_nonce', 'connection_epoch_nonce'))
            else:
                anchor_seq, anchor_up = context['measurement_sequence'], context['esp32_uptime_ms']
                valid = valid and type(anchor_seq) is int and 0 <= anchor_seq <= 65535 and type(anchor_up) is int and 0 <= anchor_up <= 0xffffffff
                if self.previous is None:
                    valid = False
                else:
                    valid = valid and (self.previous[0]-anchor_seq)&0xffff < 0x8000 and (self.previous[1]-anchor_up)&0xffffffff < 0x80000000
            issued, expiry = p['issued_at_unix'], p['expires_at_unix']
            valid = valid and finite(issued) and finite(expiry) and self.epoch_wall-5 <= issued <= wall+5
            max_ttl = 60 if manual and stage == 'INITIAL_TRIAL' else 300
            valid = valid and 0 < expiry-issued <= max_ttl and wall < expiry
            valid = valid and now is not None and (
                independent_stop_ready is True if open_loop else stationary is True)
            if not manual:
                valid = valid and self.fresh_until is not None and now <= self.fresh_until
                valid = valid and self.clear_since is not None and now-self.clear_since >= 1.
            if scope == 'MOTION_TEST':
                valid = valid and self.commissioned and p['commissioning_token_sha256'] == self.commissioning_digest
            if not valid:
                raise ValueError('Signature/binding/scope/TTL/STOP/fresh window not satisfied')
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
            self.reason = 'Operator approval rejected; no new permission granted'
            return False
        digest = hashlib.sha256(canonical(p)).hexdigest()
        if digest in self.used_tokens:
            self.reason = 'Consumed operator approval cannot be replayed'
            return False
        if len(self.used_tokens) >= 64:
            self.revoke('Approval ledger full; new epoch and review required')
            return False
        self.used_tokens.add(digest)
        self.deadlines[scope] = (now+expiry-wall, expiry)
        if scope == 'MANUAL_SUPERVISED':
            self.manual_scope = scope
            self.local_session_id = None
            self.navigation_identity = None
            self.manual_sources = tuple(p['allowed_sources'])
            self.manual_stage = p.get('acceptance_stage', 'FULL_ACCEPTANCE')
            self.manual_profile = p.get('command_profile')
            self.manual_control_mode = p.get('control_mode')
            self.manual_stationary_observed = self.manual_control_mode == MANUAL_OPEN_LOOP
            self.motion_authorized = True
        elif scope == 'ULTRASONIC_COMMISSIONING':
            self.commissioned = True
            self.motion_authorized = False
            self.deadlines.pop('MOTION_TEST', None)
            self.commissioning_digest = digest
        else:
            self.motion_authorized = True
        self.reason = 'Commissioned; separate motion approval required' if not self.motion_authorized else 'Motion review approved; explicit ARM/ACK still required'
        self.audit.append({'event': scope, 'operator': p['operator'], 'token_sha256': digest})
        return True

    def accept_local_keyboard(self, token, *, independent_stop_ready):
        """Local operator capability, NOT a physical acceptance/standstill receipt.

        Only the API-authenticated foreground terminal may obtain this signed
        capability. MUX separately binds its control lease to local_session_id.
        Transport STOP proof is required; native stationary data stays untouched.
        """
        now=self._time();wall=self.wall()
        try:
            if not isinstance(token,dict) or set(token)!={'payload','signature'}:raise ValueError()
            p=token['payload'];signature=token['signature']
            fields={'version','scope','provenance','operator','context','issued_at_unix','expires_at_unix',
                'identity','local_session_id','operation_mode','allowed_sources','control_mode','command_profile','limits'}
            if not isinstance(p,dict) or set(p)!=fields:raise ValueError()
            if not isinstance(self.key,bytes) or len(self.key)!=32 or not isinstance(signature,str):raise ValueError()
            if not hmac.compare_digest(signature,hmac.new(self.key,canonical(p),hashlib.sha256).hexdigest()):raise ValueError()
            if (type(p['version']) is not int or p['version']!=1 or p['scope']!='LOCAL_KEYBOARD'
                    or p['provenance']!='AUTHENTICATED_LOCAL_TERMINAL'
                    or p['operation_mode']!='MAPPING_MANUAL' or p['allowed_sources']!=['KEYBOARD']
                    or p['control_mode']!=MANUAL_OPEN_LOOP or p['command_profile'] not in (MAPPING_020_PROFILE,LOCAL_MAPPING_PROFILE)
                    or p['limits']!=COMMAND_PROFILES[p['command_profile']]):raise ValueError()
            identity=p['identity'];session=p['local_session_id']
            if (not isinstance(identity,dict) or set(identity)!={'uid','pid','start_ticks','tty'}
                    or type(identity['uid']) is not int or identity['uid']!=os.geteuid()
                    or p['operator']!='uid:'+str(identity['uid'])
                    or type(identity['pid']) is not int or not 1<=identity['pid']<2**31
                    or not isinstance(identity['start_ticks'],str) or not identity['start_ticks'].isdigit()
                    or not isinstance(identity['tty'],str) or not re.fullmatch(r'/dev/pts/[0-9]+',identity['tty'])
                    or not isinstance(session,str) or not re.fullmatch(r'[0-9a-f]{32}',session)):raise ValueError()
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
            self.reason='LOCAL_KEYBOARD signature/binding/scope/TTL/STOP rejected'
            return False
        self.used_tokens.add(digest)
        self.deadlines.pop('MANUAL_SUPERVISED',None)
        self.deadlines['LOCAL_KEYBOARD']=(now+expiry-wall,expiry)
        self.manual_scope='LOCAL_KEYBOARD';self.local_session_id=session
        self.manual_sources=('KEYBOARD',);self.manual_stage='LOCAL_SESSION'
        self.manual_profile=p['command_profile'];self.manual_control_mode=MANUAL_OPEN_LOOP
        self.manual_stationary_observed=False;self.motion_authorized=True
        self.reason='Authenticated local terminal; fresh STOP/lease and drive-key ARM still required'
        self.audit.append({'event':'LOCAL_KEYBOARD','operator':p['operator'],'token_sha256':digest})
        return True

    def accept_web_session(self, token, *, independent_stop_ready):
        if isinstance(token,dict) and isinstance(token.get('payload'),dict) and token['payload'].get('command_profile')==WEB_020_PROFILE:
            return self.accept_navigation(token,stationary=False,independent_stop_ready=independent_stop_ready,web=True)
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

    def accept_navigation(self, token, *, stationary, independent_stop_ready, web=False):
        # WEB020 is an operator-reviewed manual scope, never an automatic PIN grant.
        scope=WEB_SCOPE if web else NAV_SCOPE
        profiles={WEB_020_PROFILE:WEB_PROFILES[WEB_020_PROFILE]} if web else NAV_PROFILES
        checks=WEB_020_CHECKS if web else NAV_CHECKS+('speed_020_verified',) if isinstance(token,dict) and (token.get('payload') or {}).get('command_profile')==NAV_020_PROFILE else NAV_CHECKS
        session_key='web_session_id' if web else 'navigation_session_id'
        now=self._time()
        try:
            if now is None or (not web and not stationary) or not independent_stop_ready:raise ValueError('STOP/stationary')
            if not isinstance(self.key,bytes) or len(self.key)!=32:raise ValueError('key')
            if not isinstance(token,dict) or set(token)!={'payload','signature'}:raise ValueError('envelope')
            p=token['payload'];wall=self.wall()
            fields={'version','scope','operator','context','issued_at_unix','expires_at_unix','operation_mode',
                    'allowed_sources',session_key,'client_sha256','map_sha256','evidence_sha256',
                    'control_mode','command_profile','limits','acceptance'}
            if not isinstance(p,dict) or set(p)!=fields:raise ValueError('fields')
            if not isinstance(token['signature'],str) or not hmac.compare_digest(token['signature'],hmac.new(self.key,canonical(p),hashlib.sha256).hexdigest()):raise ValueError('signature')
            if (type(p['version']) is not int or p['version']!=1 or p['scope']!=scope
                    or p['operation_mode']!=('MAPPING_MANUAL' if web else 'NAVIGATION_AUTO') or p['allowed_sources']!=(['WEB'] if web else ['NAV2'])
                    or p['control_mode']!=(MANUAL_OPEN_LOOP if web else 'NAVIGATION_SUPERVISED') or p['command_profile'] not in profiles
                    or p['limits']!=profiles[p['command_profile']] or not isinstance(p['operator'],str) or not p['operator'].strip()):raise ValueError('scope')
            if (not isinstance(p['context'],dict) or any(p['context'].get(k)!=self.context()[k]
                    for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce'))):raise ValueError('binding')
            if (not isinstance(p[session_key],str) or not re.fullmatch('[0-9a-f]{32}',p[session_key])
                    or any(not isinstance(p[k],str) or not SHA.fullmatch(p[k]) for k in ('map_sha256','client_sha256','evidence_sha256'))):raise ValueError('identity')
            if not isinstance(p['acceptance'],dict) or set(p['acceptance'])!=set(checks) or any(p['acceptance'][k] is not True for k in checks):raise ValueError('physical evidence')
            issued,expiry=p['issued_at_unix'],p['expires_at_unix']
            if not all(finite(v) for v in (issued,expiry,wall)) or not self.epoch_wall<=issued<=wall+.1 or not -.1<=wall-issued<=60 or not 0<expiry-wall<=300 or expiry-issued>300:raise ValueError('TTL')
            digest=hashlib.sha256(canonical(token)).hexdigest()
            if digest in self.used_tokens:raise ValueError('replay')
        except (ValueError,TypeError,KeyError,RecursionError):
            self.reason='NAVIGATION signature/binding/map/evidence/TTL/STOP rejected';return False
        self.used_tokens.add(digest);self.deadlines.clear();self.deadlines[scope]=(now+expiry-wall,expiry)
        self.manual_scope=scope;self.manual_sources=('WEB',) if web else ('NAV2',);self.manual_stage='WEB_SESSION' if web else 'NAVIGATION_ACCEPTANCE'
        self.manual_profile=p['command_profile'];self.manual_control_mode=MANUAL_OPEN_LOOP if web else 'NAVIGATION_SUPERVISED';self.manual_stationary_observed=True
        self.local_session_id=p[session_key] if web else None
        self.navigation_identity={k:copy.deepcopy(p[k]) for k in (session_key,'client_sha256','map_sha256','evidence_sha256','acceptance')}
        self.motion_authorized=True;self.reason='Signed navigation review accepted; explicit source/ARM required'
        return True

    def manual_permission(self, source=None):
        now = self._time()
        return bool(now is not None and self.motion_authorized
                    and self.manual_scope in self.deadlines and self.manual_sources
                    and (source is None or source in self.manual_sources))

    def manual_velocity_allowed(self, linear, angular):
        if not finite(linear) or not finite(angular):return False
        if self.manual_profile in COMMAND_PROFILES:
            limits=COMMAND_PROFILES[self.manual_profile]
            return (-limits['reverse_m_s'] <= linear <= limits['linear_m_s']
                    and abs(angular) <= limits['angular_rad_s'])
        if self.manual_stage == 'INITIAL_TRIAL':
            return (abs(linear) <= INITIAL_TRIAL_LIMITS['linear_m_s']
                    and abs(angular) <= INITIAL_TRIAL_LIMITS['angular_rad_s'])
        return self.manual_stage == 'FULL_ACCEPTANCE'

    def manual_snapshot(self):
        authorized = self.manual_permission()
        return {'scope':self.manual_scope, 'operation_mode':'NAVIGATION_AUTO' if self.manual_scope==NAV_SCOPE else 'MAPPING_MANUAL',
                'authorized':authorized, 'allowed_sources':list(self.manual_sources) if authorized else [],
                'acceptance_stage':self.manual_stage,
                'command_profile':self.manual_profile,
                'control_mode':self.manual_control_mode if authorized else None,
                'operator_stationary_observed':authorized and self.manual_stationary_observed,
                'local_session_id':self.local_session_id if authorized else None,
                'web_session_id':self.local_session_id if authorized and self.manual_scope==WEB_SCOPE else None,
                'physical_verification':'SIGNED_OPERATOR_REVIEW' if self.manual_profile==WEB_020_PROFILE else 'NOT_ASSERTED_BY_WEB_AUTH' if self.manual_scope==WEB_SCOPE else 'NOT_ASSERTED_BY_LOCAL_AUTH' if self.manual_scope=='LOCAL_KEYBOARD' else 'SIGNED_OPERATOR_REVIEW',
                'odometry_trusted':True if authorized and self.manual_scope==NAV_SCOPE else False if self.manual_control_mode == MANUAL_OPEN_LOOP else None,
                'limits':dict(COMMAND_PROFILES[self.manual_profile]) if self.manual_profile in COMMAND_PROFILES else dict(INITIAL_TRIAL_LIMITS) if self.manual_stage == 'INITIAL_TRIAL' else None,
                'reason':self.reason, 'arm_action_sent':False,
                'expires_at_unix':self.deadlines.get(self.manual_scope, (None, None))[1],
                **(copy.deepcopy(self.navigation_identity) if self.manual_scope in (NAV_SCOPE,WEB_SCOPE) and self.navigation_identity else {})}

    def snapshot(self):
        now = self._time()
        fresh=bool(now is not None and self.fresh_until is not None and now<=self.fresh_until)
        release=bool(fresh and self.clear_since is not None and now-self.clear_since>=1.)
        codes=[]
        if not fresh:codes.append('SENSOR_DATA_PENDING')
        elif not release:codes.append('RELEASE_SETTLE_PENDING')
        if self.key is None:codes.append('OPERATOR_KEY_UNAVAILABLE')
        if not self.commissioned:codes.append('COMMISSIONING_PENDING')
        elif not self.motion_authorized:codes.append('MOTION_APPROVAL_PENDING')
        reason=self.reason
        if fresh and reason=='Waiting for three valid fresh channels':
            reason='Sensors valid/fresh; operator commissioning or motion approval pending'
        return {'sensor_fresh_verified':fresh,'measurement_release_ready':release,'blocker_codes':codes,
                'version': 1, 'context': self.context(), 'operator_key_configured': isinstance(self.key, bytes) and len(self.key)==32,
                'commissioned': self.commissioned, 'motion_authorized': self.motion_authorized,
                'commissioning_token_sha256': self.commissioning_digest, 'reason': reason,
                'arm_action_sent': False, 'epoch_binding': 'HOST_OBSERVED_CONNECTION_EPOCH; firmware fingerprint requires external current-boot proof',
                'audit': list(self.audit)}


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
