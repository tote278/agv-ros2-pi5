"""Temporary MOCK records, pure validators; no signer/ROS/API/real authority."""
import hashlib,importlib.util,json,sys
from pathlib import Path
import pytest
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge')]
spec=importlib.util.spec_from_file_location('staged_issuer',HERE/'stage/tools/commissioning_operator_approval.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from pi_esp32_bridge.commissioning_authorization import NAV_CHECKS

def proof(p):return {'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
@pytest.fixture
def case(tmp_path):
 artifacts={}
 for k in ['operator_confirmation','video','telemetry']:
  p=tmp_path/(k+'.MOCK');p.write_text('MOCK ONLY '+k);artifacts[k]=proof(p)
 doc={'policy_id':mod.NAV_FUNCTIONAL_STOP_POLICY,'command_profile':'NAV2_EXISTING_V1','operator':'MOCK_ONLY','functional_stop_observed':True,'limitations':'MOCK; no physical metrics claimed','artifacts':artifacts}
 f=tmp_path/'stop.json';f.write_text(json.dumps(doc))
 r={'operator':'MOCK_ONLY','command_profile':'NAV2_EXISTING_V1','acceptance_policy':mod.NAV_FUNCTIONAL_STOP_POLICY,'checks':{k:True for k in NAV_CHECKS},'evidence_files':{k:proof(f) for k in NAV_CHECKS}}
 c={'context':{'MOCK_ONLY':True},'map_sha256':'a'*64,'client_sha256':'b'*64,'navigation_session_id':'c'*32}
 return r,c,doc,f

def test_010_accepts_functional_no_fabricated_metrics(case):
 r,c,_,_=case;p=mod.navigation_review_payload(r,c,now=100)
 assert p['limits']['linear_m_s']==.10 and 'signature' not in p
 assert len(p['acceptance'])==6 and 'measurements' not in r
@pytest.mark.parametrize('key',NAV_CHECKS)
def test_six_checks_preserved(case,key):
 r,c,_,_=case;r['checks'][key]=False
 with pytest.raises(ValueError,match='PENDING'):mod.navigation_review_payload(r,c,now=100)
@pytest.mark.parametrize('kind',['operator_confirmation','video','telemetry'])
def test_tampered_nested_artifact_denied(case,kind):
 r,c,d,_=case;Path(d['artifacts'][kind]['path']).write_text('TAMPER')
 with pytest.raises(ValueError,match='artifact SHA'):mod.navigation_review_payload(r,c,now=100)
@pytest.mark.parametrize('field',['policy_id','command_profile','operator','functional_stop_observed','limitations','artifacts'])
def test_incomplete_stop_document_denied(case,field):
 r,c,d,f=case;d.pop(field);f.write_text(json.dumps(d));r['evidence_files']={k:proof(f) for k in NAV_CHECKS}
 with pytest.raises(ValueError):mod.navigation_review_payload(r,c,now=100)
def test_old_policy_does_not_silently_pass(case):
 r,c,_,_=case;r.pop('acceptance_policy')
 with pytest.raises(ValueError,match='policy required'):mod.navigation_review_payload(r,c,now=100)
def test_top_hash_required(case):
 r,c,_,_=case;r['evidence_files']['stop_under_load_verified']['sha256']='0'*64
 with pytest.raises(ValueError,match='Missing/mismatched'):mod.navigation_review_payload(r,c,now=100)
def test_020_unchanged(case):
 r,c,_,_=case;r['command_profile']='NAV2_020_V2'
 with pytest.raises(ValueError,match='measurements required'):mod.navigation_review_payload(r,c,now=100)
def test_frontend_only_two_semantic_edits():
 old=(HERE/'deployment_backup/mobile_app/web_control/app.js').read_text();new=(HERE/'stage/mobile_app/web_control/app.js').read_text()
 assert len(old.splitlines())==len(new.splitlines())
 assert sum(a!=b for a,b in zip(old.splitlines(),new.splitlines()))==2
 assert "acceptance_policy:'NAV2_010_FUNCTIONAL_STOP_20261024'" in new
 assert "if(!checks[key] || !evidence_files[key].path" in new
 assert "if(!$('navigationApprovalConfirmed').checked)" in new
@pytest.mark.parametrize('measurements,accepted',[
 ({'tested_forward_m_s':.20,'stop_time_s':.3,'stop_distance_m':.03,'free_clearance_m':.5},True),
 ({'tested_forward_m_s':.20,'stop_time_s':0,'stop_distance_m':.03,'free_clearance_m':.5},False),
 ({'tested_forward_m_s':.20,'stop_time_s':.3,'stop_distance_m':0,'free_clearance_m':.5},False),
 ({'tested_forward_m_s':.20,'stop_time_s':.3,'stop_distance_m':.5,'free_clearance_m':.5},False)])
def test_020_numeric_boundaries_still_enforced(case,measurements,accepted):
 r,c,_,f=case;r['command_profile']='NAV2_020_V2';r['checks']['speed_020_verified']=True;r['evidence_files']['speed_020_verified']=proof(f);r['measurements']=measurements;r.pop('acceptance_policy')
 if accepted:assert mod.navigation_review_payload(r,c,now=100)['limits']['linear_m_s']==.20
 else:
  with pytest.raises(ValueError,match='acceptance not satisfied'):mod.navigation_review_payload(r,c,now=100)


def test_deployed_frontend_autofill_never_attests():
 import re,json,hashlib
 s=(ROOT/'mobile_app/web_control/app.js').read_text()
 records=json.loads(re.search(r'Object.assign\(known, (.+)\);',s).group(1))
 assert set(records)=={'stop_under_load_verified','costmap_obstacle_verified'}
 for record in records.values():
  assert record['accepted'] is False
  assert hashlib.sha256(Path(record['path']).read_bytes()).hexdigest()==record['sha256']
 assert "if(!path.value.trim() && !sha.value.trim())" in s
 assert "if(record.accepted)$('navCheck_'+key).checked=true" in s
 assert "acceptance_policy:'NAV2_010_FUNCTIONAL_STOP_20261024'" in s

def test_deployed_issuer_matches_tested_stage():
 assert (ROOT/'tools/commissioning_operator_approval.py').read_bytes()==(HERE/'stage/tools/commissioning_operator_approval.py').read_bytes()
