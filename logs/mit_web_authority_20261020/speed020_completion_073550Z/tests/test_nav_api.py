import sys,time,json,hashlib,copy
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path('/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/speed020_completion_073550Z/stage');sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'src/pi_esp32_bridge'),str(ROOT/'src/totet_command_arbiter'),str(ROOT/'tools')]
import agv_mobile_api as api
import mit_sessions as sessions
from test_nav_scope import payload
from pi_esp32_bridge import commissioning_authorization as a

@pytest.fixture
def rig(monkeypatch,tmp_path):
 monkeypatch.setattr(api,'private_key',lambda _:b'X'*32);monkeypatch.setattr(api.ControlAuth,'_stored_pin',lambda _:None)
 app=api.create_app(mock=True,start_runtime=False);r=app.state.runtime;r.test_app=app;r.mock=False;r.config['safety']['live_commands_enabled']=True;r.auth.enabled=True;r.auth.configured=lambda:True;r.auth.valid=lambda t:t=='MOCK_PIN';r.source_selection_live=lambda:True
 r.control_connections['link']={'token':'MOCK_PIN','ping':time.monotonic()}
 monkeypatch.setattr(Path,'home',classmethod(lambda cls:tmp_path));private=tmp_path/'.config/totet/ultrasonic_commissioning';private.mkdir(parents=True,mode=0o700)
 monkeypatch.setattr(a,'selected_navigation_map_sha',lambda *args:'d'*64)
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);calls=[]
 rs={'ultrasonic_role':'OPTIONAL_TELEMETRY','core_telemetry_fresh':True,'motion_permitted':False,'context':g.context(),'manual_approval':g.manual_snapshot(),
 'command_boundary':{'require_arbiter':True,'owner_fault':False},'uart':{'command_protocol':'R1','stop_confirmation_pending':False},'stop_transaction':{}}
 s={'mode':'NAVIGATION','navigation_ready':True,'ros_ready':True,'safety_stop':True,'robot_safety':{'fresh':True,'status':rs},
 'pose':{'available':True,'frame':'map'},'amcl_observed':True,'localization_required':False,'action_server_available':True,
 'lifecycle_states':{k:'active' for k in ('map_server','amcl','planner_server','controller_server','smoother_server','behavior_server','bt_navigator','velocity_smoother')},
 'esp32':{'telemetry':{k:{'available':True,'value':0} for k in ('pwm_left','pwm_right')}},'nav_state':'IDLE'}
 m={'available':True,'key_available':True,'graph_errors':[],'armed':False,'phase':'STOPPED','active_source':None,'requested_source':None,'last_output':[0.,0.]}
 def proof():rs['stop_transaction'].update(last_stop_sent_mono=time.monotonic()-.02,last_stop_ack_mono=time.monotonic()-.01,navigation_start_ready=True)
 proof()
 def stop():calls.append('STOP');m.update(armed=False,phase='STOPPED',active_source=None,requested_source=None)
 r.bridge.command_mux=NS(snapshot=lambda:m.copy(),stop=stop);r.status=lambda:copy.deepcopy(s);r.bridge.snapshot=lambda:copy.deepcopy(s)
 def authorize(_):
  t=json.loads((private/'motion_approval.json').read_text());ok=g.accept(t,scope=t['payload']['scope'],stationary=True,independent_stop_ready=True);rs.update(manual_approval=g.manual_snapshot(),motion_permitted=ok);proof();return NS(done=lambda:True,result=lambda:NS(success=ok))
 def revoke(_):g.revoke('MOCK_REVOKE');rs.update(context=g.context(),manual_approval=g.manual_snapshot(),motion_permitted=False);proof();return NS(done=lambda:True,result=lambda:NS(success=True))
 r.bridge.configure_navigation_profile=lambda profile:NS(done=lambda:True,result=lambda:True);r.bridge.local_authorize_client=NS(service_is_ready=lambda:True,call_async=authorize);r.bridge.web_revoke_client=NS(service_is_ready=lambda:True,call_async=revoke);r.bridge.types={'Trigger':NS(Request=lambda:None)}
 r.bridge.select_command_source=lambda source:(m.update(phase='SELECTED',active_source=source) or True,'MOCK')
 return r,g,s,rs,m,calls,proof,private

def test_nav_pin_binding_grant_release_without_arm(rig):
 r,g,s,rs,m,calls,proof,private=rig
 context=sessions.navigation_review_context(r,'MOCK_PIN');p=payload(g);p.update({k:context[k] for k in ('navigation_session_id','client_sha256','map_sha256')})
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 q=sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch);assert q['armed'] is False and r.arm_owner is None
 proof();
 for _ in range(6):sessions.advance_web(r)

 assert r.web_manual['phase']=='READY' and m['active_source']=='NAV2';assert r.navigation_motion_ready(s)
 assert r.arm_owner is None
 sessions.web_release(r,'MOCK_RELEASE');proof();sessions.advance_web(r);sessions.advance_web(r)
 assert r.web_manual is None and r.source_owner is None and r.arm_owner is None

def test_missing_physical_receipt_denies_before_owner_reservation(rig):
 r,g,s,rs,m,calls,proof,private=rig
 with pytest.raises(api.HTTPException) as e:sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch)
 assert e.value.detail['code']=='NAVIGATION_REVIEW_REQUIRED';assert r.source_owner is None and not calls

def test_map_or_client_mismatch_denied(rig):
 r,g,s,rs,m,calls,proof,private=rig
 context=sessions.navigation_review_context(r,'MOCK_PIN');p=payload(g);p.update(navigation_session_id=context['navigation_session_id'],client_sha256='0'*64)
 (private/'motion_approval.json').write_text(json.dumps(a.sign_payload(p,b'X'*32)));(private/'motion_approval.json').chmod(0o600)
 with pytest.raises(api.HTTPException):sessions.begin_navigation(r,'MOCK_PIN',r.command_epoch)
 assert r.source_owner is None and not calls
