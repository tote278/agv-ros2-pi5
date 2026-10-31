"""Web-only signed lease transport. Dashboard observation grants no control."""
import sys
import time
import uuid
import threading
import os
import json
import hashlib
import hmac
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/totet_command_arbiter'))
from totet_command_arbiter.protocol import private_key, sign_control
from totet_command_arbiter.client import LeaseInput
from totet_command_arbiter.core import LEASE
from totet_command_arbiter.protocol import canonical


def sign_local_keyboard(payload, key):
    """Identity/intent envelope only; never a physical-review receipt."""
    return {'payload': payload, 'signature': hmac.new(key, canonical(payload), hashlib.sha256).hexdigest()}


def verify_local_keyboard(value, key, instance, boot, uid, now):
    try:
        if not isinstance(key, bytes) or len(key) != 32:return None
        if not isinstance(value, dict) or set(value) != {'payload', 'signature'}:return None
        if len(canonical(value)) > 4096:return None
        p=value['payload']
        fields={'version','scope','api_instance','host_boot_id','uid','pid','start_ticks','tty',
                'action','sequence','session_id','nonce','issued_at'}
        if not isinstance(p,dict) or set(p)!=fields:return None
        if type(p['version']) is not int or p['version']!=1 or p['scope']!='LOCAL_KEYBOARD':return None
        if p['api_instance']!=instance or p['host_boot_id']!=boot:return None
        if type(p['uid']) is not int or p['uid']!=uid:return None
        if type(p['pid']) is not int or not 1<=p['pid']<2**31:return None
        if not isinstance(p['start_ticks'],str) or not p['start_ticks'].isdigit() or len(p['start_ticks'])>24:return None
        if not isinstance(p['tty'],str) or not p['tty'].startswith('/dev/pts/') or not p['tty'][9:].isdigit():return None
        if p['action'] not in ('open','ping','pause','prepare','arm','stop','close'):return None
        if type(p['sequence']) is not int or not 1<=p['sequence']<2**31:return None
        if not isinstance(p['nonce'],str) or not LEASE.fullmatch(p['nonce']):return None
        if not isinstance(p['session_id'],str) or (p['session_id']!='' and not LEASE.fullmatch(p['session_id'])):return None
        stamp=p['issued_at']
        if type(stamp) not in (int,float) or not -.05<=now-stamp<=.3:return None
        signature=value['signature']
        if not isinstance(signature,str) or not hmac.compare_digest(signature,hmac.new(key,canonical(p),hashlib.sha256).hexdigest()):return None
        return p
    except (TypeError,ValueError,KeyError,RecursionError,OverflowError):return None


class LocalKeyboardClient:
    """Foreground loop client: no browser, PIN, ROS authority publisher or signer."""
    def __init__(self):
        if not os.isatty(0) or os.tcgetpgrp(0)!=os.getpgrp():
            raise ValueError('LOCAL_KEYBOARD requires the foreground operator TTY')
        self.key=private_key(str(Path.home()/'.config/totet/ultrasonic_commissioning/operator.key'))
        if self.key is None:raise ValueError('LOCAL_OPERATOR_KEY_MISSING_OR_UNSAFE')
        self.identity={'uid':os.getuid(),'pid':os.getpid(),
            'start_ticks':Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19],
            'tty':os.ttyname(0)}
        self.boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.instance=None;self.session='';self.sequence=0;self.nonce=uuid.uuid4().hex
        self.next_ping=0.;self.closed=False;self.last={}
        # At most ONE pending ping. The input loop must keep reading/deadman
        # publishing while localhost HTTP is slow; no independent renew loop.
        self._executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='local-keyboard-ping')
        self._ping_future=None;self._ping_started=0.

    def _exchange(self,action):
        self.sequence+=1
        payload={'version':1,'scope':'LOCAL_KEYBOARD','api_instance':self.instance,
            'host_boot_id':self.boot,**self.identity,'action':action,'sequence':self.sequence,
            'session_id':self.session,'nonce':self.nonce,'issued_at':time.time()}
        raw=canonical(sign_local_keyboard(payload,self.key))
        req=urllib.request.Request('http://127.0.0.1:8765/api/v1/control/local_keyboard',
            data=raw,headers={'Content-Type':'application/json'},method='POST')
        try:
            with urllib.request.urlopen(req,timeout=.22) as response:
                data=response.read(16385)
            if len(data)>16384:raise ValueError('LOCAL_API_RESPONSE_TOO_LARGE')
            return json.loads(data)
        except urllib.error.HTTPError as error:
            raw=error.read(8192)
            try:detail=json.loads(raw).get('detail',{})
            except ValueError:detail={'message':'Invalid API error body'}
            # Never dump a service response/receipt at keyboard repeat frequency.
            code=detail.get('code','LOCAL_API_'+str(error.code)) if isinstance(detail,dict) else 'LOCAL_API_'+str(error.code)
            message=detail.get('message','') if isinstance(detail,dict) else str(detail)
            if not isinstance(message,str):message='Request rejected; inspect API safety status'
            if message.lstrip().startswith('{'):message='Authorization rejected; inspect API safety status'
            raise ValueError(code+(': '+message.replace('\n',' ')[:180] if message else '')) from error

    def _collect_ping(self,wait=False):
        future=self._ping_future
        if future is None:return
        if not wait and not future.done():
            if time.monotonic()-self._ping_started>=.25:
                raise ValueError('LOCAL_API_HEARTBEAT_TIMEOUT')
            return
        self.last=future.result(timeout=.25 if wait else 0)
        self._ping_future=None

    def request(self,action):
        # Explicit STOP/prepare/ARM serialize with the one ping. They cannot
        # race sequence numbers or overwrite a newer reply with an older ping.
        self._collect_ping(wait=True)
        self.last=self._exchange(action);self.next_ping=time.monotonic()+.08
        return self.last

    def open(self):
        with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=2) as response:
            status=json.loads(response.read(1024*1024))
        self.instance=status['backend_id']
        result=self.request('open');self.session=result['session_id'];return result

    def tick(self):
        self._collect_ping()
        if not self.closed and self._ping_future is None and time.monotonic()>=self.next_ping:
            self._ping_started=time.monotonic();self.next_ping=self._ping_started+.08
            self._ping_future=self._executor.submit(self._exchange,'ping')
        return self.last

    def close(self):
        try:
            if self.session and not self.closed:self.request('close')
        finally:
            self.closed=True
            self._executor.shutdown(wait=False,cancel_futures=True)


def locked(method):
    @wraps(method)
    def call(self,*args,**kwargs):
        with self.lock:return method(self,*args,**kwargs)
    return call


class MuxAuthority:
    def __init__(self,key_path,emit_control,emit_input,emit_stop,clock=time.monotonic,wall=time.time):
        self.lock=threading.RLock()
        self.confirmed=False;self.selection_at=None
        self.key=private_key(key_path)
        self.control_emit,self.stop_emit=emit_control,emit_stop
        self.clock,self.wall=clock,wall
        self.input=LeaseInput('WEB',emit_input,clock,wall)
        self.source=self.lease=self.generation=None;self.sequence=0

    @locked
    def observe(self,raw):
        ok=self.input.update(raw)
        state=self.input.state
        if self.lease and (not ok or state.get('generation')!=self.generation):
            self.stop();return ok
        if ok and self.lease and self.lease in (state.get('lease_id'),state.get('pending_lease_id')):
            self.confirmed=True
        elif self.confirmed and self.lease:
            self.stop()
        return ok

    @locked
    def select(self,source):
        if self.key is None:return False,'Arbiter operator key unavailable; motion remains locked'
        if source not in ('WEB','KEYBOARD','NAV2'):return False,'Invalid source'
        state=self.snapshot();generation=state.get('generation')
        if not state['key_available'] or not isinstance(generation,str) or not LEASE.fullmatch(generation):
            return False,'Arbiter unavailable or stale; no authority granted'
        self.source,self.lease,self.sequence=source,uuid.uuid4().hex,0
        self.generation=generation
        self.confirmed=False;self.selection_at=self.clock()
        return True,'Source change pending STOP ACK; selection does not ARM'

    @locked
    def stop(self):
        self.source=self.lease=self.generation=None
        self.confirmed=False
        self.stop_emit()

    @locked
    def heartbeat(self,armed,context):
        if self.source is None or self.key is None:return
        fresh=self.input.seen is not None and 0<=self.clock()-self.input.seen<=.3
        if self.confirmed and not fresh or not self.confirmed and self.clock()-self.selection_at>1.:
            self.stop();return
        self.sequence+=1
        status=self.input.state
        accepted=self.input.seen is not None and 0<=self.clock()-self.input.seen<=.3 and self.lease in (status.get('lease_id'),status.get('pending_lease_id'))
        action='renew' if self.confirmed else 'select'
        payload={'version':1,'action':action,'source':self.source,'lease_id':self.lease,
                 'sequence':self.sequence,'issued_at':self.wall(),'armed':bool(armed) if action=='renew' else False,
                 'context':context,'generation':self.generation}
        raw=sign_control(payload,self.key)
        if raw:self.control_emit(raw)

    @locked
    def send(self,linear,angular):
        if self.source!='WEB' or self.lease!=self.input.state.get('lease_id'):return False
        return self.input.send(linear,angular)

    @locked
    def snapshot(self):
        fresh=self.input.seen is not None and 0<=self.clock()-self.input.seen<=.3
        result=dict(self.input.state) if fresh else {'phase':'UNAVAILABLE','reason':'Arbiter status missing/stale'}
        result.update(available=fresh,requested_source=self.source,key_available=bool(self.key and fresh and self.input.state.get('key_available') is True),operator_key_configured=self.key is not None)
        return result
