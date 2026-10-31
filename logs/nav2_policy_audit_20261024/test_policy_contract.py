"""Offline pure payload checks with temporary MOCK evidence; no signing/ROS/API."""
import hashlib,sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from commissioning_operator_approval import navigation_review_payload
from pi_esp32_bridge.commissioning_authorization import NAV_CHECKS
@pytest.fixture
def fixture(tmp_path):
 f=tmp_path/'MOCK_ONLY.txt';f.write_text('MOCK ONLY: not physical robot evidence')
 proof={'path':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 return ({'operator':'MOCK_ONLY','command_profile':'NAV2_EXISTING_V1','checks':{k:True for k in NAV_CHECKS},'evidence_files':{k:dict(proof) for k in NAV_CHECKS}}, {'context':{'MOCK_ONLY':True},'map_sha256':'a'*64,'client_sha256':'b'*64,'navigation_session_id':'c'*32})
def test_010_no_numeric_fields_but_all_attestations(fixture):
 r,c=fixture;p=navigation_review_payload(r,c,now=100)
 assert p['limits']['linear_m_s']==.10
 assert p['acceptance']=={k:True for k in NAV_CHECKS}
 assert 'signature' not in p
@pytest.mark.parametrize('key',NAV_CHECKS)
def test_each_attestation_required(fixture,key):
 r,c=fixture;r['checks'][key]=False
 with pytest.raises(ValueError,match='PENDING'):navigation_review_payload(r,c,now=100)
@pytest.mark.parametrize('fault',['missing_file','bad_hash'])
def test_files_and_hash_required(fixture,fault):
 r,c=fixture;p=r['evidence_files']['stop_under_load_verified']
 p['path' if fault=='missing_file' else 'sha256']='DOES_NOT_EXIST' if fault=='missing_file' else '0'*64
 with pytest.raises(ValueError,match='Missing/mismatched'):navigation_review_payload(r,c,now=100)
def test_020_requires_numeric_stop(fixture):
 r,c=fixture;r['command_profile']='NAV2_020_V2';r['checks']['speed_020_verified']=True
 with pytest.raises(ValueError,match='measurements required'):navigation_review_payload(r,c,now=100)
def test_current_frontend_has_no_numeric_stop_validation():
 s=(ROOT/'mobile_app/web_control/app.js').read_text()
 s=s[s.index('async function issueNavigationReview()'):s.index("$('navigationIssue').onclick")]
 assert "command_profile:'NAV2_EXISTING_V1'" in s
 assert 'measurements' not in s
 assert 'if(!checks[key] || !evidence_files[key].path' in s
 assert 'navigationApprovalConfirmed' in s
