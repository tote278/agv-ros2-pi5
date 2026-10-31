"""Only verify/copy/patch inside a temporary directory. NEVER deploy or contact ROS/API."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,shutil,ast,os
ROOT=Path(__file__).resolve().parents[2];REPORT=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    reference=Path(os.environ.get('TOTET_PRODUCTION_SHA_REFERENCE',str(REPORT/'baseline_sha.json')))
    protected=json.loads(reference.read_text())
    for rel,h in protected.items():
        p=(ROOT/rel).resolve();assert ROOT in p.parents and sha(p)==h,rel+' changed; stop'
    changed=json.loads((REPORT/'changed_files.json').read_text())
    with tempfile.TemporaryDirectory(prefix='totet-mission-patch-check-') as d:
        target=Path(d)
        shutil.copytree(REPORT/'baseline',target,dirs_exist_ok=True)
        for args in [['--dry-run','-p1'],['-p1']]:
            r=subprocess.run(['patch',*args,'-i',str(REPORT/'staged.patch')],cwd=target,text=True,capture_output=True)
            if r.returncode:raise RuntimeError(r.stdout+r.stderr)
        for rel in changed:assert (target/rel).read_bytes()==(REPORT/'staging'/rel).read_bytes(),rel
        r=subprocess.run(['patch','--dry-run','-R','-p1','-i',str(REPORT/'staged.patch')],cwd=target,text=True,capture_output=True)
        assert r.returncode==0,r.stdout+r.stderr
    for p in (REPORT/'staging').rglob('*.py'):
        if '__pycache__' not in p.parts:ast.parse(p.read_text(),filename=str(p))
    result={'status':'STAGED_NOT_DEPLOYED','production_hashes_unchanged':len(protected),'patch_files':len(changed),
            'patch_replay_byte_equal':True,'reverse_dry_run_in_temporary_copy':True,'python_syntax':True,'production_write':False}
    (REPORT/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
