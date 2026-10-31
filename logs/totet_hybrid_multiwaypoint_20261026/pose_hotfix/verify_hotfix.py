"""No production mutation: method replay and patch/reverse only TemporaryDirectory."""
from pathlib import Path
from types import SimpleNamespace as N
import ast,copy,difflib,hashlib,json,math,subprocess,tempfile
P=Path(__file__).resolve().parent;REPORT=P.parent;ROOT=REPORT.parents[1]
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
old=P/'before_mission_api.py';new=REPORT/'staging/mobile_app/backend/mission_api.py'
protected=json.loads((P/'production_before_sha.json').read_text())
assert all(sha(ROOT/n)==h for n,h in protected.items()),'Live source changed: stop and rebase'
rel='mobile_app/backend/mission_api.py'
assert sha(old)==protected[rel]
patch=''.join(difflib.unified_diff(old.read_text().splitlines(True),new.read_text().splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
(P/'mission_pose_hotfix.patch').write_text(patch)
r=json.loads((P/'status_fixture.json').read_text());s=r['status'];now=s['last_update_ms']/1000
runtime=N(status=lambda:copy.deepcopy(s),bridge=N(node=N(get_clock=lambda:N(now=lambda:N(nanoseconds=int(now*1e9))))))
def replay(path):
 tree=ast.parse(path.read_text());cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='RuntimePorts');fn=copy.deepcopy(next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='pose'))
 ns={'math':math};exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),'exec'),ns)
 return ns['pose'](N(r=runtime))
try:replay(old);raise AssertionError('Old bug not reproduced')
except ValueError as e:assert str(e)=='HOME_TF_AMCL_FRESH_CONFIDENCE_REQUIRED'
with tempfile.TemporaryDirectory(prefix='totet-pose-hotfix-') as d:
 target=Path(d);dest=target/rel;dest.parent.mkdir(parents=True);dest.write_bytes(old.read_bytes())
 for args in [('--dry-run','-p1'),('-p1',)]:
  result=subprocess.run(['patch',*args,'-i',str(P/'mission_pose_hotfix.patch')],cwd=target,capture_output=True,text=True);assert result.returncode==0,result.stdout+result.stderr
 assert dest.read_bytes()==new.read_bytes();sample=replay(dest);assert sample['amcl_evidence']['mode']=='CONFIRMED_CACHED'
 result=subprocess.run(['patch','-R','-p1','-i',str(P/'mission_pose_hotfix.patch')],cwd=target,capture_output=True,text=True);assert result.returncode==0,result.stdout+result.stderr
 assert dest.read_bytes()==old.read_bytes()
 # All other application files remain byte-identical to preceding staged bundle.
 original=json.loads((P/'before_source_sha.json').read_text())
 assert all(sha(REPORT/'staging'/n)==h for n,h in original.items() if n.startswith('mobile_app/') and n!=rel)
meta={'status':'STAGED_NOT_DEPLOYED','files':[rel],'patch_sha256':sha(P/'mission_pose_hotfix.patch'),'before_sha256':sha(old),'after_sha256':sha(new),'production_files_unchanged':len(protected),'live_replay_old':'409_REPRODUCED','live_replay_after':'PASS','rollback_byte_equal':True,'patch_apply_only_temp':True,'actual_replay_coordinates':{k:sample[k] for k in ('x','y','yaw_deg','timestamp')},'amcl_evidence':sample['amcl_evidence'],'physical_goal':'NOT_RUN','live_deploy':False}
(P/'HOTFIX_VERIFICATION.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta,indent=2))
