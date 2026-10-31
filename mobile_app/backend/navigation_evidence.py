"""Read-only evidence catalog; no ROS, signing, authority or client-selected paths."""
import hashlib,json,os,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
KEYS=('odometry_validated','stop_under_load_verified','physical_cutoff_verified','costmap_obstacle_verified','map_environment_verified','supervised_navigation_trial')
REGISTRY=ROOT/'config/nav2_evidence_registry.json'

def verified(record, root):
    if not isinstance(record,dict):raise ValueError('Missing record')
    p=Path(record.get('path',''));resolved=p.resolve(strict=True)
    if not p.is_absolute() or not resolved.is_relative_to(root.resolve()) or not resolved.is_file():raise ValueError('Outside workspace or not file')
    if resolved.stat().st_size>2*1024*1024:raise ValueError('Evidence document too large')
    digest=hashlib.sha256(resolved.read_bytes()).hexdigest()
    if digest!=record.get('sha256'):raise ValueError('SHA mismatch')
    return str(resolved),digest

def write_registry(document, path=REGISTRY, root=ROOT):
    """Trusted local provisioning only; no HTTP write endpoint. Atomic fsync."""
    assert document['version']==1
    for r in list(document['common'].values())+list(document['maps'].values()):verified(r,root)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.nav-evidence-',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as f:json.dump(document,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def manifest(map_sha, path=REGISTRY, root=ROOT):
    try:
        raw=Path(path).read_bytes()
        if len(raw)>1024*1024:raise ValueError('Registry too large')
        doc=json.loads(raw)
        if doc['version']!=1:raise ValueError('Unsupported registry')
        common=doc['common'];maps=doc['maps'];revision=hashlib.sha256(raw).hexdigest()
    except (OSError,ValueError,KeyError,TypeError):common={};maps={};revision='MISSING'
    entries={}
    for key in KEYS:
        record=maps.get(map_sha) if key=='map_environment_verified' else common.get(key)
        try:
            p,sha=verified(record,root)
            if key=='map_environment_verified' and record.get('map_sha256')!=map_sha:raise ValueError('Map mismatch')
            missing=record.get('missing_required_facts',[])
            status='VALID' if record.get('ready_for_operator_attestation') is True else 'PARTIAL'
            entries[key]={'path':p,'sha256':sha,'status':status,'missing_required_facts':missing,'meaning':record.get('meaning',''),'map_sha256':record.get('map_sha256'),'requires_operator_confirmation':True}
        except (OSError,ValueError,KeyError,TypeError):
            entries[key]={'path':'','sha256':'','status':'MISSING','missing_required_facts':['Evidence thiếu, sai SHA hoặc không thuộc workspace/map hiện tại.'],'requires_operator_confirmation':True}
    return {'version':1,'revision':revision,'map_sha256':map_sha,'entries':entries,'grants_motion':False,'grants_approval':False}
