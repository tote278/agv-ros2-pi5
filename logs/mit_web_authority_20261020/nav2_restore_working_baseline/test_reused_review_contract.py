"""Changed Web review submission -> existing API/issuer/STOP/select, fake only."""
import importlib.util,hashlib,time
from pathlib import Path
from fastapi.testclient import TestClient
P=Path('/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/web_release_nav2_fix/tests')
def module(name,file):
 spec=importlib.util.spec_from_file_location(name,P/file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
fixtures=module('reuse_contract_fixtures','conftest.py');reviews=module('reuse_contract_review','test_nav_review.py')
rig=fixtures.rig
review=reviews.review

def test_changed_web_review_reuses_file_proofs_then_admits_nav_only_after_ack(review):
 r,g,s,rs,m,calls,proof,private,request=review
 root=Path('/home/nhomtote/robot_ws');h={'X-AGV-Token':'MOCK_PIN'};client=TestClient(r.test_app)
 import mit_sessions as ws
 records={
  'map_environment_verified':root/'logs/mit_web_authority_20261020/nav2_completion/operator_map_acceptance.txt',
  'physical_cutoff_verified':root/'logs/manual_policy_20261018/local_keyboard_113555Z/approved_operator_review/review.json'}
 for k,path in records.items():request['review']['evidence_files'][k]={'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
 # Actual files are read for hash validation; no signature/secret is taken from them.
 # All other evidence, operator/PIN, map/context/transport/key are fixture TEST_ONLY.
 request['review']['checks']['physical_cutoff_verified']=False
 denied=client.post('/api/v1/navigation/review',headers=h,json=request)
 assert denied.status_code==409 and denied.json()['detail']['code']=='NAVIGATION_EVIDENCE_REJECTED'
 assert not (private/'motion_approval.json').exists() and r.source_owner is None
 request['review']['checks']['physical_cutoff_verified']=True # fake operator accepts continuity in test only
 signed=client.post('/api/v1/navigation/review',headers=h,json=request)
 assert signed.status_code==200 and signed.json()['grants_motion'] is False
 assert m['armed'] is False and r.arm_owner is None
 selected=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0})
 assert selected.status_code==200 and selected.json()['phase']=='WAIT_STOP'
 for _ in range(10):time.sleep(.025);proof();ws.advance_web(r)
 assert r.web_manual['phase']=='READY' and m['phase']=='SELECTED' and m['active_source']=='NAV2'
 assert rs['manual_approval']['scope']=='NAVIGATION_SUPERVISED' and rs['manual_approval']['authorized'] is True
 assert 'STOP' in calls and m['armed'] is False and r.arm_owner is None
