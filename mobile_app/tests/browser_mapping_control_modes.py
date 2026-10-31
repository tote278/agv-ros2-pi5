"""SYNTHETIC_TEST_ONLY browser fixture. Loopback, no ROS, serial or motor calls."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace as NS
import uvicorn
from websockets.sync.client import connect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from agv_mobile_api import create_app,ControlAuth,MockBridge

ROOT=Path(__file__).resolve().parents[2]
CHROME=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
OUT=ROOT/'logs/web_control_modes_20261016/browser'


def main():
    ControlAuth._stored_pin=lambda _:None
    app=create_app(mock=False,start_runtime=False);r=app.state.runtime
    r.bridge=MockBridge(r.map_cache)  # Synthetic transport with real live-mode Web/API gates.
    r.auth.pin_env='TOTET_BROWSER_TEST_ONLY_PIN';os.environ[r.auth.pin_env]='SYNTHETIC_TEST_ONLY'
    r.ensure_saved_map=lambda:None
    r.config['safety']['live_commands_enabled']=False
    r.arm_gate=lambda *_:{'ready':False,'reasons':['SYNTHETIC_TEST_ONLY: ARM denied']}
    snapshot=r.bridge.snapshot
    r.bridge.snapshot=lambda:{**snapshot(),'mode':'MAPPING'}
    r.start=lambda:(_ for _ in ()).throw(AssertionError('No ROS/runtime'))
    selection={'phase':'IDLE','active_source':None,'armed':False,'healthy':False,'available':True,
               'key_available':True,'generation':'a'*32,'reason':'SYNTHETIC_TEST_ONLY'}
    operations=[]
    r.bridge.command_mux=NS(snapshot=lambda:dict(selection),stop=lambda:selection.update(phase='STOPPED',active_source=None))
    deny_next=[False]
    def choose(source):
        if deny_next[0]:deny_next[0]=False;return False,'SYNTHETIC_TEST_ONLY: denied transport'
        operations.append(source);selection.update(phase='SELECTED' if source else 'STOPPED',active_source=source)
        return True,'SYNTHETIC_TEST_ONLY: STOP before selection; no hardware authority'
    r.bridge.select_command_source=choose
    now=time.time();sec=int(now)
    header=NS(frame_id='map',stamp=NS(sec=sec,nanosec=int((now-sec)*1e9)))
    pose=NS(position=NS(x=0.,y=0.,z=0.),orientation=NS(x=0.,y=0.,z=0.,w=1.))
    r.map_cache.update_grid(NS(header=header,info=NS(width=30,height=20,resolution=.1,origin=pose),data=[0]*600))
    r.bridge.visual_snapshot=lambda **_: {'scan':{'frame':'map','points':[[.5,.2],[.7,.1]],
        'source_topic':'/scan_filtered','timestamp':time.time(),'age_sec':0.},'global_path':{'points':[]},'local_path':{'points':[]}}
    sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen(128)
    port=sock.getsockname()[1];base=f'http://127.0.0.1:{port}'
    server=uvicorn.Server(uvicorn.Config(app,log_level='error',lifespan='off'))
    thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
    OUT.mkdir(parents=True,exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix='totet-mux-browser-') as profile:
            chrome=subprocess.Popen([str(CHROME),'--no-sandbox','--disable-gpu','--disable-background-networking',
                '--remote-debugging-port=0',f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                deadline=time.monotonic()+10;portfile=Path(profile)/'DevToolsActivePort'
                while not portfile.exists():
                    if time.monotonic()>deadline:raise RuntimeError('Chromium startup timeout')
                    time.sleep(.05)
                cport=portfile.read_text().splitlines()[0]
                target=json.load(urllib.request.urlopen(f'http://127.0.0.1:{cport}/json/list'))[0]
                with connect(target['webSocketDebuggerUrl'],max_size=10_000_000) as ws:
                    seq=0;exceptions=[];requests=[]
                    def call(method,params=None):
                        nonlocal seq
                        seq+=1;ident=seq;ws.send(json.dumps(dict(id=ident,method=method,params=params or {})))
                        while True:
                            v=json.loads(ws.recv(timeout=10))
                            if v.get('method')=='Runtime.exceptionThrown':exceptions.append(v['params'])
                            if v.get('method')=='Network.requestWillBeSent':requests.append(v['params']['request'])
                            if v.get('id')==ident:
                                if 'error' in v:raise RuntimeError(v['error'])
                                return v.get('result',{})
                    def evaluate(code):
                        v=call('Runtime.evaluate',dict(expression=code,returnByValue=True,awaitPromise=True))
                        if v.get('exceptionDetails'):raise AssertionError(v['exceptionDetails'])
                        return v.get('result',{}).get('value')
                    def until(code):
                        deadline=time.monotonic()+8
                        while not evaluate(code):
                            if time.monotonic()>deadline:raise AssertionError(code)
                            time.sleep(.05)
                    call('Page.enable');call('Runtime.enable');call('Network.enable')
                    call('Page.navigate',{'url':base+'/control'})
                    until('document.getElementById("connection")?.textContent==="CONNECTED"')
                    assert evaluate('document.getElementById("selectCommandSource").disabled')
                    assert not operations
                    # Synthetic PIN session only. No /arm, /teleop or Goal requests.
                    evaluate('document.getElementById("pin").value="SYNTHETIC_TEST_ONLY";document.getElementById("login").click()')
                    until('!document.getElementById("selectCommandSource").disabled')
                    assert evaluate('document.getElementById("armControl").disabled')
                    until('document.getElementById("controlConditions")?.innerText.includes("NOT_REQUIRED_IN_MAPPING")')
                    assert evaluate('[...document.querySelectorAll("[data-drive]")].every(b=>b.disabled && b.title.length>0)')
                    assert evaluate('document.getElementById("localizationProgress").textContent.includes("NOT_REQUIRED_IN_MAPPING")')
                    evaluate('document.getElementById("commandSource").value="WEB";document.getElementById("selectCommandSource").click()')
                    until('document.getElementById("commandSourceState").textContent.includes("WEB")')
                    evaluate('document.getElementById("commandSource").value="KEYBOARD";document.getElementById("selectCommandSource").click()')
                    until('document.getElementById("commandSourceState").textContent.includes("KEYBOARD")')
                    results=[]
                    for width,height in [(1366,768),(390,844)]:
                        call('Emulation.setDeviceMetricsOverride',dict(width=width,height=height,deviceScaleFactor=1,mobile=width<500))
                        time.sleep(.25)
                        layout=evaluate('(()=>{const c=document.getElementById("mapCanvas").getBoundingClientRect();return {overflow:document.documentElement.scrollWidth>innerWidth,map_height:c.height,source_options:[...document.getElementById("commandSource").options].map(x=>x.value)}})()')
                        assert not layout['overflow'] and layout['map_height']>=250,layout
                        assert layout['source_options']==['','WEB','KEYBOARD','NAV2']
                        shot=call('Page.captureScreenshot',{'format':'png'})
                        import base64
                        (OUT/f'{width}x{height}.png').write_bytes(base64.b64decode(shot['data']))
                        results.append(dict(width=width,height=height,result='PASS',**layout))
                    evaluate('document.getElementById("commandSource").value="";document.getElementById("selectCommandSource").click()')
                    until('document.getElementById("commandSourceState").textContent.includes("STOPPED")')
                    assert operations==['WEB','KEYBOARD',None],operations
                    # A transport error is not a PIN failure; display HTTP/code/hint.
                    deny_next[0]=True
                    evaluate('document.getElementById("commandSource").value="WEB";document.getElementById("selectCommandSource").click()')
                    until('document.getElementById("commandMessage").textContent.includes("HTTP 409") && document.getElementById("commandMessage").textContent.includes("SOURCE_TRANSPORT_UNAVAILABLE")')
                    assert not evaluate('document.getElementById("selectCommandSource").disabled')
                    # Force an actual fixture WebSocket reconnect. Lease must STOP, PIN stays valid.
                    for connection in list(server.server_state.connections):
                        if 'websocket' in type(connection).__name__.lower():connection.transport.close()
                    time.sleep(1.8)
                    until('document.getElementById("connection").textContent==="CONNECTED" && !document.getElementById("selectCommandSource").disabled')
                    assert len([q for q in requests if q.get('method')=='POST' and q['url'].endswith('/control/session')])==1
                    assert evaluate('document.getElementById("armControl").disabled')
                    assert operations==['WEB','KEYBOARD',None]
                    forbidden=[q for q in requests if q.get('method')=='POST' and any(x in q['url'] for x in ('/arm','/teleop','/nav/goal','/initial_pose'))]
                    assert not forbidden and not exceptions,(forbidden,exceptions)
                    result=dict(data_mode='SYNTHETIC_TEST_ONLY',no_ros=True,results=results,operations=operations,
                                javascript_exceptions=exceptions,forbidden_command_requests=forbidden)
                    (OUT/'results.json').write_text(json.dumps(result,indent=2))
                    print(json.dumps(result))
            finally:chrome.terminate();chrome.wait(timeout=5)
    finally:server.should_exit=True;thread.join(timeout=5);sock.close()


if __name__=='__main__':main()
