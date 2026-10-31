"""SYNTHETIC_TEST_ONLY software policy. No production key, node, serial or motor."""
import json, time
from types import SimpleNamespace as NS
import pytest
import commissioning_operator_approval as issuer
import safe_keyboard_teleop as keyboard
from pi_esp32_bridge.commissioning_authorization import sign_payload
from pi_esp32_bridge.cmd_vel_usb import lock_transport_motion
from pi_esp32_bridge.protocol import decode_frame
from test_initial_trial_manual import trial_rig, review_rig
from test_manual_bridge_policy import manual_bridge
from test_manual_mux_policy import rig as mux_rig
from test_manual_api_policy import manual_rig
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.client import LeaseInput

MODE='MANUAL_OPEN_LOOP'
LIMITS={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05}
def proposal():
 g,p,c=trial_rig()
 p.update(control_mode=MODE,command_profile='MAPPING_020_V1',limits=LIMITS.copy(),stationary_observed_at_unix=1000.)
 p['physical_checks'].update(stationary_observed=True,odometry_untrusted_accepted=True)
 return g,p,c

def accepted():
 g,p,c=proposal()
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=False,independent_stop_ready=True)
 return g,p,c

def fake_bridge():
 n,_=manual_bridge();g,p,c=proposal();n.commissioning_gate=g
 n._commissioning_stationary.update(rpm_left=1300.,rpm_right=0.)
 return n,p,c

def test_issuer_builds_separate_signed_mode_without_faking_encoder_stationary():
 g,r,c=review_rig()
 r.update(control_mode=MODE,command_profile='MAPPING_020_V1',stationary_observed_at_unix=1000.)
 r['checks'].update(stationary_observed=True,odometry_untrusted_accepted=True)
 p=issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)
 assert p['control_mode']==MODE and p['physical_checks']['stationary_observed']
 assert p['expires_at_unix']==1060. and p['limits']==LIMITS
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=False,independent_stop_ready=True)
 assert g.manual_snapshot()['odometry_trusted'] is False

@pytest.mark.parametrize('fault',['observed','odom','cutoff','supervised','stamp','old_observation','future_observation','old_issue','stage','source','profile','ttl','binding','signature','transport'])
def test_verifier_fail_closed_for_every_open_loop_admission_field(fault):
 g,p,c=proposal();proof=True
 if fault=='observed':p['physical_checks']['stationary_observed']=False
 if fault=='odom':p['physical_checks']['odometry_untrusted_accepted']=False
 if fault=='cutoff':p['physical_checks']['physical_cutoff']=False
 if fault=='supervised':p['physical_checks']['supervised_trial']=False
 if fault=='stamp':p.pop('stationary_observed_at_unix')
 if fault=='old_observation':p['stationary_observed_at_unix']=969.
 if fault=='future_observation':p['stationary_observed_at_unix']=1001.
 if fault=='old_issue':c[1]=1031.
 if fault=='stage':p['acceptance_stage']='UNKNOWN'
 if fault=='source':p['allowed_sources']=['WEB']
 if fault=='profile':p.pop('command_profile')
 if fault=='ttl':p['expires_at_unix']=1060.001
 if fault=='binding':p['context']['epoch_nonce']='OTHER_TEST_BOOT'
 if fault=='transport':proof=False
 token=sign_payload(p,b'S'*32)
 if fault=='signature':token['signature']='0'*64
 assert not g.accept(token,scope='MANUAL_SUPERVISED',stationary=False,independent_stop_ready=proof)
 assert not g.manual_permission()

def test_old_policy_does_not_gain_open_loop_or_allow_unknown_mode():
 g,p,c=trial_rig()
 assert not g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=False,independent_stop_ready=True)
 p['control_mode']='UNKNOWN'
 assert not g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True,independent_stop_ready=True)

def test_bridge_admission_preserves_rpm_and_requires_independent_signed_proof(monkeypatch):
 import pi_esp32_bridge.cmd_vel_usb as module
 n,p,c=fake_bridge();token=sign_payload(p,b'S'*32)
 monkeypatch.setattr(module,'read_private_file',lambda *a:b'S'*32)
 monkeypatch.setattr(module,'read_token',lambda *a:token)
 n._commissioning_key_path='SYNTHETIC_TEST_ONLY';n._motion_certificate_path='SYNTHETIC_TEST_ONLY'
 assert n.commissioning_stationary_verified() is False
 response=n.manual_authorize_motion(None,NS())
 assert response.success and not n.commissioning_stationary_verified()
 assert n._commissioning_stationary['rpm_left']==1300.
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
 n._stop_confirmation_pending=False;n._last_stop_ack_mono=time.monotonic()
 assert n.manual_start_ready()
 n.send_command(.03,0.)  # FAKE serial; no ROS or production key.
 assert not n.manual_start_ready()  # First movement consumes independent start attestation.
 assert n.commissioning_gate.manual_permission()

@pytest.mark.parametrize('fault',['stale','pwm','stop','ack','old_ack','owner','nonzero_cached'])
def test_bridge_independent_stop_transport_never_uses_pwm_alone(fault):
 n,p,c=fake_bridge()
 assert n.manual_stop_transport_ready()
 if fault=='stale':n._commissioning_stationary['at']-=1.
 if fault=='pwm':n._commissioning_stationary['pwm_left']=110
 if fault=='stop':n._commissioning_stationary['safety_stop']=False
 if fault=='ack':n._stop_confirmation_pending=True
 if fault=='old_ack':n._last_stop_ack_mono=time.monotonic()-6.;n._last_stop_sent_mono=time.monotonic()-7.
 if fault=='owner':n.command_owner_valid=lambda:False
 if fault=='nonzero_cached':n.latest_command=(.01,0.)
 assert not n.manual_stop_transport_ready()

@pytest.mark.parametrize('event',['timeout','reconnect','expiry','overspeed'])
def test_new_mode_preserves_fake_wire_stop_and_revoke(event):
 n,p,c=fake_bridge();g,p,c=accepted();n.commissioning_gate=g;n.send_command(.03,0.)
 if event=='timeout':n.last_cmd_time=time.monotonic()-1.;n.check_command_watchdog()
 if event=='reconnect':lock_transport_motion(n,'UART_RECONNECT: TEST_ONLY')
 if event=='expiry':c[1]=1060.;n.send_command(.03,0.)
 if event=='overspeed':n.send_command(.201,0.)
 assert not n.commissioning_gate.manual_permission()
 if event!='reconnect':assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')

def test_mux_and_api_use_explicit_start_proof_without_relabeling_stationary():
 g,p,c=accepted();n=mux_rig();n.guard['manual_approval']=g.manual_snapshot()
 n.guard['stop_transaction'].update(stationary_verified=False,manual_start_ready=True)
 healthy,start,ack=n.health()
 assert healthy and start and n.guard['stop_transaction']['stationary_verified'] is False
 n.guard['stop_transaction']['manual_start_ready']=False
 assert not n.health()[1]
 r,s=manual_rig();rs=s['robot_safety']['status'];rs['manual_approval']=g.manual_snapshot()
 rs['stop_transaction'].update(stationary_verified=False,manual_start_ready=True)
 s['control']['command_mux']['active_source']='KEYBOARD';s['esp32']['telemetry']['rpm_left']['value']=1300.
 assert r.arm_gate(s)['ready']  # Independent operator + STOP proof, not edited RPM.
 rs['stop_transaction']['manual_start_ready']=False;assert not r.arm_gate(s)['ready']

def test_keyboard_preserves_control_fault_latch_and_marks_odom_untrusted(monkeypatch):
 from test_keyboard_stop_diagnostics import rig
 n=rig(monkeypatch)
 n.lease_input=LeaseInput('KEYBOARD',lambda _:None,clock=lambda:10.,wall=lambda:1000.)
 state={'version':1,'issued_at':1000.,'phase':'SELECTED','lease_id':'a'*32,'active_source':'KEYBOARD','armed':False,'healthy':True,'motion_authorized':True,'command_profile':'MAPPING_020_V1','control_mode':MODE,'command_limits':LIMITS}
 assert n.lease_input.update(json.dumps(state))
 keyboard.Keyboard.log(n,NS(name='cmd_vel_usb',msg='Encoder counter discontinuity detected TEST_ONLY'))
 n.last_encoder={'left':0.,'right':0.}
 assert n.fault and keyboard.Keyboard.health_issue(n) is None
 keyboard.Keyboard.log(n,NS(name='cmd_vel_usb',msg='UART write error TEST_ONLY'))
 keyboard.Keyboard.log(n,NS(name='cmd_vel_usb',msg='Encoder counter discontinuity detected TEST_ONLY'))
 assert keyboard.Keyboard.health_issue(n)[0]=='UART_WRITE_FAULT_LATCHED'
 assert n.fault  # Encoder diagnostic is retained, never cleared.

def test_keyboard_speed_bindings_reset_and_no_auto_acceleration_in_new_mode():
 k=keyboard.KeyLease(.20,.05,reverse=.03,adjustable=True)
 assert k.selected_linear==.03
 for key in ['+','=','w']:k.press(key,1.,forward_limit=.20)
 assert k.selected_linear==.09
 for key in ['-','x']:k.press(key,2.,forward_limit=.20)
 assert k.selected_linear==.05
 for i in range(20):k.press('i',3.+i*.01);assert k.command(3.+i*.01,limits=LIMITS)==(.05,0.)
 k.press('k',4.);assert k.command(4.01)==(0.,0.) and k.selected_linear==.03

def test_finish_mode_is_propagated_from_verified_bridge_through_mux_and_client():
 from test_mapping020_proposal import mux
 g,p,c=accepted();n,clock,output=mux();n.guard['manual_approval']=g.manual_snapshot()
 n.guard['stop_transaction'].update(stationary_verified=False,manual_start_ready=True)
 states=[];n.status_pub=NS(publish=lambda m:states.append(json.loads(m.data)))
 n.tick();state=states[-1]
 assert state['control_mode']==MODE and state['motion_authorized'] and state['odometry_trusted'] is False
 sent=[];client=LeaseInput('KEYBOARD',sent.append)
 assert client.update(json.dumps(state)) and client.send(.03,0.)
 assert json.loads(sent[-1])['linear']==.03
 assert not client.send(.201,0.) and not client.send(-.031,0.) and not client.send(0.,.051)

@pytest.mark.parametrize('event',['deadman','lease','core','transport','graph'])
def test_finish_open_loop_does_not_weaken_mux_stop_paths(event):
 from test_mapping020_proposal import mux
 g,p,c=accepted();n,clock,output=mux();n.guard['manual_approval']=g.manual_snapshot()
 n.guard['stop_transaction'].update(stationary_verified=False,manual_start_ready=True)
 assert n.mux.ingest('KEYBOARD','a'*32,1,clock[0],.03,0.)
 if event=='deadman':clock[0]+=.26;n.mux.renew('KEYBOARD','a'*32,3,armed=True)
 if event=='lease':clock[0]+=.31
 if event=='core':n.guard['core_telemetry_fresh']=False
 if event=='transport':n.guard['uart']['stop_confirmation_pending']=True
 if event=='graph':n.graph=lambda:['TEST_ONLY competing publisher']
 n.tick();assert output and all(v==(0.,0.) for v in output) and not n.mux.armed

@pytest.mark.parametrize('event',['unsigned_mode','pwm','physical_fault','stop_pending','nav2'])
def test_finish_api_keeps_real_arm_interlocks(event):
 g,p,c=accepted();r,s=manual_rig();rs=s['robot_safety']['status'];rs['manual_approval']=g.manual_snapshot()
 rs['stop_transaction'].update(stationary_verified=False,manual_start_ready=True)
 s['control']['command_mux']['active_source']='KEYBOARD';s['esp32']['telemetry']['rpm_left']['value']=1300.
 assert r.arm_gate(s)['ready']
 if event=='unsigned_mode':rs['manual_approval']['operator_stationary_observed']=False
 if event=='pwm':s['esp32']['telemetry']['pwm_left']['value']=110
 if event=='physical_fault':s['hardware_stop']=True
 if event=='stop_pending':rs['uart']['stop_confirmation_pending']=True
 if event=='nav2':s['control']['command_mux']['active_source']='NAV2'
 assert not r.arm_gate(s)['ready']

def test_finish_observation_is_not_reusable_after_first_motion_and_stop():
 n,p,c=fake_bridge();g,p,c=accepted();n.commissioning_gate=g
 assert n.manual_start_ready()
 n.send_command(.03,0.);n.send_command(0.,0.)
 assert not n.manual_start_ready()
 assert n._commissioning_stationary['rpm_left']==1300.

def test_finish_legacy_rpm_gate_is_still_enforced_and_warning_kept(monkeypatch):
 from test_keyboard_stop_diagnostics import rig
 n=rig(monkeypatch)
 keyboard.Keyboard.log(n,NS(name='cmd_vel_usb',msg='Encoder counter discontinuity detected TEST_ONLY'))
 assert keyboard.Keyboard.health_issue(n)[0]=='ENCODER_FAULT_LATCHED'
 r,s=manual_rig();s['esp32']['telemetry']['rpm_left']['value']=1300.
 assert not r.arm_gate(s)['ready']

def test_finish_templates_default_to_no_operator_approval(capsys):
 assert issuer.main(['--template','--scope','MANUAL_SUPERVISED','--acceptance-stage','INITIAL_TRIAL',
   '--command-profile','MAPPING_020_V1','--control-mode',MODE])==0
 template=json.loads(capsys.readouterr().out)
 assert template['control_mode']==MODE and template['operator']['approved'] is False
 assert template['stationary_observed_at_unix'] is None and not any(template['checks'].values())

def test_finish_full_acceptance_uses_existing_completed_stop_check_and_300s_ttl():
 g,r,c=review_rig()
 r.update(control_mode=MODE,command_profile='MAPPING_020_V1',acceptance_stage='FULL_ACCEPTANCE',stationary_observed_at_unix=1000.)
 r['checks'].update(stationary_observed=True,odometry_untrusted_accepted=True)
 with pytest.raises(ValueError):issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)
 r['checks']['command_loss_stop']=True
 p=issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)
 assert p['expires_at_unix']==1300.
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=False,independent_stop_ready=True)

def test_finish_actual_signed_source_switch_requires_new_ack_and_independent_start_proof():
 from totet_command_arbiter.core import LeaseMux
 from totet_command_arbiter.protocol import sign_control
 g,p,c=accepted();n=mux_rig();n.key=b'M'*32  # Separate synthetic MUX vs operator keys.
 n.guard['context']=g.context();n.guard['manual_approval']=g.manual_snapshot()
 n.guard['stop_transaction'].update(stationary_verified=False,manual_start_ready=True)
 n.mux=LeaseMux(time.monotonic);n.authority_context=None;n.generation='b'*32;n.arm_wall=0.
 out=[];states=[];n.output=NS(publish=lambda m:out.append((m.linear.x,m.angular.z)))
 n.status_pub=NS(publish=lambda m:states.append(json.loads(m.data)))
 n.last_output=None;n.output_time=None;n.invalid_messages=0
 payload={'version':1,'action':'select','source':'KEYBOARD','lease_id':'a'*32,'sequence':1,
   'issued_at':time.time(),'armed':False,'context':{k:g.context()[k] for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')},'generation':n.generation}
 n.control(NS(data=sign_control(payload,b'M'*32)))
 assert n.mux.phase=='SWITCHING' and not n.mux.armed
 n.tick();assert n.mux.phase=='SWITCHING'  # Old ACK cannot finish a new source switch.
 n.guard['stop_transaction']['last_stop_ack_mono']=time.monotonic()
 n.tick();assert n.mux.phase=='SELECTED' and n.mux.source=='KEYBOARD' and not n.mux.armed
 assert out and all(v==(0.,0.) for v in out)
 assert n.guard['stop_transaction']['stationary_verified'] is False
