"""Chromium CDP acceptance against the NO_ROS fixture on loopback only."""
import base64
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request

from websockets.sync.client import connect

CHROME=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
OUT=Path(__file__).resolve().parents[1]/'test_reports/navigation_web_20261010'
BASE='http://127.0.0.1:18766'


def main():
    global BASE,OUT
    parser=argparse.ArgumentParser();parser.add_argument('--production-readonly',action='store_true')
    parser.add_argument('--pose-workflow',action='store_true');parser.add_argument('--arm-workflow',action='store_true');parser.add_argument('--output',type=Path);args=parser.parse_args()
    if args.output:OUT=args.output
    if args.pose_workflow and args.arm_workflow:raise RuntimeError('Run isolated pose and ARM workflows separately')
    live=args.production_readonly
    if (args.pose_workflow or args.arm_workflow) and live:raise RuntimeError('Command requests must ONLY use the no-ROS fixture')
    if live:
        BASE='http://127.0.0.1:8765'
        assert json.load(urllib.request.urlopen(BASE+'/api/v1/health'))['mock'] is False
    else:
        assert json.load(urllib.request.urlopen(BASE+'/__fixture/info'))['no_ros_runtime']
        urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/reset',data=b'{}',headers={'Content-Type':'application/json'})).read()
        urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=json.dumps({'on':True,'map':True,'nav':True,'silent':False,'arm_delay':0,'safety_unknown':False}).encode(),headers={'Content-Type':'application/json'})).read()
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='totet-browser-') as profile:
        process=subprocess.Popen([str(CHROME),'--no-sandbox','--disable-gpu','--remote-debugging-port=0',f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            portfile=Path(profile)/'DevToolsActivePort'
            deadline=time.monotonic()+10
            while not portfile.exists():
                if time.monotonic()>deadline:raise RuntimeError('Chromium did not start')
                time.sleep(.1)
            port=portfile.read_text().splitlines()[0]
            targets=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list'))
            while not targets:
                if time.monotonic()>deadline:raise RuntimeError('No browser target')
                time.sleep(.1)
                targets=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list'))
            with connect(targets[0]['webSocketDebuggerUrl'],max_size=10_000_000) as ws:
                counter=0;exceptions=[];requests=[]
                def call(method,params=None):
                    nonlocal counter
                    counter+=1;ident=counter;ws.send(json.dumps({'id':ident,'method':method,'params':params or {}}))
                    while True:
                        m=json.loads(ws.recv(timeout=10))
                        if m.get('method')=='Runtime.exceptionThrown':exceptions.append(m['params'])
                        if m.get('method')=='Network.requestWillBeSent':requests.append(m['params']['request'])
                        if m.get('id')==ident:
                            if 'error' in m:raise RuntimeError(m['error'])
                            return m.get('result',{})
                def evaluate(code):
                    result=call('Runtime.evaluate',{'expression':code,'returnByValue':True,'awaitPromise':True})
                    if result.get('exceptionDetails'):raise AssertionError(result['exceptionDetails'])
                    return result.get('result',{}).get('value')
                call('Page.enable');call('Runtime.enable');call('Network.enable')
                if args.arm_workflow:
                    call('Page.addScriptToEvaluateOnNewDocument',{'source':'window.__testSockets=[];const W=window.WebSocket;window.WebSocket=class extends W{constructor(...a){super(...a);window.__testSockets.push(this)}};'})
                if live:
                    call('Network.setBlockedURLs',{'urls':[BASE+'/api/v1/'+p for p in ('teleop','stop','nav/goal','nav/cancel','localization/initial_pose','maps/load','maps/upload','control/session','control/arm','control/sequence/*')]})
                call('Page.navigate',{'url':BASE+'/control'})
                deadline=time.monotonic()+10
                while evaluate('document.getElementById("connection")?.textContent')!='CONNECTED':
                    if time.monotonic()>deadline:raise AssertionError('No fixture websocket')
                    time.sleep(.15)
                results=[]
                for width,height in [(1920,1080),(1440,900),(1366,768),(390,844),(412,915)]:
                    call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1.25,'mobile':width<500})
                    time.sleep(.3)
                    d=evaluate('''(()=>{const c=document.getElementById('mapCanvas').getBoundingClientRect(),s=document.getElementById('emergency').getBoundingClientRect();return {overflow:document.documentElement.scrollWidth>innerWidth,stop_visible:s.left>=0&&s.right<=innerWidth&&s.top>=0&&s.bottom<=innerHeight,map_height:c.height,theme:document.body.dataset.theme}})()''')
                    assert not d['overflow'] and d['stop_visible'] and d['map_height']>=250,d
                    if width<500:
                        toolbar=evaluate('(()=>{const t=document.querySelector(".map-toolbar").getBoundingClientRect(),buttons=[...document.querySelectorAll(".map-toolbar button")].map(b=>b.getBoundingClientRect());return {min_height:Math.min(...buttons.map(b=>b.height)),clipped:buttons.some(b=>b.top<t.top-1||b.bottom>t.bottom+1)}})()')
                        assert toolbar['min_height']>=44 and not toolbar['clipped'],toolbar
                        d['toolbar_touch_targets']='PASS'
                    results.append({'width':width,'height':height,**d,'result':'PASS'})
                    if not live:
                        # Preview must appear BEFORE release; dragging updates yaw
                        # without HTTP commands, including fractional DPR/layouts.
                        evaluate('document.getElementById("mapMode").value="goal";document.getElementById("mapMode").dispatchEvent(new Event("change"));')
                        r=evaluate('(()=>{const r=document.getElementById("mapCanvas").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()')
                        call('Input.dispatchMouseEvent',{'type':'mousePressed','x':r['x'],'y':r['y'],'button':'left','clickCount':1})
                        time.sleep(.05)
                        assert evaluate('document.getElementById("mapCanvas").dataset.previewKind')=='goal'
                        call('Input.dispatchMouseEvent',{'type':'mouseMoved','x':r['x']+40,'y':r['y']-4,'button':'left','buttons':1})
                        time.sleep(.05)
                        yaw=evaluate('Number(document.getElementById("goalYaw").value)')
                        assert abs(yaw-5.7105931375)<1e-6,yaw
                        call('Input.dispatchMouseEvent',{'type':'mouseReleased','x':r['x']+40,'y':r['y']-4,'button':'left','clickCount':1})
                        import math
                        for angle in (0,5,-5,45,-45,90,-90,180,-180):
                            a=math.radians(angle);x=r['x']+40*math.cos(a);y=r['y']-40*math.sin(a)
                            call('Input.dispatchMouseEvent',{'type':'mousePressed','x':r['x'],'y':r['y'],'button':'left','clickCount':1})
                            call('Input.dispatchMouseEvent',{'type':'mouseMoved','x':x,'y':y,'button':'left','buttons':1})
                            actual=evaluate('Number(document.getElementById("goalYaw").value)')
                            # CDP PointerEvent coordinates are float32; tolerance
                            # is 0.002 degree, not a physical sensor accuracy claim.
                            assert abs((actual-angle+180)%360-180)<.002,(angle,actual)
                            call('Input.dispatchMouseEvent',{'type':'mouseReleased','x':x,'y':y,'button':'left','clickCount':1})
                        assert '100.0 cm' in evaluate('document.getElementById("ultrasonicStatus").textContent')
                        before=evaluate('document.getElementById("mapCanvas").width')
                        evaluate('document.getElementById("mapCanvas").style.display="none"');time.sleep(.06)
                        assert evaluate('document.getElementById("mapCanvas").width')==before
                        evaluate('document.getElementById("mapCanvas").style.display=""');time.sleep(.06)
                        for button in ('engineeringView','operatorView','fitMap'):
                            evaluate(f'document.getElementById("{button}").click()');time.sleep(.08)
                            assert evaluate('document.getElementById("mapCanvas").width>0 && document.getElementById("mapCanvas").dataset.mapAvailable==="true"')
                        evaluate('document.getElementById("mapMode").value="pan";document.getElementById("mapMode").dispatchEvent(new Event("change"));')
                    image=call('Page.captureScreenshot',{'format':'png'})
                    (OUT/f'{"live_" if live else ""}{width}x{height}.png').write_bytes(base64.b64decode(image['data']))
                def mouse(kind,x,y):call('Input.dispatchMouseEvent',{'type':kind,'x':x,'y':y,'button':'left','clickCount':1})
                map_available=evaluate('document.getElementById("mapCanvas").dataset.mapAvailable')=='true'
                if not live:assert map_available,'Fixture map not displayed'
                xy=None
                if map_available:
                    evaluate('document.getElementById("mapMode").value="goal";document.getElementById("mapMode").dispatchEvent(new Event("change"));')
                    rect=evaluate('(()=>{const r=document.getElementById("mapCanvas").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()')
                    mouse('mousePressed',rect['x'],rect['y']);mouse('mouseReleased',rect['x'],rect['y']);time.sleep(.1)
                    xy=evaluate('[Number(document.getElementById("goalX").value),Number(document.getElementById("goalY").value)]')
                    assert all(isinstance(v,(float,int)) for v in xy)
                    # Drag indicates yaw; destination stays at the down point.
                    mouse('mousePressed',rect['x'],rect['y']);mouse('mouseMoved',rect['x']+30,rect['y']);mouse('mouseReleased',rect['x']+30,rect['y']);time.sleep(.1)
                    target=evaluate('[Number(document.getElementById("goalX").value),Number(document.getElementById("goalY").value),Number(document.getElementById("goalYaw").value)]')
                    assert target[:2]==xy and abs(target[2])<.01,target
                workflow={}
                if args.pose_workflow:
                    def fixture_state(values):
                        return json.load(urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=json.dumps(values).encode(),headers={'Content-Type':'application/json'})))
                    def field(name):return evaluate(f'Number(document.getElementById("{name}").value)')
                    def canvas_center():return evaluate('(()=>{const r=document.getElementById("mapCanvas").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()')
                    def click(x,y):mouse('mousePressed',x,y);mouse('mouseReleased',x,y);time.sleep(.08)
                    def mode(value):evaluate(f'document.getElementById("mapMode").value="{value}";document.getElementById("mapMode").dispatchEvent(new Event("change"))');time.sleep(.1)
                    fixture_state({'nav':False,'localization_active':True,'pose_confirmed':False,'goal_active':False})
                    time.sleep(.8)
                    assert evaluate('document.getElementById("mapCanvas").dataset.realRobot')=='false'
                    assert evaluate('document.getElementById("robotLivePose").textContent')=='X — m · Y — m · Yaw —°'
                    evaluate('document.getElementById("previewInitial").click()');time.sleep(.2)
                    assert evaluate('document.getElementById("mapMode").value')=='initial'
                    assert evaluate('document.getElementById("initialPanel").hidden') is False
                    assert evaluate('document.getElementById("mapCanvas").dataset.previewKind')=='none'
                    rect=canvas_center();click(rect['x'],rect['y'])
                    anchor=(field('initialX'),field('initialY'))
                    assert evaluate('document.getElementById("mapCanvas").dataset.previewKind')=='initial_pose'
                    assert evaluate('document.getElementById("previewGoal").disabled') is True
                    assert json.load(urllib.request.urlopen(BASE+'/__fixture/info'))['initial_messages']==0
                    # Second click sets heading only, preserving the selected position.
                    click(rect['x'],rect['y']-35)
                    assert (field('initialX'),field('initialY'))==anchor and abs(field('initialYaw')-90)<.01
                    workflow['initial_single_and_second_click']='PASS'
                    mode('goal');assert evaluate('document.getElementById("mapCanvas").dataset.previewKind')=='none'
                    click(rect['x'],rect['y']);assert evaluate('document.getElementById("mapCanvas").dataset.previewKind')=='goal'
                    mode('initial');assert evaluate('document.getElementById("mapCanvas").dataset.previewKind')=='none'
                    mouse('mousePressed',rect['x'],rect['y']);mouse('mouseMoved',rect['x']+35,rect['y']);mouse('mouseReleased',rect['x']+35,rect['y']);time.sleep(.1)
                    assert (field('initialX'),field('initialY'))==anchor and abs(field('initialYaw'))<.01
                    workflow['initial_drag_and_exclusive_modes']='PASS'
                    # Authenticate ONLY against the loopback fixture, never the Pi API.
                    evaluate('document.getElementById("pin").value="fixture-only-pin";document.getElementById("login").click()')
                    time.sleep(.3)
                    evaluate('document.getElementById("reviewInitial").click()');time.sleep(.5)
                    assert 'VỊ TRÍ DỰ KIẾN' in evaluate('document.getElementById("previewText").textContent'),evaluate('[document.getElementById("commandMessage").textContent,document.getElementById("previewText").textContent]')
                    assert 'P1' not in evaluate('document.getElementById("previewText").textContent')
                    assert not evaluate('document.getElementById("confirmPreview").disabled')
                    assert json.load(urllib.request.urlopen(BASE+'/__fixture/info'))['initial_messages']==0
                    image=call('Page.captureScreenshot',{'format':'png'})
                    (OUT/'initial_preview_mobile.png').write_bytes(base64.b64decode(image['data']))
                    evaluate('document.getElementById("confirmPreview").click()');time.sleep(.3)
                    assert evaluate('document.getElementById("confirmation").open')
                    assert json.load(urllib.request.urlopen(BASE+'/__fixture/info'))['initial_messages']==0
                    evaluate('document.getElementById("executeConfirmed").click();document.getElementById("executeConfirmed").click()');time.sleep(.4)
                    assert json.load(urllib.request.urlopen(BASE+'/__fixture/info'))['initial_messages']==1
                    assert evaluate('document.getElementById("mapCanvas").dataset.realRobot')=='false'
                    progress=evaluate('document.getElementById("localizationProgress").textContent').lower()
                    assert 'chờ' in progress or 'chưa nhận' in progress,progress
                    assert not any('/nav/readiness' in r['url'] for r in requests), 'Initial pose must not invoke Nav2 goal gate'
                    workflow['initial_publish_confirmation_no_fake_convergence']='PASS'
                    fixture_state({'tf_before_amcl':True});time.sleep(.35)
                    assert evaluate('document.getElementById("mapCanvas").dataset.realRobot')=='true'
                    assert 'ĐỊNH VỊ ĐANG KIỂM TRA' in evaluate('document.getElementById("robotLiveTF").textContent')
                    assert 'LOCALIZING' in evaluate('document.getElementById("localizationProgress").textContent')
                    assert evaluate('document.getElementById("confirmPreview").disabled')
                    packet_to_draw=evaluate('Number(document.getElementById("mapCanvas").dataset.localizationDrawMs)')
                    assert 0<=packet_to_draw<250,packet_to_draw
                    workflow['fresh_tf_before_amcl_draw_ms']=packet_to_draw
                    workflow['amcl_pending_does_not_block_render_or_unlock_goal']='PASS'
                    workflow['latency_browser']=evaluate('document.getElementById("localizationLatency").textContent')
                    fixture_state({'pose_confirmed':True});time.sleep(.8)
                    assert evaluate('document.getElementById("mapCanvas").dataset.realRobot')=='true'
                    assert 'VALID' in evaluate('document.getElementById("robotLiveTF").textContent')
                    workflow['actual_amcl_fixture_and_tf_required']='PASS'
                    trace=json.load(urllib.request.urlopen(BASE+'/api/v1/status'))['localization_timing']
                    assert all(k in trace['elapsed_ms'] for k in ('T2_RECEIVED','T3_PUBLISHED','T4_AMCL','T5_TF','T6_LOCALIZED'))
                    assert 'T8_NAV_READY' not in trace['elapsed_ms']  # controller lifecycle OFF.
                    workflow['server_latency_fixture']=trace
                    evaluate('for(const key of ["scan","costmaps"]){const b=document.querySelector(`[data-layer-button="${key}"]`);if(b.getAttribute("aria-pressed")!=="true")b.click()}document.getElementById("laserBrightness").value=95;document.getElementById("laserSize").value="medium";document.getElementById("laserContrast").checked=true;')
                    time.sleep(.3)
                    laser=evaluate('({...document.getElementById("mapCanvas").dataset})')
                    assert float(laser['laserCount'])>0 and float(laser['laserOpacity'])==.95
                    assert laser['laserColor']=='#00e5ff' and 2<=float(laser['laserSize'])<=6,laser
                    workflow['laser_visible_over_costmaps']='PASS'
                    evaluate('document.getElementById("laserSize").value="large";document.getElementById("laserBrightness").value=70;document.getElementById("laserContrast").checked=false');time.sleep(.15)
                    adjusted=evaluate('({...document.getElementById("mapCanvas").dataset})')
                    assert float(adjusted['laserSize'])>float(laser['laserSize']) and float(adjusted['laserOpacity'])==.7
                    assert adjusted['laserColor']=='#ff872c'
                    workflow['laser_size_brightness_contrast']='PASS'
                    evaluate('document.querySelector("[data-layer-button=scan]").click()');time.sleep(.15)
                    assert evaluate('document.getElementById("mapCanvas").dataset.laserCount')=='0'
                    assert evaluate('[...document.querySelectorAll("[data-layer-check=scan]")].every(i=>!i.checked)')
                    evaluate('document.querySelector("[data-layer-check=scan]").click()');time.sleep(.2)
                    assert evaluate('document.querySelector("[data-layer-button=scan]").getAttribute("aria-pressed")')=='true'
                    fixture_state({'stale_scan':True});time.sleep(.3)
                    assert evaluate('document.getElementById("mapCanvas").dataset.laserCount')=='0'
                    fixture_state({'stale_scan':False});time.sleep(.3)
                    assert int(evaluate('document.getElementById("mapCanvas").dataset.laserCount'))>0
                    workflow['laser_toggle_sync_and_stale_points_removed']='PASS'
                    evaluate('document.getElementById("laserSize").value="medium";document.getElementById("laserBrightness").value=95;document.getElementById("laserContrast").checked=true')
                    for yaw in (90,-90,180,-180):
                        fixture_state({'pose_yaw':yaw});time.sleep(.6)
                        assert abs(field('initialYaw'))<.01  # Real yaw never overwrites preview fields.
                        assert f'{yaw:.1f}°' in evaluate('document.getElementById("robotLivePose").textContent')
                    workflow['live_yaw_chassis']='PASS'
                    # Pinch never selects a goal or an initial pose.
                    mode('pan');rect=canvas_center()
                    view_before=evaluate('JSON.parse(document.getElementById("mapCanvas").dataset.view)')
                    points=[{'x':rect['x']-30,'y':rect['y'],'id':1},{'x':rect['x']+30,'y':rect['y'],'id':2}]
                    call('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':points})
                    call('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':rect['x']-55,'y':rect['y'],'id':1},{'x':rect['x']+55,'y':rect['y'],'id':2}]})
                    call('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});time.sleep(.2)
                    view_after=evaluate('JSON.parse(document.getElementById("mapCanvas").dataset.view)')
                    assert view_after['scale']>view_before['scale']*1.2,(view_before,view_after)
                    assert evaluate('document.getElementById("mapCanvas").dataset.previewKind')=='none'
                    evaluate('document.getElementById("fitMap").click()');time.sleep(.2)
                    fitted=evaluate('JSON.parse(document.getElementById("mapCanvas").dataset.view)')
                    assert abs(fitted['scale']-view_before['scale'])<.01
                    workflow['mobile_pinch_and_fit']='PASS'
                    image=call('Page.captureScreenshot',{'format':'png'})
                    (OUT/'amcl_chassis_mobile.png').write_bytes(base64.b64decode(image['data']))
                    fixture_state({'pose_confirmed':False,'nav':False,'tf_before_amcl':False});time.sleep(.6)
                    assert evaluate('document.getElementById("mapCanvas").dataset.realRobot')=='false'
                    assert evaluate('document.getElementById("confirmPreview").disabled')
                    workflow['tf_loss_goal_locked']='PASS'
                    call('Page.reload');time.sleep(.8)
                    assert json.load(urllib.request.urlopen(BASE+'/__fixture/info'))['initial_messages']==1
                    workflow['refresh_never_republishes_initial_pose']='PASS'
                    fixture_state({'localization_active':False,'pose_yaw':0.})
                arm_workflow={}
                if args.arm_workflow:
                    def info():return json.load(urllib.request.urlopen(BASE+'/__fixture/info'))
                    def until(expression):
                        deadline=time.monotonic()+5
                        while not evaluate(expression):
                            if time.monotonic()>deadline:raise AssertionError((expression,evaluate('[document.getElementById("confirmationBlockers").textContent,document.getElementById("commandMessage").textContent]')))
                            time.sleep(.1)
                    evaluate('document.getElementById("pin").value="fixture-only-pin";document.getElementById("login").click()')
                    time.sleep(.5)
                    evaluate('document.getElementById("mapMode").value="goal";document.getElementById("mapMode").dispatchEvent(new Event("change"));document.getElementById("goalX").value=.5;document.getElementById("goalY").value=.5;document.getElementById("goalYaw").value=90;document.getElementById("previewGoal").click()')
                    until('!document.getElementById("confirmPreview").disabled')
                    evaluate('document.getElementById("confirmPreview").click()');time.sleep(.4)
                    assert evaluate('document.getElementById("confirmation").open')
                    assert evaluate('document.getElementById("executeConfirmed").disabled')
                    assert 'ARM' in evaluate('document.getElementById("confirmationBlockers").textContent')
                    assert info()['goal_messages']==0 and not info()['armed']
                    arm_workflow['modal_explains_unarmed']='PASS'
                    evaluate('document.getElementById("dialogPhysicalCheck").checked=true;document.getElementById("dialogArm").click()')
                    until('!document.getElementById("executeConfirmed").disabled')
                    assert info()['armed'] and info()['goal_messages']==0
                    arm_workflow['pin_arm_readiness_enables_confirmation_no_motion']='PASS'
                    (OUT/'arm_modal_pass.png').write_bytes(base64.b64decode(call('Page.captureScreenshot',{'format':'png'})['data']))
                    evaluate('document.getElementById("executeConfirmed").click()');time.sleep(.5)
                    assert info()['goal_messages']==1
                    assert 'ĐANG ĐIỀU HƯỚNG' in evaluate('document.getElementById("journeyLabel").textContent')
                    arm_workflow['explicit_goal_fixture_only']='PASS'
                    evaluate('document.getElementById("emergency").click()');time.sleep(.5)
                    assert not info()['armed'] and info()['stop_requests']>0
                    arm_workflow['stop_priority_and_latch']='PASS'
                    evaluate('document.getElementById("armPhysicalCheck").checked=true;document.getElementById("armControl").click()');time.sleep(.4)
                    assert info()['armed']
                    evaluate('window.__testSockets.at(-1).close()');time.sleep(1.5)
                    until('document.getElementById("connection").textContent==="CONNECTED"')
                    assert not info()['armed']
                    arm_workflow['reconnect_does_not_arm']='PASS'
                    evaluate('document.getElementById("armControl").click()');time.sleep(.4)
                    assert info()['armed']
                    call('Page.reload');time.sleep(1)
                    assert not info()['armed'] and info()['goal_messages']==1
                    assert 'PIN' in evaluate('document.getElementById("commandLock").textContent')
                    arm_workflow['refresh_does_not_arm_or_resend_goal']='PASS'
                    evaluate('document.getElementById("pin").value="fixture-only-pin";document.getElementById("login").click()');time.sleep(.5)
                    urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=b'{"arm_delay":6}',headers={'Content-Type':'application/json'})).read()
                    evaluate('document.getElementById("armPhysicalCheck").checked=true;document.getElementById("armControl").click()')
                    time.sleep(7)
                    assert not info()['armed'] and info()['goal_messages']==1
                    assert 'CHƯA ARM' in evaluate('document.getElementById("commandLock").textContent')
                    arm_workflow['http_timeout_and_late_arm_never_unlock']='PASS'
                    urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=b'{"arm_delay":0}',headers={'Content-Type':'application/json'})).read()
                # Exercise true absence of TF; UI must remove robot pose.
                if not live:
                    urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=b'{"nav":false}',headers={'Content-Type':'application/json'})).read()
                    time.sleep(1.1)
                    assert 'KHÔNG CÓ' in evaluate('document.getElementById("currentPoseCompact").textContent')
                    urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=b'{"nav":true,"goal_active":true}',headers={'Content-Type':'application/json'})).read()
                    time.sleep(.8)
                    assert 'ĐANG ĐIỀU HƯỚNG' in evaluate('document.getElementById("journeyLabel").textContent')
                    urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=b'{"silent":true}',headers={'Content-Type':'application/json'})).read()
                    time.sleep(3.5)
                    assert 'MẤT QUAN SÁT' in evaluate('document.getElementById("journeyLabel").textContent')
                    assert 'chưa xác nhận robot đã dừng' in evaluate('document.getElementById("journeyMessage").textContent')
                assert not exceptions,exceptions
                dangerous=[r for r in requests if r['method']=='POST' and any(p in r['url'] for p in ('/nav/goal','/initial_pose','/teleop','/stop','/maps/load'))]
                if args.pose_workflow:
                    assert len(dangerous)==1 and '/localization/initial_pose' in dangerous[0]['url'],dangerous
                elif args.arm_workflow:
                    assert sum('/nav/goal' in r['url'] for r in dangerous)==1
                    assert not any('/initial_pose' in r['url'] or '/maps/load' in r['url'] for r in dangerous)
                else:assert not dangerous,dangerous
                report={'viewport_tests':results,'javascript_errors':exceptions,'click_does_not_send_goal':'PASS','drag_yaw_keeps_target_xy':'PASS','no_pose_when_tf_absent':'PASS','production_commands_sent':'NONE','fixture_control_posts_only':True,'selected_click_xy':xy}
                report['lost_navigation_telemetry']='NOT INJECTED' if live else 'PASS: UNKNOWN, no stopped claim'
                if not map_available:
                    report['click_does_not_send_goal']='NOT TESTED: /map unavailable'
                    report['drag_yaw_keeps_target_xy']='NOT TESTED: /map unavailable'
                report['pose_workflow']=workflow
                report['arm_workflow']=arm_workflow
                if not live:report['yaw_angles_immediate_preview_ultrasonic_density_resize']='PASS (5 viewports, 9 angles; fixture only)'
                if workflow:report['mock_initial_messages']=1
                if live:
                    assert all(r['method']=='GET' for r in requests),requests
                    report['mode']='PRODUCTION_GET_ONLY';report['fixture_control_posts_only']=False
                    report['no_pose_when_tf_absent']='NOT FORCED ON PRODUCTION; verified on fixture'
                    report['live_render']=evaluate('({...document.getElementById("mapCanvas").dataset})')
                    report['live_pose_text']=evaluate('document.getElementById("robotLivePose").textContent')
                    report['live_tf_text']=evaluate('document.getElementById("robotLiveTF").textContent')
                (OUT/('live_browser_report.json' if live else 'browser_report.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
        finally:
            process.terminate();process.wait(timeout=10)


if __name__=='__main__':main()
