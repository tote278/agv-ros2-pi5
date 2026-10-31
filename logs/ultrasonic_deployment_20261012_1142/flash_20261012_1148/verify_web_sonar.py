"""Chromium production GET-only; intercept and refuse every non-GET API call."""
import base64
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from websockets.sync.client import connect

base='http://127.0.0.1:8765'
out=Path(__file__).resolve().parent/'web_real_sonar'
out.mkdir(exist_ok=True)
chrome=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'
with tempfile.TemporaryDirectory(prefix='sonar-readonly-') as profile:
    process=subprocess.Popen([str(chrome),'--no-sandbox','--disable-gpu','--remote-debugging-port=0',
        f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        deadline=time.monotonic()+10; portfile=Path(profile)/'DevToolsActivePort'
        while not portfile.exists():
            if time.monotonic()>deadline: raise RuntimeError('Browser unavailable')
            time.sleep(.1)
        port=portfile.read_text().splitlines()[0]
        targets=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list'))
        with connect(targets[0]['webSocketDebuggerUrl'],max_size=10_000_000) as ws:
            counter=0; blocked=[]; errors=[]
            def call(method,params=None):
                global counter
                counter+=1; ident=counter
                ws.send(json.dumps({'id':ident,'method':method,'params':params or {}}))
                while True:
                    message=json.loads(ws.recv(timeout=10))
                    if message.get('method')=='Runtime.exceptionThrown': errors.append(message['params'])
                    if message.get('method')=='Fetch.requestPaused':
                        request=message['params']; allowed=request['request']['method']=='GET'
                        counter+=1
                        parameters={'requestId':request['requestId']}
                        if not allowed:
                            blocked.append(request['request']); parameters['errorReason']='BlockedByClient'
                        ws.send(json.dumps({'id':counter,'method':'Fetch.continueRequest' if allowed else 'Fetch.failRequest',
                                            'params':parameters}))
                    if message.get('id')==ident:
                        if 'error' in message: raise RuntimeError(message['error'])
                        return message.get('result',{})
            def evaluate(code):
                value=call('Runtime.evaluate',{'expression':code,'returnByValue':True})
                if value.get('exceptionDetails'): raise AssertionError(value)
                return value.get('result',{}).get('value')
            call('Page.enable');call('Runtime.enable')
            call('Fetch.enable',{'patterns':[{'urlPattern':base+'/api/*','requestStage':'Request'}]})
            call('Page.navigate',{'url':base+'/control'})
            deadline=time.monotonic()+10
            while evaluate('document.getElementById("connection")?.textContent')!='CONNECTED':
                if time.monotonic()>deadline: raise RuntimeError('No live WebSocket')
                time.sleep(.1)
            evaluate('document.querySelector("[data-tab=diagnostics]").click()')
            time.sleep(.5)
            rows=evaluate('document.getElementById("ultrasonicStatus").textContent')
            assert all('US'+str(i) in rows for i in (1,2,3)),rows
            assert 'cm' in rows,rows
            result={'mode':'PRODUCTION_GET_ONLY','rows':rows,'errors':errors,
                    'api_nonget_blocked':blocked,'fake_values_used':False}
            evaluate('document.getElementById("ultrasonicStatus").scrollIntoView({block:"center"})')
            picture=call('Page.captureScreenshot',{'format':'png'})
            (out/'ultrasonic_live.png').write_bytes(base64.b64decode(picture['data']))
            assert not errors,errors
            (out/'report.json').write_text(json.dumps(result,indent=2))
            print(json.dumps(result,ensure_ascii=False))
    finally:
        process.terminate(); process.wait(timeout=5)
