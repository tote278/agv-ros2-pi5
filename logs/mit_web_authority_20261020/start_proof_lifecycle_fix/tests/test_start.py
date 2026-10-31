import sys,time,json,copy
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
import agv_mobile_api as api
import mit_sessions as ws
sys.path.insert(0,str(Path('logs/mit_web_authority_20261020/web_session_timeout_fix/tests').resolve()))
from test_web_idle import video


def test_six_second_idle_is_start_proof_required_not_pin_or_stop_fault(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 clock[0]=110.;r.control_connections['link']['ping']=110.;rs['stop_transaction']['manual_start_ready']=False
 ws.advance_web(r);gate=r.arm_gate(s);s['control']['arm_gate']=gate
 row=next(x for x in r.control_conditions(s) if x['code']=='STOP_DEADMAN')
 assert row['state']=='START_PROOF_REQUIRED'
 assert r.web_manual['phase']=='READY' and r.arm_owner=='MOCK_PIN'
 assert {x['code'] for x in gate['checks'] if x['state']=='FAIL'}=={'UART_STOP_PROOF'}


def test_stale_first_motion_denied_without_sending_then_explicit_prepare_no_replay(video,monkeypatch):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 clock[0]=110.;r.control_connections['link']['ping']=110.;rs['stop_transaction']['manual_start_ready']=False
 commands=[];r.bridge.teleop.command=lambda *a,**k:commands.append(a)
 reply=client.post('/api/v1/teleop',headers=h,json={'linear':.03,'angular':0.,'connection_id':'link','sequence':1,'command_epoch':r.command_epoch})
 assert reply.status_code==409 and reply.json()['detail']['code']=='START_PROOF_REQUIRED'
 assert not commands
 # Real async worker is replaced with deterministic ticks/ACK only, never motion.
 def tick(_):
  m.update(armed=False,last_output=[0.,0.]);clock[0]+=.01
  r.control_connections['link']['ping']=clock[0];proof();rs['stop_transaction']['manual_start_ready']=True
  ws.advance_web(r)
 monkeypatch.setattr(api.time,'sleep',tick)
 receipt=(private/'motion_approval.json').read_bytes();expires=r.web_manual['expires']
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'prepare','connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==200,reply.text
 assert reply.json()['requires_arm'] and reply.json()['requires_new_input']
 assert r.arm_owner is None and not m['armed'] and r.web_manual['phase']=='READY'
 assert not commands and r.web_manual['expires']==expires
 new=json.loads((private/'motion_approval.json').read_text())['payload'];old=json.loads(receipt)['payload']
 assert new['web_session_id']==old['web_session_id'] and new['expires_at_unix']<=old['expires_at_unix']+.1
 assert new['issued_at_unix']>old['issued_at_unix']
 assert r.arm_gate(s)['ready']

@pytest.mark.parametrize('fault',['missing_ack','invalid_authority','moving','lost_lease','stop_active'])
def test_prepare_never_overrides_real_gate(video,monkeypatch,fault):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 clock[0]=110.;r.control_connections['link']['ping']=110.;rs['stop_transaction']['manual_start_ready']=False
 if fault=='invalid_authority':rs['manual_approval']['authorized']=False
 if fault=='moving':m['last_output']=[.03,0.]
 if fault=='lost_lease':m['phase']='STOPPED'
 if fault=='stop_active':s['stop_status']={'state':'STOPPING'}
 if fault=='missing_ack':
  def tick(_):
   clock[0]+=.5;r.control_connections['link']['ping']=clock[0];m['armed']=False
  monkeypatch.setattr(api.time,'sleep',tick)
 reply=client.post('/api/v1/control/web_authority',headers=h,json={'action':'prepare','connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==409
 assert m['last_output']==[0.,0.] or fault=='moving'


def test_nav_goal_rejected_while_manual_source_selected(video):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 reply=client.post('/api/v1/nav/goal',headers=h,json={'x':.2,'y':.1,'yaw_deg':0,'confirmed':True})
 assert reply.status_code==409
 assert reply.json()['detail']['code']=='NAVIGATION_SOURCE_REQUIRED'


def test_web_release_then_nav2_missing_review_then_valid_scope_goal_fake_only(video):
 from test_nav_scope import payload
 from pi_esp32_bridge import commissioning_authorization as a
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 # NAV2 cannot steal an armed WEB owner.
 reply=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':r.command_epoch})
 assert reply.status_code==409 and reply.json()['detail']['code']=='SOURCE_BUSY'
 client.post('/api/v1/control/web_authority',headers=h,json={'action':'release','connection_id':'link','command_epoch':r.command_epoch})
 for _ in range(3):clock[0]+=.02;proof();ws.advance_web(r)
 assert r.web_manual is None and r.source_owner is None and not m['armed']
 reply=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':r.command_epoch})
 assert reply.status_code==409 and reply.json()['detail']['code']=='NAVIGATION_REVIEW_REQUIRED'
 assert r.web_manual is None and r.source_owner is None
 # TEST_ONLY signed review, no physical claims are made about the real robot.
 ctx=ws.navigation_review_context(r,'MOCK_PIN');p=payload(g);p.update({k:ctx[k] for k in ('navigation_session_id','client_sha256','map_sha256')})
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 reply=client.post('/api/v1/control/source',headers=h,json={'source':'NAV2','command_epoch':r.command_epoch});assert reply.status_code==200,reply.text
 for _ in range(7):clock[0]+=.02;proof();ws.advance_web(r)
 assert m['active_source']=='NAV2' and r.web_manual['phase']=='READY' and r.navigation_motion_ready(s)
 for k in ('rpm_left','rpm_right'):s['esp32']['telemetry'][k]={'available':True,'value':0}
 reply=client.post('/api/v1/control/arm',headers=h,json={'confirmed':True,'physical_stop_released':True,'connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==200,reply.text
 m['armed']=True
 s['selected_map']={'valid':True,'yaml':'MOCK_MAP_ONLY'};r._goal_gate_pass_time=clock[0];r._goal_gate_selection='MOCK_MAP_ONLY'
 from PIL import Image
 import io
 image=io.BytesIO();Image.new('L',(100,100),255).save(image,format='PNG')
 r.map_cache.meta={'width':100,'height':100,'resolution':.05,'origin_x':-2.,'origin_y':-2.,'origin_yaw':0.,'revision':1}
 r.map_cache.png=image.getvalue()
 points=[{'x':.2,'y':.1,'yaw_deg':0.,'wait_sec':0.}]
 r.previews['PREVIEW_ONLY']={'expires':clock[0]+10,'kind':'goal','token':'MOCK_PIN','points':points,'revision':1}
 dispatched=[];r.bridge.send_goal=lambda *args:(dispatched.append(args) or True,'FAKE Goal contract')
 clock[0]+=6.;r.control_connections['link']['ping']=clock[0];rs['stop_transaction']['navigation_start_ready']=False
 denied=client.post('/api/v1/nav/goal',headers=h,json={'x':.2,'y':.1,'yaw_deg':0,'confirmed':True,'preview_id':'PREVIEW_ONLY'})
 assert denied.status_code==409 and denied.json()['detail']['code']=='START_PROOF_REQUIRED' and not dispatched
 proof();r._goal_gate_pass_time=clock[0]
 s['esp32']['telemetry']['pwm_left']['value']=1
 blocked=client.post('/api/v1/nav/goal',headers=h,json={'x':.2,'y':.1,'yaw_deg':0,'confirmed':True,'preview_id':'PREVIEW_ONLY'})
 assert blocked.status_code==409 and blocked.json()['detail']['code']=='NAVIGATION_START_BLOCKED' and not dispatched
 s['esp32']['telemetry']['pwm_left']['value']=0
 reply=client.post('/api/v1/nav/goal',headers=h,json={'x':.2,'y':.1,'yaw_deg':0,'confirmed':True,'preview_id':'PREVIEW_ONLY'})
 assert reply.status_code==202,reply.text
 assert dispatched==[(.2,.1,0.)]


def test_idle_thirty_still_releases_with_heartbeat(video):
 r,g,s,rs,m,calls,proof,private,clock,*_=video
 clock[0]=134.;r.control_connections['link']['ping']=134.;ws.advance_web(r)
 assert r.web_manual['phase'] in ('RELEASING','WAIT_REVOKE') and r.arm_owner is None
 assert r.web_manual['reason']=='WEB_IDLE_TIMEOUT'

@pytest.mark.parametrize('fault',['stop','lease','heartbeat'])
def test_nonzero_blocked_when_session_safety_lost(video,fault):
 r,g,s,rs,m,calls,proof,private,clock,client,h=video
 if fault=='stop':s['stop_status']={'state':'STOPPING'}
 if fault=='lease':m['phase']='STOPPED'
 if fault=='heartbeat':clock[0]+=4
 dispatched=[];r.bridge.teleop.command=lambda *args,**kwargs:dispatched.append(args)
 reply=client.post('/api/v1/teleop',headers=h,json={'linear':.03,'angular':0,'connection_id':'link','sequence':1,'command_epoch':r.command_epoch})
 assert reply.status_code==409 and not dispatched


def test_ros_goal_action_contract_fake_transport_only():
 import threading,math
 dispatched=[]
 def goal():
  return NS(pose=NS(header=NS(),pose=NS(position=NS(),orientation=NS())))
 b=NS(command_mux=NS(snapshot=lambda:{'available':True},input=NS(state={'active_source':'NAV2'})),
  motion_allowed=lambda:True,node=NS(get_clock=lambda:NS(now=lambda:NS(to_msg=lambda:'MOCK_STAMP'))),
  action_client=NS(wait_for_server=lambda _:True,send_goal_async=lambda g,**k:(dispatched.append(g) or NS(add_done_callback=lambda _:None))),
  lock=threading.RLock(),nav_state='IDLE',types={'NavigateToPose':NS(Goal=goal)},_goal_feedback=lambda _:None,_goal_response=lambda _:None)
 ok,_=api.RosBridge.send_goal(b,.2,.1,90.)
 assert ok and len(dispatched)==1
 msg=dispatched[0];assert msg.pose.header.frame_id=='map' and msg.pose.header.stamp=='MOCK_STAMP'
 assert (msg.pose.pose.position.x,msg.pose.pose.position.y)==(.2,.1)
 assert abs(msg.pose.pose.orientation.z-math.sin(math.pi/4))<1e-9
 assert msg.behavior_tree.endswith('/totet_nav_wait_recovery.xml')
 b.motion_allowed=lambda:False
 assert not api.RosBridge.send_goal(b,1.,1.,0.)[0] and len(dispatched)==1


def test_deadman_expiry_never_replays_old_velocity_fake_writer_only():
 writes=[];t=api.TeleopSafety(lambda v,w:writes.append((v,w)))
 t.command(.03,0.,ttl_ms=350,now=1.)
 assert t.tick(now=1.351) and writes[-1]==(0.,0.) and not t.active
 t.tick(now=2.);t.tick(now=6.);assert writes==[(.03,0.),(0.,0.)]
 t.stop();assert writes[-1]==(0.,0.)


def test_goal_preflight_existing_five_second_cache_not_extended_or_used_across_epoch(rig,monkeypatch):
 r,g,s,rs,m,*_=rig
 s.update(selected_map={'valid':True,'yaml':'MOCK_MAP'},map_loaded=True,map_identity_verified=True,localization_state='LOCALIZED',nav2_active=True)
 r.selection=lambda:{'yaml':'MOCK_MAP'}
 now=[100.];monkeypatch.setattr(time,'monotonic',lambda:now[0]);runs=[]
 monkeypatch.setattr(api.subprocess,'run',lambda *args,**kwargs:(runs.append('PREVIEW_READONLY') or NS(returncode=0)))
 assert r.goal_gate()['ready'];first=r._goal_gate_pass_time
 now[0]=102.;assert r.goal_gate()['ready'];assert len(runs)==1
 assert r._goal_gate_pass_time==first # cached reads never renew the5s proof
 now[0]=106.;assert r.goal_gate()['ready'];assert len(runs)==2
 r.command_epoch+=1;now[0]=107.;assert r.goal_gate()['ready'];assert len(runs)==3
 s['localization_state']='NOT_LOCALIZED'
 assert not r.goal_gate()['ready'];assert len(runs)==3
