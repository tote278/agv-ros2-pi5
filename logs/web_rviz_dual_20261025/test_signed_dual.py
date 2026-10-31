"""Existing real issuer/verifier, TEMP test keys/evidence, fake UART/action only."""
import importlib.util,time,io
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
import mit_sessions as ms
ROOT=Path.cwd()
spec=importlib.util.spec_from_file_location('dual_signed_base',ROOT/'logs/nav2_operator_flow_20261024/test_signed_chain.py');b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
rig=b.rig;review=b.review

def test_official_receipt_select_web_arm_once_planner_confirm_two_goals_then_revoke(review):
 r,g,s,rs,m,calls,proof,private,request=b.install_functional_fixture(review)
 r.bridge.rviz_goal_gated=lambda:True;r.bridge.initial_pose_input_safe=lambda:True;r.operator_owner_valid=lambda t:r.auth.valid(t);r.operator_commands_enabled=lambda _:True;r.bridge.acknowledge_control=lambda:True
 s.update(control={'command_mux':m},safety_available=True,stop_status={'state':'IDLE'})
 s['esp32']['telemetry'].update({k:{'available':True,'value':0,'age_sec':.01} for k in ('rpm_left','rpm_right','pwm_left','pwm_right')})
 client=TestClient(r.test_app);h={'X-AGV-Token':'MOCK_PIN'}
 q=client.post('/api/v1/navigation/review',headers=h,json=request);assert q.status_code==200,q.text
 q=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0,'navigation_client':'WEB'});assert q.status_code==200,q.text
 for _ in range(10):time.sleep(.025);proof();ms.advance_web(r)
 assert r.web_manual['phase']=='READY' and r.web_manual['navigation_client']=='WEB'
 m['lease_id']='a'*32
 q=client.post('/api/v1/control/arm',headers=h,json={'connection_id':'link','command_epoch':0,'confirmed':True,'physical_stop_released':True});assert q.status_code==200,q.text
 m.update(armed=True,healthy=True,last_output=[0.,0.])
 s.update(selected_map={'valid':True,'yaml':'TEST_MAP_ONLY'},map_loaded=True,map_identity_verified=True,localization_state='LOCALIZED',nav2_active=True,safety_stop=True)
 r.selection=lambda:{'yaml':'TEST_MAP_ONLY'};r._goal_gate_selection='TEST_MAP_ONLY';r._goal_gate_pass_epoch=0
 img=io.BytesIO();Image.new('L',(100,100),255).save(img,format='PNG');r.map_cache.png=img.getvalue();r.map_cache.meta={'width':100,'height':100,'resolution':.05,'origin_x':-2.,'origin_y':-2.,'origin_yaw':0.,'revision':1}
 r.bridge.plan_rviz_path=lambda p:{'ready':True,'path':[{'x':0,'y':0},p],'length_m':.25}
 dispatched=[];r.bridge.send_goal=lambda *a:(dispatched.append(a) or True,'TEST_ONLY_ACTION')
 lease=m['lease_id'];receipt_expiry=r.web_manual['expires'];epoch=r.command_epoch
 for x in (.2,.3):
  q=client.post('/api/v1/control/preview',headers=h,json={'kind':'goal','points':[{'x':x,'y':.1,'yaw_deg':0.}]});assert q.status_code==200,q.text
  p=q.json();assert p['planner_checked'] and len(dispatched)==(0 if x==.2 else 1)
  r._goal_gate_pass_time=time.monotonic()
  body={**p['points'][0],'preview_id':p['preview_id'],'confirmed':True}
  q=client.post('/api/v1/nav/goal',headers=h,json=body);assert q.status_code==202,q.text
  assert client.post('/api/v1/nav/goal',headers=h,json=body).status_code==409
  s['nav_state']='SUCCEEDED';s['active_goal']=None;r.arbiter.sync(s['nav_state'],False)
  assert r.arm_owner=='MOCK_PIN' and m['lease_id']==lease and r.command_epoch==epoch and r.web_manual['expires']==receipt_expiry
 assert len(dispatched)==2
 # No implicit mode mutation or second owner during live session.
 q=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':0,'navigation_client':'RVIZ'});assert q.status_code==409
 assert r.web_manual['navigation_client']=='WEB'
 r.web_manual['expires']=time.monotonic();ms.advance_web(r)
 assert r.web_manual['phase']=='RELEASING' and r.arm_owner is None
