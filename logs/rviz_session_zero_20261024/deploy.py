"""One maintenance reload of existing MUX only. No authority/ARM/Goal/STOP API."""
import json,os,sys,time,signal,shlex,subprocess,hashlib
from pathlib import Path
ROOT=Path('/home/nhomtote/robot_ws');OUT=ROOT/'logs/rviz_session_zero_20261024'
sys.path.insert(0,str(ROOT/'tools'));import nav2_rviz_isolate as guard
stage=ROOT/'logs/mit_web_authority_20261020/speed020_completion_073550Z/stage/src/totet_command_arbiter/totet_command_arbiter/core.py'
source=ROOT/'src/totet_command_arbiter/totet_command_arbiter/core.py'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=guard.get('status');c=guard.get('control/state');guard.check_safe(s,c);before=guard.processes()
assert len(before.get('command_arbiter',[]))==1
old=before['command_arbiter'][0];oldpid=old['pid'];argv=old['argv']
assert str(ROOT/'logs/mit_web_authority_20261020/speed020_completion_073550Z/install') in argv[1]
assert sha(stage)==sha(OUT/'backup'/stage.relative_to(ROOT)),'Untracked installed core edit'
(OUT/'deploy_before.json').write_text(json.dumps({'processes':before,'status':s,'control':c,'stage_sha':sha(stage),'candidate_sha':sha(source)},indent=2))
state={'stage':'PREPARED','old_pid':oldpid}
def journal(v,**extra):
 state.update(stage=v,at_unix=time.time(),**extra);tmp=OUT/'deploy_journal.tmp';tmp.write_text(json.dumps(state,indent=2));tmp.replace(OUT/'deploy_journal.json')
api_stopped=False
try:
 guard.check_safe(guard.get('status'),guard.get('control/state'))
 subprocess.run(['sudo','-n','systemctl','stop','agv-mobile-api.service'],check=True,timeout=20);api_stopped=True;journal('API_STOPPED')
 os.kill(oldpid,signal.SIGTERM)
 until=time.monotonic()+10
 while Path('/proc',str(oldpid)).exists() and time.monotonic()<until:time.sleep(.05)
 assert not Path('/proc',str(oldpid)).exists(),'Old MUX still alive; no second publisher'
 assert not guard.processes().get('command_arbiter'),'Unexpected second MUX; refusing duplicate'
 journal('OLD_MUX_EXITED')
 temp=stage.with_suffix('.py.new');temp.write_bytes(source.read_bytes());temp.chmod(stage.stat().st_mode&0o777);temp.replace(stage)
 assert sha(stage)==sha(source);journal('ARTIFACT_UPDATED',source_sha256=sha(source),artifact=str(stage))
 shell='source '+shlex.quote(str(ROOT/'agv_env.sh'))+'; source '+shlex.quote(str(ROOT/'logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash'))+'; source '+shlex.quote(str(ROOT/'logs/mit_web_authority_20261020/local_expiry_fix/install/local_setup.bash'))+'; exec '+shlex.join(argv)
 subprocess.run(['tmux','new-window','-d','-t','agv-command','-n','mux_zero_fix','bash','-lc',shell],check=True)
 until=time.monotonic()+12
 while time.monotonic()<until:
  found=guard.processes().get('command_arbiter',[])
  if len(found)==1:break
  assert len(found)<2,'Duplicate MUX detected';time.sleep(.1)
 else:raise RuntimeError('New MUX missing')
 after=guard.processes();newpid=after['command_arbiter'][0]['pid'];assert newpid!=oldpid
 for key in before:
  if key!='command_arbiter':assert before[key]==after.get(key),'Protected process changed: '+key
 journal('MUX_REPLACED',new_pid=newpid)
 # Prove the replacement interpreter resolves this exact frozen core, not a
 # different source or an obsolete overlay. Inspect only its Python path.
 raw=Path('/proc',str(newpid),'environ').read_bytes().decode().split('\0');env=dict(os.environ)
 for item in raw:
  if item.startswith('PYTHONPATH='):env['PYTHONPATH']=item.split('=',1)[1]
 verify=subprocess.run(['/usr/bin/python3','-c','import totet_command_arbiter.core as c,hashlib;print(c.__file__);print(hashlib.sha256(open(c.__file__,"rb").read()).hexdigest())'],env=env,capture_output=True,text=True,check=True)
 lines=verify.stdout.strip().splitlines();assert Path(lines[0]).resolve()==stage.resolve() and lines[1]==sha(source),verify.stdout
 (OUT/'loaded_core.txt').write_text(verify.stdout)
finally:
 if api_stopped:
  subprocess.run(['sudo','-n','systemctl','start','agv-mobile-api.service'],check=True,timeout=20);journal('API_STARTED')
until=time.monotonic()+30
while time.monotonic()<until:
 try:
  s=guard.get('status');c=guard.get('control/state');guard.check_safe(s,c)
  if s.get('navigation_ready') and s.get('localization_state')=='LOCALIZED' and len(s.get('lifecycle_states',{}))==8 and all(v=='active' for v in s['lifecycle_states'].values()):break
 except Exception:pass
 time.sleep(.3)
else:raise RuntimeError('READY/safe state not verified; do not ARM')
(OUT/'deploy_after.json').write_text(json.dumps({'processes':guard.processes(),'status':s,'control':c},indent=2));journal('VERIFIED',new_pid=newpid)
print('VERIFIED: MUX',oldpid,'->',newpid,'; original frozen overlay core matched; protected PIDs unchanged; Nav2 READY LOCALIZED8ACTIVE; noowner disarmed ZERO PWM0; no agent ARM/Goal.')
