"""Actual bounded trainer processes. No ROS. Records true resume and SIGINT/TERM."""
import json,os,signal,subprocess,time,hashlib,urllib.request
from pathlib import Path
ROOT=Path('/home/nhomtote/robot_ws/totet_nav_ai_v1').resolve();OUT=Path(__file__).parent
base=ROOT/'checkpoints/phase2_20261025T132128_833793Z/latest.zip'
results=[]
def launch(label,parent,maxsteps,tb=False,action=None):
 before=json.loads(parent.with_suffix('.manifest.json').read_text());log=(OUT/(label+'.txt')).open('w')
 args=[str(ROOT/'train_auto.sh'),'--resume',str(parent),'--max-total-steps',str(maxsteps),'--max-wall-time','30','--eval-interval','64' if action else '128','--checkpoint-interval','64','--eval-episodes','20']
 if not tb:args+=['--no-tensorboard']
 p=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT);run=None;start=time.monotonic();fired=False;tb_ok=False
 while p.poll() is None and time.monotonic()-start<50:
  meta=ROOT/'checkpoints/auto/active.json'
  if meta.exists():
   state=json.loads(meta.read_text())
   if state['pid']==p.pid:
    run=Path(state['run']);s=json.loads((run/'status.json').read_text())
    if tb and not tb_ok:
     try:
      with urllib.request.urlopen('http://127.0.0.1:8786/',timeout=.15) as r:tb_ok=r.status==200
     except Exception:pass
    if action and not fired and s['state']=='EVALUATING':
     if action=='stop_command':
      subprocess.run([str(ROOT/'train_auto.sh'),'stop'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=5)
     else:os.kill(p.pid,signal.SIGINT)
     fired=True
  time.sleep(.05)
 if p.poll() is None:p.send_signal(signal.SIGTERM);p.wait(timeout=15)
 else:p.wait()
 log.close();assert p.returncode==0,(label,p.returncode)
 assert run is not None
 summary=json.loads((run/'summary.json').read_text());status=json.loads((run/'status.json').read_text());assert status['state']=='STOPPED'
 ck=Path(summary['latest']['checkpoint']);m=json.loads(ck.with_suffix('.manifest.json').read_text())
 assert hashlib.sha256(ck.read_bytes()).hexdigest()==m['sha256'];assert m['num_timesteps']<=maxsteps
 parentmeta=json.loads((run/'parent.json').read_text());assert parentmeta['initial_policy_sha256']==before['policy_weights_sha256'];assert parentmeta['optimizer_entries']>0
 if 'optimizer_sha256' in before:assert parentmeta['initial_optimizer_sha256']==before['optimizer_sha256']
 assert all((ck.parent/n).exists() for n in ['rng.pkl','normalization.json','trainer_state.json','config.json'])
 if action:assert fired and summary['reason']==('SIGTERM' if action=='stop_command' else 'SIGINT')
 evaluations=[]
 if (run/'evaluations.jsonl').exists():evaluations=[json.loads(x) for x in (run/'evaluations.jsonl').read_text().splitlines()]
 if tb:assert tb_ok,'TensorBoard actual HTTP did not open'
 results.append({'label':label,'run':str(run),'reason':summary['reason'],'initial_steps':summary['initial_steps'],'final_steps':summary['final_steps'],'optimizer_restored_entries':parentmeta['optimizer_entries'],'weights_changed':summary['weights_changed'],'checkpoint':str(ck),'sha256':m['sha256'],'evaluations':len(evaluations),'tensorboard_http':tb_ok,'signal_executed':fired})
 (OUT/'smoke_results.json').write_text(json.dumps(results,indent=2));return ck
first=launch('smoke_fresh_orchestration',base,12928,tb=True)
steps=json.loads(first.with_suffix('.manifest.json').read_text())['num_timesteps']
second=launch('smoke_resume',first,steps+128)
# Exact continuation proved above. Signals are separate new runs, preserved too.
launch('smoke_sigterm',second,json.loads(second.with_suffix('.manifest.json').read_text())['num_timesteps']+512,action='stop_command')
launch('smoke_sigint',second,json.loads(second.with_suffix('.manifest.json').read_text())['num_timesteps']+512,action='SIGINT')
print(json.dumps(results,indent=2))
