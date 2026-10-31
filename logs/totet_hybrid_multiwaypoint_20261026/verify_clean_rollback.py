"""Apply/reverse ONLY in TemporaryDirectory, with isolated API factory probes."""
import ast,hashlib,json,os,shutil,subprocess,tempfile
from pathlib import Path
P=Path(__file__).resolve().parent;ROOT=P.parents[1];S=P/'staging'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
paths=json.loads((P/'changed_files.json').read_text());assert len(paths)==7
node=next(Path('/home/nhomtote/.vscode-server/cli/servers').glob('*/server/node'))
python=ROOT/'mobile_app/.venv/bin/python'
env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1'}
with tempfile.TemporaryDirectory(prefix='totet-clean-rollback-') as directory:
    target=Path(directory);shutil.copytree(P/'baseline',target,dirs_exist_ok=True)
    (target/'tools').mkdir();shutil.copy2(S/'tools/map_selection.py',target/'tools/map_selection.py')
    (target/'mobile_app/web_map').mkdir();shutil.copy2(ROOT/'mobile_app/web_map/coordinates.js',target/'mobile_app/web_map/coordinates.js')
    snap=lambda:{name:sha(target/name) if (target/name).exists() else 'ABSENT' for name in paths}
    before=snap();probes=[]
    def probe(flag,expected):
        r=subprocess.run([str(python),str(S/'tests/rollback_probe.py'),str(target),str(flag),expected],text=True,capture_output=True,timeout=15,env=env)
        assert r.returncode==0,r.stdout+r.stderr
        probes.append(json.loads(r.stdout.strip().splitlines()[-1]))
    def syntax():
        for path in (target/'mobile_app/backend').glob('*.py'):ast.parse(path.read_text(),filename=str(path))
        for name in ['app.js','mission.js']:
            path=target/'mobile_app/web_control'/name
            if path.exists():subprocess.run([str(node),'--check',str(path)],check=True,capture_output=True,timeout=5)
    syntax();probe(0,'absent')
    for args in [('--dry-run','-p1'),('-p1',)]:
        r=subprocess.run(['patch',*args,'-i',str(P/'staged.patch')],cwd=target,text=True,capture_output=True);assert r.returncode==0,r.stdout+r.stderr
    applied=snap();assert all((target/name).read_bytes()==(S/name).read_bytes() for name in paths)
    syntax();probe(0,'absent');probe(1,'supported')
    r=subprocess.run(['patch','-R','-p1','-i',str(P/'staged.patch')],cwd=target,text=True,capture_output=True);assert r.returncode==0,r.stdout+r.stderr
    restored=snap();assert before==restored,(before,restored)
    syntax();probe(0,'absent')
    result={'status':'PASS','production_modified':False,'patch_sha256':sha(P/'staged.patch'),'candidate_paths':paths,'before':before,'applied':applied,'after_rollback':restored,'byte_equal_all_seven_slots':True,'new_files_removed':sum(v=='ABSENT' for v in restored.values()),'actual_reverse_apply':True,'probes':probes,'scope':'Real copied source/ASGI routes with runtime/hardware fixtures; no global app/start/ROS/TCP service'}
(P/'compatibility_review/ROLLBACK_RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'status':result['status'],'seven_slots_restored':True,'actual_reverse_apply':True,'API_factory_probes':len(probes),'production_modified':False},indent=2))
