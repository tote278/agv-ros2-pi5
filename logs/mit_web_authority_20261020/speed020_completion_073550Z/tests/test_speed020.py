import sys,time,json,copy,hashlib,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from test_nav_scope import payload
from test_nav_api import rig
from pi_esp32_bridge import commissioning_authorization as a
import mit_sessions as sessions
import agv_mobile_api as api
from totet_command_arbiter.node import manual_trial_metadata
from totet_command_arbiter.client import LeaseInput

def web_payload(g):
 p=payload(g);p.update(scope=a.WEB_SCOPE,operation_mode='MAPPING_MANUAL',allowed_sources=['WEB'],control_mode=a.MANUAL_OPEN_LOOP,command_profile=a.WEB_020_PROFILE,limits=a.WEB_PROFILES[a.WEB_020_PROFILE],acceptance={k:True for k in a.WEB_020_CHECKS},web_session_id=p.pop('navigation_session_id'))
 return p

@pytest.mark.parametrize('source',['WEB','NAV2'])
def test_new_profile_exact_boundary(source):
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);p=web_payload(g) if source=='WEB' else payload(g)
 if source=='NAV2':p.update(command_profile=a.NAV_020_PROFILE,limits=a.NAV_PROFILES[a.NAV_020_PROFILE],acceptance={**p['acceptance'],'speed_020_verified':True})
 assert g.accept(a.sign_payload(p,b'X'*32),scope=p['scope'],stationary=source=='NAV2',independent_stop_ready=True)
 snap=g.manual_snapshot();assert manual_trial_metadata(snap)[0];assert g.manual_velocity_allowed(.20,0) and not g.manual_velocity_allowed(.201,0)
 c=LeaseInput(source,lambda _:None);c.update(json.dumps({'version':1,'issued_at':time.time(),'lease_id':'f'*32,'active_source':source,'phase':'SELECTED','armed':True,'healthy':True,'motion_authorized':True,'command_profile':p['command_profile'],'command_limits':p['limits'],'armed_at_unix':0}))
 assert c.send(.20,0);assert not c.send(.201,0);assert c.send(-p['limits']['reverse_m_s'],0);assert not c.send(-p['limits']['reverse_m_s']-.01,0)
 c.source='KEYBOARD';assert not c.send(.1,0)

@pytest.mark.parametrize('fault',['evidence','expired','signature','source','limits','stop','profile_upgrade'])
def test_web020_bad_grants_blocked(fault):
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);p=web_payload(g)
 if fault=='evidence':p['acceptance']['stop_under_load_verified']=False
 if fault=='expired':p.update(issued_at_unix=time.time()-10,expires_at_unix=time.time()-1)
 if fault=='source':p['allowed_sources']=['KEYBOARD']
 if fault=='limits':p['limits']={**p['limits'],'linear_m_s':.21}
 if fault=='profile_upgrade':p['command_profile']='WEB_MAPPING_010_V1'
 assert not g.accept(a.sign_payload(p,b'Z'*32 if fault=='signature' else b'X'*32),scope=a.WEB_SCOPE,stationary=False,independent_stop_ready=fault!='stop')

def test_old_receipt_retains_limits():
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);p=payload(g);assert g.accept(a.sign_payload(p,b'X'*32),scope=a.NAV_SCOPE,stationary=True,independent_stop_ready=True)
 assert g.manual_velocity_allowed(.10,0) and not g.manual_velocity_allowed(.20,0)
 from commissioning_operator_approval import web_session_payload
 g.revoke('TEST');p=web_session_payload(g.context(),'b'*32)
 assert g.accept(a.sign_payload(p,b'X'*32),scope=a.WEB_SCOPE,stationary=False,independent_stop_ready=True)
 assert g.manual_velocity_allowed(.10,0) and not g.manual_velocity_allowed(.20,0)

def test_http_clamp_uses_grant_and_deadman():
 emitted=[];t=api.TeleopSafety(lambda v,w:emitted.append((v,w)))
 limits=a.WEB_PROFILES[a.WEB_020_PROFILE];assert t.command(.30,.40,250,now=1,limits=limits)[:2]==(.20,.15)
 assert t.command(-.20,0,250,now=1,limits=limits)[0]==-.03
 assert t.tick(now=1.251) and emitted[-1]==(0.,0.)
 assert t.command(.20,0,250,now=2)[0]==.10
 t.stop();assert emitted[-1]==(0.,0.)

def test_web020_session_missing_receipt_does_not_claim(rig):
 r,g,s,rs,m,calls,proof,private=rig
 with pytest.raises(api.HTTPException) as e:sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch,source='WEB')
 assert e.value.detail['code']=='SPEED020_REVIEW_REQUIRED';assert r.source_owner is None and not calls

def test_web020_session_grant_release_in_nav_mode(rig):
 r,g,s,rs,m,calls,proof,private=rig
 ctx=sessions.navigation_review_context(r,'MOCK_PIN','WEB');p=web_payload(g);p.update({k:ctx[k] for k in ('web_session_id','client_sha256','map_sha256')})
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 q=sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch,source='WEB');proof();rs['stop_transaction']['manual_start_ready']=True
 for _ in range(5):sessions.advance_web(r)
 assert r.web_manual['phase']=='READY' and m['active_source']=='WEB';assert r.manual_motion_ready(s)
 assert r.arm_owner is None
 with pytest.raises(api.HTTPException):sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch,source='NAV2')
 sessions.web_release(r,'RELEASE');proof()
 for _ in range(3):sessions.advance_web(r)
 assert r.web_manual is None and r.source_owner is None

def test_no_web_authority_on_navigation_receipt(rig):
 r,g,s,rs,m,calls,proof,private=rig
 ctx=sessions.navigation_review_context(r,'MOCK_PIN','WEB');p=payload(g)
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 with pytest.raises(api.HTTPException):sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch,source='WEB')
 assert r.source_owner is None


def test_nav_profile_parameter_set_and_readback():
 from concurrent.futures import Future
 from threading import RLock
 settings={};b=object.__new__(api.RosBridge);b.command_mux=NS(snapshot=lambda:{'armed':False,'last_output':[0.,0.]})
 b.types={'SetParameters':NS(Request=lambda:NS()),'GetParameters':NS(Request=lambda:NS())};b.nav_speed_setters={};b.nav_speed_getters={}
 def completed(value):f=Future();f.set_result(value);return f
 for owner in ('controller_server','velocity_smoother'):
  def set_values(req,k=owner):
   settings[k]={p.name:p.value for p in req.parameters};return completed(NS(results=[NS(successful=True) for p in req.parameters]))
  def get_values(req,k=owner):return completed(NS(values=[settings[k][name] for name in req.names]))
  b.nav_speed_setters[owner]=NS(service_is_ready=lambda:True,call_async=set_values)
  b.nav_speed_getters[owner]=NS(service_is_ready=lambda:True,call_async=get_values)
 assert b.configure_navigation_profile('NAV2_020_V2').result() is True
 assert settings['controller_server']['FollowPath.max_vel_x'].double_value==.20
 assert list(settings['velocity_smoother']['max_velocity'].double_array_value)==[.20,0.,.30]
 assert b.configure_navigation_profile('NAV2_EXISTING_V1').result() is True
 assert settings['controller_server']['FollowPath.max_vel_x'].double_value==.10
 b.command_mux=NS(snapshot=lambda:{'armed':True,'last_output':[0.,0.]})
 assert b.configure_navigation_profile('NAV2_020_V2').result() is False

def test_nav_feedback_eta_real_duration_only():
 from threading import RLock
 b=object.__new__(api.RosBridge);b.lock=RLock();b.cancel_pending=False
 api.RosBridge._goal_feedback(b,NS(feedback=NS(distance_remaining=1.2,navigation_time=NS(sec=2,nanosec=0),estimated_time_remaining=NS(sec=6,nanosec=500000000))))
 assert b.estimated_time_remaining==6.5 and b.distance_remaining==1.2

def test_official_issuer020_rejects_missing_measurement(tmp_path):
 from commissioning_operator_approval import navigation_review_payload
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32)
 ctx={'context':g.context(),'web_session_id':'b'*32,'client_sha256':'c'*64,'map_sha256':'d'*64}
 proof=tmp_path/'MOCK_ONLY';proof.write_text('SYNTHETIC; NOT PHYSICAL PASS')
 review={'operator':'MOCK_OPERATOR','command_profile':'WEB_MAPPING_020_V1','checks':{k:True for k in a.WEB_020_CHECKS},'evidence_files':{k:{'path':str(proof),'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()} for k in a.WEB_020_CHECKS}}
 with pytest.raises(ValueError):navigation_review_payload(review,ctx,scope=a.WEB_SCOPE)
 review['measurements']={'tested_forward_m_s':.20,'stop_time_s':.8,'stop_distance_m':.08,'free_clearance_m':1.}
 p=navigation_review_payload(review,ctx,scope=a.WEB_SCOPE)
 assert p['command_profile']=='WEB_MAPPING_020_V1' and p['allowed_sources']==['WEB']
 review['measurements']['tested_forward_m_s']=.10
 with pytest.raises(ValueError):navigation_review_payload(review,ctx,scope=a.WEB_SCOPE)

def test_nav_goal_http_fake_action_and_revoke(rig):
 from fastapi.testclient import TestClient
 r,g,s,rs,m,calls,proof,private=rig
 context=sessions.navigation_review_context(r,'MOCK_PIN');p=payload(g);p.update({k:context[k] for k in ('navigation_session_id','client_sha256','map_sha256')})
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch);proof()
 for _ in range(6):sessions.advance_web(r)
 r.arm_owner='MOCK_PIN';r.arm_connection='link';r.arm_epoch=r.command_epoch;r.operator_owner_valid=lambda token:True
 s.update(safety_available=True,stop_status={'state':'IDLE'},selected_map={'valid':True,'yaml':'MOCK_MAP'})
 r._goal_gate_pass_time=time.monotonic();r._goal_gate_selection='MOCK_MAP';r.consume_preview=lambda *args:None
 dispatched=[];r.bridge.send_goal=lambda x,y,yaw:(dispatched.append((x,y,yaw)) or True,'MOCK_ACTION_ONLY')
 client=TestClient(r.test_app);headers={'X-AGV-Token':'MOCK_PIN'}
 response=client.post('/api/v1/nav/goal',headers=headers,json={'x':.3,'y':0,'yaw_deg':0,'confirmed':True})
 assert response.status_code==202,response.text
 assert dispatched==[(.3,0.,0.)]
 g.revoke('MOCK_RECONNECT',invalidate_connection=True);rs['manual_approval']=g.manual_snapshot()
 response=client.post('/api/v1/nav/goal',headers=headers,json={'x':.4,'y':0,'yaw_deg':0,'confirmed':True})
 assert response.status_code==409 and len(dispatched)==1


def test_arm_ack_follows_signed_scope_not_screen_mode(rig):
 r,g,s,rs,m,calls,proof,private=rig
 ctx=sessions.navigation_review_context(r,'MOCK_PIN','WEB');p=web_payload(g);p.update({k:ctx[k] for k in ('web_session_id','client_sha256','map_sha256')})
 assert g.accept(a.sign_payload(p,b'X'*32),scope=a.WEB_SCOPE,stationary=False,independent_stop_ready=True)
 rs.update(manual_approval=g.manual_snapshot(),motion_permitted=True);rs['stop_transaction']['manual_start_ready']=True
 assert s['mode']=='NAVIGATION'
 b=NS(snapshot=lambda:s)
 assert api.RosBridge.acknowledge_control(b) is True
 rs['manual_approval']['authorized']=False
 assert api.RosBridge.acknowledge_control(b) is False


def test_web020_expiry_reconnect_no_replay():
 clock=[100.];wall=[time.time()];g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32,clock=lambda:clock[0],wall=lambda:wall[0]);p=web_payload(g);p.update(issued_at_unix=wall[0],expires_at_unix=wall[0]+1)
 t=a.sign_payload(p,b'X'*32);assert g.accept(t,scope=a.WEB_SCOPE,stationary=False,independent_stop_ready=True)
 clock[0]+=2;wall[0]+=2;assert not g.manual_permission('WEB')
 g.revoke('UART_RECONNECT',invalidate_connection=True);assert not g.accept(t,scope=a.WEB_SCOPE,stationary=False,independent_stop_ready=True)

def test_web020_idle_release_requires_new_ack(rig):
 r,g,s,rs,m,calls,proof,private=rig;ctx=sessions.navigation_review_context(r,'MOCK_PIN','WEB');p=web_payload(g);p.update({k:ctx[k] for k in ('web_session_id','client_sha256','map_sha256')})
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch,source='WEB');proof();rs['stop_transaction']['manual_start_ready']=True
 for _ in range(5):sessions.advance_web(r)
 assert r.web_manual['phase']=='READY'
 r.web_manual['activity']-=31;sessions.advance_web(r)
 assert r.web_manual['phase']=='RELEASING' and r.source_owner=='MOCK_PIN'
 sessions.advance_web(r);assert r.source_owner=='MOCK_PIN' # unchanged ACK cannot release owner
 proof()
 for _ in range(3):sessions.advance_web(r)
 assert r.web_manual is None and r.source_owner is None and r.arm_owner is None

def test_nav_config_failure_keeps_disarmed_no_authorize(rig):
 r,g,s,rs,m,calls,proof,private=rig;ctx=sessions.navigation_review_context(r,'MOCK_PIN');p=payload(g);p.update({k:ctx[k] for k in ('navigation_session_id','client_sha256','map_sha256')})
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 r.bridge.configure_navigation_profile=lambda _:NS(done=lambda:True,result=lambda:False)
 sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch);proof();sessions.advance_web(r);sessions.advance_web(r)
 assert r.web_manual['phase']=='RELEASING' and r.arm_owner is None and not g.manual_permission()


def test_capabilities_do_not_report_expired_grant_as_authorized(rig):
 from fastapi.testclient import TestClient
 r,g,s,rs,m,calls,proof,private=rig;client=TestClient(r.test_app)
 rs['manual_approval']={'authorized':False,'limits':a.WEB_PROFILES[a.WEB_020_PROFILE]}
 assert client.get('/api/v1/control/capabilities').json()['authorized_limits'] is None
 rs['manual_approval']['authorized']=True
 assert client.get('/api/v1/control/capabilities').json()['authorized_limits']['linear_m_s']==.20
 s['robot_safety']['fresh']=False
 assert client.get('/api/v1/control/capabilities').json()['authorized_limits'] is None


def test_local_keyboard_in_navigation_keeps_manual_scope(rig,monkeypatch):
 r,g,s,rs,m,calls,proof,private=rig
 p={'action':'open','nonce':'LOCAL_MOCK_NONCE','uid':1000,'pid':123,'start_ticks':'456','tty':'/dev/pts/99','sequence':1}
 monkeypatch.setattr(api,'verify_local_keyboard',lambda *args:p)
 r._local_terminal_valid=lambda value:True;r.local_commands_enabled=lambda:True;r.expire_local_keyboard=lambda:None
 result=r.local_keyboard_action({})
 assert r.local_keyboard and r.arm_owner is None and calls==['STOP']
 ident=r.local_keyboard['ident'];payout=__import__('commissioning_operator_approval').local_keyboard_session_payload(g.context(),r.local_keyboard['identity'],ident)
 assert g.accept(a.sign_payload(payout,b'X'*32),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
 rs.update(manual_approval=g.manual_snapshot(),motion_permitted=True);rs['stop_transaction']['manual_start_ready']=True
 m.update(phase='SELECTED',active_source='KEYBOARD');r.source_selection_live=lambda:True
 assert r.manual_motion_ready(s) is True
 gate=r.arm_gate({**s,'control':{'command_mux':m},'safety_available':True,'stop_status':{'state':'IDLE'}})
 assert not any(c['code']=='NAVIGATION_AUTHORIZATION' for c in gate['checks'])
 assert r.arm_owner is None and g.manual_snapshot()['odometry_trusted'] is False

def test_local_keyboard_cannot_take_navigation_with_active_goal(rig,monkeypatch):
 r,g,s,rs,m,calls,proof,private=rig
 p={'action':'open','nonce':'LOCAL_MOCK_NONCE','uid':1000,'pid':123,'start_ticks':'456','tty':'/dev/pts/99','sequence':1}
 monkeypatch.setattr(api,'verify_local_keyboard',lambda *args:p)
 r._local_terminal_valid=lambda value:True;r.local_commands_enabled=lambda:True;r.expire_local_keyboard=lambda:None
 s.update(active_goal={'x':1,'y':1},nav_state='NAVIGATING')
 with pytest.raises(api.HTTPException) as err:r.local_keyboard_action({})
 assert err.value.detail['code']=='LOCAL_SOURCE_BUSY_OR_NOT_READY' and not calls and r.local_keyboard is None


@pytest.mark.parametrize('profile',['WEB_MAPPING_020_V1','NAV2_020_V2'])
def test_local_signature_cannot_impersonate_new_profiles(profile):
 import os
 from commissioning_operator_approval import local_keyboard_session_payload
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32)
 p=local_keyboard_session_payload(g.context(),{'uid':os.geteuid(),'pid':123,'start_ticks':'456','tty':'/dev/pts/99'},'b'*32)
 p.update(command_profile=profile,limits=a.COMMAND_PROFILES[profile])
 assert not g.accept(a.sign_payload(p,b'X'*32),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)


@pytest.mark.parametrize('scope',['WEB_MANUAL_SESSION','NAVIGATION_SUPERVISED'])
def test_official_cli_speed020_template(scope,capsys):
 from commissioning_operator_approval import main
 assert main(['--scope',scope,'--template'])==0
 template=json.loads(capsys.readouterr().out)
 assert template['command_profile'] in ('WEB_MAPPING_020_V1','NAV2_020_V2')
 assert not any(template['checks'].values()) and all(v is None for v in template['measurements'].values())


def test_bounded_wait_recovery_xml_matches_installed_contract():
 import xml.etree.ElementTree as ET
 from test_nav_api import ROOT
 root=ET.parse(ROOT/'src/pi_esp32_bridge/config/totet_nav_wait_recovery.xml').getroot()
 recovery=root.find('./BehaviorTree/RecoveryNode');assert recovery.get('number_of_retries')=='1'
 assert len(recovery)==2 and recovery[0].tag=='PipelineSequence'
 assert [x.tag for x in recovery[1][0]]==['WouldAControllerRecoveryHelp','WouldAPlannerRecoveryHelp']
 assert recovery[1][1].tag=='Wait' and recovery[1][1].get('wait_duration')=='1.0'
 assert not any(x.tag in ('Spin','BackUp','DriveOnHeading','ClearEntireCostmap') for x in root.iter())
 assert len(list(root.iter('ComputePathToPose')))==1 and len(list(root.iter('FollowPath')))==1
 official=ET.parse('/opt/ros/jazzy/share/nav2_bt_navigator/behavior_trees/navigate_to_pose_w_replanning_and_recovery.xml').getroot()
 assert {x.tag for x in root.iter()}<={x.tag for x in official.iter()}


def test_real_bridge_goal_method_uses_server_bounded_tree_fake_transport():
 from threading import RLock
 from nav2_msgs.action import NavigateToPose
 from builtin_interfaces.msg import Time
 captured=[];b=object.__new__(api.RosBridge);b.lock=RLock();b.nav_state='IDLE';b.types={'NavigateToPose':NavigateToPose}
 b.motion_allowed=lambda:True;b.command_mux=NS(snapshot=lambda:{'available':True},input=NS(state={'active_source':'NAV2'}))
 b.node=NS(get_clock=lambda:NS(now=lambda:NS(to_msg=lambda:Time())))
 b.action_client=NS(wait_for_server=lambda timeout:True,send_goal_async=lambda goal,feedback_callback:(captured.append(goal) or NS(add_done_callback=lambda cb:None)))
 ok,_=b.send_goal(.3,.2,90)
 assert ok and len(captured)==1 and captured[0].pose.header.frame_id=='map'
 assert captured[0].behavior_tree.endswith('/config/totet_nav_wait_recovery.xml')
 captured.clear();b.motion_allowed=lambda:False;b.nav_state='IDLE'
 assert b.send_goal(.4,0,0)[0] is False and not captured
