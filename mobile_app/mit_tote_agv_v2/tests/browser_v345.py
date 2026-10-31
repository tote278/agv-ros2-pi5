#!/usr/bin/env python3
"""60s real Chromium touch/DOM + generated BKY interpreter; NOT Android.
Only localhost test HTTP; synthetic approval/ROS. Delay callbacks after execution.
"""
import asyncio,json,os,time
from pathlib import Path
from urllib.request import urlopen
import websockets
import browser_v343 as harness
from browser_test import CDP

OUT=Path(os.environ['V345_EVIDENCE']);OUT.mkdir(parents=True,exist_ok=True)
(OUT/'evidence').mkdir(exist_ok=True)
harness.OUT=OUT
class JitterRig(harness.BrowserRig):
    def __init__(self,patch):
        self.due=[];self.jitter_index=0
        super().__init__(patch)
    def exchange(self,web,url,body):
        reply=super().exchange(web,url,body)
        if reply and web in ('WebMotion','WebStatus','WebState'):
            delay=(15,40,80,25,60)[self.jitter_index%5];self.jitter_index+=1
            self.due.append((self.now+delay,web,url,reply))
            return None
        return reply
    def flush(self):
        for item in self.due[:]:
            due,web,url,reply=item
            if due<=self.now:
                self.due.remove(item)
                self.delayed[:]=[x for x in self.delayed if x[1]!=url]
                self.n.event(web,'GotText',url=url,responseCode=reply[0],responseContent=json.dumps(reply[1]))
        super().flush()

async def run(base,port,r):
    tab=None
    for _ in range(100):
        try:tab=next(t for t in json.loads(urlopen(f'http://127.0.0.1:{port}/json',timeout=1).read()) if t['type']=='page');break
        except Exception:await asyncio.sleep(.05)
    assert tab
    async with websockets.connect(tab['webSocketDebuggerUrl'],max_size=20_000_000) as ws:
        cdp=CDP(ws)
        await cdp.call('Runtime.enable');await cdp.call('Page.enable');await cdp.call('Network.enable')
        await cdp.call('Network.setBlockedURLs',{'urls':['*://100.*/*','*://192.168.*/*','*://10.*/*','*://127.0.0.1:8765/*']})
        await cdp.call('Page.setBypassCSP',{'enabled':True})
        await cdp.call('Page.addScriptToEvaluateOnNewDocument',{'source':harness.SHIM})
        await cdp.call('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
        js=cdp.js
        async def wait(expr):
            for _ in range(100):
                if await js(expr):return
                await asyncio.sleep(.05)
            raise AssertionError((expr,await js('TotetApp.controller.message')))
        async def down(direction):
            await wait('TotetApp.controller.canDrive()&&!TotetApp.controller.channels.has("zero")&&!TotetApp.controller.channels.has("motion")')
            x,y=await js(f'''(()=>{{const e=document.querySelector('[data-dir="{direction}"]');e.scrollIntoView({{block:'center'}});const b=e.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2];}})()''')
            await cdp.call('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
        async def up():
            await cdp.call('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
            await asyncio.sleep(.15)
        await cdp.call('Page.navigate',{'url':base+'/index.html'})
        await wait('!!window.TotetApp&&TotetApp.nativeReady')
        await js('document.getElementById("heroConnect").click()');await wait('TotetApp.controller.online')
        await js('TotetApp.controller.setTab("settings")');await wait('!document.getElementById("login").disabled')
        await js('document.getElementById("pin").value="SYNTHETIC_PIN";document.getElementById("login").click()');await wait('!!TotetApp.controller.token')
        await js('TotetApp.controller.setTab("drive")');await wait('!document.getElementById("acquire").disabled')
        await js('document.getElementById("acquire").click()');await wait('TotetApp.controller.isOwned()&&!TotetApp.controller.acquiring')
        await js('document.getElementById("physicalCheck").click()');await wait('!document.getElementById("arm").disabled')
        await js('document.getElementById("arm").click()');await wait('TotetApp.controller.canDrive()')
        await js('''window.probe={events:[],mutations:[],samples:[],trace:[]};
        window.padNodes=[...document.querySelectorAll('[data-dir]')];window.ackNode=document.getElementById('prepare');
        const ctrl=TotetApp.controller,originalTrace=ctrl.trace.bind(ctrl);
        ctrl.trace=(...args)=>{originalTrace(...args);probe.trace.push(ctrl.diagnostics.at(-1));};
        for(const type of ['pointerdown','pointerup','pointercancel','lostpointercapture'])window.addEventListener(type,e=>probe.events.push({at:performance.now(),type,id:e.pointerId,target:e.target.id,trusted:e.isTrusted,held:ctrl.held}),true);
        new MutationObserver(items=>{for(const m of items)if(m.target===ackNode&&m.attributeName==='disabled')probe.mutations.push({at:performance.now(),held:ctrl.held,disabled:ackNode.disabled});}).observe(ackNode,{attributes:true});
        ''')
        connection=await js('TotetApp.controller.connection')
        await down('forward')
        started=time.monotonic()
        for i in range(60):
            await asyncio.sleep(max(0,started+i+1-time.monotonic()))
            await js('''probe.samples.push({at:performance.now(),held:TotetApp.controller.held,owned:TotetApp.controller.isOwned(),armed:TotetApp.controller.state?.armed,prepareEnabled:!ackNode.disabled,sameNodes:padNodes.every((n,i)=>n===document.querySelectorAll('[data-dir]')[i])&&ackNode===document.getElementById('prepare')})''')
            if i%15==14:print('hold seconds',i+1,flush=True)
        data=await js('probe')
        data['hold_wall_seconds']=time.monotonic()-started
        await up();await wait('TotetApp.controller.canDrive()')
        assert r.output==[0.,0.]
        for i in range(30):
            await down('left' if i%2==0 else 'forward');await asyncio.sleep(.12);await up()
        data['final']=await js('({connection:TotetApp.controller.connection,owned:TotetApp.controller.isOwned(),armed:TotetApp.controller.state.armed,held:TotetApp.controller.held})')
        with r.lock:
            data['http']=[{k:v for k,v in w.items() if k!='body'}|{'action':(w['body'] or {}).get('action'),'sequence':(w['body'] or {}).get('sequence')} for w in r.wire]
        data['scope']='Chromium DOM + generated BKY interpreter + ASGI HTTP_APP. Synthetic admission/ROS. NOT_ANDROID.'
        (OUT/'browser_hold60.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
        assert not r.errors and not cdp.errors,(r.errors,cdp.errors)
        assert all(x['held']=='forward' and x['owned'] and x['armed'] and x['sameNodes'] for x in data['samples'])
        assert data['final']=={'connection':connection,'owned':True,'armed':True,'held':None}
        assert sum(w['web']=='WebArm' for w in r.wire)==1
        assert not any((w['body'] or {}).get('action') in ('prepare','release','close') or w['web'] in ('WebStop','WebEmergency') for w in r.wire)
        # Fails V344: prepare flips on/off once per completed motion, during hold.
        flips=[m for m in data['mutations'] if m['held']=='forward' and not m['disabled']]
        assert not flips,{'prepare_enabled_while_held_count':len(flips),'first':flips[:1]}
        print('PASS 60s hold + jitter + telemetry; 30 taps; stable owner/ARM/DOM; no unsolicited STOP/prepare/release',flush=True)

harness.BrowserRig=JitterRig;harness.run=run
if __name__=='__main__':harness.main()
