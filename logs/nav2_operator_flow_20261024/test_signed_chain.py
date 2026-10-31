"""Official issuer/verifier + actual source/ARM/Goal handlers, temporary test keys only."""
import sys,importlib.util,json,hashlib
from pathlib import Path
sys.path[:0]=[str(Path.cwd()/'mobile_app/backend'),str(Path.cwd()/'tools'),str(Path.cwd()/'src/pi_esp32_bridge')]
OLD=Path.cwd()/'logs/mit_web_authority_20261020/web_release_nav2_fix/tests'
def load(name,f):
 spec=importlib.util.spec_from_file_location(name,OLD/f);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
fixtures=load('current_nav_chain_fixtures','conftest.py');reviews=load('current_nav_chain_review','test_nav_review.py')
rig=fixtures.rig;review=reviews.review

def install_functional_fixture(review):
 import commissioning_operator_approval as issuer
 r,g,s,rs,m,calls,proof,private,request=review
 artifacts={}
 for kind in ('operator_confirmation','video','telemetry'):
  f=private/(kind+'.TEST_ONLY');f.write_text('TEST ONLY SIMULATION, NOT PHYSICAL EVIDENCE')
  artifacts[kind]={'path':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 f=private/'functional_stop_TEST_ONLY.json'
 f.write_text(json.dumps({'policy_id':issuer.NAV_FUNCTIONAL_STOP_POLICY,'command_profile':'NAV2_EXISTING_V1','operator':'TEST_OPERATOR','functional_stop_observed':True,'limitations':'TEST ONLY; no physical claims','artifacts':artifacts}))
 request['review']['acceptance_policy']=issuer.NAV_FUNCTIONAL_STOP_POLICY
 request['review']['evidence_files']['stop_under_load_verified']={'path':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 return review

def test_official_signed_review_select_fresh_stop_arm_one_goal_and_real_ttl(review):
 reviews.test_web_release_nav_review_issuer_select_arm_goal_contract_fake_only(install_functional_fixture(review))

def test_expired_start_proof_refreshes_real_state_machine_before_explicit_arm(review):
 import time,threading
 from fastapi.testclient import TestClient
 import mit_sessions as ms
 r,g,s,rs,m,calls,proof,private,request=install_functional_fixture(review)
 r.operator_owner_valid=lambda t:r.auth.valid(t);r.operator_commands_enabled=lambda _:True
 r.bridge.acknowledge_control=lambda:True
 s.update(control={'command_mux':m},safety_available=True,stop_status={'state':'IDLE'})
 s['esp32']['telemetry'].update({k:{'available':True,'value':0} for k in ('rpm_left','rpm_right')})
 client=TestClient(r.test_app);h={'X-AGV-Token':'MOCK_PIN'}
 assert client.post('/api/v1/navigation/review',headers=h,json=request).status_code==200
 assert client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0}).status_code==200
 for _ in range(10):time.sleep(.025);proof();ms.advance_web(r)
 assert r.web_manual['phase']=='READY'
 rs['stop_transaction'].update(navigation_start_ready=False,last_stop_sent_mono=time.monotonic()-11,last_stop_ack_mono=time.monotonic()-10)
 assert {x['code'] for x in r.arm_gate()['checks'] if x['state']=='FAIL'}=={'UART_STOP_PROOF'}
 done=threading.Event()
 def transport():
  while not done.wait(.02):
   # Simulated new UART ACK after requested STOP. No production transport.
   if r.web_manual and r.web_manual['phase']=='WAIT_STOP_REFRESH':rs['stop_transaction']['navigation_start_ready']=True
   proof();ms.advance_web(r)
 worker=threading.Thread(target=transport);worker.start()
 try:
  reply=client.post('/api/v1/control/arm',headers=h,json={'connection_id':'link','command_epoch':0,'confirmed':True,'physical_stop_released':True})
  assert reply.status_code==200,reply.text
  assert r.arm_owner=='MOCK_PIN' and r.web_manual['phase']=='READY'
 finally:done.set();worker.join()
 # A real hardware safety fault still denies an ARM and cannot create a Goal.
 r.disarm('TEST_ONLY');s['hardware_stop']=True
 reply=client.post('/api/v1/control/arm',headers=h,json={'connection_id':'link','command_epoch':r.command_epoch,'confirmed':True,'physical_stop_released':True})
 assert reply.status_code==409 and r.arm_owner is None and not s.get('active_goal')
