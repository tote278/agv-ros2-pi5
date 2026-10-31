"""Actual AIA BKY + JS + LeaseMux deadman, without ROS initialization or motors.

Admission/physical proof are synthetic (Rig); HTTP model/sequence gate and the
MUX core are production code. Delay only Android's GotText callback, not input.
This specifically catches the gap missed by the older fixture's inert fake MUX.
"""
import ast
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace as Obj
import pytest
from test_v343_bridge import Rig, contract, api, TOKEN, HTTPException

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src/totet_command_arbiter'))
from totet_command_arbiter.core import LeaseMux
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.client import LeaseInput
import totet_command_arbiter.node as mux_node


class CadenceRig(Rig):
    def __init__(self, monkeypatch):
        super().__init__(monkeypatch)
        self.core = LeaseMux(lambda: self.now / 1000)
        # Execute actual node input callback/tick/zero methods, without Node.__init__.
        monkeypatch.setattr(mux_node, 'time', Obj(monotonic=lambda:self.now/1000,
                                                time=lambda:1700000000+self.now/1000))
        n = object.__new__(CommandArbiter)
        self.node = n
        n.mux = self.core; n.guard = {}; n.guard_at = self.now/1000
        n.graph = lambda:[]; n.health = lambda:(True, True, self.now/1000)
        n.key = b'T'*32; n.generation = 'b'*32; n.arm_wall = 0.
        n.invalid_messages = 0; n.authority_context = None
        n.last_output = None; n.output_time = None
        self.outputs = []
        n.output = Obj(publish=lambda msg:self.outputs.append(
            {'at':self.now,'linear':msg.linear.x,'angular':msg.angular.z}))
        n.status_pub = Obj(publish=lambda msg:None)
        self.callback_delay = 0
        self.clock_enabled = True
        self.renew_enabled = True
        self.replies = []
        self.accepted = []
        self.first_loss = None
        self.sequence = 1
        self.input_client=LeaseInput('WEB',lambda raw:self.node.input_callback('WEB')(Obj(data=raw)),
                                    clock=lambda:self.now/1000,wall=lambda:1700000000+self.now/1000)
        self.r.bridge.teleop=api.TeleopSafety(self.publish_input)
        self.r.require_motion=lambda token:None if token==TOKEN and self.r.arm_owner==TOKEN else (_ for _ in ()).throw(AssertionError('No ARM'))
        self.r.arm_gate=lambda:{'checks':[]}
        self.r.arbiter=Obj(request_manual=lambda *a:(True,'OK'),sync=lambda *a:'MANUAL')
        self.r.mock=False
        # Compile the unmodified production route and its command-lock decorator.
        tree=ast.parse((ROOT/'mobile_app/backend/agv_mobile_api.py').read_text())
        functions=[]
        for name in ('serialized_command','teleop'):
            f=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name)
            f.decorator_list=[ast.Name(id='serialized_command',ctx=ast.Load())] if name=='teleop' else []
            functions.append(f)
        scope={**vars(api),'runtime':self.r,'require_auth':lambda token:None if token==TOKEN else (_ for _ in ()).throw(AssertionError('No PIN'))}
        exec(compile(ast.fix_missing_locations(ast.Module(body=functions,type_ignores=[])),
                     'production_teleop_unchanged','exec'),scope)
        self.teleop_route=scope['teleop']

    def publish_input(self,linear,angular):
        # Same passive ROS input client as MuxAuthority; no source/key escalation.
        self.input_client.send(linear,angular)
        self.output=list(self.node.last_output or (0.,0.))

    def zero(self):
        self.r.bridge.teleop.stop()
        self.mux['last_output']=self.output[:]

    def stop(self):
        self.node.revoke('Priority STOP')
        self.zero()
        self.sync_mux()

    def fake_admission(self):
        super().fake_admission()
        self.core.select('WEB', 'a' * 32, 1)
        self.core.tick(healthy=True, stationary=True, stop_ack_at=self.now / 1000)
        self.sync_mux()

    def sync_mux(self):
        self.mux.update(self.core.snapshot())
        self.mux['last_output'] = self.output[:]
        self.mux.update(issued_at=1700000000+self.now/1000,healthy=True,
                        generation=self.node.generation,armed_at_unix=0.)
        self.input_client.update(json.dumps(self.mux))

    def exchange(self, web, url, body):
        if web in ('WebMotion','WebZero'):
            try:reply=(200,self.teleop_route(api.TeleopRequest.model_validate(body),TOKEN))
            except HTTPException as error:reply=(error.status_code,{'detail':error.detail})
        else:reply = super().exchange(web, url, body)
        if web == 'WebArm' and reply and reply[0] == 200:
            self.sequence += 1
            assert self.core.renew('WEB', 'a'*32, self.sequence, armed=True)
            self.core.tick(healthy=True)
            self.sync_mux()
        if web in ('WebMotion', 'WebZero') and reply and reply[0] == 200:
            assert self.core.input_seq == self.input_client.sequence and self.core.source == 'WEB'
            self.accepted.append({'at': self.now, 'sequence': body['sequence'],
                                  'linear': body['linear'], 'angular': body['angular']})
            self.sync_mux()
            if web == 'WebMotion' and self.callback_delay:
                self.replies.append((self.now + self.callback_delay, web, url, reply))
                return None
        return reply

    def tick(self, dt=100):
        self.elapse(dt)

    def elapse(self, milliseconds):
        for _ in range(milliseconds // 10):
            self.now += 10
            self.n.time = 1700000000000 + self.now
            if self.now % 100 == 0 and self.core.source and self.renew_enabled:
                self.sequence += 1
                self.core.renew('WEB', 'a'*32, self.sequence, armed=bool(self.r.arm_owner))
            if self.now%50==0:
                self.node.tick()
                self.r.bridge.teleop.tick()
            self.output = list(self.node.last_output or (0.,0.))
            self.sync_mux()
            if self.core.phase == 'STOPPED' and not self.first_loss:
                self.first_loss = {'at': self.now, 'reason': self.core.reason}
            if self.now % 100 == 0:
                contract.advance_web(self.r)
                contract.expire_http_connections(self.r)
                if self.clock_enabled:self.n.event('ForegroundClock', 'Timer')
            for due, web, url, reply in self.replies[:]:
                if due <= self.now:
                    self.replies.remove((due, web, url, reply))
                    self.n.event(web, 'GotText', url=url, responseCode=reply[0],
                                 responseContent=json.dumps(reply[1]))
            self.flush()


@pytest.fixture
def cadence(monkeypatch,request):
    r = CadenceRig(monkeypatch)
    try:
        r.own()
        yield r
    finally:
        path=ROOT/'logs/mit_lease_p0_20261021/cadence_results.json'
        results=json.loads(path.read_text()) if path.exists() else {}
        version='patched' if 'v3_4_4' in os.environ.get('V343_CONTROL','') else 'baseline'
        results.setdefault(version,{})[request.node.name]={
            'scope':'Actual BKY/JS/production teleop route+TTL/LeaseInput/MUX node methods; synthetic admission, health, physical IO; no ROS init or motors',
            'first_loss':r.first_loss,'accepted_http_inputs':r.accepted,'node_outputs':r.outputs,
            'mux':r.core.snapshot(),'connection_id':r.state.get('connection'),
            'command_epoch':r.r.command_epoch,'client':r.state,
            'release_requests':sum((w['body'] or {}).get('action')=='release' for w in r.wire),
            'arm_requests':sum(w['web']=='WebArm' for w in r.wire)}
        path.write_text(json.dumps(results,indent=2)+'\n')
        r.close()


@pytest.mark.parametrize('delay', [110,150,200,210,240])
def test_callback_must_not_add_next_clock_wait_and_expire_mux(cadence,delay):
    r = cadence
    r.callback_delay = delay
    conn = r.state['connection']
    r.press()
    r.elapse(5000)
    assert not r.first_loss, {'first_loss': r.first_loss, 'inputs': r.accepted}
    assert r.core.armed and r.core.source == 'WEB' and r.state['connection'] == conn
    assert max(b['at']-a['at'] for a,b in zip(r.accepted,r.accepted[1:])) < 250
    r.up()
    r.elapse(100)
    assert r.output == [0.,0.] and r.core.armed and r.core.lease_id == 'a'*32
    assert r.outputs[-1]['linear'] == r.outputs[-1]['angular'] == 0.


def test_thirty_taps_and_five_second_hold_keep_real_core_owner(cadence):
    r = cadence
    conn = r.state['connection']
    for i in range(30):
        r.press('forward' if i%2 else 'left', i+1)
        r.elapse(100)
        r.up()
        r.elapse(100)
        assert r.output == [0.,0.] and r.core.armed and r.core.lease_id == 'a'*32
        assert r.state['connection'] == conn
    r.press()
    r.elapse(5000)
    assert not r.first_loss and r.core.armed
    r.up()
    r.elapse(100)
    assert not any((w['body'] or {}).get('action') in ('release','close') for w in r.wire)
    assert sum(w['web']=='WebArm' for w in r.wire) == 1


def test_true_nonzero_input_gap_still_revokes_at_250ms(cadence):
    r = cadence
    r.callback_delay = 400
    r.press()
    r.elapse(600)
    assert r.first_loss and r.first_loss['reason'] == 'Command deadman expired'
    assert not r.core.armed and r.core.lease_id is None and r.output == [0.,0.]
    assert not r.state['canDrive'] and r.state['held'] is None


def test_idle_29sec_after_zero_retains_owner_but_30sec_policy_releases(cadence):
    r=cadence
    r.press();r.elapse(100);r.up();r.elapse(29000)
    assert not r.first_loss and r.core.armed and r.r.web_manual['phase']=='READY'
    r.elapse(1200)
    assert r.r.web_last_release['reason']=='WEB_IDLE_TIMEOUT'


def test_real_health_fault_revokes_and_stale_reply_cannot_restart(cadence):
    r=cadence
    r.callback_delay=210;r.press();r.elapse(100)
    r.node.health=lambda:(False,False,None)
    r.elapse(100)
    assert r.first_loss['reason']=='Commissioning/sensor/graph safety lost'
    assert not r.core.armed and r.output==[0.,0.]
    contract.advance_web(r.r)
    r.callback_delay=0;r.elapse(400)
    assert r.core.phase=='STOPPED' and r.output==[0.,0.]
    assert not r.state['canDrive'] and r.state['held'] is None


def test_new_zero_blocks_old_request_and_old_reply_with_same_owner(cadence):
    r=cadence;conn=r.state['connection'];r.callback_delay=210
    r.press();r.elapse(100)
    old=next(w['body'] for w in r.wire if w['web']=='WebMotion')
    r.up();zero_seq=r.core.input_seq
    r.elapse(400)  # delayed old GotText arrives after actual node ZERO
    with pytest.raises(HTTPException) as error:
        r.teleop_route(api.TeleopRequest.model_validate(old),TOKEN)
    assert error.value.detail['code']=='STALE_MOTION_SEQUENCE'
    assert r.core.input_seq==zero_seq and r.node.last_output==(0.,0.)
    assert r.core.armed and r.core.lease_id=='a'*32 and r.state['connection']==conn
    assert r.state['held'] is None
    assert not any((w['body'] or {}).get('action')=='release' for w in r.wire)


def test_old_epoch_rejected_before_input_publish(cadence):
    r=cadence;r.press();r.elapse(100);r.up()
    old=next(w['body'] for w in r.wire if w['web']=='WebMotion')
    before=r.core.input_seq;r.r.command_epoch+=1
    with pytest.raises(HTTPException) as error:
        r.teleop_route(api.TeleopRequest.model_validate({**old,'sequence':100}),TOKEN)
    assert error.value.detail['code']=='STALE_COMMAND_EPOCH'
    assert r.core.input_seq==before and r.node.last_output==(0.,0.)


def test_native_clock_gap_really_expires_input_and_does_not_rearm(cadence):
    r=cadence;r.press();r.elapse(100);r.clock_enabled=False;r.elapse(300)
    assert r.first_loss['reason']=='Command deadman expired'
    r.clock_enabled=True;r.elapse(300)
    assert r.core.phase=='STOPPED' and r.node.last_output==(0.,0.)
    assert not r.state['canDrive'] and r.state['held'] is None
    assert sum(w['web']=='WebArm' for w in r.wire)==1


def test_held_render_stall_keeps_heartbeat_but_real_mux_stops_then_no_replay(cadence):
    r=cadence;r.press();r.elapse(100);r.pause_js=True;r.elapse(400)
    assert r.first_loss['reason']=='Command deadman expired'
    assert r.r.web_last_release['reason']=='WEB_SOURCE_LEASE_LOST'
    assert r.r.web_last_release['heartbeat_age_sec']<.5
    r.pause_js=False
    for script in r.queue:r.rpc(script)
    r.queue.clear();r.flush();r.elapse(200)
    assert r.node.last_output==(0.,0.) and not r.state['canDrive'] and r.state['held'] is None
    assert sum(w['web']=='WebArm' for w in r.wire)==1


def test_mux_renewal_expiry_while_idle_still_revokes(cadence):
    r=cadence;r.press();r.elapse(100);r.up();r.renew_enabled=False;r.elapse(500)
    assert r.first_loss['reason']=='Operator lease/connection expired'
    assert r.node.last_output==(0.,0.) and not r.core.armed and not r.state['canDrive']
