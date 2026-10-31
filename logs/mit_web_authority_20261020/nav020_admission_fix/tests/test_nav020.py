import importlib.util,sys,copy
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
p=Path('/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/web_release_nav2_fix/tests/test_nav_review.py')
spec=importlib.util.spec_from_file_location('prior_nav_fixture',p);prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
review=prior.review
@pytest.mark.parametrize('valid',[False,True])
def test_explicit_nav020_admission(review,valid):
 r,g,s,rs,m,calls,proof,private,request=review
 d=request['review'];d['command_profile']='NAV2_020_V2'
 d['checks']['speed_020_verified']=True
 d['evidence_files']['speed_020_verified']=copy.deepcopy(d['evidence_files']['stop_under_load_verified'])
 if valid:d['measurements']={'tested_forward_m_s':.20,'stop_time_s':.5,'stop_distance_m':.04,'free_clearance_m':1.}
 response=TestClient(r.test_app).post('/api/v1/navigation/review',headers={'X-AGV-Token':'MOCK_PIN'},json=request)
 if valid:
  assert response.status_code==200,response.text
  import json
  payload=json.loads((private/'motion_approval.json').read_text())['payload']
  assert payload['command_profile']=='NAV2_020_V2' and payload['limits']['linear_m_s']==.20
  assert g.accept(__import__('json').loads((private/'motion_approval.json').read_text()),scope='NAVIGATION_SUPERVISED',stationary=True,independent_stop_ready=True)
 else:
  assert response.status_code==409
  assert response.json()['detail']['code']=='NAVIGATION_EVIDENCE_REJECTED'
  assert not (private/'motion_approval.json').exists()
 assert r.arm_owner is None and m['armed'] is False

def test_nav020_explicit_arm_goal_expiry_fake_only(review):
 d=review[-1]['review'];d['command_profile']='NAV2_020_V2'
 d['checks']['speed_020_verified']=True
 d['evidence_files']['speed_020_verified']=copy.deepcopy(d['evidence_files']['stop_under_load_verified'])
 d['measurements']={'tested_forward_m_s':.20,'stop_time_s':.5,'stop_distance_m':.04,'free_clearance_m':1.}
 prior.test_web_release_nav_review_issuer_select_arm_goal_contract_fake_only(review)

@pytest.mark.parametrize('profile',['NAV2_EXISTING_V1','NAV2_FAKE'])
def test_baseline_and_unknown_profile(review,profile):
 r,g,s,rs,m,calls,proof,private,request=review;request['review']['command_profile']=profile
 response=TestClient(r.test_app).post('/api/v1/navigation/review',headers={'X-AGV-Token':'MOCK_PIN'},json=request)
 assert response.status_code==(200 if profile=='NAV2_EXISTING_V1' else 409),response.text
 assert m['armed'] is False and r.arm_owner is None
