"""LIVE_ROS dashboard acceptance. GET/WebSocket monitoring only, commands blocked."""
import json,time,tempfile,subprocess,urllib.request,base64
from pathlib import Path
from websockets.sync.client import connect
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent/'browser_live_reviewed';OUT.mkdir(exist_ok=True)
CHROME=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
BASE='http://127.0.0.1:8765'
assert json.load(urllib.request.urlopen(BASE+'/api/v1/health'))['mock'] is False
with tempfile.TemporaryDirectory(prefix='totet-live-readonly-') as profile:
    process=subprocess.Popen([str(CHROME),'--no-sandbox','--disable-gpu','--disable-background-networking','--remote-debugging-port=0',f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        portfile=Path(profile)/'DevToolsActivePort';end=time.monotonic()+10
        while not portfile.exists():
            assert time.monotonic()<end,'Chrome startup timeout';time.sleep(.05)
        port=portfile.read_text().splitlines()[0];targets=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list'))
        with connect(targets[0]['webSocketDebuggerUrl'],max_size=12_000_000) as ws:
            sequence=0;requests=[];exceptions=[]
            def call(method,params=None):
                global sequence
                sequence+=1;ident=sequence;ws.send(json.dumps({'id':ident,'method':method,'params':params or {}}))
                while True:
                    v=json.loads(ws.recv(timeout=10))
                    if v.get('method')=='Runtime.exceptionThrown':exceptions.append(v['params'])
                    if v.get('method')=='Network.requestWillBeSent':requests.append(v['params']['request'])
                    if v.get('id')==ident:
                        if 'error' in v:raise RuntimeError(v['error'])
                        return v.get('result',{})
            def evaluate(code):
                v=call('Runtime.evaluate',{'expression':code,'returnByValue':True,'awaitPromise':True})
                assert not v.get('exceptionDetails'),v
                return v.get('result',{}).get('value')
            call('Page.enable');call('Runtime.enable');call('Network.enable')
            call('Network.setBlockedURLs',{'urls':[BASE+'/api/v1/'+s for s in ('teleop*','stop*','nav/*','localization/*','control/*','maps/load*','maps/upload*','mapping/*')]})
            call('Page.navigate',{'url':BASE+'/control'})
            end=time.monotonic()+12
            while evaluate('document.getElementById("connection")?.textContent')!='CONNECTED':
                assert time.monotonic()<end,'WebSocket not connected';time.sleep(.1)
            layouts=[]
            for width,height in [(1366,768),(390,844)]:
                call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':width<500});time.sleep(.3)
                layout=evaluate('(()=>{const c=document.getElementById("mapCanvas").getBoundingClientRect();return {overflow:document.documentElement.scrollWidth>innerWidth,map_height:c.height,source:document.getElementById("commandSourceState").textContent,select_disabled:document.getElementById("selectCommandSource").disabled,body:document.body.innerText.slice(0,1200)}})()')
                assert not layout['overflow'] and layout['map_height']>=250 and layout['select_disabled'],layout
                shot=call('Page.captureScreenshot',{'format':'png'});(OUT/f'{width}x{height}.png').write_bytes(base64.b64decode(shot['data']))
                layouts.append({'width':width,'height':height,'result':'PASS',**layout})
            assert evaluate('document.getElementById("controlConditions").innerText.includes("NOT_REQUIRED_IN_MAPPING")')
            assert evaluate('document.getElementById("armControl").disabled')
            assert evaluate('[...document.querySelectorAll("[data-drive]")].every(b=>b.disabled && b.title.length>0)')
            state=json.load(urllib.request.urlopen(BASE+'/api/v1/status'));meta=json.load(urllib.request.urlopen(BASE+'/api/v1/map/meta'))
            assert meta.get('available') and meta.get('source')=='live'
            assert state['pose']['available'] and state['pose']['source']=='TF map->base_link'
            assert state['rates']['scan_filtered_hz']>1 and state['safety_available']
            assert not exceptions and not [r for r in requests if r.get('method')=='POST']
            result={'data_mode':'LIVE_ROS','layouts':layouts,'javascript_exceptions':exceptions,'post_requests':[],
                    'map':{k:meta.get(k) for k in ('width','height','resolution','source','revision')},
                    'pose':state['pose'],'scan_filtered_hz':state['rates']['scan_filtered_hz'],'safety_stop':state['safety_stop']}
            (OUT/'results.json').write_text(json.dumps(result,indent=2));print('LIVE browser desktop/mobile PASS; live map/scan/TF/safety; POST count0')
    finally:process.terminate();process.wait(timeout=5)
