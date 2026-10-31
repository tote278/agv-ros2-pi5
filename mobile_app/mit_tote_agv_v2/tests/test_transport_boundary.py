"""Transport boundary evidence, not an Android fix or physical acceptance test.

Actual V345 JS/BKY, HTTP motion route, sequence gate and MUX core/node methods;
synthetic admission/health and IO. Response delay is one transport contribution,
not a measurement of Android RTT or Pi DDS executor scheduling.
"""
import io
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit
import pytest

from test_v344_cadence import CadenceRig, ROOT
sys.path.insert(0,str(ROOT/'tools'))
import mit_control_trace as trace

OUT=ROOT/'logs/mit_p0_first_failure_20261022'

@pytest.fixture
def rig(monkeypatch,request):
    r=CadenceRig(monkeypatch)
    try:
        r.own();yield r
    finally:
        p=OUT/'boundary_results.json'
        results=json.loads(p.read_text()) if p.exists() else {}
        results[request.node.name]={
            'scope':'SIMULATED_TIME, actual V345 JS/BKY and MUX source, synthetic admission/health/IO; NOT_ANDROID',
            'first_loss':r.first_loss,'accepted_inputs':len(r.accepted),
            'max_accepted_gap_ms':max((b['at']-a['at'] for a,b in zip(r.accepted,r.accepted[1:])),default=None),
            'mux':r.core.snapshot(),'output':r.output,
            'connection_id':r.state.get('connection'),'canDrive':r.state.get('canDrive'),
            'arm_requests':sum(w['web']=='WebArm' for w in r.wire),
            'release_requests':sum((w['body'] or {}).get('action')=='release' for w in r.wire),
            'last_release':r.r.web_last_release if hasattr(r.r,'web_last_release') else None}
        p.write_text(json.dumps(results,indent=2)+'\n');r.close()

@pytest.mark.parametrize('delay',[50,100,150,200,240,250,300,350])
def test_hold_60_seconds_transport_boundary(rig,delay):
    r=rig;conn=r.state['connection'];r.callback_delay=delay;r.press();r.elapse(60000)
    if delay<250:
        assert r.first_loss is None and r.core.armed and r.state['connection']==conn
        r.up();r.elapse(400)
        assert r.node.last_output==(0.,0.) and r.core.lease_id=='a'*32 and r.core.armed
        assert not any((w['body'] or {}).get('action') in ('prepare','release','close') for w in r.wire)
    else:
        assert r.first_loss['reason']=='Command deadman expired'
        assert not r.core.armed and r.node.last_output==(0.,0.)
        assert not r.state['canDrive'] and r.state['held'] is None
    assert sum(w['web']=='WebArm' for w in r.wire)==1

def test_variable_50_to_350ms_jitter_fails_closed_without_replay(rig):
    r=rig;r.press()
    for second in range(60):
        r.callback_delay=(50,150,100,200,240,350,300)[second%7];r.elapse(1000)
    assert r.first_loss['reason']=='Command deadman expired'
    assert not r.state['canDrive'] and r.node.last_output==(0.,0.) and not r.core.armed
    assert sum(w['web']=='WebArm' for w in r.wire)==1

def test_heartbeat_delivery_loss_with_live_motion_channel(rig):
    r=rig;exchange=r.exchange
    def without_heartbeat(web,url,body):
        if urlsplit(url).path=='/api/v1/control/connection' and body.get('action')=='ping':return None
        return exchange(web,url,body)
    r.exchange=without_heartbeat;r.press();r.elapse(900)
    # This rig runs advance_web before registry expiry. Production also has the
    # expiry loop, which labels the same connection deadline WEB_CONNECTION_LOST.
    assert r.r.web_last_release['reason']=='WEB_HEARTBEAT_TIMEOUT'
    assert r.node.last_output==(0.,0.) and not r.core.armed and not r.state['canDrive']
    r.exchange=exchange;r.elapse(500)
    assert r.state['held'] is None and sum(w['web']=='WebArm' for w in r.wire)==1

def test_network_outage_drops_all_channels_including_motion(rig):
    r=rig;r.press();r.elapse(100);exchange=r.exchange;r.exchange=lambda *args:None
    r.elapse(1000)
    assert r.first_loss['reason']=='Command deadman expired'
    assert r.node.last_output==(0.,0.) and not r.core.armed and not r.state['canDrive']
    count=len(r.accepted);r.exchange=exchange;r.elapse(1000)
    assert len(r.accepted)==count and r.state['held'] is None

def test_transport_health_loss_latches_without_replaying_after_recovery(rig):
    # Models Bridge health loss only; not a physical power sag/USB emulation.
    r=rig;r.press();r.elapse(100);health=r.node.health
    r.node.health=lambda:(False,False,None);r.elapse(200)
    assert r.first_loss['reason']=='Commissioning/sensor/graph safety lost'
    r.node.health=health;r.elapse(1000)
    assert not r.core.armed and r.node.last_output==(0.,0.) and not r.state['canDrive']

def test_trace_redacts_secrets_and_distinguishes_observer_from_mux():
    stream=io.StringIO();c=trace.Capture(stream)
    c.input(json.dumps({'source':'WEB','lease_id':'public-id','sequence':5,'linear':.1,'angular':0,
        'token':'SECRET','pin':'SECRET','key':'SECRET'}))
    c.input('[]');c.input('{bad');c.input(json.dumps({'source':[],'lease_id':{}}))
    rows=[json.loads(x) for x in stream.getvalue().splitlines()]
    assert 'SECRET' not in stream.getvalue()
    assert rows[0]['data']['mux_accepted']=='UNKNOWN'
    assert rows[0]['data']['input']['sequence']==5
    assert rows[1]['kind']=='dds_input_invalid_schema'
    event=trace.event_view({'timestamp':123,'message':'WEB_RELEASE '+json.dumps({'reason':'WEB_SOURCE_LEASE_LOST','token':'SECRET'})})
    assert event['data']=={'reason':'WEB_SOURCE_LEASE_LOST'}
    assert trace.event_view({'message':'untrusted SECRET'}) is None

def test_trace_only_gets_from_local_fixture(monkeypatch):
    import threading
    done=threading.Event();requests=[];stream=io.StringIO()
    def open_request(req,timeout):
        requests.append((req.method,req.full_url,req.data))
        if len(requests)==2:done.set()
        return io.StringIO(json.dumps({'events':[]} if '/events?' in req.full_url else {'control':{},'robot_safety':{}}))
    monkeypatch.setattr(trace.urllib.request,'urlopen',open_request)
    trace.api_loop(trace.Capture(stream),done,'http://fixture.invalid')
    assert len(requests)==2 and all(method=='GET' and body is None for method,_,body in requests)
    assert 'not Android control RTT' in stream.getvalue()


def test_trace_jazzy_dict_message_info_without_gid_does_not_invent_identity():
    from types import SimpleNamespace
    assert trace.message_gid({'source_timestamp':123,'received_timestamp':456}) is None
    assert trace.message_gid({'publisher_gid':b'\x01\x02'})=='0102'
    assert trace.message_gid(SimpleNamespace(publisher_gid=b'\x03\x04'))=='0304'
    assert trace.message_gid(None) is None
