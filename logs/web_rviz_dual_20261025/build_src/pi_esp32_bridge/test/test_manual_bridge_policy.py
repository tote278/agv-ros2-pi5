"""SYNTHETIC_TEST_ONLY: fake serial, no ROS node or real approval files."""
import json,time
from types import SimpleNamespace as NS
import pytest
from pi_esp32_bridge.commissioning_authorization import AuthorizationGate,sign_payload
from pi_esp32_bridge.cmd_vel_usb import lock_transport_motion
from pi_esp32_bridge.protocol import decode_frame
from test_mapping_transport_safety import bridge


def grant_rig():
 clock=[10.,1000.]
 g=AuthorizationGate('TEST_ONLY_BOOT','a'*64,b'S'*32,clock=lambda:clock[0],wall=lambda:clock[1])
 p={'version':1,'scope':'MANUAL_SUPERVISED','provenance':'LIVE_PHYSICAL_OPERATOR_REVIEW',
    'operator':'SYNTHETIC_TEST_ONLY','context':g.context(),'firmware_sha256':'b'*64,
    'hardware_sha256':'c'*64,'evidence_review_sha256':'d'*64,'issued_at_unix':1000.,'expires_at_unix':1100.,
    'operation_mode':'MAPPING_MANUAL','allowed_sources':['KEYBOARD','WEB'],
    'physical_checks':{'physical_cutoff':True,'command_loss_stop':True,'supervised_trial':True}}
 return g,p,clock


def manual_bridge():
 n=bridge();n.ultrasonic_role='OPTIONAL_TELEMETRY';n.latest_command=(0.,0.)
 n.require_command_arbiter=True;n.command_owner_valid=lambda:True;n._command_owner_fault=False
 n._stop_confirmation_pending=False;n._manual_in_motion=False
 n._last_stop_sent_mono=time.monotonic()-.02;n._last_stop_ack_mono=time.monotonic()-.01
 n._commissioning_stationary={'at':time.monotonic(),'safety_stop':True,'pwm_left':0,'pwm_right':0,'rpm_left':0.,'rpm_right':0.}
 n.commissioning_gate,p,clock=grant_rig()
 assert n.commissioning_gate.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 return n,clock


def test_manual_review_without_sonar_anchor_does_not_commission_or_arm():
 g,p,c=grant_rig();assert g.previous is None
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 assert g.manual_permission('KEYBOARD') and not g.commissioned
 assert not g.manual_permission('NAV2')
 assert not g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 c[0]=111.;assert not g.manual_permission('KEYBOARD')


@pytest.mark.parametrize('fault',['key','binding','scope','ttl','physical','stationary','source','provenance'])
def test_manual_review_rejects_invalid_approval(fault):
 g,p,c=grant_rig();stationary=True
 if fault=='key':g.key=None
 if fault=='binding':p['context']['connection_epoch_nonce']=''
 if fault=='scope':p['operation_mode']='NAVIGATION_AUTO'
 if fault=='ttl':p['expires_at_unix']=1400.
 if fault=='physical':p['physical_checks']['physical_cutoff']=False
 if fault=='stationary':stationary=False
 if fault=='source':p['allowed_sources']=['NAV2']
 if fault=='provenance':p['provenance']='SYNTHETIC_TEST_ONLY'
 assert not g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=stationary)
 assert not g.motion_authorized


@pytest.mark.parametrize('fault',['none','broken','stale','invalid'])
def test_manual_bridge_ignores_optional_sonar(fault):
 n,c=manual_bridge()
 if fault=='none':n.ultrasonic_guard=None
 elif fault=='broken':n.ultrasonic_guard=NS(snapshot=lambda:(_ for _ in ()).throw(RuntimeError('TEST_ONLY sonar')))
 else:n.ultrasonic_guard=NS(snapshot=lambda:{'blocked':True,'hardware_verified':False,'reason':fault.upper()})
 assert n.motor_interlock_clear()
 n.send_command(.01,0.)
 assert decode_frame(n.ser.writes[-1]).fields[0]=='0.0100'  # Fake transport only.
 s=json.loads(n.robot_safety_status(None,NS()).message)
 assert s['motion_permitted'] and s['manual_approval']['authorized']


@pytest.mark.parametrize('fault',['stale','ack','owner','expiry'])
def test_manual_transport_loss_clamps_fake_output(fault):
 n,c=manual_bridge()
 if fault=='stale':n._commissioning_stationary['at']-=1.
 if fault=='ack':n._stop_confirmation_pending=True
 if fault=='owner':n.command_owner_valid=lambda:False
 if fault=='expiry':c[0]=111.
 n.send_command(.01,0.)
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')


def test_stationary_is_admission_only_and_idle_zero_cannot_replay_old_velocity():
 n,c=manual_bridge();n._commissioning_stationary.update(rpm_left=12.,rpm_right=12.,pwm_left=110,pwm_right=110,safety_stop=False)
 assert n.motor_interlock_clear()  # Legitimately moving synthetic core sample.
 n.send_command(.01,0.);n.send_command(0.,0.)
 assert n.commissioning_gate.manual_permission()  # Ordinary idle zero is not a new physical review.
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
 assert n.latest_command==(0.,0.)


def test_reconnect_and_timeout_cannot_replay_permission():
 n,c=manual_bridge();old=n.commissioning_gate.context()['connection_epoch_nonce']
 lock_transport_motion(n,'UART_RECONNECT: SYNTHETIC')
 assert not n.motor_interlock_clear() and n.commissioning_gate.context()['connection_epoch_nonce']!=old
 n,c=manual_bridge();n.send_command(.01,0.);n.last_cmd_time=time.monotonic()-1.
 n.check_command_watchdog()
 assert not n.commissioning_gate.manual_permission() and n.latest_command==(0.,0.)


def test_manual_activation_reads_only_explicit_private_motion_review(monkeypatch):
 import pi_esp32_bridge.cmd_vel_usb as module
 n,c=manual_bridge();n.commissioning_gate,p,c=grant_rig()
 n._commissioning_key_path='/TEST_ONLY/key';n._motion_certificate_path='/TEST_ONLY/manual_review'
 seen=[]
 monkeypatch.setattr(module,'read_private_file',lambda path,limit:seen.append(path) or b'S'*32)
 monkeypatch.setattr(module,'read_token',lambda path:seen.append(path) or sign_payload(p,b'S'*32))
 response=n.manual_authorize_motion(None,NS())
 assert response.success and seen==['/TEST_ONLY/key','/TEST_ONLY/manual_review']
 assert json.loads(response.message)['grants_arm'] is False and n.latest_command==(0.,0.)
 assert n._stop_confirmation_pending


def test_optional_sensor_absence_cannot_break_transport_revocation():
 n,c=manual_bridge();n.ultrasonic_guard=None
 lock_transport_motion(n,'UART_READ_FAILED: TEST_ONLY')
 assert not n.commissioning_gate.manual_permission() and n.latest_command==(0.,0.)


def test_new_mcu_stop_during_active_manual_motion_revokes_without_auto_resume():
 n,c=manual_bridge();n.send_command(.01,0.)
 n._commissioning_stationary.update(at=time.monotonic(),safety_stop=True)
 n.send_command(.01,0.)
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
 assert not n.commissioning_gate.manual_permission() and n.latest_command==(0.,0.)


def test_cached_idle_stop_before_first_command_does_not_revoke_review():
 n,c=manual_bridge();n.send_command(.01,0.)
 assert n.motor_interlock_clear()  # Cached pre-command TEL, no new MCU STOP observation.


def test_manual_activation_stop_write_failure_is_not_reported_as_success(monkeypatch):
 import pi_esp32_bridge.cmd_vel_usb as module
 from test_mapping_transport_safety import FakeSerial
 n,c=manual_bridge();n.commissioning_gate,p,c=grant_rig();n.ser=FakeSerial(partial=True)
 n._commissioning_key_path='/TEST_ONLY/key';n._motion_certificate_path='/TEST_ONLY/review'
 monkeypatch.setattr(module,'read_private_file',lambda *_:b'S'*32)
 monkeypatch.setattr(module,'read_token',lambda *_:sign_payload(p,b'S'*32))
 response=n.manual_authorize_motion(None,NS())
 assert response.success is False and not n.commissioning_gate.manual_permission()


def test_manual_activation_without_serial_revokes_approval(monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as module
    n,c=manual_bridge();n.ser=None
    n._commissioning_key_path='/TEST_ONLY/key';n._motion_certificate_path='/TEST_ONLY/review'
    g,p,c=grant_rig();n.commissioning_gate=g
    monkeypatch.setattr(module,'read_private_file',lambda *_:b'S'*32)
    monkeypatch.setattr(module,'read_token',lambda *_:sign_payload(p,b'S'*32))
    response=n.manual_authorize_motion(None,NS())
    assert response.success is False and not n.commissioning_gate.manual_permission()
