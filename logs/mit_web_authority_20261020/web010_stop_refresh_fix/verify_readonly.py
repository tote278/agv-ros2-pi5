import asyncio,json,datetime,hashlib,re,subprocess,urllib.request
from pathlib import Path
import websockets
P=Path(__file__).parent;BASE='http://127.0.0.1:8765'
def get(path):
 with urllib.request.urlopen(BASE+path,timeout=5) as f:return json.load(f)
health=get('/api/v1/health');s=get('/api/v1/status');control=get('/api/v1/control/state')
with urllib.request.urlopen(BASE+'/control',timeout=5) as response:
 html=response.read().decode();sha=response.headers.get('X-TOTET-App-SHA256');cache=response.headers.get('Cache-Control')
url=re.search(r'src="([^"]*app.js[^"]*)"',html).group(1)
with urllib.request.urlopen(BASE+url,timeout=5) as response:served=hashlib.sha256(response.read()).hexdigest()
expected=hashlib.sha256(Path('mobile_app/web_control/app.js').read_bytes()).hexdigest()
async def socket_check():
 async with websockets.connect('ws://127.0.0.1:8765/ws/realtime',open_timeout=5) as ws:
  packet=json.loads(await asyncio.wait_for(ws.recv(),5));await ws.send(json.dumps({'type':'ping','client_time_ms':1}))
  for _ in range(25):
   data=json.loads(await asyncio.wait_for(ws.recv(),5))
   if data.get('type')=='pong':return {'pong':True,'ros_ready':packet['status']['ros_ready'],'mock':packet['status']['mock'],'authenticated':packet['status']['control'].get('session_authenticated')}
  raise AssertionError('Anonymous WS pong missing')
ws=asyncio.run(socket_check());m=s['control']['command_mux'];rs=s['robot_safety']['status']
assert s['ros_ready'] is True and s['mock'] is False
assert s['control']['armed'] is False and m['armed'] is False and m['last_output']==[0.,0.]
assert all(m.get(k) is None for k in ('active_source','requested_source','lease_id','pending_lease_id'))
assert all(s['esp32']['telemetry'][k]['value']==0 for k in ('pwm_left','pwm_right'))
assert cache=='no-store' and sha==served==expected
assert 'webSpeed020Requested' in Path('mobile_app/web_control/app.js').read_text()
report={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'health':health,'status':s,'control_state':control,'websocket':ws,'js':{'url':url,'sha256':served,'cache_control':cache,'server_sha_match':True,'actual_operator_browser':'NOT_VERIFIED'},'owners':subprocess.getoutput('fuser /dev/ttyUSB0 /dev/ttyUSB1'),'api':subprocess.getoutput('systemctl show agv-mobile-api.service -p MainPID'),'real_pin':'REAL_PIN_NOT_VERIFIED','physical_motion':'NOT_VERIFIED'}
(P/'runtime_after.json').write_text(json.dumps(report,indent=2));print(json.dumps({'ros_ready':s['ros_ready'],'mock':s['mock'],'arm':s['control']['armed'],'mux_phase':m['phase'],'source':m['active_source'],'zero':m['last_output'],'ws':ws,'js_sha_match':True,'owners':report['owners'],'api':report['api'],'real_pin':report['real_pin']},indent=2))
