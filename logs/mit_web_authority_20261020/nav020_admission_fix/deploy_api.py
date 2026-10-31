"""Approved API-only deploy after explicit current MOTOR OFF. Never ARM/Goal."""
from pathlib import Path
import json,hashlib,shutil,subprocess,time,urllib.request,datetime,contextlib,io,py_compile
ROOT=Path('/home/nhomtote/robot_ws');D=ROOT/'logs/mit_web_authority_20261020/nav020_admission_fix'
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def run(args,**kwargs):return subprocess.run(args,check=True,**kwargs)
def state():return json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=2))
def idle(s):
 m=s['control']['command_mux'];t=s['esp32']['telemetry']
 return (s['ros_ready'] and not s['mock'] and not s['control']['armed'] and m.get('armed') is False
         and m.get('last_output')==[0.,0.] and all(m.get(k) is None for k in ('active_source','requested_source','lease_id','pending_lease_id'))
         and all(t.get(k,{}).get('value')==0 for k in ('pwm_left','pwm_right')) and not s.get('active_goal'))
def stop_proof(label):
 # Reuse the exact existing one-priority-STOP tool; change evidence output path only.
 code=(ROOT/'logs/mapping_static_20261020/one_stop_handshake.py').read_text()
 code=code.replace('logs/mapping_static_20261020/one_stop_result.json',str(D/(label+'.json')))
 captured=io.StringIO()
 with contextlib.redirect_stdout(captured):exec(compile(code,'existing_one_stop_handshake.py','exec'),{'__name__':'__main__'})
 (D/(label+'.log')).write_text(captured.getvalue())
 proof=json.loads((D/(label+'.json')).read_text())
 assert proof['result']=='STOP_HANDSHAKE_PASS' and proof['stop_publish_count']==1,proof.get('error')
 assert 0<=time.monotonic()-proof['after']['stop_transaction']['last_stop_ack_mono']<=5
 return proof
before=json.loads((D/'before_sha.json').read_text());after=json.loads((D/'after_sha.json').read_text())
physical=json.loads((D/'operator_motor_off.json').read_text());assert physical['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip() and physical['operator_response']=='MOTOR OFF — đã trực tiếp ngắt'
assert '5 passed' in (D/'green.log').read_text()
for file,sha in before.items():assert digest(ROOT/file)==after[file] and digest(D/'backup'/file)==sha
for file,sha in after.items():assert digest(D/'stage'/file)==sha;py_compile.compile(str(D/'stage'/file),doraise=True)
assert idle(state()),'Not idle before deploy'
report={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'motor_off':'PRIOR_EXPLICIT_MOTOR_OFF_SAME_BOOT_NO_SUBSEQUENT_REPORTED_MOTION','old_api_pid':subprocess.check_output(['systemctl','show','agv-mobile-api.service','-p','MainPID','--value'],text=True).strip(),'reloads':[],'changed_files':list(after)}
pre=stop_proof('predeploy_stop');assert idle(state());report['pre_stop_latency_ms']=pre['latency_ms']
try:
 assert time.monotonic()-pre['after']['stop_transaction']['last_stop_ack_mono']<=5
 for file in after:shutil.copy2(D/'stage'/file,ROOT/file);assert digest(ROOT/file)==after[file]
 assert time.monotonic()-pre['after']['stop_transaction']['last_stop_ack_mono']<=5
 run(['sudo','systemctl','restart','agv-mobile-api.service'],timeout=20);report['reloads'].append('API_RESTART_ONCE')
 deadline=time.monotonic()+25;ready=False
 while time.monotonic()<deadline:
  try:
   snapshot=state()
   if idle(snapshot):ready=True;break
  except Exception:pass
  time.sleep(.2)
 assert ready,'API ROS/idle recovery deadline'
 report['new_api_pid']=subprocess.check_output(['systemctl','show','agv-mobile-api.service','-p','MainPID','--value'],text=True).strip()
 assert report['new_api_pid']!=report['old_api_pid']
 post=stop_proof('postdeploy_stop');report['post_stop_latency_ms']=post['latency_ms']
 snapshot=state();assert idle(snapshot);(D/'runtime_after.json').write_text(json.dumps(snapshot,indent=2))
 report['result']='DEPLOY_PASS';report['after_sha']={file:digest(ROOT/file) for file in after}
except Exception as error:
 report.update(result='DEPLOY_FAIL',error=str(error));(D/'deployment.json').write_text(json.dumps(report,indent=2))
 # Restore only these three files; never restart core or repeat the candidate reload.
 for file in before:shutil.copy2(D/'backup'/file,ROOT/file)
 run(['sudo','systemctl','restart','agv-mobile-api.service'],timeout=20)
 report['reloads'].append('ROLLBACK_ORIGINAL_API_RESTORE_ONCE');report['rollback']='ORIGINAL_FILES_RESTORED';raise
finally:(D/'deployment.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
