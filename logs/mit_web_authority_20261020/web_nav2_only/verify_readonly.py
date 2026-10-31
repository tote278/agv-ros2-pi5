import json,hashlib,urllib.request,asyncio,datetime
from pathlib import Path
from html.parser import HTMLParser
import websockets
out=Path(__file__).resolve().parent
root=Path('/home/nhomtote/robot_ws')
base='http://127.0.0.1:8765'
def get(path):
 with urllib.request.urlopen(base+path,timeout=8) as r:return r.read(),{k.lower():v for k,v in r.headers.items()}
s=json.loads(get('/api/v1/status')[0]);health=json.loads(get('/api/v1/health')[0]);(out/'runtime_final.json').write_text(json.dumps(s,indent=2))
html,headers=get('/control');sha=hashlib.sha256((root/'mobile_app/web_control/app.js').read_bytes()).hexdigest();assert headers['x-totet-app-sha256']==sha
script=get('/control-assets/app.js?v='+sha)[0];assert hashlib.sha256(script).hexdigest()==sha
assert ('/control-assets/app.js?v='+sha).encode() in html
class Designer(HTMLParser):
 def __init__(self):super().__init__();self.ids={};self.manual=False;self.legacy=False;self.nav=False
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get('id'):assert a['id'] not in self.ids;self.ids[a['id']]=a
  if 'manual-card' in a.get('class',''):self.manual='hidden' in a
  if tag=='div' and a.get('class')=='fields two compact-fields' and 'hidden' in a:self.legacy=True
  if tag=='option' and a.get('value')=='NAV2' and 'selected' in a:self.nav=True
p=Designer();p.feed(html.decode());assert p.manual and p.legacy and p.nav;assert 'hidden' in p.ids['manualMode']
for key in ['mapCanvas','initialX','initialY','initialYaw','reviewInitial','goalX','goalY','goalYaw','navigationAcceptance','armControl','navigationMode','releaseAuthority']:assert key in p.ids,key
async def ws():
 async with websockets.connect('ws://127.0.0.1:8765/ws/realtime') as w:
  await w.send(json.dumps({'type':'ping','client_time_ms':1}))
  seen={}
  for _ in range(15):
   packet=json.loads(await asyncio.wait_for(w.recv(),3));seen[packet.get('type')]=True
   if 'pong' in seen and 'telemetry' in seen:break
  return seen
seen=asyncio.run(ws());assert seen.get('pong') and seen.get('telemetry'),seen
c=s['control'];m=c['command_mux'];a=s['robot_safety']['status']['manual_approval']
summary={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'health':health,'served_sha':sha,'static_served_matches':True,'html_layout_guards':True,'anonymous_ws':seen,'ros_ready':s['ros_ready'],'mock':s['mock'],'mode':s['mode'],'map':s['selected_map']['yaml'],'localization':s['localization_state'],'nav_ready':s['navigation_ready'],'lifecycle':s.get('lifecycle_states'),'mux':m,'native_scope':a.get('scope'),'native_authorized':a.get('authorized'),'native_reason':a.get('reason'),'real_pin':'NOT_VERIFIED','physical_goal':'NOT_VERIFIED'}
(out/'runtime_summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps({k:v for k,v in summary.items() if k not in ('health','mux')},indent=2));print('MUX',m.get('phase'),m.get('active_source'),m.get('armed'),m.get('output'),m.get('graph_errors'))
for path,expected in json.loads((out/'unchanged_sha.json').read_text()).items():assert hashlib.sha256((root/path).read_bytes()).hexdigest()==expected,path
print('PASS unchanged backend/MUX/Bridge/issuer/KEYBOARD/map hashes; no control request sent.')
