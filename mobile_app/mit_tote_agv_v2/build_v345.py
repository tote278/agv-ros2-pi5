#!/usr/bin/env python3
"""App-only V3.4.5 P0 lifecycle fix, using preserved V2/V3 MIT schema helpers.

No backend import, ROS, build server upload, secret, or previous artifact mutation.
Assets live in releases/v3_4_5/source/assets; SCM/BKY are reproducible output.
"""
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import build_native_v31 as b

h = b.h
T, N, B, G, S, C, I, M = b.T, b.N, b.B, b.G, b.S, b.C, b.I, b.M
cg, cs, eq, both = b.cg, b.cs, b.eq, b.both
HERE = Path(__file__).resolve().parent
OUT = HERE / 'releases/v3_4_5'
SOURCE = OUT / 'source'
NAME = 'TOTET_AGV_MIT_V3_4_5'
DEFAULT_API = 'http://100.109.41.107:8765'
NS = 'https://developers.google.com/blockly/xml'
ROUTES = {
    'status': '/api/v1/status', 'state': '/api/v1/control/state',
    'caps': '/api/v1/control/capabilities', 'auth': '/api/v1/control/session',
    'logout': '/api/v1/control/session/logout', 'link': '/api/v1/control/connection',
    'close': '/api/v1/control/connection', 'authority': '/api/v1/control/web_authority',
    'release': '/api/v1/control/web_authority', 'arm': '/api/v1/control/arm',
    'motion': '/api/v1/teleop', 'zero': '/api/v1/teleop', 'stop': '/api/v1/stop',
    'meta': '/api/v1/map/meta',
}
WEBS = {key: 'Web' + key.title() for key in ROUTES}


def request(key, fallback=None):
    return b.get(G('request'), key, fallback)


def encode(value):
    return M('WebStatus', 'Web', 'JsonObjectEncode', (value,))


def emit(name, *args):
    pieces = [T('if(window.TotetNative){TotetNative.' + name + '(')]
    for index, arg in enumerate(args):
        if index:
            pieces.append(T(','))
        pieces.append(encode(arg))
    pieces.append(T(');}'))
    return M('OperatorUI', 'WebViewer', 'RunJavaScript', (h.join(*pieces),))


def native_request(channel):
    web = WEBS[channel]
    get = channel in ('status', 'state', 'caps', 'meta')
    steps = [cs(web, 'Web', 'Url', h.join(G('apiBase'), T(ROUTES[channel] + '?v34='), request('nonce'))),
             cs(web, 'Web', 'RequestHeaders', b.v.L(
                 b.v.L(T('Content-Type'), T('application/json')),
                 b.v.L(T('X-AGV-Token'), request('token')))),
             M(web, 'Web', 'Get') if get else M(web, 'Web', 'PostText', (request('body'),))]
    if channel == 'close':
        # Native owns the heartbeat sequence; close must be newer than every ping.
        body = M('WebStatus', 'Web', 'JsonTextDecodeWithDictionaries', (request('body'),))
        steps = [S('closeBody', body), I(eq(b.get(G('closeBody'), 'connection_id'), G('hbConnection')), C([
            S('hbEnabled', B(False)), S('hbSequence', b.add(G('hbSequence'), N(1))),
            S('closeBody', b.v.D(action=T('close'), connection_id=G('hbConnection'), sequence=G('hbSequence'))),
        ]))] + steps[:-1] + [M(web, 'Web', 'PostText', (encode(G('closeBody')),)), S('closeBody', b.v.D())]
    if channel == 'motion':
        now = M('ForegroundClock', 'Clock', 'SystemTime')
        steps.insert(0, emit('dispatch', request('url'), now, G('lastTick'), G('nativeTrip'), G('inputGeneration')))
        recent = both(b.gt(N(230), b.sub(now, request('issuedAt', N(0)))),
                      b.gt(b.add(b.sub(now, request('issuedAt', N(0))), N(1)), N(0)))
        guard = both(both(recent, eq(request('inputGeneration', N(-1)), G('inputGeneration'))),
                     both(eq(request('nativeTrip', N(-1)), G('nativeTrip')),
                     both(G('ownershipRisk'), both(b.gt(N(230), b.sub(M('ForegroundClock', 'Clock', 'SystemTime'), G('lastTick'))),
                                                   b.gt(G('lastTick'), N(0))))))
        return I(guard, C(steps), emit('failure', request('url'), T('Native foreground/trip gate đã chặn vận tốc')))
    if channel in ('release', 'close'):
        kinds = h.logic(eq(request('releaseKind'), T('operator')), 'OR',
                        h.logic(eq(request('releaseKind'), T('exit')), 'OR', eq(request('releaseKind'), T('fault'))))
        intent = both(kinds, both(b.ne(request('releaseTrigger'), T('')), b.ne(request('releaseCaller'), T(''))))
        trace = emit('releaseTrace', b.v.D(caller=request('releaseCaller'), trigger=request('releaseTrigger'),
            kind=request('releaseKind'), channel=T(channel), nativeTrip=G('nativeTrip'),
            connection_id=request('connectionId'), generation=G('inputGeneration'),
            phase=request('phase'), at_ms=M('ForegroundClock', 'Clock', 'SystemTime')))
        return I(intent, C([trace] + steps), emit('failure', request('url'), T('RELEASE thiếu caller/trigger/intent; native đã chặn')))
    return C(steps)


def build():
    h.counter = 90000
    components = [h.component('AppRoot', 'VerticalArrangement', 34001, version=4,
                  Width='-2', Height='-2', BackgroundColor='&HFF0B1220', children=[
                    h.component('OperatorUI', 'WebViewer', 34002, version=10, HomeUrl='http://localhost/index.html',
                      Width='-2', Height='-2', FollowLinks='False', UsesLocation='False',
                      PromptforPermission='False', IgnoreSslErrors='False'),
                    h.button('NativeEmergency', 34003, '■  DỪNG KHẨN CẤP', bg='&HFFCB3047', color='&HFFFFFFFF',
                             height=54, size=15),
                  ])]
    for index, (channel, web) in enumerate(WEBS.items()):
        components.append(h.component(web, 'Web', 34100 + index, version=8,
                          Timeout='350' if channel in ('link', 'motion') else '1200' if channel in ('state', 'status') else '4000'))
    components.extend([
        h.component('WebHeartbeat', 'Web', 34204, version=8, Timeout='350'),
        h.component('WebEmergency', 'Web', 34201, version=8, Timeout='4000'),
        h.component('TinyDB1', 'TinyDB', 34202, version=2, Namespace='TOTET_AGV_MIT_V3_4'),
        h.component('ForegroundClock', 'Clock', 34203, version=4, TimerInterval='100',
                    TimerEnabled='True', TimerAlwaysFires='False'),
    ])
    scm = {'authURL': ['ai2.appinventor.mit.edu'], 'YaVersion': '233', 'Source': 'Form', 'Properties': {
        '$Name': 'Screen1', '$Type': 'Form', '$Version': '31', 'Uuid': '0',
        'AppName': 'TOTET AGV', 'Title': 'TOTET AGV · V3.4.5', 'TitleVisible': 'False',
        'ShowStatusBar': 'False', 'ActionBar': 'False', 'Sizing': 'Responsive', 'ScreenOrientation': 'portrait',
        'Scrollable': 'False', 'BackgroundColor': '&HFF0B1220', 'Theme': 'AppTheme',
        'PrimaryColor': '&HFF2563DB', 'PrimaryColorDark': '&HFF0B1220', 'AccentColor': '&HFF2563DB',
        '$Components': components}}
    blocks = []
    for index, (name, value) in enumerate([
        ('request', b.v.D()), ('apiBase', T(DEFAULT_API)), ('nativeTrip', N(0)),
        ('ownershipRisk', B(False)), ('lastTick', N(0)), ('inputGeneration', N(0)),
        ('hbEnabled', B(False)), ('hbConnection', T('')), ('hbToken', T('')), ('hbProofUntil', N(0)),
        ('hbSequence', N(0)), ('hbLastSent', N(0)), ('hbBusy', B(False)),
        ('hbUrl', T('')), ('hbRequestConnection', T('')), ('closeBody', b.v.D()), ('tripTrigger', T('UNCLASSIFIED_NATIVE_INTERRUPT')),
    ]):
        blocks.append(h.block('global_declaration', h.field('NAME', name) + h.val('VALUE', value), x=20, y=index * 100))

    def proc(name, body):
        h.PROC_ARGS[name] = ()
        blocks.append(h.proc(name, body, x=400, y=len(blocks) * 90))

    def call(name):
        return h.call(name)

    def event(inst, typ, name, body):
        blocks.append(h.event(inst, typ, name, body, 1300, len(blocks) * 90))

    proc('NativeStop', C([
        cs('WebEmergency', 'Web', 'Url', h.join(G('apiBase'), T('/api/v1/stop?v34=native'))),
        cs('WebEmergency', 'Web', 'RequestHeaders', b.v.L(b.v.L(T('Content-Type'), T('application/json')))),
        M('WebEmergency', 'Web', 'PostText', (T('{}'),)),
    ]))
    # A cached ownership flag may outlive the HTTP lease after suspension. Never
    # send anonymous STOP here: a different Web/Pi owner could already be driving.
    # Fence queued motion, then let JS ZERO/release its token-bound connection;
    # if JS/OS is unavailable, the unchanged server deadman/lease must expire.
    proc('Trip', C([S('nativeTrip', b.add(G('nativeTrip'), N(1))),
                   S('ownershipRisk', B(False)), S('hbEnabled', B(False)), S('hbToken', T('')), emit('interrupt', G('tripTrigger'), G('nativeTrip'))]))
    now = M('ForegroundClock', 'Clock', 'SystemTime')
    proc('PauseInput', C([S('nativeTrip', b.add(G('nativeTrip'), N(1))),
                          emit('pause', G('nativeTrip'), now)]))
    native_expiry = I(both(G('hbEnabled'), b.gt(now, G('hbProofUntil'))), C([
        S('nativeTrip', b.add(G('nativeTrip'), N(1))), S('ownershipRisk', B(False)),
        S('hbEnabled', B(False)), S('hbToken', T('')),
        emit('heartbeatExpired', G('hbConnection'), G('nativeTrip'), now),
    ]))
    heartbeat_send = I(both(G('hbEnabled'), both(eq(G('hbBusy'), B(False)),
        b.gt(b.sub(now, G('hbLastSent')), N(149)))), C([
        S('hbSequence', b.add(G('hbSequence'), N(1))), S('hbLastSent', now),
        S('hbRequestConnection', G('hbConnection')), S('hbBusy', B(True)),
        S('hbUrl', h.join(G('apiBase'), T('/api/v1/control/connection?v341hb='), G('hbConnection'), T('-'), G('hbSequence'))),
        cs('WebHeartbeat', 'Web', 'Url', G('hbUrl')),
        cs('WebHeartbeat', 'Web', 'RequestHeaders', b.v.L(b.v.L(T('Content-Type'), T('application/json')), b.v.L(T('X-AGV-Token'), G('hbToken')))),
        M('WebHeartbeat', 'Web', 'PostText', (encode(b.v.D(action=T('ping'), connection_id=G('hbConnection'), sequence=G('hbSequence'))),)),
    ]))
    proc('Heartbeat', C([native_expiry, heartbeat_send]))
    heartbeat_reply = C([S('hbBusy', B(False)),
        I(both(G('hbEnabled'), both(eq(G('hbRequestConnection'), G('hbConnection')),
          both(eq(h.local_get('responseCode', event=True), N(200)), b.gt(b.add(G('hbLastSent'), N(501)), now)))),
          I(eq(b.get(M('WebStatus', 'Web', 'JsonTextDecodeWithDictionaries', (h.local_get('responseContent', event=True),)), 'connection_id'), G('hbConnection')),
            # Native transport silence is measured from actual ACK receipt.
            # JS motion permission keeps the stricter send-time proof separately.
            S('hbProofUntil', b.add(now, N(500))))),
        emit('heartbeat', G('hbRequestConnection'), h.local_get('responseCode', event=True),
             h.local_get('responseContent', event=True), G('hbLastSent'))])
    event('WebHeartbeat', 'Web', 'GotText', I(eq(h.local_get('url', event=True), G('hbUrl')), heartbeat_reply))
    heartbeat_failure = C([S('hbBusy', B(False)),
        emit('heartbeat', G('hbRequestConnection'), N(0), T('{}'), G('hbLastSent'))])
    event('WebHeartbeat', 'Web', 'TimedOut', I(eq(h.local_get('url', event=True), G('hbUrl')), heartbeat_failure))
    heartbeat_configure = I(eq(request('base'), G('apiBase')), I(request('enabled', B(False)), C([
        I(b.ne(request('connection'), G('hbConnection')), C([S('hbSequence', N(0)), S('hbProofUntil', b.add(now, N(500)))])),
        S('hbConnection', request('connection')), S('hbToken', request('token')),
        S('hbEnabled', B(True)), S('hbLastSent', N(0)),
    ]), I(eq(request('connection'), G('hbConnection')), C([S('hbEnabled', B(False)), S('hbToken', T(''))]))))
    branch = emit('failure', request('url'), T('Kênh HTTP không được hỗ trợ'))
    for channel in reversed(ROUTES):
        branch = I(eq(request('channel'), T(channel)), native_request(channel), branch)
    proc('APIRequest', I(eq(request('base'), G('apiBase')), branch,
                        emit('failure', request('url'), T('API đã đổi; request cũ bị loại'))))
    # Store an allowlist of two non-secret settings; never serialize a request/token/PIN into TinyDB.
    prefs = b.v.D(api=request('api'), theme=request('theme'))
    storage = M('TinyDB1', 'TinyDB', 'StoreValue', (T('preferences'), encode(prefs)))
    restore = emit('restore', M('TinyDB1', 'TinyDB', 'GetValue', (T('preferences'), T('{}'))))
    handler = I(eq(request('type'), T('restore')), restore,
                I(eq(request('type'), T('storage')), storage,
                  I(eq(request('type'), T('configure')), S('apiBase', request('base')),
                    I(eq(request('type'), T('ownership')), S('ownershipRisk', request('value', B(False))),
                      I(eq(request('type'), T('request')), call('APIRequest'))))))
    handler = I(eq(request('type'), T('heartbeat')), heartbeat_configure,
                I(eq(request('type'), T('inputFence')), I(b.gt(request('generation', N(0)), G('inputGeneration')), S('inputGeneration', request('generation', N(0)))), handler))
    event('OperatorUI', 'WebViewer', 'WebViewStringChange', C([
        S('request', M('WebStatus', 'Web', 'JsonTextDecodeWithDictionaries', (h.local_get('value', event=True),))),
        handler, S('request', b.v.D()),
    ]))
    for web in WEBS.values():
        event(web, 'Web', 'GotText', emit('response', h.local_get('url', event=True),
              h.local_get('responseCode', event=True), h.local_get('responseContent', event=True),
              now, G('lastTick')))
        event(web, 'Web', 'TimedOut', emit('failure', h.local_get('url', event=True), T('Native HTTP timeout')))
    now = M('ForegroundClock', 'Clock', 'SystemTime')
    event('ForegroundClock', 'Clock', 'Timer', C([
        I(both(b.gt(G('lastTick'), N(0)), b.gt(b.sub(now, G('lastTick')), N(260))), call('PauseInput')),
        S('lastTick', now), call('Heartbeat'), emit('tick', G('nativeTrip'), now),
    ]))
    # Native STOP never depends on PIN, JavaScript success, or remembered ownership.
    event('NativeEmergency', 'Button', 'Click', C([
        S('nativeTrip', b.add(G('nativeTrip'), N(1))), S('ownershipRisk', B(False)), S('hbEnabled', B(False)), S('hbToken', T('')),
        call('NativeStop'), emit('emergency'),
    ]))
    event('WebEmergency', 'Web', 'GotText', emit('nativeStopReply', h.local_get('responseCode', event=True)))
    event('WebEmergency', 'Web', 'TimedOut', emit('nativeStopReply', N(0)))
    event('Screen1', 'Form', 'Initialize', M('OperatorUI', 'WebViewer', 'GoHome'))
    event('Screen1', 'Form', 'BackPressed', C([S('tripTrigger', T('BACK_PRESSED')), call('Trip'), emit('back')]))
    def component_ref(inst):
        return h.block('component_component_block', h.mutation(f'component_type="Web" instance_name="{inst}"') + h.field('COMPONENT_SELECTOR', inst))
    error_handler = C([S('tripTrigger', T('NATIVE_RUNTIME_ERROR')), call('Trip'), emit('nativeError')])
    for web in reversed(list(WEBS.values())):
        error_handler = I(eq(h.local_get('component', event=True), component_ref(web)),
            emit('failure', cg(web, 'Web', 'Url'), h.local_get('message', event=True)), error_handler)
    error_handler = I(eq(h.local_get('component', event=True), component_ref('WebHeartbeat')), heartbeat_failure, error_handler)
    event('Screen1', 'Form', 'ErrorOccurred', error_handler)
    tree = ET.fromstring('<xml xmlns="' + NS + '">' + ''.join(blocks) + '<yacodeblocks ya-version="233" language-version="36"/></xml>')
    for index, node in enumerate(tree.iter()):
        node.tag = '{' + NS + '}' + node.tag.split('}')[-1]
        if node.tag.endswith('}block'):
            node.set('id', 'v34_' + str(index))
    ET.register_namespace('', NS)
    package = SOURCE / 'src/appinventor/ai_nhomtote' / NAME
    package.mkdir(parents=True, exist_ok=True)
    (package / 'Screen1.scm').write_text('#|\n$JSON\n' + json.dumps(scm, ensure_ascii=False, indent=2) + '\n|#\n')
    (package / 'Screen1.bky').write_text(ET.tostring(tree, encoding='unicode') + '\n')
    project = SOURCE / 'youngandroidproject'
    project.mkdir(exist_ok=True)
    (project / 'project.properties').write_text(f'main=appinventor.ai_nhomtote.{NAME}.Screen1\nname={NAME}\nassets=../assets\nsource=../src\nbuild=../build\nversioncode=345\nversionname=3.4.5\nuseslocation=False\nandroidminsdk=21\nactionbar=false\nsizing=Responsive\nshowlistsasjson=True\ntheme=AppTheme\n')
    shutil.copyfile(HERE / 'assets/coordinates.js', SOURCE / 'assets/coordinates.js')
    archive = OUT / (NAME + '.aia')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(SOURCE.rglob('*')):
            if p.is_file():
                info = zipfile.ZipInfo(p.relative_to(SOURCE).as_posix(), (2026, 10, 22, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, p.read_bytes())
    print(archive)
    print('sha256=' + hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == '__main__':
    build()
