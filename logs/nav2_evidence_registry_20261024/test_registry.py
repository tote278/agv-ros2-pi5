import importlib.util,json,hashlib
from pathlib import Path
import pytest
P=Path(__file__).parent
spec=importlib.util.spec_from_file_location('registry',P/'stage/mobile_app/backend/navigation_evidence.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
@pytest.fixture
def data(tmp_path):
 f=tmp_path/'fact.json';f.write_text('{"MOCK":true}')
 r={'path':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'ready_for_operator_attestation':True}
 doc={'version':1,'common':{k:dict(r) for k in m.KEYS if k!='map_environment_verified'},'maps':{'a':{**r,'map_sha256':'a'},'b':{**r,'map_sha256':'b'}}}
 path=tmp_path/'registry.json';m.write_registry(doc,path,tmp_path);return tmp_path,path,doc,f

def test_all_six_persist_new_reader(data):
 root,path,doc,f=data
 for _ in range(3):
  x=m.manifest('a',path,root);assert len(x['entries'])==6;assert all(e['status']=='VALID' for e in x['entries'].values());assert x['grants_motion'] is False and x['grants_approval'] is False
@pytest.mark.parametrize('key',m.KEYS)
def test_invalid_sha_denied(data,key):
 root,path,doc,f=data
 r=doc['maps']['a'] if key=='map_environment_verified' else doc['common'][key];r['sha256']='0'*64;path.write_text(json.dumps(doc))
 assert m.manifest('a',path,root)['entries'][key]['status']=='MISSING'
def test_missing_file(data):
 root,path,doc,f=data;f.unlink();assert all(e['status']=='MISSING' for e in m.manifest('a',path,root)['entries'].values())
def test_map_switch(data):
 root,path,doc,f=data
 assert m.manifest('b',path,root)['entries']['map_environment_verified']['map_sha256']=='b'
 assert m.manifest('unknown',path,root)['entries']['map_environment_verified']['path']==''
def test_partial_keeps_pair(data):
 root,path,doc,f=data;doc['common']['odometry_validated']['ready_for_operator_attestation']=False;m.write_registry(doc,path,root)
 e=m.manifest('a',path,root)['entries']['odometry_validated'];assert e['status']=='PARTIAL' and e['path'] and e['sha256']
def test_symlink_escape_and_atomic_failure(data,tmp_path_factory):
 root,path,doc,f=data;outside=tmp_path_factory.mktemp('external')/'x';outside.write_text('secret');link=root/'link';link.symlink_to(outside);doc['common']['odometry_validated'].update(path=str(link),sha256=hashlib.sha256(outside.read_bytes()).hexdigest());before=path.read_bytes()
 with pytest.raises(ValueError):m.write_registry(doc,path,root)
 assert path.read_bytes()==before
