"""One local bounded test program; not an RL quality experiment."""
import json,os,subprocess,time,signal,sys
from pathlib import Path
R=Path('/home/nhomtote/robot_ws/totet_nav_ai_v1').resolve();OUT=Path(__file__).parent
os.chdir(R);sys.path.insert(0,str(R))
from training.v2_recovery import load_verified,BASE
from training.auto_curriculum import optimizer_hash
from training.train import weights_hash
results=[];env=os.environ.copy();env.pop('PYTHONPATH',None);env['OPENBLAS_NUM_THREADS']=env['OMP_NUM_THREADS']='1'
def call(variant,resume=None,cap=340256):
 cmd=['./experiments/run_v2_recovery.sh','--variant',variant,'--max-total-steps',str(cap),'--max-wall-time','30','--technical-smoke']
 if resume:cmd+=['--resume',str(resume)]
 p=subprocess.run(cmd,env=env,text=True,capture_output=True,timeout=50)
 (OUT/f'smoke_{variant}_{cap}.log').write_text(p.stdout+p.stderr)
 assert p.returncode==0,(p.returncode,p.stderr)
 run=Path(p.stdout.strip().splitlines()[-1]);summary=json.loads((run/'summary.json').read_text());cp=Path(json.loads((run/'latest.json').read_text())['checkpoint']);model,m,_=load_verified(cp)
 assert model.n_steps==128 and model.target_kl==.01 and m['optimizer_sha256']==optimizer_hash(model)
 results.append({'variant':variant,'run':str(run),'checkpoint':str(cp),'summary':summary,'sha256':m['sha256']});return cp,run
parent,_,_=load_verified(BASE);parent_weights=weights_hash(parent)
a,run=call('A');initial=next(run.glob('*_initial_*/model.zip'));init,_,_=load_verified(initial);assert weights_hash(init)==parent_weights
b,run2=call('A',a,340512);initial2=next(run2.glob('*_initial_*/model.zip'));before,_,_=load_verified(a);after,_,_=load_verified(initial2);assert optimizer_hash(before)==optimizer_hash(after) and weights_hash(before)==weights_hash(after)
call('B');call('C')
# SIGTERM flags/saves a partially collected rollout; never kill arbitrary Python.
log=(OUT/'signal_smoke.log').open('w');p=subprocess.Popen(['./experiments/run_v2_recovery.sh','--max-total-steps','400000','--max-wall-time','20','--technical-smoke'],env=env,stdout=log,stderr=subprocess.STDOUT)
for _ in range(200):
 time.sleep(.05)
 active=R/'checkpoints/classroom_v2_recovery/active.json'
 if active.exists():
  st=json.loads(active.read_text())
  if st['pid']==p.pid and st.get('latest'):break
else:raise RuntimeError('no active trainer during signaltest')
p.send_signal(signal.SIGTERM);assert p.wait(timeout=20)==0;log.close();st=json.loads(active.read_text());assert st['phase']=='STOPPED';cp=Path(st['latest']['checkpoint']);load_verified(cp)
# Actual resume after signal, not only file-presence test.
cap=int(json.loads(cp.with_suffix('.manifest.json').read_text())['steps'])+256
call('A',cp,cap)
(OUT/'integration_smoke.json').write_text(json.dumps({'purpose':'TECHNICAL_SMOKE_ONLY','save_optimizer_resume_pass':True,'SIGTERM_resume_pass':True,'runs':results},indent=2));print('Integration save/resume/signal PASS')
