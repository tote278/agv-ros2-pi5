"""Passive LIVE API browser evidence: no login, source, ARM or motion requests."""
import base64,json,subprocess,tempfile,time,urllib.request
from pathlib import Path
from websockets.sync.client import connect
OUT=Path(__file__).resolve().parent
CHROME=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
deadline=time.monotonic()+15
while True:
    try:
        with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=2) as response:
            if response.status==200:break
    except (OSError,TimeoutError):
        if time.monotonic()>deadline:raise
        time.sleep(.1)
with tempfile.TemporaryDirectory(prefix='totet-sonar-passive-') as profile:
    child=subprocess.Popen([str(CHROME),'--no-sandbox','--disable-gpu','--disable-background-networking','--remote-debugging-port=0',f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        f=Path(profile)/'DevToolsActivePort';deadline=time.monotonic()+10
        while not f.exists():
            if time.monotonic()>deadline:raise RuntimeError('Chromium startup timeout')
            time.sleep(.05)
        port=f.read_text().splitlines()[0]
        target=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list'))[0]
        with connect(target['webSocketDebuggerUrl'],max_size=10_000_000) as ws:
            seq=0;errors=[];requests=[]
            def call(method,params=None):
                global seq
                seq+=1;ident=seq;ws.send(json.dumps({'id':ident,'method':method,'params':params or {}}))
                while True:
                    x=json.loads(ws.recv(timeout=10))
                    if x.get('method')=='Runtime.exceptionThrown':errors.append(x['params'])
                    if x.get('method')=='Network.requestWillBeSent':requests.append(x['params']['request'])
                    if x.get('id')==ident:
                        if 'error' in x:raise RuntimeError(x['error'])
                        return x.get('result',{})
            def ev(js):
                x=call('Runtime.evaluate',{'expression':js,'returnByValue':True,'awaitPromise':True})
                if x.get('exceptionDetails'):raise AssertionError(x['exceptionDetails'])
                return x.get('result',{}).get('value')
            call('Page.enable');call('Runtime.enable');call('Network.enable')
            navigation=call('Page.navigate',{'url':'http://127.0.0.1:8765/control'})
            assert not navigation.get('errorText'),navigation
            deadline=time.monotonic()+12
            while not ev('document.getElementById("ultrasonicNote")?.textContent.includes("GUARD_UNAVAILABLE")'):
                if time.monotonic()>deadline:raise AssertionError('New live sonar diagnostics missing')
                time.sleep(.1)
            results=[]
            for width,height in [(1366,768),(390,844)]:
                call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':width<500})
                time.sleep(.25)
                data=ev('(()=>{return {sonar:document.getElementById("ultrasonicNote").textContent,conditions:document.getElementById("controlConditions").innerText,source_disabled:document.getElementById("selectCommandSource").disabled,source_reason:document.getElementById("selectCommandSource").title,arm_disabled:document.getElementById("armControl").disabled,overflow:document.documentElement.scrollWidth>innerWidth}})()')
                assert 'Hardware commissioning: UNKNOWN' in data['sonar'],data
                assert 'COMMISSIONING_PENDING' not in data['sonar'],data
                assert 'không khóa Web giám sát' in data['sonar'],data
                assert data['arm_disabled'] and not data['overflow'],data
                shot=call('Page.captureScreenshot',{'format':'png'})
                (OUT/f'live_{width}x{height}.png').write_bytes(base64.b64decode(shot['data']))
                results.append({'width':width,'height':height,'result':'PASS',**data})
            assert not errors,errors
            assert not [r for r in requests if r.get('method')=='POST'],requests
            result={'data_mode':'LIVE_API_ROBOT_STACK_OFFLINE','results':results,'javascript_exceptions':errors,'post_requests':0,'physical_validation':False}
            (OUT/'browser_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
            print(json.dumps({'layouts':2,'result':'PASS','javascript_exceptions':len(errors),'post_requests':0}))
    finally:
        child.terminate();child.wait(timeout=5)
