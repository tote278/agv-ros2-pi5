"""Execute generated BKY (not a JS-only fake). No Android/ROS/serial certificate."""
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
import pytest
import test_native_v3 as old
from test_v34_aia import Native

HERE=Path(__file__).resolve().parents[1]
OUT=HERE/'releases/v3_4_2'
AIA_ROOT=Path(os.environ.get('V342_RELEASE',OUT))

def archive():
    with zipfile.ZipFile(next(AIA_ROOT.glob('*.aia'))) as z:
        scm=json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON')[1].rsplit('|#',1)[0])
        return scm,ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))

@pytest.fixture
def native(monkeypatch):
    monkeypatch.setattr(old,'archive',archive)
    return Native()

def heartbeat(native):
    native.message(type='heartbeat',enabled=True,connection='TEST_CONN',token='TEST_TOKEN',base=native.g['apiBase'])

def test_native_rejects_release_with_no_classified_intent(native):
    native.message(type='request',channel='release',base=native.g['apiBase'],url='u',nonce='x',token='TEST_TOKEN',
        body='{"action":"release","connection_id":"TEST_CONN","command_epoch":7}')
    assert not native.sent

def test_native_logs_the_exact_release_dispatch_without_secrets(native):
    native.g.update(nativeTrip=3,inputGeneration=9)
    native.message(type='request',channel='release',base=native.g['apiBase'],url='u',nonce='x',token='TEST_TOKEN',
        body='{"action":"release","connection_id":"TEST_CONN","command_epoch":7}',
        connectionId='TEST_CONN',releaseKind='operator',releaseTrigger='OPERATOR_RELEASE',releaseCaller='ui.release',phase='READY')
    assert native.sent[-1][2]['action']=='release'
    trace=next(s for s in native.js if 'TotetNative.releaseTrace' in s)
    assert all(v in trace for v in ['TEST_CONN','OPERATOR_RELEASE','ui.release','READY'])
    assert 'TEST_TOKEN' not in trace

def test_native_heartbeat_expiry_uses_native_ack_not_renderer_cache(native):
    native.time=1000;heartbeat(native);native.event('ForegroundClock','Timer')
    web,url,_=native.sent[-1]
    native.event(web,'GotText',url=url,responseCode=200,responseContent='{"connection_id":"TEST_CONN"}')
    native.time=1400;native.event('ForegroundClock','Timer')
    assert not any('TotetNative.heartbeatExpired' in s for s in native.js)
    native.time=1600;native.event('ForegroundClock','Timer')
    assert any('TotetNative.heartbeatExpired' in s for s in native.js)
    assert not native.g['ownershipRisk'] and not native.g['hbEnabled']

def test_valid_300ms_heartbeat_rtt_does_not_expire_while_next_ping_is_inflight(native):
    native.time=1000;heartbeat(native);native.event('ForegroundClock','Timer')
    web,url,_=native.sent[-1]
    native.time=1300;native.event(web,'GotText',url=url,responseCode=200,responseContent='{"connection_id":"TEST_CONN"}')
    for t in (1400,1500,1600):native.time=t;native.event('ForegroundClock','Timer')
    assert native.g['hbEnabled']
    assert not any('TotetNative.heartbeatExpired' in s for s in native.js)
    web,url,_=native.sent[-1]
    native.time=1700;native.event(web,'GotText',url=url,responseCode=200,responseContent='{"connection_id":"TEST_CONN"}')
    native.time=1800;native.event('ForegroundClock','Timer')
    assert native.g['hbEnabled']

def test_gap_fences_old_input_without_marking_a_live_owner_released(native):
    native.g.update(ownershipRisk=True,lastTick=1000)
    native.time=1300;native.event('ForegroundClock','Timer')
    assert native.g['ownershipRisk'] is True
    assert native.g['nativeTrip']==1
    assert not any('/stop' in url or (body or {}).get('action')=='close' for _,url,body in native.sent)

def test_heartbeat_native_clock_runs_without_any_js_tick_execution(native):
    heartbeat(native)
    for t in (1000,1100,1200,1300):
        native.time=t;native.event('ForegroundClock','Timer')
        if native.sent:
            web,url,body=native.sent[-1]
            if body and body.get('action')=='ping':
                native.event(web,'GotText',url=url,responseCode=200,responseContent=json.dumps({'ok':True,'connection_id':'TEST_CONN'}))
    pings=[b for _,_,b in native.sent if b and b.get('action')=='ping']
    assert len(pings)>=2
    assert all(b['connection_id']=='TEST_CONN' for b in pings)
    assert all(b['sequence']>a['sequence'] for a,b in zip(pings,pings[1:]))

def test_native_close_sequence_is_newer_than_all_native_pings(native):
    heartbeat(native)
    for t in (1000,1200,1400):
        native.time=t;native.event('ForegroundClock','Timer')
        web,url,body=native.sent[-1]
        native.event(web,'GotText',url=url,responseCode=200,responseContent='{"connection_id":"TEST_CONN"}')
    last=native.sent[-1][2]['sequence']
    native.message(type='heartbeat',enabled=False,connection='TEST_CONN',base=native.g['apiBase'])
    native.message(type='request',channel='close',base=native.g['apiBase'],url='u',nonce='close',token='TEST_TOKEN',
        body=json.dumps({'action':'close','connection_id':'TEST_CONN','sequence':1}),
        releaseKind='operator',releaseTrigger='OPERATOR_RELEASE',releaseCaller='ui.release',connectionId='TEST_CONN')
    assert native.sent[-1][2]['sequence']>last
    count=len(native.sent);native.time=1700;native.event('ForegroundClock','Timer')
    assert len(native.sent)==count

def test_native_heartbeat_one_inflight_and_old_callback_cannot_clear_new_busy(native):
    heartbeat(native)
    native.event('ForegroundClock','Timer');web,oldurl,body=native.sent[-1]
    for t in (1100,1200,1300):native.time=t;native.event('ForegroundClock','Timer')
    assert len(native.sent)==1
    native.event(web,'TimedOut',url=oldurl)
    native.time=1400;native.event('ForegroundClock','Timer');newurl=native.sent[-1][1]
    assert newurl!=oldurl and native.g['hbBusy']
    native.event(web,'GotText',url=oldurl,responseCode=200,responseContent='{"connection_id":"TEST_CONN"}')
    assert native.g['hbBusy']

def test_native_new_touch_fence_rejects_old_motion_even_if_trip_is_unchanged(native):
    native.g.update(ownershipRisk=True,lastTick=1000)
    payload=dict(type='request',channel='motion',base=native.g['apiBase'],url='u',nonce='x',
        token='TEST_TOKEN',body='{"linear":0.1,"angular":0}',nativeTrip=0,inputGeneration=0,issuedAt=1000)
    native.message(**payload);assert len(native.sent)==1
    native.message(type='inputFence',generation=1)
    native.message(type='inputFence',generation=0) # delayed old fence cannot roll back
    native.message(**payload);assert len(native.sent)==1
    native.message(**{**payload,'inputGeneration':1});assert len(native.sent)==2
    native.time=1400;native.g['lastTick']=1400
    native.message(**{**payload,'inputGeneration':1});assert len(native.sent)==2 # queued old JS frame

def test_native_web_error_is_routed_to_its_channel_not_global_Trip(native):
    from test_v342_bridge import IntegratedNative
    # The interpreter must model component object identity for Form.ErrorOccurred.
    native.__class__=IntegratedNative
    native.g.update(ownershipRisk=True,lastTick=1000)
    native.props['WebStatus','Url']='http://fixture.invalid/status?nonce=1'
    native.event('Screen1','ErrorOccurred',component='WebStatus',functionName='Get',errorNumber=1101,message='Synthetic offline')
    assert native.g['ownershipRisk'] and native.g['nativeTrip']==0
    assert 'TotetNative.failure' in native.js[-1]
    native.event('Screen1','ErrorOccurred',component='OperatorUI',functionName='RunJavaScript',errorNumber=1,message='Synthetic programming error')
    assert not native.g['ownershipRisk'] and native.g['nativeTrip']==1
    assert not native.sent

def test_archive_single_foreground_clock_references_and_preferences_no_old_mutation():
    scm,tree=archive();ns=old.NS
    components={'Screen1':'Form'};clocks=[]
    def walk(items):
        for q in items:
            assert q['$Name'] not in components
            components[q['$Name']]=q['$Type']
            if q['$Type']=='Clock':clocks.append(q)
            walk(q.get('$Components',[]))
    walk(scm['Properties']['$Components'])
    assert len(clocks)==1 and clocks[0]['TimerAlwaysFires']=='False'
    assert components['WebHeartbeat']=='Web' and components['NativeEmergency']=='Button'
    tiny = next(q for q in scm['Properties']['$Components'] if q['$Name']=='TinyDB1')
    assert tiny['Namespace']=='TOTET_AGV_MIT_V3_4'
    ids=[];events=set();names={b.find('b:field[@name="NAME"]',ns).text for b in tree if b.get('type')=='global_declaration'}
    procs={b.find('b:field[@name="NAME"]',ns).text for b in tree if b.get('type','').startswith('procedures_def')}
    for b in tree.iter():
        if b.tag.endswith('}block'):ids.append(b.get('id'))
        if b.get('type') in ('lexical_variable_get','lexical_variable_set'):
            name=b.find('b:field[@name="VAR"]',ns).text
            if name.startswith('global '):assert name[7:] in names
        for m in b.findall('b:mutation',ns):
            if m.get('instance_name'):assert components[m.get('instance_name')]==m.get('component_type')
            if b.get('type','').startswith('procedures_call'):assert m.get('name') in procs
            if b.get('type')=='component_event':
                key=m.get('instance_name'),m.get('event_name');assert key not in events;events.add(key)
    assert len(ids)==len(set(ids))
    for name,kind in components.items():
        if kind=='Web':assert (name,'GotText') in events and (name,'TimedOut') in events
    with zipfile.ZipFile(next(AIA_ROOT.glob('*.aia'))) as z:
        assert z.testzip() is None
        for name in z.namelist():assert z.read(name)==(OUT/'source'/name).read_bytes()
        props=z.read('youngandroidproject/project.properties').decode()
        assert 'name=TOTET_AGV_MIT_V3_4_2\n' in props and 'versionname=3.4.2\n' in props
    import hashlib
    root=HERE.parents[1]
    before=json.loads((OUT/'evidence/protected_before.json').read_text())
    assert all(hashlib.sha256((root/name).read_bytes()).hexdigest()==sha for name,sha in before.items())
