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
    global BASE
    parser=argparse.ArgumentParser();parser.add_argument('--production-readonly',action='store_true');args=parser.parse_args()
    live=args.production_readonly
    if live:
        BASE='http://127.0.0.1:8765'
        assert json.load(urllib.request.urlopen(BASE+'/api/v1/health'))['mock'] is False
    else:
        assert json.load(urllib.request.urlopen(BASE+'/__fixture/info'))['no_ros_runtime']
        urllib.request.urlopen(urllib.request.Request(BASE+'/__fixture/state',data=json.dumps({'on':True,'map':True,'nav':True}).encode(),headers={'Content-Type':'application/json'})).read()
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
                if live:
                    call('Network.setBlockedURLs',{'urls':[BASE+'/api/v1/'+p for p in ('teleop','stop','nav/goal','nav/cancel','localization/initial_pose','maps/load','maps/upload','control/session')]})
                call('Page.navigate',{'url':BASE+'/control'})
                deadline=time.monotonic()+10
                while evaluate('document.getElementById("connection")?.textContent')!='CONNECTED':
                    if time.monotonic()>deadline:raise AssertionError('No fixture websocket')
                    time.sleep(.15)
                results=[]
                for width,height in [(1920,1080),(1440,900),(1366,768),(390,844),(412,915)]:
                    call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':width<500})
                    time.sleep(.3)
                    d=evaluate('''(()=>{const c=document.getElementById('mapCanvas').getBoundingClientRect(),s=document.getElementById('emergency').getBoundingClientRect();return {overflow:document.documentElement.scrollWidth>innerWidth,stop_visible:s.left>=0&&s.right<=innerWidth&&s.top>=0&&s.bottom<=innerHeight,map_height:c.height,theme:document.body.dataset.theme}})()''')
                    assert not d['overflow'] and d['stop_visible'] and d['map_height']>=250,d
                    results.append({'width':width,'height':height,**d,'result':'PASS'})
                    image=call('Page.captureScreenshot',{'format':'png'})
                    (OUT/f'{"live_" if live else ""}{width}x{height}.png').write_bytes(base64.b64decode(image['data']))
                evaluate('document.getElementById("mapMode").value="goal";document.getElementById("mapMode").dispatchEvent(new Event("change"));')
                rect=evaluate('(()=>{const r=document.getElementById("mapCanvas").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()')
                def mouse(kind,x,y):call('Input.dispatchMouseEvent',{'type':kind,'x':x,'y':y,'button':'left','clickCount':1})
                mouse('mousePressed',rect['x'],rect['y']);mouse('mouseReleased',rect['x'],rect['y']);time.sleep(.1)
                xy=evaluate('[Number(document.getElementById("goalX").value),Number(document.getElementById("goalY").value)]')
                assert all(isinstance(v,(float,int)) for v in xy)
                # Drag indicates yaw; destination stays at the down point.
                mouse('mousePressed',rect['x'],rect['y']);mouse('mouseMoved',rect['x']+30,rect['y']);mouse('mouseReleased',rect['x']+30,rect['y']);time.sleep(.1)
                target=evaluate('[Number(document.getElementById("goalX").value),Number(document.getElementById("goalY").value),Number(document.getElementById("goalYaw").value)]')
                assert target[:2]==xy and abs(target[2])<.01,target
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
                assert not dangerous,dangerous
                report={'viewport_tests':results,'javascript_errors':exceptions,'click_does_not_send_goal':'PASS','drag_yaw_keeps_target_xy':'PASS','no_pose_when_tf_absent':'PASS','production_commands_sent':'NONE','fixture_control_posts_only':True,'selected_click_xy':xy}
                report['lost_navigation_telemetry']='NOT INJECTED' if live else 'PASS: UNKNOWN, no stopped claim'
                if live:
                    assert all(r['method']=='GET' for r in requests),requests
                    report['mode']='PRODUCTION_GET_ONLY';report['fixture_control_posts_only']=False
                    report['no_pose_when_tf_absent']='NOT FORCED ON PRODUCTION; verified on fixture'
                (OUT/('live_browser_report.json' if live else 'browser_report.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
        finally:
            process.terminate();process.wait(timeout=10)


if __name__=='__main__':main()
