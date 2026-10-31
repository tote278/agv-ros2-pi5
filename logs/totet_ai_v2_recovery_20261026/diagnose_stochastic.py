"""Small stochastic sensitivity diagnostic, not validation qualification."""
import sys,time,json,os,fcntl
from pathlib import Path
root=Path('/home/nhomtote/robot_ws/totet_nav_ai_v1').resolve();os.chdir(root);sys.path.insert(0,str(root))
from training.v2_recovery import load_verified,rollout,BASE
from training.auto_curriculum import configure_resources
from types import SimpleNamespace
configure_resources(SimpleNamespace(threads=1,ram_mb=2048,device='cpu'))
import torch,numpy as np
lock=(root/'checkpoints/auto/train.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);torch.set_num_threads(1)
paths={'BEST340k':BASE,'LATEST390k':root/'checkpoints/classroom_reward_v2/20261025T173447_218112Z/390000_final_20261025T174638_556863Z/model.zip'}
models={k:load_verified(v)[0] for k,v in paths.items()};rows=[];deadline=time.monotonic()+180
for seed in range(13000,13005):
 for label,m in models.items():
  torch.manual_seed(26026+seed);np.random.seed(26026+seed)
  r=rollout(m,seed,deadline,stochastic=True);r['model']=label;rows.append(r)
  print(seed,label,r.get('success'),r.get('collision'),r.get('timeout'),flush=True)
  if not r['complete']:break
 if not rows[-1]['complete']:break
out={'kind':'STOCHASTIC_SENSITIVITY_DIAGNOSTIC_ONLY','seed_scope':'first5newvalidation, seedtorch26026+seed perpolicy pertrial','not_qualification':True,'rows':rows}
Path(__file__).with_name('stochastic_diagnostic.json').write_text(json.dumps(out,indent=2))
