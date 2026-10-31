"""Execute V3.4 native Blocks with fake Web/TinyDB; no sockets/ROS/serial.

These checks do not substitute the MIT importer/compiler or Android lifecycle.
"""
import ast
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest
import test_native_v3 as old

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
OUT = HERE / 'releases/v3_4'
NS = old.NS


def archive():
    with zipfile.ZipFile(OUT / 'TOTET_AGV_MIT_V3_4.aia') as z:
        assert z.testzip() is None
        scm = json.loads(z.read(next(n for n in z.namelist() if n.endswith('.scm'))).decode().split('$JSON')[1].rsplit('|#', 1)[0])
        xml = ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith('.bky'))))
        return scm, xml


class Native(old.Blocks):
    def __init__(self):
        self.js = []
        self.stored = {}
        self.homes = 0
        super().__init__()
        # The V3 interpreter seeds its old lastTick fixture to 1000; V3.4 startup declares 0.
        self.g['lastTick'] = 0

    def run(self, block):
        if block is not None and block.get('type') == 'component_method':
            m = self.mutation(block)
            method = m.get('method_name')
            if method == 'GetValue':
                return self.stored.get(self.value(block, 'ARG0'), self.value(block, 'ARG1'))
            if method in ('RunJavaScript', 'StoreValue', 'GoHome'):
                if method == 'RunJavaScript':
                    self.js.append(self.value(block, 'ARG0'))
                elif method == 'StoreValue':
                    self.stored[self.value(block, 'ARG0')] = self.value(block, 'ARG1')
                else:
                    self.homes += 1
                self.run(block.find('b:next/b:block', NS))
                return
        return super().run(block)

    def message(self, **request):
        self.event('OperatorUI', 'WebViewStringChange', value=json.dumps(request))


@pytest.fixture
def native(monkeypatch):
    monkeypatch.setattr(old, 'archive', archive)
    return Native()


def web_request(native, channel='status', **updates):
    routes = {'motion': '/api/v1/teleop', 'status': '/api/v1/status', 'zero': '/api/v1/teleop'}
    native.message(type='request', channel=channel, base=native.g['apiBase'],
                   url=native.g['apiBase'] + routes[channel] + '?v34=2-9', nonce='2-9',
                   body=json.dumps({'linear': .1 if channel == 'motion' else 0, 'angular': 0}),
                   token='SYNTHETIC_TEST_TOKEN', nativeTrip=updates.get('trip', native.g['nativeTrip']))


def test_archive_components_procedures_events_globals_assets():
    scm, tree = archive()
    components = {'Screen1': 'Form'}
    clocks = []
    def walk(children):
        for c in children:
            assert c['$Name'] not in components
            components[c['$Name']] = c['$Type']
            if c['$Type'] == 'Clock':
                clocks.append(c)
            walk(c.get('$Components', []))
    walk(scm['Properties']['$Components'])
    assert len(clocks) == 1 and clocks[0]['TimerAlwaysFires'] == 'False'
    assert components['OperatorUI'] == 'WebViewer' and components['NativeEmergency'] == 'Button'
    names = [x.find('b:field[@name="NAME"]', NS).text for x in tree if x.get('type') == 'global_declaration']
    assert len(names) == len(set(names))
    ids = [x.get('id') for x in tree.iter() if x.tag.endswith('}block')]
    assert len(ids) == len(set(ids))
    procedures = {x.find('b:field[@name="NAME"]', NS).text for x in tree if x.get('type', '').startswith('procedures_def')}
    events = set()
    for x in tree.iter():
        assert len(x.findall('b:next', NS)) <= 1
        if x.get('type') in ('lexical_variable_get', 'lexical_variable_set'):
            name = x.find('b:field[@name="VAR"]', NS).text
            if name.startswith('global '):
                assert name[7:] in names
        for m in x.findall('b:mutation', NS):
            if m.get('instance_name'):
                assert components[m.get('instance_name')] == m.get('component_type')
            if x.get('type', '').startswith('procedures_call'):
                assert m.get('name') in procedures
            if x.get('type') == 'component_event':
                key = m.get('instance_name'), m.get('event_name')
                assert key not in events
                events.add(key)
    assert ('OperatorUI', 'WebViewStringChange') in events
    assert ('NativeEmergency', 'Click') in events
    assert ('ForegroundClock', 'Timer') in events
    assert not any(e[1] in ('OnPause', 'OnResume') for e in events)
    for c, kind in components.items():
        if kind == 'Web':
            assert (c, 'GotText') in events and (c, 'TimedOut') in events
    with zipfile.ZipFile(OUT / 'TOTET_AGV_MIT_V3_4.aia') as z:
        for name in z.namelist():
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            assert (OUT / 'source' / name).read_bytes() == z.read(name)
        assert z.read('assets/coordinates.js') == (HERE / 'assets/coordinates.js').read_bytes()
        assert 'main=appinventor.ai_nhomtote.TOTET_AGV_MIT_V3_4.Screen1' in z.read('youngandroidproject/project.properties').decode()


def test_native_startup_never_requests_auth_acquire_arm_or_motion(native):
    native.event('Screen1', 'Initialize')
    native.time = 10000
    native.event('ForegroundClock', 'Timer')
    assert native.homes == 1 and not native.sent
    assert 'TotetNative.tick(0' in native.js[-1]


def test_native_tinydb_two_way_allowlist_no_pin_or_token(native):
    native.message(type='storage', api='http://example.invalid:8765', theme='light', pin='FORBIDDEN', token='FORBIDDEN')
    assert json.loads(native.stored['preferences']) == {'api': 'http://example.invalid:8765', 'theme': 'light'}
    native.message(type='restore')
    assert 'TotetNative.restore(' in native.js[-1] and 'light' in native.js[-1]
    assert 'FORBIDDEN' not in ''.join(native.js) and native.g['request'] == {}


def test_native_url_and_token_dispatch_and_callback_real_blocks(native):
    native.message(type='configure', base='http://example.invalid:8765')
    web_request(native)
    assert native.sent == [('WebStatus', 'http://example.invalid:8765/api/v1/status?v34=2-9', None)]
    assert native.props['WebStatus', 'RequestHeaders'][1] == ['X-AGV-Token', 'SYNTHETIC_TEST_TOKEN']
    native.event('WebStatus', 'GotText', url=native.sent[-1][1], responseCode=200, responseContent='{"ros_ready":false}')
    assert 'TotetNative.response(' in native.js[-1] and 'ros_ready' in native.js[-1]
    native.event('WebStatus', 'TimedOut', url=native.sent[-1][1])
    assert 'TotetNative.failure(' in native.js[-1]


def test_native_foreground_trip_owner_fence_blocks_nonzero(native):
    web_request(native, 'motion')
    assert not native.sent
    native.g.update(ownershipRisk=True, lastTick=1000)
    web_request(native, 'motion')
    assert native.sent[-1][2]['linear'] == .1
    count = len(native.sent)
    native.time = 1300
    web_request(native, 'motion')
    assert len(native.sent) == count
    native.time = 1000
    web_request(native, 'motion', trip=99)
    assert len(native.sent) == count
    # ZERO never waits for foreground permission.
    web_request(native, 'zero')
    assert native.sent[-1][2] == {'linear': 0, 'angular': 0}


def test_native_emergency_before_pin_and_queued_old_motion_rejected(native):
    native.g.update(ownershipRisk=True, lastTick=1000)
    old_trip = native.g['nativeTrip']
    native.event('NativeEmergency', 'Click')
    assert native.sent[-1][0] == 'WebEmergency' and '/stop?' in native.sent[-1][1]
    assert native.sent[-1][2] == {} and not native.g['ownershipRisk']
    count = len(native.sent)
    web_request(native, 'motion', trip=old_trip)
    assert len(native.sent) == count
    assert 'TotetNative.emergency(' in ''.join(native.js)


@pytest.mark.parametrize('owned', [False, True])
def test_native_clock_gap_and_back_cannot_stop_a_new_foreign_owner(native, owned):
    native.g.update(ownershipRisk=owned, lastTick=1000)
    native.time = 1400
    native.event('ForegroundClock', 'Timer')
    assert native.g['nativeTrip'] == 1
    # Even ownershipRisk=True may be stale after the 500ms lease. Only explicit
    # NativeEmergency may POST anonymous STOP; interruption uses JS bound release.
    assert not native.sent
    assert 'TotetNative.tick(1' in native.js[-1]
    native.g['ownershipRisk'] = owned
    native.event('Screen1', 'BackPressed')
    assert not native.sent
    assert 'TotetNative.interrupt(' in ''.join(native.js)


def test_contract_routes_match_current_source_and_readonly_runtime():
    sys.path.insert(0, str(HERE))
    import build_v34
    routes = set()
    for name in ('agv_mobile_api.py', 'mit_sessions.py'):
        tree = ast.parse((ROOT / 'mobile_app/backend' / name).read_text())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ('get', 'post') and n.args and isinstance(n.args[0], ast.Constant):
                routes.add(n.args[0].value)
    assert set(build_v34.ROUTES.values()) <= routes
    runtime = json.loads((OUT / 'evidence/readonly_intake.json').read_text())['data']['/openapi.json']['paths']
    for channel, route in build_v34.ROUTES.items():
        assert route in runtime
        assert ('get' if channel in ('status', 'state', 'caps', 'meta') else 'post') in runtime[route]
    models = json.loads((OUT / 'evidence/readonly_intake.json').read_text())['data']['/openapi.json']['components']['schemas']
    assert models['ConnectionRequest']['properties']['action']['enum'] == ['open', 'ping', 'close']
    assert 'WEB_MAPPING_010_V1' in models['WebAuthorityRequest']['properties']['command_profile']['enum']
    assert {'connection_id', 'command_epoch', 'sequence', 'linear', 'angular', 'ttl_ms'} <= set(models['TeleopRequest']['properties'])


def test_no_production_or_previous_aia_mutation():
    before = json.loads((OUT / 'evidence/protected_before.json').read_text())
    changed = [name for name, sha in before.items() if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != sha]
    assert not changed
