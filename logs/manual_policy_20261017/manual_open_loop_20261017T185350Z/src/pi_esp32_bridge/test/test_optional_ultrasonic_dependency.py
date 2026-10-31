"""SYNTHETIC_TEST_ONLY; no ROS node, real serial or operator approval."""
import json
from types import SimpleNamespace as NS
import pytest
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from pi_esp32_bridge.commissioning_authorization import AuthorizationGate
from pi_esp32_bridge.protocol import decode_frame,encode_frame,ProtocolError
from test_mapping_transport_safety import bridge
from test_ultrasonic_diagnostics import node_fixture


def optional():
 n=bridge();n.ultrasonic_role='OPTIONAL_TELEMETRY'
 n.commissioning_gate=AuthorizationGate('SYNTHETIC_BOOT','a'*64)
 return n


def test_optional_profile_refuses_nonzero_even_with_a_clear_legacy_sensor_guard():
 n=optional();n.commissioning_gate=None;assert n.ultrasonic_guard.allow_motion()
 n.send_command(.1,.2)
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')


def test_transport_status_is_available_when_the_optional_sensor_module_is_broken():
 n=optional();n.ultrasonic_guard=NS(snapshot=lambda:(_ for _ in ()).throw(RuntimeError('SYNTHETIC sensor failure')))
 response=n.robot_safety_status(None,NS(success=False,message=''))
 s=json.loads(response.message)
 assert response.success and s['ultrasonic_role']=='OPTIONAL_TELEMETRY'
 assert s['motion_permitted'] is False and s['motion_blocker']=='MANUAL_APPROVAL_OR_TRANSPORT_PENDING'
 assert s['context']['host_boot_id']=='SYNTHETIC_BOOT'


def test_optional_bad_ust_order_does_not_invalidate_the_transport_context():
 n=optional();before=n.commissioning_gate.context()['epoch_nonce']
 for seq,up in [(5,2000),(4,1900)]:
  n.handle_serial_line(encode_frame('UST',seq,(up,800.,1,0,800.,1,0,800.,1,0)).decode())
 assert n.commissioning_gate.context()['epoch_nonce']==before
 assert n.latest_command==(0.,0.)


def test_optional_commissioning_route_is_disabled_without_file_access():
 n=optional();response=n.commissioning_apply(NS(success=True,message=''),'ULTRASONIC_COMMISSIONING','/TEST_ONLY/must-not-open')
 assert response.success is False
 assert json.loads(response.message)['code']=='ULTRASONIC_COMMISSIONING_NOT_REQUIRED'


@pytest.mark.parametrize('bad',['nan','not-a-number','1e100','3.4028234661e38'])
def test_optional_aux_number_failure_preserves_core_telemetry(bad):
 n,observed=node_fixture();n.ultrasonic_role='OPTIONAL_TELEMETRY';delivered=[]
 n.update_odometry=lambda *_:delivered.append(True)  # Opaque core delivery, no encoder audit.
 n.handle_telemetry_frame(decode_frame(encode_frame('TEL',1,(1000,0,0,0.,0.,bad,800.,900.,1,500,0,0,120,1000))))
 assert observed['safety']==[True] and observed['left_pwm']==[0] and delivered==[True]
 assert observed['ultrasonic_left']==[-1.]  # Invalid, never a safe distance.


def test_optional_module_failure_does_not_break_core_safety_telemetry():
 n,observed=node_fixture();n.ultrasonic_role='OPTIONAL_TELEMETRY'
 n.ultrasonic_guard=NS(measurement_mode=False,update=lambda *_:(_ for _ in ()).throw(RuntimeError('SYNTHETIC broken optional module')))
 n.handle_telemetry_frame(decode_frame(encode_frame('TEL',1,(1000,0,0,0.,0.,800.,800.,900.,1,500,0,0,120,1000))))
 assert observed['safety']==[True] and observed['si_center']==[-1.]


def test_optional_adapter_does_not_accept_corrupt_checksum_or_core_numeric_fault():
 n,observed=node_fixture();n.ultrasonic_role='OPTIONAL_TELEMETRY'
 raw=encode_frame('TEL',1,(1000,0,0,'nan',0.,800.,800.,900.,1,500,0,0,120,1000)).decode()
 CmdVelUSB.handle_serial_line(n,raw)
 raw=encode_frame('TEL',2,(1000,0,0,0.,0.,800.,800.,900.,1,500,0,0,120,1000)).decode()
 CmdVelUSB.handle_serial_line(n,raw.replace('800.','900.',1))
 assert observed['safety']==[] and observed['left_pwm']==[]
