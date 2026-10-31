#!/usr/bin/env python3
"""Render shipped assets in Chromium; native bridge fixture, no robot POST.

Screenshots use anonymous production GET snapshots (HTTP OK / ROS unavailable),
watermarked as a browser preview. Separate synthetic state is used only for input
tests, visibly watermarked. A local server serves assets and a saved map PNG only.
"""
import asyncio
import base64
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import tempfile
import threading
from urllib.request import urlopen

import websockets
from browser_test import CDP, CHROME

OUT = Path(__file__).resolve().parents[1] / 'releases/v3_4'
ASSETS = OUT / 'source/assets'

FIXTURE = r'''
window.__requests=[];window.__mode='readonly';window.__phase='NONE';window.__armed=false;window.__conn='';
window.__deny=false;window.__dropMotion=false;window.__pauseTicks=false;
window.__wire=[];
window.AppInventor={setWebViewString(raw){const r=JSON.parse(raw);
 if(r.type==='restore'){setTimeout(()=>TotetNative.restore(localStorage.getItem('prefs')||'{}'),5);return;}
 if(r.type==='storage'){localStorage.setItem('prefs',JSON.stringify({api:r.api,theme:r.theme}));return;}
 if(r.type!=='request')return;
 window.__requests.push(r);
 const b=JSON.parse(r.body||'{}');
 let code=200,data={ok:true};
 if(r.channel==='status'){
   data=structuredClone(SNAPSHOT['/api/v1/status']);
   if(__mode==='synthetic')Object.assign(data,{ros_ready:true,safety_available:true,robot_safety:{fresh:true},hardware_stop:false,safety_fault:false,
     active_goal:null,cancel_pending:false,control:{command_epoch:7,commands_enabled:true,live_locked:false,armed:__armed,
     command_mux:{available:true,key_available:true,graph_errors:[],armed:__armed,phase:__phase==='READY'?'SELECTED':'STOPPED',active_source:__phase==='READY'?'WEB':null}}});
 }else if(r.channel==='state'){
   data=structuredClone(SNAPSHOT['/api/v1/control/state']);
   if(__mode==='synthetic')Object.assign(data,{session_valid:!!r.token,command_epoch:7,armed:__armed,arm_owned:__armed,
    connection_id:__conn||null,arm_gate:{ready:true,reasons:[]},web_authority:__phase==='NONE'?{phase:'NONE',owned:false,ready:false}:{
      phase:__phase,source:'WEB',owned:true,ready:__phase==='READY',armed:__armed,connection_id:__conn,
      command_profile:'WEB_MAPPING_010_V1',limits:{linear_m_s:.1,reverse_m_s:.03,angular_rad_s:.15},expires_in_sec:290,idle_remaining_sec:29}});
 }else if(r.channel==='caps')data=SNAPSHOT['/api/v1/control/capabilities'];
 else if(r.channel==='meta')data=SNAPSHOT['/api/v1/map/meta'];
 else if(__mode!=='synthetic'){code=403;data={detail:{code:'PREVIEW_READ_ONLY',message:'Không POST production'}};}
 else if(r.channel==='auth')data={token:'SYNTHETIC_BROWSER_SESSION'};
 else if(r.channel==='link'&&b.action==='open'){__conn='SYNTHETIC_HTTP_APP';data={connection_id:__conn,command_epoch:7};}
 else if(r.channel==='authority'&&b.action==='acquire'){
   if(__deny){code=409;data={detail:{code:'WEB_NOT_READY',message:'Synthetic permission denied'}};}
   else{__phase='READY';data={phase:'WAIT_STOP'};}
 }else if(r.channel==='authority'&&b.action==='prepare'){__armed=false;data={requires_arm:true};}
 else if(r.channel==='arm'){__armed=true;data={armed:true};}
 else if(r.channel==='release'||r.channel==='stop'){__phase='NONE';__armed=false;data={phase:'RELEASING'};}
 else if(r.channel==='close')__conn='';
 if(r.channel==='motion'&&__dropMotion){__wire.push(r);return;}
 setTimeout(()=>TotetNative.response(r.url,code,JSON.stringify(data)),12);
}};
window.__tickTimer=setInterval(()=>{if(window.TotetNative&&!__pauseTicks)TotetNative.tick(0);},100);
window.addEventListener('DOMContentLoaded',()=>{
 const watermark=document.createElement('div');watermark.id='test-watermark';
 Object.assign(watermark.style,{fontSize:'8px',letterSpacing:'.7px',color:'#8da3c3',textAlign:'center',padding:'5px',borderBottom:'1px solid #8da3c333'});
 watermark.textContent='BROWSER PREVIEW · ANONYMOUS API GET SNAPSHOT · ROS OFFLINE';document.body.prepend(watermark);
});
'''


async def run(base, debug_port):
    tab = None
    for _ in range(100):
        try:
            tabs = json.loads(urlopen(f'http://127.0.0.1:{debug_port}/json', timeout=1).read())
            tab = next(t for t in tabs if t['type'] == 'page')
            break
        except Exception:
            await asyncio.sleep(.1)
    if not tab:
        raise RuntimeError('Chromium CDP did not open')
    checks, shots = [], []
    snapshot = json.loads((OUT / 'evidence/readonly_intake.json').read_text())['data']
    async with websockets.connect(tab['webSocketDebuggerUrl'], max_size=20_000_000) as ws:
        cdp = CDP(ws)
        await cdp.call('Runtime.enable')
        await cdp.call('Page.enable')
        await cdp.call('Network.enable')
        await cdp.call('Network.setBlockedURLs', {'urls': ['*://100.*/*', '*://192.168.*/*', '*://10.*/*', '*://127.0.0.1:8765/*', '*tote-pi*']})
        await cdp.call('Page.addScriptToEvaluateOnNewDocument', {'source': 'const SNAPSHOT=' + json.dumps(snapshot) + ';\n' + FIXTURE})
        await cdp.call('Emulation.setDeviceMetricsOverride', {'width': 390, 'height': 844, 'deviceScaleFactor': 1, 'mobile': True})

        async def js(expression):
            return await cdp.js(expression)

        async def check(name, expression):
            value = await js(expression)
            if not value:
                debug = await js('JSON.stringify({message:TotetApp.controller.message,permission:TotetApp.controller.permissionError,held:TotetApp.controller.held,canDrive:TotetApp.controller.canDrive(),tab:TotetApp.controller.tab,connected:TotetApp.controller.connected,online:TotetApp.controller.online,foreground:TotetApp.controller.foreground,hasPIN:!!TotetApp.controller.token,connection:TotetApp.controller.connection,acquiring:TotetApp.controller.acquiring,releasing:TotetApp.controller.releasing,state:TotetApp.controller.state,statusAge:performance.now()-TotetApp.controller.statusAt,stateAge:performance.now()-TotetApp.controller.stateAt,channels:[...TotetApp.controller.channels.keys()]})')
                raise AssertionError(f'{name}: {value}; {debug}')
            checks.append(name)
            print('PASS', name)

        async def shot(name):
            r = await cdp.call('Page.captureScreenshot', {'format': 'png'})
            p = OUT / 'previews' / name
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(base64.b64decode(r['data']))
            shots.append(str(p.relative_to(OUT)))

        await cdp.call('Page.navigate', {'url': base + '/index.html'})
        await asyncio.sleep(.4)
        await check('opens with 5 tabs, no startup commands', 'document.querySelectorAll("[data-tab]").length===5 && __requests.length===0 && TotetApp.nativeReady')
        await js('document.getElementById("themeQuick").click()')
        await check('instant light theme uses TinyDB bridge', 'document.documentElement.dataset.theme==="light" && JSON.parse(localStorage.getItem("prefs")).theme==="light"')
        await cdp.call('Page.reload')
        await asyncio.sleep(.4)
        await check('theme restored through native callback', 'document.documentElement.dataset.theme==="light"')
        await js('document.getElementById("heroConnect").click()')
        await asyncio.sleep(.45)
        await check('HTTP reachable is separate from ROS/MUX readiness', 'document.getElementById("httpBadge").textContent.includes("HTTP OK") && document.getElementById("heroStatus").textContent.includes("ROS chưa") && document.getElementById("health-1").textContent.includes("KHÔNG SẴN SÀNG")')
        await check('read-only snapshot never claims manual ready', '!TotetApp.controller.canDrive() && __requests.every(r=>r.method==="GET")')
        for width, height in [(320, 700), (360, 800), (390, 844), (412, 915), (600, 960)]:
            await cdp.call('Emulation.setDeviceMetricsOverride', {'width': width, 'height': height, 'deviceScaleFactor': 1, 'mobile': True})
            for theme in ('light', 'dark'):
                await js(f'TotetApp.controller.setTheme({json.dumps(theme)})')
                for tabname in ('robot', 'drive', 'map', 'nav', 'settings'):
                    await js(f'TotetApp.controller.setTab({json.dumps(tabname)});window.scrollTo(0,0)')
                    await asyncio.sleep(.05)
                    await check(f'layout {width} {theme} {tabname}', 'document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll(".bottom-nav button")].every(b=>{const r=b.getBoundingClientRect();return r.width>=48 && r.height>=48 && r.bottom<=innerHeight+1}) && [...document.querySelectorAll(".page:not([hidden]) button")].every(b=>b.scrollWidth<=b.clientWidth+1)')
                    if width == 390 and tabname in ('robot', 'drive', 'settings'):
                        await shot(f'{theme}-{tabname}.png')
        await cdp.call('Emulation.setDeviceMetricsOverride', {'width': 390, 'height': 844, 'deviceScaleFactor': 1, 'mobile': True})
        # Serve the actual saved map PNG only on this ephemeral localhost asset server.
        await js('TotetApp.controller.disconnect();TotetApp.controller.setAPI(' + json.dumps(base) + ');TotetApp.controller.connect()')
        await asyncio.sleep(.3)
        await js('TotetApp.controller.setTab("map")')
        await asyncio.sleep(.4)
        await check('real saved PNG rendered; unavailable pose not invented', '!document.getElementById("mapCanvas").hidden && document.getElementById("mapSource").textContent.includes("ĐÃ LƯU") && document.getElementById("poseX").textContent==="—"')
        await asyncio.sleep(4.6)  # Capture the map after the API-switch notice has naturally expired.
        for theme in ('light', 'dark'):
            await js(f'TotetApp.controller.setTheme({json.dumps(theme)})')
            await shot(f'{theme}-map.png')

        # Current backend pose has no age_sec: available is server-side freshness checked.
        # Display the real schema, reject an explicitly stale age, and never invent a pose.
        await js('__pauseTicks=true;window.__oldPose=TotetApp.controller.status.pose;TotetApp.controller.status.pose={available:true,frame:"map",x:.2,y:-.4,yaw_deg:90,timestamp:1};TotetApp.render()')
        await check('current pose schema without age_sec displays only published values', 'document.getElementById("poseX").textContent==="0.20" && document.getElementById("poseYaw").textContent==="90.0"')
        await js('TotetApp.controller.status.pose.age_sec=9;TotetApp.render()')
        await check('explicitly stale pose is hidden', 'document.getElementById("poseX").textContent==="—"')
        await js('TotetApp.controller.status.pose=__oldPose;__pauseTicks=false')

        # Separate, visibly marked synthetic manual tests. No production HTTP occurs.
        await js('__mode="synthetic";document.getElementById("test-watermark").textContent="SYNTHETIC INPUT TEST · NO ROBOT";TotetApp.controller.disconnect();TotetApp.controller.connect()')
        await asyncio.sleep(.4)
        await js('TotetApp.controller.setTab("settings");document.getElementById("pin").value="SYNTHETIC_ONLY";document.getElementById("login").click()')
        await asyncio.sleep(.4)
        await check('PIN input cleared and no stored secret', 'document.getElementById("pin").value==="" && !localStorage.getItem("prefs").includes("SYNTHETIC") && !!TotetApp.controller.token')
        await js('__pauseTicks=true;TotetApp.controller.setTab("drive");window.__oldState=TotetApp.controller.state;TotetApp.controller.state={...__oldState,web_authority:{phase:"WAIT_STOP",owned:true,ready:false,connection_id:"UI_CONTRACT_TEST",reason:"WAIT_FOR_ACK_TEST"}};TotetApp.controller.connection="UI_CONTRACT_TEST";TotetApp.controller.acquiring=true;TotetApp.render()')
        await check('WAIT_STOP reservation is not reported as granted; actual server reason shown', 'document.getElementById("authorityTitle").textContent==="Đang nhận quyền" && document.getElementById("authorityHint").textContent.includes("WAIT_FOR_ACK_TEST") && document.getElementById("forward").disabled')
        await js('TotetApp.controller.state=__oldState;TotetApp.controller.connection="";TotetApp.controller.acquiring=false;__pauseTicks=false')

        async def own():
            await js('TotetApp.controller.setForeground(true);TotetApp.controller.setTab("drive")')
            # Observe readiness rather than racing the 250/600 ms state/status polling phases.
            for _ in range(50):
                if await js('!document.getElementById("acquire").disabled'):
                    break
                await asyncio.sleep(.05)
            await check('acquire available after state/release barrier ' + str(len(checks)), '!document.getElementById("acquire").disabled')
            await js('document.getElementById("acquire").click()')
            for _ in range(50):
                if await js('TotetApp.controller.isOwned() && TotetApp.controller.state.web_authority.ready && !TotetApp.controller.acquiring'):
                    break
                await asyncio.sleep(.05)
            await js('document.getElementById("physicalCheck").checked=true;document.getElementById("physicalCheck").dispatchEvent(new Event("change"));document.getElementById("arm").click()')
            for _ in range(50):
                if await js('TotetApp.controller.canDrive()'):
                    break
                await asyncio.sleep(.05)
            await check('explicit acquire/ARM ready ' + str(len(checks)), 'TotetApp.controller.canDrive()')

        async def down():
            r = await js('(()=>{window.scrollTo(0,0);const r=document.getElementById("forward").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()')
            await cdp.call('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': r['x'], 'y': r['y']}]})
            await asyncio.sleep(.23)

        await own()
        await down()
        await check('real pointer hold emits sequenced nonzero', 'TotetApp.controller.held==="forward" && __requests.some(r=>r.channel==="motion"&&JSON.parse(r.body).linear===.1)')
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        await asyncio.sleep(.15)
        await check('real pointer release emits newer ZERO', '!TotetApp.controller.held && (()=>{let m=__requests.findLast(r=>r.channel==="motion"),z=__requests.findLast(r=>r.channel==="zero");return z&&JSON.parse(z.body).sequence>JSON.parse(m.body).sequence&&JSON.parse(z.body).linear===0})()')
        await down()
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 5, 'y': 5}]})
        await asyncio.sleep(.12)
        await check('leave hit area while captured clears hold', '!TotetApp.controller.held')
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        await down()
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchCancel', 'touchPoints': []})
        await asyncio.sleep(.1)
        await check('pointer cancellation clears hold', '!TotetApp.controller.held')
        await down()
        await js('document.getElementById("padStop").click()')
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        await asyncio.sleep(.4)
        await check('STOP never resumes old touch', '!TotetApp.controller.held && !TotetApp.controller.canDrive() && __requests.some(r=>r.channel==="stop")')
        await own()
        await down()
        await js('document.querySelector("[data-tab=settings]").click()')
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        await asyncio.sleep(.3)
        await check('tab change returns ownership and stops', '!TotetApp.controller.held && !TotetApp.controller.connection && __requests.some(r=>r.channel==="release")')
        await own()
        await down()
        await js('window.dispatchEvent(new Event("blur"));window.dispatchEvent(new Event("focus"))')
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        await asyncio.sleep(.2)
        await check('brief blur/focus cannot retain touch', '!TotetApp.controller.held && TotetApp.controller.blocked')
        await own()
        await down()
        await js('Object.defineProperty(document,"hidden",{get:()=>true,configurable:true});document.dispatchEvent(new Event("visibilitychange"))')
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        await js('delete document.hidden;document.dispatchEvent(new Event("visibilitychange"))')
        await asyncio.sleep(.2)
        await check('background/resume cannot retain command', '!TotetApp.controller.held && TotetApp.controller.blocked && !TotetApp.controller.connection')
        await own()
        await down()
        await js('window.dispatchEvent(new Event("offline"))')
        await cdp.call('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        await asyncio.sleep(.25)
        await check('offline clears command and permission', '!TotetApp.controller.held && !TotetApp.controller.connection && TotetApp.controller.blocked')
        await asyncio.sleep(.6)
        await js('__deny=true;document.getElementById("acquire").click()')
        await asyncio.sleep(.5)
        await check('permission denial is distinct from HTTP connectivity', 'TotetApp.controller.online && !TotetApp.controller.canDrive() && document.getElementById("authorityHint").textContent.includes("WEB_NOT_READY")')
        await check('no Goal/initialpose/keyboard/source takeover requests', r'__requests.every(r=>!(/\/nav\/goal|initial_pose|local_keyboard|control\/source/.test(r.url)))')
        assert not cdp.errors, cdp.errors
    result = {'checks': checks, 'count': len(checks), 'screenshots': shots,
              'engine': 'Chromium native-bridge fixture, not Android/MIT importer',
              'robot_POST': 'NONE', 'screenshots_data': 'Anonymous API GET snapshot, ROS unavailable; real saved map PNG',
              'synthetic_input_tests': True}
    (OUT / 'evidence/browser_results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')


def main():
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            if self.path.startswith('/api/v1/map/image.png'):
                data = (OUT / 'evidence/saved_map_readonly.png').read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'image/png')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                super().do_GET()
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(ASSETS)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    # Chromium chooses a free debugger port; read it from its temporary profile.
    with tempfile.TemporaryDirectory(prefix='totet-v34-preview-') as profile:
        log = open(OUT / 'evidence/chromium.log', 'w')
        browser = subprocess.Popen([str(CHROME), '--no-sandbox', '--headless', '--disable-gpu', '--disable-background-networking',
                                    '--remote-debugging-port=0', '--remote-allow-origins=*', '--user-data-dir=' + profile, 'about:blank'], stdout=log, stderr=log)
        try:
            import time
            match = None
            for _ in range(100):
                match = re.search(r'DevTools listening on ws://127.0.0.1:(\d+)/', (OUT / 'evidence/chromium.log').read_text())
                if match:
                    break
                time.sleep(.05)
            if not match:
                raise RuntimeError('Chromium did not expose CDP: ' + (OUT / 'evidence/chromium.log').read_text())
            debug_port = int(match[1])
            asyncio.run(run(f'http://127.0.0.1:{server.server_port}', debug_port))
        finally:
            browser.terminate()
            browser.wait(timeout=10)
            log.close()
            server.shutdown()


if __name__ == '__main__':
    main()
