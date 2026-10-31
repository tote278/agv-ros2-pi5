"""Approved software deploy; static only. No ARM/nonzero/receipt/Goal."""
from pathlib import Path
import hashlib,json,shutil,subprocess,time,urllib.request,datetime,os
ROOT=Path('/home/nhomtote/robot_ws');P=ROOT/'logs/mit_web_authority_20261020/web_release_nav2_fix'
def run(args,**kwargs):return subprocess.run(args,check=True,**kwargs)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ids(suffix):
 result=[]
 for p in Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:args=(p/'cmdline').read_bytes().split(b'\0')
  except (FileNotFoundError,PermissionError,ProcessLookupError):continue
  if any(a.decode(errors='ignore').endswith(suffix) for a in args):result.append(int(p.name))
 return sorted(result)
def status():return json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=2))
def idle(s):
 m=s['control']['command_mux']
 return (not s['control']['armed'] and m.get('armed') is False and m.get('last_output')==[0.,0.]
  and all(m.get(k) is None for k in ('active_source','requested_source','lease_id','pending_lease_id'))
  and all(s['esp32']['telemetry'][k]['value']==0 for k in ('pwm_left','pwm_right')))
before=json.loads((P/'before_sha.json').read_text());art=json.loads((P/'runtime_artifact_sha.json').read_text())
assert '20 passed' in (P/'targeted_final.log').read_text() and '7 passed' in (P/'release_trace_check.log').read_text()
assert '1 package finished' in (P/'build.log').read_text() and (P/'js_tests.log').read_text().startswith('PASS:')
after={f:sha(ROOT/f) for f in before};(P/'after_sha.json').write_text(json.dumps(after,indent=2))
for f,h in before.items():assert sha(P/'backup'/f)==h
for f,values in art.items():assert sha(ROOT/f)==values['before']
proof=json.loads((ROOT/'logs/mapping_static_20261020/one_stop_result.json').read_text())
assert proof['result']=='STOP_HANDSHAKE_PASS' and time.monotonic()-proof['after']['stop_transaction']['last_stop_ack_mono']<=5
(P/'predeploy_stop.json').write_text(json.dumps(proof,indent=2));assert idle(status())
old_mux=ids('/totet_command_arbiter/command_arbiter');old_adapter=ids('/totet_command_arbiter/nav2_command_input')
assert len(old_mux)==len(old_adapter)==1
report={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'old_mux':old_mux,'old_adapter':old_adapter,'motor_off':'OPERATOR_CONFIRMED_CURRENT_TURN','reloads':[]}
command='cd /home/nhomtote/robot_ws && source ./agv_env.sh && source ./logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash && ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key'
try:
 run(['sudo','systemctl','stop','agv-mobile-api.service'],timeout=15);report['reloads'].append('API_STOP')
 run(['tmux','send-keys','-t','agv-command:0.0','C-c'])
 deadline=time.monotonic()+10
 while any(Path('/proc/'+str(pid)).exists() for pid in old_mux+old_adapter) and time.monotonic()<deadline:time.sleep(.1)
 assert not any(Path('/proc/'+str(pid)).exists() for pid in old_mux+old_adapter),'Old MUX/adapter still alive; no duplicate launch'
 for f,values in art.items():
  source=ROOT/'src/totet_command_arbiter/totet_command_arbiter'/Path(f).name
  assert sha(source)==values['after'];shutil.copy2(source,ROOT/f);assert sha(ROOT/f)==values['after']
 run(['tmux','send-keys','-t','agv-command:0.0','-l',command]);run(['tmux','send-keys','-t','agv-command:0.0','Enter'])
 deadline=time.monotonic()+10
 while time.monotonic()<deadline:
  new=ids('/totet_command_arbiter/command_arbiter');adapter=ids('/totet_command_arbiter/nav2_command_input')
  if len(new)==len(adapter)==1:break
  time.sleep(.1)
 assert len(new)==len(adapter)==1 and new!=old_mux
 report.update(new_mux=new,new_adapter=adapter);report['reloads'].append('MUX_ADAPTER_REPLACED')
 run(['sudo','systemctl','start','agv-mobile-api.service'],timeout=15);report['reloads'].append('API_START')
 deadline=time.monotonic()+20;ready=False
 while time.monotonic()<deadline:
  try:
   s=status();ready=s['ros_ready'] and not s['mock'] and idle(s)
   if ready:break
  except Exception:pass
  time.sleep(.2)
 assert ready,'API ROS/no-owner/ZERO readiness timeout; no repeated restart'
 report['api']=subprocess.getoutput('systemctl show agv-mobile-api.service -p MainPID');report['result']='DEPLOY_PASS'
except Exception as error:
 report.update(result='DEPLOY_FAIL',error=str(error));(P/'deployment.json').write_text(json.dumps(report,indent=2))
 # Fail closed. Do not start a duplicate owner or alter unrelated runtime.
 raise
finally:(P/'deployment.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
