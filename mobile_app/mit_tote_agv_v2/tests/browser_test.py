#!/usr/bin/env python3
"""Chromium CDP tests against local assets plus a native bridge fixture only.

No production API is reachable from this fixture. No ROS is imported.
"""
import asyncio
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
from urllib.request import urlopen

import websockets

HERE=Path(__file__).resolve().parents[1]
CHROME=Path('/home/nhomtote/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell')
OUT=HERE/'validation'
OUT.mkdir(exist_ok=True)


class CDP:
    def __init__(self,ws): self.ws=ws; self.seq=0; self.errors=[]
    async def call(self,method,params=None):
        self.seq+=1; ident=self.seq
        await self.ws.send(json.dumps({'id':ident,'method':method,'params':params or {}}))
        while True:
            message=json.loads(await self.ws.recv())
            if message.get('method')=='Runtime.exceptionThrown': self.errors.append(message['params'])
            if message.get('id')==ident:
                if 'error' in message: raise RuntimeError(message['error'])
                return message.get('result',{})
    async def js(self,expression):
        r=await self.call('Runtime.evaluate',{'expression':expression,'returnByValue':True,'awaitPromise':True})
        if 'exceptionDetails' in r: raise RuntimeError(r['exceptionDetails'])
        return r['result'].get('value')
    async def test(self,name,expression):
        ok=await self.js(expression)
        if not ok:
            print('DEBUG',await self.js("JSON.stringify({command:ToteV2.state.command,detail:document.getElementById('commandDetail').textContent,holding:ToteV2.state.holding,requests:__requests.slice(-8).map(r=>({channel:r.channel,url:r.url})),events:ToteV2.state.events.slice(0,4)})"))
        assert ok,(name,ok)
        print('PASS',name)
        return name


FIXTURE=r'''
window.__requests=[];window.__stored=sessionStorage.getItem('tinydbFixture');window.__fail=false;window.__delayMotion=false;
window.WebSocket=class {constructor(){this.onclose=null;}close(){if(this.onclose)this.onclose();}};
window.AppInventor={setWebViewString(raw){const r=JSON.parse(raw);
 if(r.type==='restore'){setTimeout(()=>ToteNative.restore(window.__stored||'{}'),10);return;}
 if(r.type==='storage'){window.__stored=r.value;sessionStorage.setItem('tinydbFixture',r.value);return;}
 if(r.type!=='request')return;
 window.__requests.push(r);
 if(window.__delayMotion&&r.channel==='motion'){window.__delayed=r;return;}
 const path=new URL(r.url).pathname;let code=200,data={ok:true};
 if(window.__fail){code=0;data={detail:'Mock HTTP timeout'};}
 else if(path.endsWith('/status')){data={...new ToteEngine.Simulator().snapshot(),mock:false,safety_stop:false,backend_id:'TEST_FIXTURE',map_revision:1};}
 else if(path.endsWith('/map/meta')){code=404;data={detail:'No map in fixture'};}
 else if(path.endsWith('/session'))data={ok:true,token:'MOCK_TOKEN'};
 else if(path.endsWith('/preview'))data={valid:true,errors:[],preview_id:'MOCK_PREVIEW',expires_sec:60};
 else if(path.endsWith('/readiness'))data={ready:true,reasons:[]};
 else if(path.endsWith('/goal'))code=202;
 setTimeout(()=>ToteNative.response(r.url,code,JSON.stringify(data)),20);
}};
setInterval(()=>{if(window.ToteNative)ToteNative.tick();},100);
'''


async def run(url,port):
    tab=None
    for _ in range(100):
        try:
            tabs=json.loads(urlopen(f'http://127.0.0.1:{port}/json').read())
            tab=next(t for t in tabs if t['type']=='page');break
        except Exception: await asyncio.sleep(.1)
    assert tab
    checks=[]
    async with websockets.connect(tab['webSocketDebuggerUrl'],max_size=20_000_000) as ws:
        c=CDP(ws)
        await c.call('Runtime.enable'); await c.call('Page.enable')
        await c.call('Page.addScriptToEvaluateOnNewDocument',{'source':FIXTURE})
        await c.call('Network.enable')
        # Only loopback asset requests are allowed; this blocks all physical hosts.
        await c.call('Network.setBlockedURLs',{'urls':['*tote-pi*','*192.168.*','*100.*','*10.*']})
        await c.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
        await c.call('Page.navigate',{'url':url})
        await asyncio.sleep(.4)
        checks.append(await c.test('APP_OPENS_AND_NATIVE_RESTORE',"ToteV2.state.restored && !ToteV2.state.loggedIn"))
        await c.js("document.getElementById('password').value='bad';document.getElementById('loginBtn').click();true")
        await asyncio.sleep(.15)
        checks.append(await c.test('LOGIN_BAD_REJECTED',"!ToteV2.state.loggedIn"))
        await c.js("document.getElementById('password').value='1234';document.getElementById('remember').checked=true;document.getElementById('loginBtn').click();true")
        await asyncio.sleep(.2)
        checks.append(await c.test('LOGIN_REMEMBER_TINYDB',"ToteV2.state.loggedIn && JSON.parse(__stored).remember"))
        await c.call('Page.reload');await asyncio.sleep(.4)
        checks.append(await c.test('SETTINGS_RELOAD_REMEMBER_LOGIN',"ToteV2.state.loggedIn && ToteV2.state.settings.host==='tote-pi.local' && ToteV2.state.settings.linearMax===.1"))
        initial=await c.js('JSON.stringify(ToteV2.sim.pose)')
        await asyncio.sleep(.35)
        checks.append(await c.test('DEMO_PAUSED_DEFAULT',f'JSON.stringify(ToteV2.sim.pose)==={json.dumps(initial)}'))
        checks.append(await c.test('DEMO_NO_ROBOT_REQUEST',"__requests.length===0"))
        await c.js("ToteV2.ShowPage('manual');ToteV2.TeleopStart('forward');true")
        await asyncio.sleep(.35)
        checks.append(await c.test('MANUAL_SIMULATION_MOVES',"ToteV2.sim.pose.x>-1.5 && ToteV2.state.command==='EXECUTING'"))
        await c.js('ToteV2.TeleopStop();true'); pause=await c.js('JSON.stringify(ToteV2.sim.pose)')
        await asyncio.sleep(.2)
        checks.append(await c.test('RELEASE_STOP',f'JSON.stringify(ToteV2.sim.pose)==={json.dumps(pause)}'))
        await c.js("ToteV2.TeleopStart('left');ToteV2.TeleopStart('right');true")
        checks.append(await c.test('COMMAND_LOCK_PREVENTS_OVERWRITE',"ToteV2.state.drive[1]>0"))
        await c.js("ToteV2.ShowPage('sensors');true")
        checks.append(await c.test('SCREEN_CHANGE_STOP',"!ToteV2.state.holding && ToteV2.sim.w===0"))
        await c.js("ToteV2.ShowPage('manual');ToteV2.TeleopStart('forward');document.getElementById('emergency').click();true")
        checks.append(await c.test('STOP_OVERRIDES_LOCK',"ToteV2.state.command==='IDLE' && !ToteV2.state.holding"))
        await c.js("ToteV2.TeleopStart('forward');ToteV2.state.nativeTick=performance.now()-500;ToteNative.tick();true")
        checks.append(await c.test('RESUME_REQUIRES_NEW_TOUCH',"!ToteV2.state.holding && ToteV2.sim.v===0"))
        await c.js("ToteV2.TeleopStart('forward');Object.defineProperty(document,'hidden',{get:()=>true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));true")
        checks.append(await c.test('APP_PAUSE_STOP',"!ToteV2.state.holding && ToteV2.sim.v===0"))
        await c.js('delete document.hidden;true')
        await c.js("ToteV2.ShowPage('map');ToteV2.SelectGoal(-1,-1);true")
        checks.append(await c.test('MAP_TOUCH_SELECT_NO_AUTO_GO',"ToteV2.sim.goal===null && ToteV2.state.selected.x===-1"))
        await c.js("document.getElementById('goalX').value='-1';document.getElementById('goalY').value='-1';document.getElementById('goalYaw').value='0';ToteV2.ShowPage('nav');ToteV2.preview('goal')")
        await c.js("ToteV2.SendGoal('goal')")
        checks.append(await c.test('GO_REQUIRES_CONFIRMATION',"ToteV2.sim.goal===null && document.getElementById('confirmDialog').open"))
        await c.js("document.getElementById('confirmYes').click();true")
        await asyncio.sleep(.2)
        checks.append(await c.test('DEMO_GO_PROGRESS',"ToteV2.sim.goal!==null && ToteV2.sim.nav==='NAVIGATING'"))
        await c.js('ToteV2.CancelGoal()')
        checks.append(await c.test('DEMO_CANCEL',"ToteV2.sim.goal===null && ToteV2.sim.nav==='CANCELED'"))
        await c.js("ToteV2.ShowPage('sensors');true"); await asyncio.sleep(.2)
        checks.append(await c.test('SENSOR_CARDS_AND_LOG',"document.getElementById('sensorCards').children.length===10 && ToteV2.state.events.length>5"))
        for width,height in [(390,844),(412,915),(320,700),(768,1024)]:
            await c.call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':width<700})
            await c.js("ToteV2.ShowPage('map');true");await asyncio.sleep(.15)
            checks.append(await c.test(f'RESPONSIVE_{width}x{height}',"document.documentElement.scrollWidth<=innerWidth && document.getElementById('mapCanvas').getBoundingClientRect().height>=300 && document.getElementById('emergency').getBoundingClientRect().bottom<=innerHeight"))
            shot=await c.call('Page.captureScreenshot',{'format':'png'})
            (OUT/f'v2-{width}x{height}.png').write_bytes(base64.b64decode(shot['data']))
        # Native LIVE fixture uses only mocked callbacks; no outgoing HTTP to any robot.
        await c.js("ToteV2.ShowPage('settings');document.getElementById('demoMode').checked=false;document.getElementById('settingsForm').requestSubmit();true")
        await asyncio.sleep(.7)
        checks.append(await c.test('LIVE_LOCK_DEFAULT',"!ToteV2.state.settings.demo && !ToteV2.state.settings.enableCommands"))
        await c.js("document.getElementById('backendPin').value='mock';document.getElementById('authPi').click();true")
        await asyncio.sleep(.15)
        checks.append(await c.test('NATIVE_SESSION_CONTRACT',"ToteV2.state.token==='MOCK_TOKEN' && __requests.some(r=>new URL(r.url).pathname==='/api/v1/control/session')"))
        await c.js("ToteV2.state.settings.enableCommands=true;ToteV2.ShowPage('manual');ToteV2.TeleopStart('forward');true")
        await asyncio.sleep(.25)
        checks.append(await c.test('NATIVE_TELEOP_PAYLOAD',"__requests.some(r=>r.channel==='motion' && JSON.parse(r.body).linear===.1 && JSON.parse(r.body).ttl_ms===300)"))
        await c.js('ToteV2.TeleopStop();true');await asyncio.sleep(.2)
        checks.append(await c.test('NATIVE_RELEASE_STOP_CHANNEL',"__requests.findLastIndex(r=>r.channel==='stop')>__requests.findLastIndex(r=>r.channel==='motion') && ToteV2.state.command==='IDLE'"))
        await c.js("__delayMotion=true;ToteV2.TeleopStart('forward');true");await asyncio.sleep(.1)
        await c.js('ToteV2.EmergencyStop();true');await asyncio.sleep(.1)
        await c.js("if(__delayed)ToteNative.response(__delayed.url,200,'{}');__delayMotion=false;true");await asyncio.sleep(.1)
        checks.append(await c.test('STALE_CALLBACK_CANNOT_RESTART',"!ToteV2.state.holding && ToteV2.state.command!=='EXECUTING' && __requests.findLastIndex(r=>r.channel==='stop')>__requests.findLastIndex(r=>r.channel==='motion')"))
        await c.js("__fail=true;ToteV2.ShowPage('manual');ToteV2.TeleopStart('forward');true");await asyncio.sleep(.8)
        checks.append(await c.test('DISCONNECT_STOPS_NO_REPLAY',"!ToteV2.state.holding && !ToteV2.state.connected"))
        checks.append(await c.test('LIVE_NO_FAKE_POSE',"ToteV2.state.status===null"))
        await c.js("__fail=false;ToteV2.ShowPage('settings');document.getElementById('host').value='bad://host';document.getElementById('settingsForm').requestSubmit();true")
        await asyncio.sleep(.15)
        checks.append(await c.test('INVALID_HOST_NO_CRASH',"ToteV2.state.settings.host==='tote-pi.local' && ToteV2.state.events[0].message.includes('Hostname')"))
        checks.append(await c.test('NO_DECORATIVE_ICONS',"document.querySelectorAll('svg,i.fa,[class*=material-icons]').length===0"))
        assert not c.errors,c.errors
        report={'result':'PASS','checks':checks,'production_requests':'NONE','browser_errors':c.errors,'scope':'Chromium native-bridge fixture, Android lifecycle remains phone-side validation'}
        (OUT/'browser_result.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')


def main():
    handler=partial(SimpleHTTPRequestHandler,directory=str(HERE/'assets'))
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with socket.socket() as s: s.bind(('127.0.0.1',0)); debug=s.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix='tote-mit-v2-browser-') as profile:
        process=subprocess.Popen([str(CHROME),'--headless','--no-sandbox','--disable-gpu',f'--remote-debugging-port={debug}',f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try: asyncio.run(run(f'http://127.0.0.1:{server.server_port}/index.html',debug))
        finally: process.terminate();process.wait(timeout=10);server.shutdown()


if __name__=='__main__':main()
