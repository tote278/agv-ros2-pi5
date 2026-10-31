"""Restore exactly the7 frozen baseline files and native BT input. No ARM/Goal."""
import os,sys,json,time,subprocess,hashlib
from pathlib import Path
ROOT=Path('/home/nhomtote/robot_ws');OUT=ROOT/'logs/web_rviz_dual_20261025'
sys.path.insert(0,str(ROOT/'tools'));import nav2_rviz_isolate as g
s=g.get('status');c=g.get('control/state');g.check_safe(s,c)
files=json.loads((OUT/'changed_files.json').read_text());hashes=json.loads((OUT/'source_sha.json').read_text())
for p in files:assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==hashes[p]['after'],'Refuse overwriting later work: '+p
before=g.processes();bt=before.get('bt_navigator',[]);assert len(bt)==1
assert 'goal_pose:=/navigation/rviz_goal_admitted' in bt[0]['argv']
oldargs=json.loads((OUT/'deploy_before.json').read_text())['BT_original_args']
subprocess.run(['sudo','-n','systemctl','stop','agv-mobile-api.service'],check=True,timeout=20)
try:
 g.lifecycle(3);pid=bt[0]['pid'];os.kill(pid,15);end=time.monotonic()+30
 while time.monotonic()<end:
  try:
   path=Path('/proc')/str(pid);state=(path/'stat').read_text().rsplit(')',1)[1].split()[0];cmd=(path/'cmdline').read_bytes()
   if state in ('Z','X') and not cmd:break
  except FileNotFoundError:break
  time.sleep(.1)
 else:raise RuntimeError('BT still live; refusing duplicate restore')
 assert not g.processes().get('bt_navigator')
 for p in files:
  target=ROOT/p;tmp=target.with_name(target.name+'.rollback.tmp');tmp.write_bytes((OUT/'backup'/p).read_bytes());tmp.chmod(target.stat().st_mode&0o777);tmp.replace(target)
 restored=g.start_bt(oldargs,'bt_baseline_restored');time.sleep(2);g.lifecycle(0)
 after=g.processes()
 for k,v in before.items():
  if k!='bt_navigator':assert after[k]==v,k
 (OUT/'rollback_result.json').write_text(json.dumps({'at_unix':time.time(),'BT':restored,'processes':after},indent=2))
finally:subprocess.run(['sudo','-n','systemctl','start','agv-mobile-api.service'],check=True,timeout=20)
print('Baseline files/nativeBT restored. Check READY/LOCALIZED/graph/ACK before operator use; do not ARM automatically.')
