"""Shipped BKY interpreter <-> real JS <-> actual HTTP_APP/model/READY guard.

SYNTHETIC_TRANSPORT: never construct ROS Runtime or sign/accept a real receipt.
Fake signed approval/ARM/MUX execution are explicit test boundaries. No socket.
"""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace as Obj
from urllib.parse import urlsplit
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import test_native_v3 as old
from test_v34_aia import Native
from test_v343_native import archive, OUT

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'src/pi_esp32_bridge'),str(ROOT/'tools')]
import mit_sessions as contract
import agv_mobile_api as api
TOKEN='SYNTHETIC_SESSION'
NODE=Path('/home/nhomtote/.local/share/pi-node/current/bin/node')
WALL=1700000000000

class IntegratedNative(Native):
    def run(self,block):
        if block is not None and block.get('type')=='component_component_block':
            return self.mutation(block).get('instance_name')
        return super().run(block)

class Rig:
    def __init__(self,monkeypatch):
        self.now=1000;self.cursor=0;self.js_cursor=0;self.wire=[];self.delayed=[];self.queue=[]
        self.hold_motion=False;self.network=True;self.pause_js=False;self.snapshot={}
        monkeypatch.setattr(old,'archive',archive)
        self.n=IntegratedNative();self.n.time=WALL+self.now
        self.p=subprocess.Popen([str(NODE),str(Path(__file__).with_name('v343_js_worker.cjs')),
            str(Path(os.environ.get('V343_CONTROL',OUT/'source/assets/control.js')).resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        fake_time=Obj(monotonic=lambda:self.now/1000)
        monkeypatch.setattr(contract,'time',fake_time);monkeypatch.setattr(api,'time',fake_time)
        self.events=[];self.output=[0.,0.]
        self.mux={'available':True,'key_available':True,'armed':False,'last_output':[0.,0.],
            'phase':'STOPPED','active_source':None,'requested_source':None,'graph_errors':[],'lease_id':None,'generation':'FAKE_MUX'}
        self.s={'backend_id':'ISOLATED_V341','ros_ready':True,'mock':False,'mode':'MAPPING','safety_available':True,
            'hardware_stop':False,'safety_fault':False,'active_goal':None,'cancel_pending':False,'safety_stop':True,'nav_state':'IDLE',
            'robot_safety':{'fresh':True,'status':{'context':{k:'FAKE_'+k for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')},
             'core_telemetry_fresh':True,'manual_approval':{},'stop_transaction':{},'uart':{}}}}
        r=Obj(command_lock=threading.RLock(),control_connections={},command_epoch=7,
            auth=Obj(valid=lambda token:token==TOKEN),source_owner=None,source_connection=None,
            arm_owner=None,arm_connection=None,arm_epoch=None,stop_requested=False,local_keyboard=None,web_manual=None,
            commands_enabled=True,manual_owner=None,sequence=None,local_keyboard_key=b'T'*32,
            events=Obj(add=lambda *args:self.events.append(args)))
        r.connection_live=lambda c:api.Runtime.connection_live(r,c)
        r.operator_commands_enabled=lambda t:True;r.operator_owner_valid=lambda t:t==TOKEN
        r.disarm=lambda reason:self.disarm(reason)
        r.bridge=Obj(snapshot=lambda:copy.deepcopy(self.s),
            command_mux=Obj(snapshot=lambda:copy.deepcopy(self.mux),stop=self.stop),teleop=Obj(active=False,stop=self.zero))
        r.connection_lost=lambda ident:self.lost(ident)
        # web_state checks actual live registry + exact fake approval and MUX.
        self.r=r;self.client=TestClient(self.make_app())
        self.state={}
    def make_app(self):
        app=FastAPI();contract.attach(app,self.r);contract.attach_web_authority(app,self.r);return app
    def disarm(self,reason):
        if self.r.arm_owner:self.r.command_epoch+=1
        self.r.arm_owner=self.r.arm_connection=None;self.r.motion_enabled=False;self.mux['armed']=False
    def zero(self):
        self.output=[0.,0.];self.r.bridge.teleop.active=False;self.mux['last_output']=[0.,0.]
    def stop(self):
        self.zero();self.mux.update(phase='STOPPED',active_source=None,requested_source=None,armed=False,lease_id=None)
    def lost(self,ident):
        if self.r.web_manual and self.r.web_manual['ident']==ident:contract.web_release(self.r,'WEB_CONNECTION_LOST')
        self.r.control_connections.pop(ident,None)
    def rpc(self,js='null'):
        self.p.stdin.write(json.dumps({'now':self.now,'js':js})+'\n');self.p.stdin.flush()
        raw=self.p.stdout.readline();assert raw,'JS worker exited'
        d=json.loads(raw);assert 'error' not in d,d
        self.state=d['state']
        for m in d['messages']:self.n.message(**m)
        return d.get('result')
    def status(self):
        return {**copy.deepcopy(self.s),'control':{'commands_enabled':True,'live_locked':False,
            'command_epoch':self.r.command_epoch,'armed':bool(self.r.arm_owner),'command_mux':copy.deepcopy(self.mux)}}
    def control_state(self,token):
        owned=token==TOKEN and bool(self.r.arm_owner)
        return {'session_valid':token==TOKEN,'command_epoch':self.r.command_epoch,'connection_id':self.r.source_connection,
            'armed':bool(self.r.arm_owner),'arm_owned':owned,'arm_gate':{'ready':True,'reasons':[]},
            'web_authority':contract.web_state(self.r,token)}
    def fake_admission(self):
        # Explicit fake signed-approval boundary; real issuer/verifier not invoked.
        g=self.r.web_manual;g['phase']='READY';g['context']=self.s['robot_safety']['status']['context']
        self.mux.update(phase='SELECTED',active_source='WEB',lease_id='FAKE_SIGNED_LEASE')
        self.s['robot_safety']['status']['manual_approval']={'authorized':True,'scope':'WEB_MANUAL_SESSION',
            'web_session_id':g['session'],'command_profile':'WEB_MAPPING_010_V1',
            'limits':{'linear_m_s':.1,'reverse_m_s':.03,'angular_rad_s':.15}}
    def exchange(self,web,url,body):
        route=urlsplit(url).path;token=dict(self.n.props.get((web,'RequestHeaders'),[])).get('X-AGV-Token','')
        if not self.network:return None
        if route=='/api/v1/control/session':api.PinRequest.model_validate(body);return 200,{'token':TOKEN}
        if route=='/api/v1/control/connection':
            q=self.client.post(route,headers={'X-AGV-Token':token},json=body);return q.status_code,q.json()
        if route=='/api/v1/control/web_authority':
            q=self.client.post(route,headers={'X-AGV-Token':token},json=body)
            if q.status_code==200 and body['action']=='acquire':self.fake_admission()
            return q.status_code,q.json()
        if route=='/api/v1/status':return 200,self.status()
        if route=='/api/v1/control/state':return 200,self.control_state(token)
        if route=='/api/v1/control/capabilities':return 200,{'manual_drive':True,'live_commands_locked':False}
        if route=='/api/v1/control/arm':
            q=api.ArmRequest.model_validate(body);assert q.confirmed and q.physical_stop_released
            assert self.r.web_manual['ident']==q.connection_id and q.command_epoch==self.r.command_epoch
            self.r.arm_owner=TOKEN;self.r.arm_connection=q.connection_id;self.r.arm_epoch=q.command_epoch
            self.r.motion_enabled=True;self.r.web_manual['activity']=self.now/1000;self.mux['armed']=True
            return 200,{'armed':True}
        if route=='/api/v1/teleop':
            q=api.TeleopRequest.model_validate(body)
            try:contract.validate_http_motion(self.r,q,token)
            except HTTPException as e:return e.status_code,{'detail':e.detail}
            g=self.r.web_manual
            if not g or g['phase']!='READY' or q.command_epoch!=self.r.command_epoch:return 409,{'detail':{'code':'WEB_NOT_OWNER_OR_RELEASING'}}
            if q.linear or q.angular:
                assert token==TOKEN and self.r.arm_owner==TOKEN
                assert self.mux['active_source']=='WEB' and self.mux['lease_id']=='FAKE_SIGNED_LEASE'
                self.output=[q.linear,q.angular];self.r.bridge.teleop.active=True;self.mux['last_output']=self.output[:]
                g['activity']=self.now/1000
            else:self.zero()
            return 200,{'ok':True}
        if route=='/api/v1/stop':
            if self.r.web_manual:contract.web_release(self.r,'OPERATOR_STOP')
            self.stop();return 200,{'ok':True}
        if route.endswith('/logout'):return 200,{'ok':True}
        raise AssertionError(route)
    def flush(self):
        for _ in range(100):
            progress=False
            while self.cursor<len(self.n.sent):
                web,url,body=self.n.sent[self.cursor];self.cursor+=1;progress=True
                self.wire.append({'at':self.now,'web':web,'url':url,'body':body})
                if self.hold_motion and web=='WebMotion':self.delayed.append((web,url,body));continue
                reply=self.exchange(web,url,body)
                if reply is None:
                    self.delayed.append((web,url,body));continue
                code,data=reply
                self.n.event(web,'GotText',url=url,responseCode=code,responseContent=json.dumps(data))
            while self.js_cursor<len(self.n.js):
                script=self.n.js[self.js_cursor];self.js_cursor+=1;progress=True
                if self.pause_js:self.queue.append(script)
                else:self.rpc(script)
            if not progress:return
        raise AssertionError('bridge loop')
    def tick(self,dt=100):
        self.now+=dt;self.n.time=WALL+self.now
        if self.r.web_manual:
            contract.advance_web(self.r)
        contract.expire_http_connections(self.r)
        self.n.event('ForegroundClock','Timer');self.flush()
    def boot(self):
        self.rpc('c.restore({api:"http://fixture.invalid:8765",theme:"dark"});c.connect()');self.flush();self.tick()
        self.rpc('c.login("SYNTHETIC_PIN")');self.flush();self.tick();self.rpc('c.setTab("drive")');self.flush()
    def own(self):
        self.boot();assert self.rpc('c.acquire()') is True;self.flush()
        for _ in range(3):self.tick()
        self.rpc('c.physicalChecked=true;c.arm()');self.flush()
        for _ in range(6):self.tick()
        assert self.state['canDrive'],self.state
    def press(self,d='forward',pointer=1):
        assert self.rpc(f'c.press({json.dumps(d)},{pointer})') is True,self.state
        self.flush()
    def up(self):self.rpc('c.releaseTouch()');self.flush()
    def close(self):
        self.client.close();self.p.terminate();self.p.wait(timeout=3)
    def artifact(self):
        return {'kind':'SYNTHETIC_NATIVE_BLOCKS_JS_HTTP_APP_NO_ROS_NO_MOTORS','wire':self.wire,
            'events':self.events,'state':self.state,'output':self.output}

@pytest.fixture
def rig(monkeypatch):
    r=Rig(monkeypatch)
    try:yield r
    finally:r.close()

def test_A_B_same_session_thirty_taps_and_multiple_directions(rig):
    r=rig;r.own();conn=r.state['connection'];r.press()
    for _ in range(20):r.tick()
    assert r.output==[.1,0.];r.up();assert r.output==[0.,0.]
    r.tick();r.press('left',2);r.tick();assert r.output==[0.,.15];r.up();r.tick()
    for i in range(30):
        r.press('forward' if i%2 else 'right',i+3);r.tick();r.up();r.tick()
        assert r.state['connection']==conn and r.state['canDrive']
        assert r.output==[0.,0.]
    r.press();r.tick();r.up()
    assert sum(w['web']=='WebArm' for w in r.wire)==1
    assert sum((w['body'] or {}).get('action')=='acquire' for w in r.wire)==1
    assert not any((w['body'] or {}).get('action') in ('release','close') for w in r.wire)
    (OUT/'evidence/native_bridge_30_taps.json').write_text(json.dumps(r.artifact(),indent=2)+'\n')

def test_C_native_gap_zero_and_no_client_release_when_backend_still_holds_owner(rig):
    r=rig;r.own();conn=r.state['connection'];r.press();r.tick()
    r.tick(300)
    assert r.state['held'] is None and r.output==[0.,0.]
    assert r.state['connection']==conn and r.r.web_manual['phase']=='READY' and r.mux['armed']
    assert not any((w['body'] or {}).get('action')=='release' for w in r.wire)
    r.tick();r.press('left');r.tick();r.up()

def test_C_render_stall_native_heartbeat_keeps_live_server_connection_no_replay(rig):
    r=rig;r.own();conn=r.state['connection'];r.press();r.tick();r.up()
    r.pause_js=True
    for _ in range(8):r.tick()
    assert r.r.connection_live(r.r.control_connections[conn]) and r.r.web_manual['phase']=='READY'
    assert r.output==[0.,0.] and r.mux['armed']
    r.pause_js=False
    for script in r.queue:r.rpc(script)
    r.queue.clear();r.flush();r.tick()
    assert r.state['connection']==conn and r.state['held'] is None
    r.tick();r.press('left');r.tick();r.up()

def test_C_delayed_motion_after_touchup_zero_is_rejected_without_losing_owner(rig):
    r=rig;r.own();conn=r.state['connection'];r.hold_motion=True;r.press();r.tick();old=r.delayed.pop()
    r.up();assert r.output==[0.,0.]
    web,url,body=old;code,data=r.exchange(*old);assert code==409 and data['detail']['code']=='STALE_MOTION_SEQUENCE'
    r.n.event(web,'GotText',url=url,responseCode=code,responseContent=json.dumps(data));r.flush()
    assert r.state['connection']==conn and r.state['canDrive']

def test_D_real_transport_loss_releases_no_replay_after_recovery(rig):
    r=rig;r.own();r.press();r.tick();r.network=False
    for _ in range(8):r.tick()
    assert r.state['connection']=='' and r.state['held'] is None and not r.state['canDrive']
    assert r.output==[0.,0.] and r.r.web_manual['phase']=='RELEASING'
    count=sum(w['web']=='WebMotion' for w in r.wire);r.network=True
    for _ in range(5):r.tick()
    assert sum(w['web']=='WebMotion' for w in r.wire)==count

def test_E_server_revoke_and_exact_reason_locks_client(rig):
    r=rig;r.own();r.press();r.tick()
    contract.web_release(r.r,'WEB_SOURCE_LEASE_LOST')
    for _ in range(4):r.tick()
    assert r.state['connection']=='' and r.state['held'] is None and not r.state['canDrive']
    assert 'WEB_SOURCE_LEASE_LOST' in r.state['permission']

def test_F_idle_30_seconds_not_extended_by_native_heartbeat(rig):
    r=rig;r.own();r.press();r.tick();r.up();activity=r.r.web_manual['activity']
    for _ in range(310):r.tick()
    assert r.r.web_last_release['reason']=='WEB_IDLE_TIMEOUT'
    assert r.r.web_last_release['idle_age_sec']>=30
    assert r.r.web_manual['activity']==activity
    assert r.state['connection']=='' and not r.state['canDrive']

def test_G_native_STOP_fences_queued_motion_and_late_reply(rig):
    r=rig;r.own();r.hold_motion=True;r.press();r.tick();old=r.delayed.pop()
    r.n.event('NativeEmergency','Click');r.flush();count=len(r.wire)
    # Requeue exact old JS request after native STOP. Fence rejects it before HTTP.
    url=old[1];body=old[2]
    r.n.message(type='request',channel='motion',base=r.n.g['apiBase'],url=url,nonce='old',token=TOKEN,
        body=json.dumps(body),nativeTrip=0,inputGeneration=0,issuedAt=WALL+r.now)
    r.flush();assert not any(w['web']=='WebMotion' for w in r.wire[count:])
    web,url,body=old;r.n.event(web,'GotText',url=url,responseCode=200,responseContent='{"ok":true}');r.flush()
    assert r.output==[0.,0.] and r.state['held'] is None and not r.state['canDrive']

@pytest.mark.parametrize('owner',['KEYBOARD','OTHER_WEB'])
def test_H_cannot_acquire_foreign_owner(rig,owner):
    r=rig;r.boot();r.mux.update(active_source=owner,phase='SELECTED');r.r.source_owner='FOREIGN'
    for _ in range(7):r.tick()
    assert r.rpc('c.acquire()') is False;r.flush()
    assert r.r.source_owner=='FOREIGN' and not any(w['web']=='WebAuthority' for w in r.wire)

def test_thirty_taps_with_lost_ZERO_replies_keep_owner_and_actual_output_zero(rig):
    r=rig;r.own();conn=r.state['connection'];original=r.exchange
    def lose_zero_reply(web,url,body):
        reply=original(web,url,body)
        return None if web=='WebZero' else reply
    r.exchange=lose_zero_reply
    for i in range(30):
        r.press('forward' if i%2 else 'left',i+1);r.tick();r.up()
        assert r.output==[0.,0.]
        pending=next(q for q in r.delayed if q[0]=='WebZero');r.delayed.remove(pending)
        r.n.event('WebZero','TimedOut',url=pending[1]);r.flush();r.tick()
        assert r.state['connection']==conn and r.mux['armed'] and r.state['canDrive']
    assert not any((w['body'] or {}).get('action') in ('release','close') for w in r.wire)
    (OUT/'evidence/lost_zero_replies.json').write_text(json.dumps(r.artifact(),indent=2)+'\n')

def test_idle_29_seconds_and_reordered_renderer_callbacks_do_not_release(rig):
    r=rig;r.own();conn=r.state['connection'];r.press();r.tick();r.up()
    for _ in range(285):r.tick()
    assert r.r.web_manual['phase']=='READY' and r.state['connection']==conn and r.mux['armed']
    r.pause_js=True
    for _ in range(8):r.tick()
    # Deliver the newest Clock before the queued heartbeat JS callbacks. Native
    # ACKs have kept the real HTTP_APP alive throughout the renderer stall.
    latest=next(s for s in reversed(r.queue) if 'TotetNative.tick' in s)
    r.pause_js=False;r.rpc(latest)
    for s in r.queue:r.rpc(s)
    r.queue.clear();r.flush()
    assert r.state['connection']==conn and r.r.web_manual['phase']=='READY' and r.mux['armed']
    assert not any((w['body'] or {}).get('action') in ('release','close') for w in r.wire)

def test_actual_production_teleop_NORMAL_ZERO_precedes_mux_update_and_rejects_old_nonzero(rig):
    """Execute unchanged production handler/decorator; fake only physical IO.

    NORMAL_ZERO records the request, not an instantaneous physical ACK. Delayed
    MUX feedback is intentional, while the actual sequence gate must reject old
    nonzero BEFORE it can reach the transport.
    """
    import ast
    r=rig;r.own();conn=r.state['connection']
    source=ast.parse((ROOT/'mobile_app/backend/agv_mobile_api.py').read_text())
    funcs=[]
    for name in ('serialized_command','teleop'):
        q=next(n for n in ast.walk(source) if isinstance(n,ast.FunctionDef) and n.name==name)
        q.decorator_list=[ast.Name(id='serialized_command',ctx=ast.Load())] if name=='teleop' else []
        funcs.append(q)
    pending_zero=[];commands=[]
    def command(linear,angular,ttl,limits):
        assert r.r.arm_owner==TOKEN and r.mux['armed']
        commands.append((linear,angular));r.output=[linear,angular];r.mux['last_output']=r.output[:]
        r.r.bridge.teleop.active=True
        return linear,angular,ttl
    def queue_zero():r.r.bridge.teleop.active=False;pending_zero.append(True)
    r.r.bridge.teleop.command=command;r.r.bridge.teleop.stop=queue_zero
    r.r.require_motion=lambda token:None if token==TOKEN and r.r.arm_owner==TOKEN else (_ for _ in ()).throw(AssertionError('no ARM'))
    r.r.arm_gate=lambda:{'checks':[]}
    r.r.arbiter=Obj(request_manual=lambda *a:(True,'OK'),sync=lambda *a:'MANUAL')
    r.r.mock=False
    ns={**vars(api),'runtime':r.r,'require_auth':lambda token:None if token==TOKEN else (_ for _ in ()).throw(AssertionError('auth'))}
    code=ast.fix_missing_locations(ast.Module(body=funcs,type_ignores=[]))
    exec(compile(code,'production_teleop_unchanged','exec'),ns)
    payload={'linear':.1,'angular':0.,'ttl_ms':250,'takeover':False,'connection_id':conn,
        'command_epoch':r.r.command_epoch,'sequence':100}
    ns['teleop'](api.TeleopRequest(**payload),TOKEN)
    ns['teleop'](api.TeleopRequest(**{**payload,'linear':0.,'sequence':101}),TOKEN)
    assert pending_zero and r.mux['last_output']==[.1,0.]
    event=next(json.loads(e[2].split(' ',1)[1]) for e in reversed(r.events) if e[2].startswith('WEB_HANDSHAKE ') and 'NORMAL_ZERO' in e[2])
    assert event['output']==[.1,0.] and event['phase']=='READY'
    r.zero()  # Physical transport completes the queued ZERO, independently.
    with pytest.raises(HTTPException) as error:ns['teleop'](api.TeleopRequest(**payload),TOKEN)
    assert error.value.detail['code']=='STALE_MOTION_SEQUENCE'
    assert commands==[(.1,0.)] and r.output==[0.,0.] and r.mux['armed']
    (OUT/'evidence/actual_teleop_order.json').write_text(json.dumps({'scope':'unchanged actual handler/decorator/sequence gate; fake physical IO',
        'normal_zero_event':event,'mux_after_zero':r.mux,'commands_executed':commands,
        'late_nonzero_rejected':error.value.detail['code'],'physical':'NOT_VERIFIED'},indent=2)+'\n')

def test_thirty_START_PROOF_409_prepare_new_ACK_then_new_touch_same_ARM(rig):
    """Actual prepare route + app/BKY; fake only admission/STOP ACK execution."""
    r=rig;r.own();conn=r.state['connection'];original=r.exchange
    proof={'needed':False,'ack':0.,'refreshes':0}
    def prepare(token,ident,prepare_only=False):
        assert prepare_only and token==TOKEN and ident==conn
        assert r.r.arm_owner==TOKEN and r.mux['lease_id']=='FAKE_SIGNED_LEASE'
        assert r.output==[0.,0.] and not r.r.bridge.teleop.active
        old=proof['ack'];proof['ack']=r.now/1000;assert proof['ack']>old
        proof['needed']=False;proof['refreshes']+=1
        return True  # Fake transport produced NEW ACK; actual route binds owner.
    r.r.refresh_web_stop_for_arm=prepare;r.r.arm_gate=lambda:{'ready':True,'reasons':[]}
    def exchange(web,url,body):
        if web=='WebMotion' and proof['needed']:
            q=api.TeleopRequest.model_validate(body)
            contract.validate_http_motion(r.r,q,TOKEN)
            return 409,{'detail':{'code':'START_PROOF_REQUIRED','message':'Fresh ZERO/ACK required'}}
        return original(web,url,body)
    r.exchange=exchange
    for i in range(30):
        proof['needed']=True;r.press('forward',i*2+1);r.tick()
        assert r.state['held'] is None and not r.state['canDrive'] and r.output==[0.,0.]
        n=sum(w['web']=='WebMotion' for w in r.wire)
        assert r.rpc('c.prepare()');r.flush()
        for _ in range(3):r.tick()
        assert sum(w['web']=='WebMotion' for w in r.wire)==n  # no automatic replay
        assert r.state['connection']==conn and r.state['canDrive'] and r.mux['armed']
        assert r.rpc('c.arm()') is False
        r.press('left' if i%2 else 'forward',i*2+2);r.tick();r.up()
        assert r.output==[0.,0.]
    assert proof['refreshes']==30
    assert sum(w['web']=='WebArm' for w in r.wire)==1
    assert sum((w['body'] or {}).get('action')=='acquire' for w in r.wire)==1
    assert not any((w['body'] or {}).get('action') in ('release','close') for w in r.wire)
    (OUT/'evidence/thirty_proof_409_cycles.json').write_text(json.dumps(r.artifact(),indent=2)+'\n')
