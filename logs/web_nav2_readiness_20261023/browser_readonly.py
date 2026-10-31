"""Live Chromium GET/anonymous-WS observation; CDP blocks every non-GET HTTP.

No login, command, selection, initialpose, Goal, STOP or approval request.
Phone-sized Chromium is not an Android/remote-device acceptance test.
"""
import asyncio,base64,json,pathlib,subprocess,tempfile,time
from urllib.request import urlopen
import websockets

OUT=pathlib.Path(__file__).resolve().parent
CHROME=pathlib.Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
BASE='http://192.168.137.248:8765'  # Resolved from current wlan0 in this capture.

class CDP:
    def __init__(self,ws):
        self.ws=ws;self.seq=0;self.pending={};self.errors=[];self.blocked=[];self.telemetry=[];self.http=[]
        self.reader=asyncio.create_task(self.read())
    async def send(self,method,params=None,wait=True):
        self.seq+=1;ident=self.seq
        if wait:self.pending[ident]=asyncio.get_running_loop().create_future()
        await self.ws.send(json.dumps({'id':ident,'method':method,'params':params or {}}))
        if wait:return await asyncio.wait_for(self.pending[ident],10)
    async def read(self):
        async for raw in self.ws:
            d=json.loads(raw);method=d.get('method');p=d.get('params',{})
            if 'id' in d:
                future=self.pending.get(d['id'])
                if future and not future.done():
                    if 'error' in d:future.set_exception(RuntimeError(d['error']))
                    else:future.set_result(d.get('result',{}))
            elif method=='Fetch.requestPaused':
                request=p['request'];ident={'requestId':p['requestId']}
                if request['method']!='GET':
                    self.blocked.append({'method':request['method'],'url':request['url'].split('?')[0]})
                    await self.send('Fetch.failRequest',{**ident,'errorReason':'Aborted'},False)
                else:await self.send('Fetch.continueRequest',ident,False)
            elif method=='Runtime.exceptionThrown':self.errors.append(p['exceptionDetails'].get('text'))
            elif method=='Network.responseReceived':self.http.append({'url':p['response']['url'].split('?')[0],'status':p['response']['status']})
            elif method=='Network.webSocketFrameReceived':
                try:packet=json.loads(p['response']['payloadData'])
                except (ValueError,KeyError):continue
                if packet.get('type')=='telemetry':
                    s=packet.get('status',{});v=packet.get('visual',{})
                    self.telemetry.append({'mode':s.get('mode'),'mock':s.get('mock'),
                        'pose_available':s.get('pose',{}).get('available'),
                        'scan_points':len(v.get('scan',{}).get('points',[])),
                        'navigation_ready':s.get('navigation_ready')})
    async def js(self,source):
        d=await self.send('Runtime.evaluate',{'expression':source,'returnByValue':True,'awaitPromise':True})
        if 'exceptionDetails' in d:raise RuntimeError(d['exceptionDetails'])
        return d['result'].get('value')

async def run(port):
    tab=next(t for t in json.load(urlopen(f'http://127.0.0.1:{port}/json')) if t['type']=='page')
    result={'scope':'LIVE_GET_ANONYMOUS_WS_ONLY; Chromium viewport, NOT_ANDROID'}
    async with websockets.connect(tab['webSocketDebuggerUrl'],max_size=20_000_000) as ws:
        c=CDP(ws)
        for m in ('Page.enable','Runtime.enable','Network.enable'):await c.send(m)
        await c.send('Fetch.enable',{'patterns':[{'urlPattern':'*','requestStage':'Request'}]})
        for width,height in ((1366,768),(390,844)):
            await c.send('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':width<500})
            await c.send('Page.navigate',{'url':BASE+'/control'})
            for _ in range(100):
                if await c.js('document.getElementById("connection")?.textContent==="CONNECTED" && document.getElementById("mapMessage")?.hidden'):break
                await asyncio.sleep(.1)
            await asyncio.sleep(2)
            snapshot=await c.js('''(()=>{
              const text=id=>document.getElementById(id)?.textContent;
              const b=document.getElementById('emergency').getBoundingClientRect();
              return {connection:text('connection'),map:text('mapSource'),pose:text('robotLivePose'),
                lock:text('commandLock'),message:text('commandMessage'),banner:text('safetyBanner'),
                demoVisible:!document.getElementById('demoBanner').hidden,
                manualHidden:!document.querySelector('.manual-card').getClientRects().length,
                overflow:document.documentElement.scrollWidth>innerWidth+1,
                stop:{x:b.x,y:b.y,width:b.width,height:b.height,visible:b.x>=0&&b.y>=0&&b.right<=innerWidth&&b.bottom<=innerHeight},
                armDisabled:document.getElementById('armControl')?.disabled,
                canvas:{width:document.getElementById('mapCanvas').width,height:document.getElementById('mapCanvas').height}};
            })()''')
            result[str(width)]=snapshot
            image=await c.send('Page.captureScreenshot',{'format':'png','captureBeyondViewport':False})
            (OUT/f'web_{width}x{height}.png').write_bytes(base64.b64decode(image['data']))
        result.update(errors=c.errors,blocked_non_get=c.blocked,telemetry_packets=len(c.telemetry),
            telemetry_sample=c.telemetry[-1] if c.telemetry else None,http=c.http)
        for size in ('1366','390'):
            r=result[size]
            assert r['connection']=='CONNECTED' and not r['demoVisible']
            assert r['manualHidden'] and not r['overflow']
            assert r['stop']['visible'] and r['stop']['height']>=44
        assert not c.errors and not c.blocked and len(c.telemetry)>5
        assert any(x['pose_available'] for x in c.telemetry)
        assert any(x['scan_points']>0 for x in c.telemetry)
        result['checks']='PASS: actual live map/pose/scan, no JS errors, STOP visible, no command HTTP'
        (OUT/'browser_results.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps({k:v for k,v in result.items() if k!='http'},indent=2))
        c.reader.cancel()

def main():
    with tempfile.TemporaryDirectory(prefix='totet-readonly-web-') as profile:
        p=subprocess.Popen([str(CHROME),'--no-sandbox','--disable-gpu','--disable-background-networking',
            '--remote-debugging-port=0',f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            f=pathlib.Path(profile)/'DevToolsActivePort';deadline=time.monotonic()+10
            while not f.exists() and time.monotonic()<deadline:time.sleep(.05)
            asyncio.run(run(int(f.read_text().splitlines()[0])))
        finally:p.terminate();p.wait(timeout=5)

if __name__=='__main__':main()
