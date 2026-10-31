from pathlib import Path
import difflib,hashlib,json,tarfile
p=Path(__file__).parent;stage=p/'staging';base=p/'baseline';root=p.parents[1]
sha=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
changes=[];records=[];patch=[]
for f in sorted((stage/'mobile_app').rglob('*')):
    if not f.is_file() or '__pycache__' in f.parts or f.suffix not in ('.py','.js','.html','.css'):continue
    rel=f.relative_to(stage);old=base/rel
    if old.is_file() and old.read_bytes()==f.read_bytes() or f.name=='mission_mock.html':continue
    changes.append(str(rel));records.append({'path':str(rel),'before_sha256':sha(old) if old.exists() else None,'staged_sha256':sha(f)})
    patch+=difflib.unified_diff(old.read_text().splitlines(True) if old.exists() else [],f.read_text().splitlines(True),fromfile='a/'+str(rel) if old.exists() else '/dev/null',tofile='b/'+str(rel))
(p/'staged.patch').write_text(''.join(patch));(p/'changed_files.json').write_text(json.dumps(changes,indent=2)+'\n');(p/'change_sha.json').write_text(json.dumps(records,indent=2)+'\n')
# Explicit read-only checkpoint protection, no weight loads or training.
ref=root/'logs/totet_ai_v2_recovery_20261026/historical_model_hashes.json'
check={f:{'sha256':h,'unchanged':sha(Path(f))==h} for f,h in json.loads(ref.read_text()).items()}
new=root/'totet_nav_ai_v1/checkpoints/classroom_v2_recovery/A_20261026T032227_418875Z/summary.json'
for row in json.loads(new.read_text()).values():
    if isinstance(row,dict) and 'checkpoint' in row and 'sha256' in row:check[row['checkpoint']]={'sha256':row['sha256'],'unchanged':sha(Path(row['checkpoint']))==row['sha256']}
assert all(v['unchanged'] for v in check.values())
(p/'ai_checkpoint_protection.json').write_text(json.dumps(check,indent=2)+'\n')
(p/'source_sha.json').write_text(json.dumps({str(f.relative_to(stage)):sha(f) for f in sorted(stage.rglob('*')) if f.is_file() and '__pycache__' not in f.parts and '.pytest_cache' not in f.parts and 'data' not in f.relative_to(stage).parts},indent=2)+'\n')
archive=p/'STAGED_SOURCE.tar.gz'
with tarfile.open(archive,'w:gz') as tf:
    for f in sorted(stage.rglob('*')):
        if f.is_file() and '__pycache__' not in f.parts and '.pytest_cache' not in f.parts and 'data' not in f.relative_to(stage).parts:tf.add(f,arcname=Path('staging')/f.relative_to(stage))
print('Patch7files, source archive, sourceSHA and12model protection records prepared; no deployment.')
