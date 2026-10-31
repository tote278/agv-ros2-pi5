import sys,time,threading,json
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path(__file__).resolve().parents[4]
sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'src/totet_command_arbiter'),str(ROOT/'tools')]
import agv_mobile_api as api
from totet_command_arbiter.client import LeaseInput

def web_client():
 c=LeaseInput('WEB',lambda _:None);c.update(json.dumps({'version':1,'issued_at':time.time(),'lease_id':'a'*32,
 'phase':'SELECTED','active_source':'WEB','motion_authorized':True,'command_profile':'WEB_MAPPING_010_V1',
 'armed':True,'healthy':True,'armed_at_unix':0,'command_limits':{'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15}}));return c

def test_web_approved_profile_can_send_at_existing_limits():
 c=web_client();assert c.send(.10,.15);assert c.send(-.03,0);assert not c.send(.1001,0);assert not c.send(0,.1501)

def test_web_profile_wrong_source_and_stale_rejected():
 c=web_client();c.source='KEYBOARD';assert not c.send(.05,0)
 c=web_client();c.seen-=1;assert not c.send(.05,0)

@pytest.fixture
def runtime(monkeypatch):
 monkeypatch.setattr(api,'private_key',lambda _:b'X'*32);monkeypatch.setattr(api.ControlAuth,'_stored_pin',lambda _:None)
 return api.create_app(mock=True,start_runtime=False).state.runtime

def test_web_open_loop_uses_stop_proof_without_faking_encoder_stationary(runtime):
 r=runtime;r.mock=False;r.manual_motion_ready=lambda _:True;r.operator_commands_enabled=lambda _:True
 s={'mode':'MAPPING','control':{'command_mux':{'active_source':'WEB'}},'robot_safety':{'fresh':True,'status':{
 'ultrasonic_role':'OPTIONAL_TELEMETRY','manual_approval':{'scope':'WEB_MANUAL_SESSION','authorized':True,'operation_mode':'MAPPING_MANUAL',
 'acceptance_stage':'WEB_SESSION','control_mode':'MANUAL_OPEN_LOOP','command_profile':'WEB_MAPPING_010_V1','allowed_sources':['WEB'],
 'web_session_id':'a'*32,'operator_stationary_observed':False,'physical_verification':'NOT_ASSERTED_BY_WEB_AUTH','odometry_trusted':False,
 'limits':{'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15}},
 'stop_transaction':{'stationary_verified':False,'manual_start_ready':True,'last_stop_sent_mono':time.monotonic()-.02,'last_stop_ack_mono':time.monotonic()-.01}}}}
 gate=r.arm_gate(s);assert gate['control_mode']=='MANUAL_OPEN_LOOP';assert next(x for x in gate['checks'] if x['code']=='UART_STOP_PROOF')['state']=='PASS'
 assert s['robot_safety']['status']['stop_transaction']['stationary_verified'] is False
 s['robot_safety']['status']['stop_transaction']['manual_start_ready']=False
 assert next(x for x in r.arm_gate(s)['checks'] if x['code']=='UART_STOP_PROOF')['state']=='FAIL'

def test_nav_arm_reports_separate_missing_grant_and_unverified_odometry(runtime):
 r=runtime;r.mock=False;r.operator_commands_enabled=lambda _:True
 gate=r.arm_gate({'mode':'NAVIGATION','robot_safety':{'fresh':True,'status':{'ultrasonic_role':'OPTIONAL_TELEMETRY'}},'control':{'command_mux':{}}})
 codes={x['code'] for x in gate['checks'] if x['state']=='FAIL'}
 assert {'NAVIGATION_AUTHORIZATION','ODOMETRY_UNVERIFIED'}<=codes;assert 'MANUAL_APPROVAL' not in codes

def test_initialpose_comparison_yaw_wrap_and_no_fake_estimate():
 r={'frame':'map','x':1.,'y':2.,'yaw_deg':179.}
 d=api.initial_pose_comparison(r,{'available':True,'frame':'map','x':1.03,'y':1.96,'yaw_deg':-179.})
 assert d['distance_m']==pytest.approx(.05);assert d['yaw_delta_deg']==pytest.approx(2.)
 assert api.initial_pose_comparison(r,{'available':False})['available'] is False

def test_mux_stop_worker_does_not_create_direct_cmdvel_publisher(monkeypatch):
 n=time.monotonic();s={'ros_ready':True,'safety_stop':True,'robot_safety':{'fresh':True,'status':{'core_telemetry_fresh':True,
 'uart':{'command_protocol':'R1','stop_confirmation_pending':False},'command_boundary':{'require_arbiter':True,'owner_fault':False},'stop_transaction':{'last_stop_sent_mono':n-.02,'last_stop_ack_mono':n-.01}}},
 'esp32':{'telemetry':{k:{'available':True,'value':0} for k in ('pwm_left','pwm_right')}}}
 mux={'available':True,'graph_errors':[],'armed':False,'active_source':None,'requested_source':None,'last_output':[0.,0.]}
 o=object.__new__(api.RosBridge);o.lock=threading.RLock();o.command_mux=NS(snapshot=lambda:mux);o.snapshot=lambda:s;o.stop_mux_requested_at=n-.03;o.stop_mux_ack_baseline=n-.04
 monkeypatch.setattr(api.subprocess,'run',lambda *a,**k:pytest.fail('direct publisher script must not execute'))
 o._safe_stop_worker();assert o.stop_status['confirmed'] is True

def test_stop_worker_rejects_stale_ack_without_running_legacy(monkeypatch):
 o=object.__new__(api.RosBridge);o.lock=threading.RLock();o.command_mux=NS(snapshot=lambda:{'available':True});o.snapshot=lambda:{}
 ticks=iter([0.,.1,6.]);monkeypatch.setattr(api.time,'monotonic',lambda:next(ticks));monkeypatch.setattr(api.time,'sleep',lambda _:None)
 monkeypatch.setattr(api.subprocess,'run',lambda *a,**k:pytest.fail('legacy script called'))
 o._safe_stop_worker();assert o.stop_status=={'state':'UNCONFIRMED','confirmed':False,'message':'STOP đã gửi qua MUX; thiếu ACK/ZERO/cancel proof. Giữ khóa.'}

def test_initialpose_publish_map_xy_yaw_degrees_without_tf_adjustment():
 from math import sin,cos,radians
 from contextlib import nullcontext
 msg=NS(header=NS(),pose=NS(pose=NS(position=NS(),orientation=NS()),covariance=[0.]*36))
 o=object.__new__(api.RosBridge);published=[];o.commands_allowed=lambda:True;o.node=NS(get_clock=lambda:NS(now=lambda:NS(nanoseconds=1000000000,to_msg=lambda:'stamp')))
 o.types={'PoseWithCovarianceStamped':lambda:msg};o.lock=threading.RLock();o.amcl_sequence=0;o.amcl_pose=None;o.initial_pose_pub=NS(publish=published.append);o._localization_stage=lambda _:None
 assert o.set_initial_pose(1.2,-2.3,90.)
 assert published[0].header.frame_id=='map';assert msg.pose.pose.position.x==1.2 and msg.pose.pose.position.y==-2.3
 assert msg.pose.pose.orientation.z==pytest.approx(sin(radians(90)/2));assert msg.pose.pose.orientation.w==pytest.approx(cos(radians(90)/2))
 assert o.initial_pose_request=={'frame':'map','x':1.2,'y':-2.3,'yaw_deg':90.}

def test_goal_preview_allowed_disarmed_but_real_goal_denied(runtime):
 from fastapi.testclient import TestClient
 # Use the app carrying the fixture runtime without starting its lifespan.
 app=api.create_app(mock=True,start_runtime=False);app.state.runtime.ensure_saved_map=lambda:None;app.state.runtime.validate_points=lambda _:[]
 c=TestClient(app);rr=app.state.runtime
 q=c.post('/api/v1/control/preview',json={'kind':'goal','points':[{'x':1,'y':2,'yaw_deg':0}]})
 assert q.status_code==200 and q.json()['valid'];assert rr.arm_owner is None
 rr.mock=False;rr.config['safety']['live_commands_enabled']=True;rr.auth.enabled=True;rr.auth.configured=lambda:True;rr.auth.valid=lambda t:t=='TEST_ONLY';rr.bridge.send_goal=lambda *args:pytest.fail('must not send a goal')
 q=c.post('/api/v1/nav/goal',headers={'X-AGV-Token':'TEST_ONLY'},json={'x':1,'y':2,'yaw_deg':0,'preview_id':q.json()['preview_id']})
 assert q.status_code==409,q.text

def test_explicit_web_arm_refreshes_only_stale_stop_proof(runtime):
 r=runtime;r.auth.valid=lambda t:t=='TEST_ONLY';r.source_owner='TEST_ONLY';r.command_epoch=2
 r.control_connections['link']={'token':'TEST_ONLY','ping':time.monotonic()}
 r.web_manual={'phase':'READY','token':'TEST_ONLY','ident':'link'};calls=[];fresh=[False]
 r.arm_gate=lambda:{'ready':fresh[0],'checks':[{'code':'UART_STOP_PROOF','state':'PASS' if fresh[0] else 'FAIL'}]}
 def select(source):calls.append(source);fresh[0]=True;r.web_manual['phase']='READY';return True,'MOCK_ONLY'
 r.bridge.select_command_source=select
 r.refresh_web_stop_for_arm('TEST_ONLY','link')
 assert calls==['WEB'];assert r.arm_owner is None

def test_stop_refresh_does_not_bypass_other_fault_or_wrong_client(runtime):
 r=runtime;r.auth.valid=lambda _:True;r.source_owner='TEST_ONLY';r.control_connections['link']={'token':'TEST_ONLY','ping':time.monotonic()}
 r.web_manual={'phase':'READY','token':'TEST_ONLY','ident':'link'};r.bridge.select_command_source=lambda _:pytest.fail('must not reselect')
 r.arm_gate=lambda:{'checks':[{'code':'STRICT_BOUNDARY','state':'FAIL'},{'code':'UART_STOP_PROOF','state':'FAIL'}]}
 r.refresh_web_stop_for_arm('TEST_ONLY','link');r.refresh_web_stop_for_arm('OTHER','link')
 assert r.web_manual['phase']=='READY' and r.arm_owner is None

def test_keyboard_profile_and_explicit_physical_confirmation_preserved(runtime):
 c=web_client();c.source='KEYBOARD';c.state.update(active_source='KEYBOARD',command_profile='MAPPING_020_V2',command_limits={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.15})
 assert c.send(.20,.15);assert not c.send(.201,0)
 r=runtime;r.operator_owner_valid=lambda _:True;r.refresh_web_stop_for_arm=lambda *args:pytest.fail('no proof refresh before confirmation')
 with pytest.raises(api.HTTPException):r.arm_control(NS(confirmed=False,physical_stop_released=False),'TEST_ONLY')
 assert r.arm_owner is None
