#!/usr/bin/env python3
"""Chromium shipped UI <-> generated BKY interpreter <-> ASGI HTTP_APP.

One real 100ms native-clock thread keeps heartbeat running while the renderer is
blocked. Synthetic ROS/approval/ARM only. No production POST or Android claim.
"""
import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import os
import json
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from urllib.request import urlopen
import pytest
import websockets
from browser_test import CDP,CHROME
from test_v343_bridge import Rig,OUT

SHIM=r'''
window.__bridgeMessages=[];
window.AppInventor={setWebViewString(raw){__bridgeMessages.push(JSON.parse(raw));}};
let pumpBusy=false;
setInterval(async()=>{
 if(pumpBusy)return;pumpBusy=true;
 try{const messages=__bridgeMessages.splice(0);const reply=await fetch('/_test_native',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({messages})});
 for(const script of await reply.json())(0,eval)(script);
 }finally{pumpBusy=false;}
},20);
'''

class BrowserRig(Rig):
    def __init__(self,monkeypatch):
        self.scripts=[];super().__init__(monkeypatch)
        self.lock=threading.RLock();self.origin=time.monotonic()
        self.errors=[];self.done=threading.Event()
    def rpc(self,script='null'):
        self.scripts.append(script)
    def update_time(self):
        self.now=1000+int((time.monotonic()-self.origin)*1000)
        self.n.time=int(time.time()*1000)
    def clock(self):
        while not self.done.wait(.1):
            try:
                with self.lock:
                    self.update_time()
                    if self.r.web_manual:
                        import mit_sessions
                        mit_sessions.advance_web(self.r)
                    import mit_sessions
                    mit_sessions.expire_http_connections(self.r)
                    self.n.event('ForegroundClock','Timer');self.flush()
            except Exception as e:self.errors.append(repr(e));self.done.set()

async def run(base,port,r):
    tab=None
    for _ in range(100):
        try:tab=next(t for t in json.loads(urlopen(f'http://127.0.0.1:{port}/json',timeout=1).read()) if t['type']=='page');break
        except Exception:await asyncio.sleep(.05)
    assert tab
    checks=[]
    async with websockets.connect(tab['webSocketDebuggerUrl'],max_size=20_000_000) as ws:
        cdp=CDP(ws)
        await cdp.call('Runtime.enable');await cdp.call('Page.enable');await cdp.call('Network.enable')
        await cdp.call('Network.setBlockedURLs',{'urls':['*://100.*/*','*://192.168.*/*','*://10.*/*','*://127.0.0.1:8765/*']})
        # Test-only bridge HTTP is local; shipped CSP stays unchanged in AIA.
        await cdp.call('Page.setBypassCSP',{'enabled':True})
        await cdp.call('Page.addScriptToEvaluateOnNewDocument',{'source':SHIM})
        await cdp.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
        async def js(s):return await cdp.js(s)
        async def wait(s):
            for _ in range(80):
                if await js(s):return
                await asyncio.sleep(.05)
            raise AssertionError((s,await js('JSON.stringify({message:TotetApp.controller.message,conn:TotetApp.controller.connection,ready:TotetApp.controller.canDrive(),state:TotetApp.controller.state,channels:[...TotetApp.controller.channels.keys()],diag:TotetApp.controller.diagnostics.slice(-5)})')))
        async def check(name,expr):
            if not await js(expr):
                snapshot=await js('({message:TotetApp.controller.message,held:TotetApp.controller.held,online:TotetApp.controller.online,connection:TotetApp.controller.connection,state:TotetApp.controller.state,diagnostics:TotetApp.controller.diagnostics})')
                (OUT/'evidence/browser_failure.json').write_text(json.dumps({'check':name,'client':snapshot,'events':r.events,'native_errors':r.errors},ensure_ascii=False,indent=2))
                raise AssertionError((name,snapshot["message"],"see evidence/browser_failure.json"))
            checks.append(name);print('PASS',name,flush=True)
        async def down(direction):
            await wait('TotetApp.controller.canDrive()&&!TotetApp.controller.channels.has("zero")&&!TotetApp.controller.channels.has("motion")')
            x,y=await js(f'''(()=>{{const e=document.querySelector('[data-dir="{direction}"]');e.scrollIntoView({{block:'center'}});const b=e.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2];}})()''')
            await cdp.call('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
        async def up():await cdp.call('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});await asyncio.sleep(.12)
        await cdp.call('Page.navigate',{'url':base+'/index.html'})
        await wait('!!window.TotetApp&&TotetApp.nativeReady')
        await js('document.getElementById("heroConnect").click()');await wait('TotetApp.controller.online')
        await js('TotetApp.controller.setTab("settings")')
        await wait('!document.getElementById("login").disabled')
        await js('document.getElementById("pin").value="SYNTHETIC_PIN";document.getElementById("login").click()')
        await wait('!!TotetApp.controller.token')
        await js('TotetApp.controller.setTab("drive")');await wait('!document.getElementById("acquire").disabled')
        await js('document.getElementById("acquire").click()');await wait('TotetApp.controller.isOwned()&&!TotetApp.controller.acquiring')
        await js('document.getElementById("physicalCheck").click()');await wait('!document.getElementById("arm").disabled')
        await js('document.getElementById("arm").click()');await wait('TotetApp.controller.canDrive()')
        await check('one explicit acquire/ARM through actual generated Blocks and HTTP_APP','TotetApp.controller.isOwned()&&TotetApp.controller.state.armed')
        await check('P0 ARM remains disabled once this server owner is armed','document.getElementById("arm").disabled&&TotetApp.controller.arm()===false')
        await down('forward');await asyncio.sleep(.15)
        await js('window.dispatchEvent(new Event("blur"))');await asyncio.sleep(.2)
        await check('P0 visible WebViewer blur stops input without releasing owner/ARM','TotetApp.controller.connection!==""&&TotetApp.controller.state.armed&&TotetApp.controller.held===null')
        assert r.output==[0.,0.]
        await up()  # End the real CDP contact before a deliberate new touch.
        await js('window.dispatchEvent(new Event("focus"))');await wait('TotetApp.controller.canDrive()')
        await down('forward');await asyncio.sleep(2)
        await check('A forward hold 2s keeps same owner/ARM and emits repeated native motion','TotetApp.controller.held==="forward"&&TotetApp.controller.canDrive()')
        await up();await check('TouchUp ZERO preserves owner and ARM','TotetApp.controller.held===null&&TotetApp.controller.canDrive()')
        assert r.output==[0.,0.]
        await down('left');await asyncio.sleep(.2);await up();await down('forward');await asyncio.sleep(.2);await up()
        for i in range(30):await down('left' if i%2 else 'forward');await asyncio.sleep(.11);await up()
        await check('B 30 real Chromium touch press/release cycles in one session','TotetApp.controller.canDrive()&&TotetApp.controller.held===null')
        assert sum(w['web']=='WebArm' for w in r.wire)==1
        assert sum((w['body'] or {}).get('action')=='acquire' for w in r.wire)==1
        await down('forward');await asyncio.sleep(.15)
        await cdp.call('Input.dispatchTouchEvent',{'type':'touchCancel','touchPoints':[]});await asyncio.sleep(.15)
        await check('PointerCancel is ZERO without RELEASE/ARM loss','TotetApp.controller.canDrive()&&TotetApp.controller.held===null')
        # Renderer is truly blocked for 800ms. Native Blocks clock/HTTP continue.
        await js('const until=performance.now()+800;while(performance.now()<until){}')
        await asyncio.sleep(.35)
        await check('C 800ms render stall retains native HTTP_APP heartbeat, no old input replay','TotetApp.controller.connection!==""&&TotetApp.controller.canDrive()&&TotetApp.controller.held===null')
        assert not any((w['body'] or {}).get('action')=='release' for w in r.wire)
        await down('forward');await asyncio.sleep(.15)
        with r.lock:r.hold_motion=True
        # Timeout starts when the next motion is issued, not when injection is
        # enabled between requests. Wait for the actual pause; deterministic
        # controller/native tests separately assert the unchanged budgets.
        await wait('TotetApp.controller.held===null')
        await check('C delayed HTTP motion pauses input but keeps API online/owner','TotetApp.controller.held===null&&TotetApp.controller.online&&TotetApp.controller.connection!==""')
        with r.lock:
            r.hold_motion=False
            for old in r.delayed:
                web,url,body=old;code,data=r.exchange(*old)
                r.n.event(web,'GotText',url=url,responseCode=code,responseContent=json.dumps(data))
            r.delayed.clear();r.flush()
        await up();await wait('TotetApp.controller.canDrive()')
        await check('late HTTP motion response after newer ZERO does not revoke','TotetApp.controller.canDrive()&&!TotetApp.controller.held')
        # HTTP link is still live while telemetry is temporarily stale.
        await js('TotetApp.controller.statusAt=performance.now()-1600;TotetApp.render()')
        await check('stale telemetry badge is not false DISCONNECTED','document.getElementById("httpBadge").textContent.includes("CHỜ TELEMETRY")')
        await js('TotetNative.emergency()');await asyncio.sleep(.3)
        await check('G explicit STOP locks and never replays','!TotetApp.controller.connection&&!TotetApp.controller.held&&!TotetApp.controller.canDrive()')
        assert not r.errors,r.errors
        assert not cdp.errors,cdp.errors
        (OUT/'evidence/browser_native_results.json').write_text(json.dumps({'checks':checks,'count':len(checks),
            'scope':'Chromium real DOM + generated Blocks interpreter + ASGI HTTP_APP; synthetic approval/ROS; NOT_ANDROID',
            'robot_post':'NONE','clock':'single real 100ms Python scheduler executing shipped BKY, NOT MIT Android Clock runtime'},ensure_ascii=False,indent=2)+'\n')
        (OUT/'evidence/browser_native_trace.json').write_text(json.dumps(r.artifact(),ensure_ascii=False,indent=2)+'\n')

def main():
    with pytest.MonkeyPatch.context() as patch:
        r=BrowserRig(patch)
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                assert self.path=='/_test_native'
                data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                with r.lock:
                    r.update_time()
                    for message in data['messages']:r.n.message(**message)
                    r.flush();scripts=r.scripts[:];r.scripts.clear()
                raw=json.dumps(scripts).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=os.environ.get('V343_ASSETS',str(OUT/'source/assets'))))
        threading.Thread(target=server.serve_forever,daemon=True).start();threading.Thread(target=r.clock,daemon=True).start()
        with tempfile.TemporaryDirectory(prefix='totet-v343-') as profile:
            log=open(OUT/'evidence/chromium_native.log','w')
            browser=subprocess.Popen([str(CHROME),'--no-sandbox','--headless','--disable-gpu','--disable-background-networking',
                '--remote-debugging-port=0','--remote-allow-origins=*','--user-data-dir='+profile,'about:blank'],stdout=log,stderr=log)
            try:
                match=None
                for _ in range(200):
                    match=re.search(r'DevTools listening on ws://127.0.0.1:(\d+)/',(OUT/'evidence/chromium_native.log').read_text())
                    if match:break
                    time.sleep(.05)
                assert match
                asyncio.run(run(f'http://127.0.0.1:{server.server_port}',int(match[1]),r))
            finally:
                browser.terminate();browser.wait(timeout=10);log.close();r.done.set();server.shutdown();r.close()

if __name__=='__main__':main()
