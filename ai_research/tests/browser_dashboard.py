"""Chromium/CDP against explicit TEST_FIXTURE manager; never spawns training/ROS."""
import json
import argparse
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from websockets.sync.client import connect
from ai_research.dashboard import handler
from ai_research.common import save_json

CHROME=Path.home()/'.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell'


class Fixture:
    token='OFFLINE_TEST_ONLY'
    current=[]
    starts=0
    commands=[]
    def jobs(self):return self.current
    def datasets(self):return []
    def models(self):return []
    def start(self,body):
        assert body['operator_confirmed'] is True
        self.starts+=1
        self.current=[{'id':'20261012_abcd','status':'RUNNING','purpose':'TEST_FIXTURE','author':'FIXTURE',
                       'metrics':{'kind':'DL','loss':.35,'accuracy':.7,'progress':.2,'wall_elapsed_sec':1},'checkpoint':None}]
        return self.current[0]
    def action(self,jid,action):
        self.commands.append(action)
        self.current[0]['status']={'pause':'PAUSED','resume':'RUNNING','stop':'STOPPED'}[action]
        self.current[0]['checkpoint']='FIXTURE_CHECKPOINT_ONLY'
        return self.current[0]
    def job(self,jid):return Path('/nonexistent_fixture_metrics')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--readonly-url')
    args=parser.parse_args()
    fixture=Fixture()
    server=None
    if args.readonly_url:
        base=args.readonly_url.rstrip('/')
        assert base.startswith('http://127.0.0.1:'), 'Read-only validation restricted to loopback AI dashboard'
    else:
        server=ThreadingHTTPServer(('127.0.0.1',0),handler(fixture))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{server.server_port}'
    out=Path(__file__).resolve().parents[1]/'evidence'/'20261012'
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='totet-ai-browser-') as profile:
        process=subprocess.Popen([str(CHROME),'--no-sandbox','--disable-gpu','--disable-background-networking',
            '--remote-debugging-port=0',f'--user-data-dir={profile}','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            portfile=Path(profile)/'DevToolsActivePort';deadline=time.monotonic()+10
            while not portfile.exists():
                if time.monotonic()>deadline:raise RuntimeError('Chromium failed to start')
                time.sleep(.1)
            port=portfile.read_text().splitlines()[0]
            target=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/list'))[0]
            with connect(target['webSocketDebuggerUrl'],max_size=10_000_000) as ws:
                ident=0;exceptions=[]
                def call(method,params=None):
                    nonlocal ident
                    ident+=1;n=ident;ws.send(json.dumps({'id':n,'method':method,'params':params or {}}))
                    while True:
                        r=json.loads(ws.recv(timeout=10))
                        if r.get('method')=='Runtime.exceptionThrown':exceptions.append(r['params'])
                        if r.get('id')==n:
                            if 'error' in r:raise RuntimeError(r['error'])
                            return r.get('result',{})
                def evaluate(expression):
                    r=call('Runtime.evaluate',{'expression':expression,'returnByValue':True,'awaitPromise':True})
                    if r.get('exceptionDetails'):raise AssertionError(r['exceptionDetails'])
                    return r.get('result',{}).get('value')
                call('Runtime.enable');call('Page.enable')
                call('Page.navigate',{'url':base})
                time.sleep(.6)
                assert fixture.starts==0
                results=[]
                for width,height in [(1440,900),(390,844)]:
                    call('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1.25,'mobile':width<500})
                    time.sleep(.2)
                    info=evaluate("({overflow:document.documentElement.scrollWidth>innerWidth,innerWidth:innerWidth,canvasRight:document.getElementById('simCanvas').getBoundingClientRect().right,trainDisabled:document.getElementById('start').disabled,loss:document.getElementById('loss').textContent})")
                    assert not info['overflow'] and info['innerWidth']==width and info['canvasRight']<=width and info['trainDisabled'] and info['loss']=='—',info
                    results.append({'viewport':[width,height],'result':'PASS'})
                if not args.readonly_url:
                    evaluate("window.confirm=()=>true;document.getElementById('consent').click();document.getElementById('start').click()")
                    time.sleep(.5)
                    assert fixture.starts==1
                    assert evaluate("document.getElementById('loss').textContent")=='0.350'
                    for button in ['pause','resume','stop']:
                        evaluate(f"document.getElementById('{button}').click()")
                        time.sleep(.4)
                    assert fixture.commands==['pause','resume','stop'],fixture.commands
                call('Page.reload');time.sleep(.6)
                assert fixture.starts==(0 if args.readonly_url else 1) and not evaluate("document.getElementById('consent').checked")
                assert not exceptions,exceptions
                screenshot=call('Page.captureScreenshot',{'format':'png'})['data']
                import base64
                prefix='dashboard_readonly' if args.readonly_url else 'dashboard'
                (out/(prefix+'_mobile.png')).write_bytes(base64.b64decode(screenshot))
                save_json(out/(prefix+'_browser.json'),{'result':'PASS','scope':'READONLY_REAL_AI_DASHBOARD' if args.readonly_url else 'TEST_FIXTURE_NOT_REAL_TRAINING',
                    'viewports':results,'start_requests':fixture.starts,'controls':fixture.commands,
                    'javascript_errors':exceptions,'training_subprocesses':0,'robot_commands':0})
        finally:
            process.terminate();process.wait(timeout=5)
            if server:
                server.shutdown();server.server_close()
    print('BROWSER_DASHBOARD_READONLY_PASS' if args.readonly_url else 'BROWSER_DASHBOARD_FIXTURE_PASS')


if __name__=='__main__':main()
