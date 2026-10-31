"""One guarded offline-verified deployment. No PIN/review/lease/ARM/Goal/pose calls."""
import json,os,sys,time,hashlib,shutil,subprocess
from pathlib import Path
ROOT=Path('/home/nhomtote/robot_ws');OUT=ROOT/'logs/web_rviz_dual_20261025'
sys.path.insert(0,str(ROOT/'tools'));import nav2_rviz_isolate as g
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
files=[Path(p) for p in json.loads((OUT/'changed_files.json').read_text())]
assert all((OUT/'candidate'/p).is_file() for p in files)
s=g.get('status');c=g.get('control/state');g.check_safe(s,c)
assert s['navigation_ready'] and s['localization_state']=='LOCALIZED'
for p in files:assert sha(ROOT/p)==sha(OUT/'backup'/p),'Source drift before deploy: '+str(p)
for p,h in json.loads((OUT/'protected_sha.json').read_text()).items():assert sha(ROOT/p)==h,'Protected drift: '+p
before=g.processes();assert len(before.get('bt_navigator',[]))==1
old=before['bt_navigator'][0];oldargs=old['argv'];newargs=list(oldargs)
assert not any('goal_pose:=' in arg for arg in oldargs),'Unexpected BT topic binding'
newargs+=['-r','goal_pose:=/navigation/rviz_goal_admitted']
(OUT/'deploy_before.json').write_text(json.dumps({'processes':before,'status':s,'control':c,'files':[str(p) for p in files],'BT_original_args':oldargs},indent=2))
state={'stage':'SAFE_VERIFIED','old_bt':old['pid'],'new_bt':None,'api_stopped':False};newpid=None;installed=False

def stage(name,**extra):
 state.update(stage=name,at_unix=time.time(),**extra);p=OUT/'deploy_journal.tmp';p.write_text(json.dumps(state,indent=2));p.replace(OUT/'deploy_journal.json')
 with (OUT/'deploy_history.jsonl').open('a') as history:history.write(json.dumps(state)+'\n')

def terminate_maintenance_bt(pid):
 # Bounded graceful maintenance shutdown, unrelated to motion safety deadlines.
 # A zombie has no executable/publishers and must not be treated as a live BT.
 os.kill(pid,15);end=time.monotonic()+30;history=[]
 while time.monotonic()<end:
  path=Path('/proc')/str(pid)
  try:
   status=(path/'stat').read_text().rsplit(')',1)[1].split()[0]
   live_command=bool((path/'cmdline').read_bytes())
  except FileNotFoundError:
   status='EXITED';live_command=False
  if not history or history[-1]['state']!=status:history.append({'state':status,'at':time.time()})
  if status in ('Z','X','EXITED') and not live_command:
   (OUT/('bt_shutdown_'+str(pid)+'.json')).write_text(json.dumps(history,indent=2));return
  time.sleep(.1)
 (OUT/('bt_shutdown_'+str(pid)+'.json')).write_text(json.dumps(history,indent=2))
 raise RuntimeError('BT still live after graceful maintenance wait; no duplicate start')

def install(tree):
 for rel in files:
  target=ROOT/rel;tmp=target.with_name(target.name+'.dual.tmp');tmp.write_bytes((OUT/tree/rel).read_bytes());tmp.chmod(target.stat().st_mode&0o777);tmp.replace(target)

try:
 g.check_safe(g.get('status'),g.get('control/state'))
 subprocess.run(['sudo','-n','systemctl','stop','agv-mobile-api.service'],check=True,timeout=20);stage('API_STOPPED',api_stopped=True)
 # Disconnect existing manager bonds; preserve controller/planner/smoother PIDs,
 # AMCL/map/core untouched. Only BT process is replaced for its input remap.
 g.lifecycle(3);stage('NAVIGATION_RESET')
 terminate_maintenance_bt(old['pid']);stage('OLD_BT_EXITED')
 install('candidate');installed=True;stage('FILES_INSTALLED')
 newpid=g.start_bt(newargs,'bt_dual');stage('NEW_BT_STARTED',new_bt=newpid)
 time.sleep(2);g.lifecycle(0);stage('NAVIGATION_ACTIVE')
 after=g.processes()
 for key,values in before.items():
  if key!='bt_navigator':assert after.get(key)==values,'Protected process changed: '+key
 subprocess.run(['sudo','-n','systemctl','start','agv-mobile-api.service'],check=True,timeout=20);stage('API_STARTED',api_stopped=False)
 end=time.monotonic()+35
 while time.monotonic()<end:
  try:
   s=g.get('status');c=g.get('control/state');g.check_safe(s,c)
   route=g.get('nav/rviz/proposal')
   if (s['navigation_ready'] and s['localization_state']=='LOCALIZED' and len(s['lifecycle_states'])==8
       and all(v=='active' for v in s['lifecycle_states'].values()) and route['admitted_route_available'] and route['initialpose_route_safe']):break
  except Exception:pass
  time.sleep(.3)
 else:raise RuntimeError('READY/safe/admission graph not verified; rolling back')
 for p,h in json.loads((OUT/'protected_sha.json').read_text()).items():assert sha(ROOT/p)==h,'Protected SHA changed: '+p
 (OUT/'deploy_after.json').write_text(json.dumps({'status':s,'control':c,'route':route,'processes':g.processes()},indent=2));stage('VERIFIED')
 print('DEPLOY VERIFIED: only BT/API process replacement; protected PIDs/SHA unchanged; READY/LOCALIZED8ACTIVE/noowner/disarmedZERO; gated Goal/initialpose route ready. NO agent ARM/Goal/pose.')
except Exception as error:
 stage('ROLLBACK_REQUIRED',error=str(error))
 # Restore exactly the frozen baseline; no retry of authentication/motion.
 subprocess.run(['sudo','-n','systemctl','stop','agv-mobile-api.service'],check=True,timeout=20)
 try:g.lifecycle(3)
 except Exception:pass
 g.normalize_nodes(g.node_state,g.node_transition)
 current=g.processes().get('bt_navigator',[])
 if len(current)>1:raise RuntimeError('Duplicate BT, manual inspection required') from error
 if current:
  if current[0]['pid'] not in (old['pid'],newpid):raise RuntimeError('Untracked BT, rollback refused') from error
  terminate_maintenance_bt(current[0]['pid'])
 if installed:install('backup')
 restored=g.start_bt(oldargs,'bt_dual_rollback');time.sleep(2);g.lifecycle(0)
 subprocess.run(['sudo','-n','systemctl','start','agv-mobile-api.service'],check=True,timeout=20)
 stage('ROLLED_BACK',restored_bt=restored)
 raise SystemExit('Deployment failed; baseline files/BT restored: '+str(error))
