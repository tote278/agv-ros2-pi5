"""Web-only signed lease transport. Dashboard observation grants no control."""
import sys
import time
import uuid
import threading
from functools import wraps
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src/totet_command_arbiter'))
from totet_command_arbiter.protocol import private_key, sign_control
from totet_command_arbiter.client import LeaseInput
from totet_command_arbiter.core import LEASE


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
