import time,json,hashlib,copy
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from types import SimpleNamespace as NS
import agv_mobile_api as api
import mit_sessions as ws
from pi_esp32_bridge import commissioning_authorization as a
import commissioning_operator_approval as issuer


@pytest.fixture
def review(rig,monkeypatch):
 r,g,s,rs,m,calls,proof,private=rig
 (private/'operator.key').write_bytes(b'X'*32);(private/'operator.key').chmod(0o600)
 mux=private/'TEST_ONLY_MUX_KEY';mux.write_bytes(b'Y'*32);mux.chmod(0o600)
 monkeypatch.setattr(issuer,'configured_mux_key_path',lambda:mux)
 context=ws.navigation_review_context(r,'MOCK_PIN')
 proof_file=private/'TEST_ONLY_SYNTHETIC_EVIDENCE_NOT_REAL_ACCEPTANCE.txt'
 proof_file.write_text('TEST ONLY simulated physical acceptance. No production measurements or claims.')
 document={'operator':'TEST_OPERATOR','command_profile':'NAV2_EXISTING_V1','ttl_sec':120,
  'checks':{k:True for k in a.NAV_CHECKS},'evidence_files':{k:{'path':str(proof_file),'sha256':hashlib.sha256(proof_file.read_bytes()).hexdigest()} for k in a.NAV_CHECKS}}
 request={'command_epoch':0,'operator_confirmed':True,'context':{k:context[k] for k in ('context','navigation_session_id','client_sha256','map_sha256')},'review':document}
 return (*rig,request)


def test_web_release_nav_review_issuer_select_arm_goal_contract_fake_only(review):
 r,g,s,rs,m,calls,proof,private,request=review;client=TestClient(r.test_app);h={'X-AGV-Token':'MOCK_PIN'}
 r.operator_owner_valid=lambda t:r.auth.valid(t);r.operator_commands_enabled=lambda _:True
 r.bridge.acknowledge_control=lambda:True
 s.update(control={'command_mux':m},safety_available=True,stop_status={'state':'IDLE'})
 s['esp32']['telemetry'].update({k:{'available':True,'value':0} for k in ('rpm_left','rpm_right')})
 # No receipt: source is not reserved, no ARM or Goal.
 missing=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0})
 assert missing.status_code==409 and missing.json()['detail']['code']=='NAVIGATION_REVIEW_REQUIRED'
 assert r.web_manual is None and r.source_owner is None
 signed=client.post('/api/v1/navigation/review',headers=h,json=request)
 assert signed.status_code==200,signed.text
 receipt=json.loads((private/'motion_approval.json').read_text())
 assert receipt['payload']['scope']=='NAVIGATION_SUPERVISED' and receipt['payload']['allowed_sources']==['NAV2']
 assert signed.json()['grants_motion'] is False and r.arm_owner is None and r.web_manual is None
 selected=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0});assert selected.status_code==200,selected.text
 for _ in range(10):time.sleep(.025);proof();ws.advance_web(r)
 assert r.web_manual['phase']=='READY' and m['active_source']=='NAV2'
 assert r.navigation_motion_ready(s) and r.arm_owner is None
 # Live Goal still denied until the fake operator explicitly ARM.
 denied=client.post('/api/v1/nav/goal',headers=h,json={'x':.2,'y':.1,'yaw_deg':0.,'confirmed':True})
 assert denied.status_code==409
 arm=client.post('/api/v1/control/arm',headers=h,json={'connection_id':'link','command_epoch':0,'confirmed':True,'physical_stop_released':True});assert arm.status_code==200,arm.text
 # Reuse a fake action boundary and preview, no ROS publisher or physical Goal.
 m['armed']=True
 s.update(selected_map={'valid':True,'yaml':'TEST_MAP_ONLY'},map_loaded=True,map_identity_verified=True,localization_state='LOCALIZED',nav2_active=True)
 s['esp32']['telemetry'].update({k:{'available':True,'value':0} for k in ('rpm_left','rpm_right')})
 r.selection=lambda:{'yaml':'TEST_MAP_ONLY'};r._goal_gate_selection='TEST_MAP_ONLY';r._goal_gate_pass_epoch=0;r._goal_gate_pass_time=time.monotonic()
 from PIL import Image
 import io
 image=io.BytesIO();Image.new('L',(100,100),255).save(image,format='PNG')
 r.map_cache.meta={'width':100,'height':100,'resolution':.05,'origin_x':-2.,'origin_y':-2.,'origin_yaw':0.,'revision':1};r.map_cache.png=image.getvalue()
 r.previews['TEST_PREVIEW']={'expires':time.monotonic()+10,'kind':'goal','token':'MOCK_PIN','points':[{'x':.2,'y':.1,'yaw_deg':0.,'wait_sec':0.}],'revision':1}
 dispatched=[];r.bridge.send_goal=lambda *args:(dispatched.append(args) or True,'TEST_ONLY_ACTION')
 reply=client.post('/api/v1/nav/goal',headers=h,json={'x':.2,'y':.1,'yaw_deg':0.,'confirmed':True,'preview_id':'TEST_PREVIEW'})
 assert reply.status_code==202,reply.text
 assert dispatched==[(.2,.1,0.)]
 # Active navigation is exempt only from manual idle, not TTL/heartbeat.
 r.web_manual['activity']=time.monotonic()-40;s['nav_state']='NAVIGATING';ws.advance_web(r);assert r.web_manual['phase']=='READY'
 r.web_manual['expires']=time.monotonic();ws.advance_web(r);assert r.web_manual['reason']=='WEB_SESSION_EXPIRED' and r.arm_owner is None


@pytest.mark.parametrize('fault,code',[('pin','AUTH_REQUIRED'),('confirmation','NAVIGATION_OPERATOR_CONFIRMATION_REQUIRED'),('owner','NAVIGATION_REVIEW_REQUIRES_IDLE'),('context','NAVIGATION_REVIEW_CONTEXT_CHANGED'),('pending_physical','NAVIGATION_EVIDENCE_REJECTED'),('bad_sha','NAVIGATION_EVIDENCE_REJECTED'),('profile','NAVIGATION_REVIEW_PROFILE_INVALID')])
def test_nav_review_fails_closed_no_receipt_or_arm(review,fault,code):
 r,g,s,rs,m,calls,proof,private,request=review;h={'X-AGV-Token':'MOCK_PIN'}
 if fault=='pin':h={'X-AGV-Token':'WRONG'}
 if fault=='confirmation':request['operator_confirmed']=False
 if fault=='owner':r.source_owner='OTHER_OWNER'
 if fault=='context':request['context']['context']={**request['context']['context'],'connection_epoch_nonce':'OTHER_UART'}
 if fault=='pending_physical':request['review']['checks']['odometry_validated']=False
 if fault=='bad_sha':request['review']['evidence_files']['stop_under_load_verified']['sha256']='0'*64
 if fault=='profile':request['review']['command_profile']='WEB_MAPPING_010_V1'
 reply=TestClient(r.test_app).post('/api/v1/navigation/review',headers=h,json=request)
 assert reply.status_code in (401,409) and reply.json()['detail']['code']==code,reply.text
 assert not (private/'motion_approval.json').exists() and r.arm_owner is None


def test_nav_release_waits_for_action_cancel_not_only_ack_revoke(rig):
 r,g,s,rs,m,calls,proof,private=rig
 r.web_manual={'source':'NAV2','token':'MOCK_PIN','ident':'link','session':'a'*32,'phase':'READY','context':rs['context'],'expires':time.monotonic()+120,'activity':time.monotonic(),'deadline':time.monotonic()+5,'stop_baseline':None}
 r.source_owner='MOCK_PIN';s.update(nav_state='NAVIGATING',active_goal={'x':1},cancel_pending=False)
 cancel=[]
 def pending():cancel.append('CANCEL');s['cancel_pending']=True;return True,'TEST_ONLY_PENDING'
 r.bridge.cancel=pending
 ws.web_release(r,'OPERATOR_RELEASE')
 assert cancel==['CANCEL'] and calls[-1]=='STOP' and r.source_owner=='MOCK_PIN'
 for _ in range(4):time.sleep(.02);proof();ws.advance_web(r)
 assert r.web_manual['phase']=='WAIT_REVOKE' and r.source_owner=='MOCK_PIN'
 s.update(nav_state='CANCELED',active_goal=None,cancel_pending=False);proof();ws.advance_web(r)
 assert r.web_manual is None and r.source_owner is None
