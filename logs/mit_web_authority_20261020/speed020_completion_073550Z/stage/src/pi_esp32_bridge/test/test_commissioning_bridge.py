"""Actual Bridge methods with TEST_ONLY serial/approval files; no real device."""
import json
from types import SimpleNamespace as NS
import pytest

from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from pi_esp32_bridge.protocol import encode_frame,decode_frame
from test_mapping_transport_safety import bridge
from test_commissioning_authorization import gate, token, status, KEY


def prepare(gate,tmp_path):
    g,clock,wall=gate;node=bridge();node.commissioning_gate=g
    node.ultrasonic_guard.hardware_verified=False
    node._commissioning_key_path='';node._commissioning_certificate_path=str(tmp_path/'commission.json')
    node._motion_certificate_path=str(tmp_path/'motion.json')
    node._commissioning_stationary={'at':100.9,'rpm_left':0.,'rpm_right':0.,'pwm_left':0,'pwm_right':0,'safety_stop':True}
    node._stop_confirmation_pending=False
    node.ultrasonic_guard.snapshot=lambda:dict(status(21,11000),hardware_verified=node.ultrasonic_guard.hardware_verified,blocked=True,latched=True)
    return node,g,clock,wall


def save(path,receipt):
    from pathlib import Path
    p=Path(path);p.write_text(json.dumps(receipt));p.chmod(0o600)


def test_hardware_commission_requires_operator_token_and_keeps_motion_locked(gate,tmp_path,monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as usb
    node,g,clock,wall=prepare(gate,tmp_path);monkeypatch.setattr(usb.time,'monotonic',lambda:clock[0])
    save(node._commissioning_certificate_path,token(g))
    result=node.commissioning_activate(None,NS())
    assert result.success and g.commissioned and not g.motion_authorized
    assert node.ultrasonic_guard.hardware_verified is False
    assert node.ultrasonic_guard.latched
    assert not node.ultrasonic_acknowledge(None,NS()).success
    assert all(decode_frame(x).fields[:2]==('0.0000','0.0000') for x in node.ser.writes)


def test_bad_or_missing_token_never_changes_guard_or_grants(gate,tmp_path,monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as usb
    node,g,clock,_=prepare(gate,tmp_path);monkeypatch.setattr(usb.time,'monotonic',lambda:clock[0])
    assert not node.commissioning_activate(None,NS()).success
    assert not g.commissioned and node.ultrasonic_guard.hardware_verified is False
    save(node._commissioning_certificate_path,{'payload':{'scope':'ARM'},'signature':'0'*64})
    assert not node.commissioning_activate(None,NS()).success


def test_transport_error_or_hello_revokes_real_bridge_authorization(gate,tmp_path,monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as usb
    node,g,clock,_=prepare(gate,tmp_path);monkeypatch.setattr(usb.time,'monotonic',lambda:clock[0])
    assert g.accept(token(g),scope='ULTRASONIC_COMMISSIONING',stationary=True)
    assert g.accept(token(g,'MOTION_TEST'),scope='MOTION_TEST',stationary=True)
    node.ultrasonic_guard.hardware_verified=True
    node.handle_serial_line(encode_frame('ERR',0,('TOO_LONG',)).decode())
    assert not g.commissioned and not node.ultrasonic_guard.hardware_verified
    old=g.context()['epoch_nonce']
    node.handle_serial_line(encode_frame('HELLO',0,('esp32_robot',2,'111')).decode())
    assert g.context()['epoch_nonce']!=old and not node.ultrasonic_guard.hardware_verified


def test_expiry_is_enforced_before_ack_or_cached_motion(gate,tmp_path,monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as usb
    node,g,clock,wall=prepare(gate,tmp_path);monkeypatch.setattr(usb.time,'monotonic',lambda:clock[0])
    assert g.accept(token(g),scope='ULTRASONIC_COMMISSIONING',stationary=True)
    assert g.accept(token(g,'MOTION_TEST'),scope='MOTION_TEST',stationary=True)
    node.ultrasonic_guard.hardware_verified=True
    node.latest_command=(.1,0.);clock[0]+=121;wall[0]+=121
    assert not node.ultrasonic_acknowledge(None,NS()).success
    assert node.latest_command==(0.,0.) and not node.ultrasonic_guard.hardware_verified
    node.ultrasonic_stop_timer()
    assert decode_frame(node.ser.writes[-1]).fields[:2]==('0.0000','0.0000')


def test_real_ros_ctor_and_two_stage_services_use_only_test_serial(tmp_path,monkeypatch):
    import rclpy
    import pi_esp32_bridge.cmd_vel_uart as uart
    import pi_esp32_bridge.cmd_vel_usb as usb
    from test_mapping_transport_safety import FakeSerial
    opened=[];serial=FakeSerial()
    def fake_open(**kwargs):
        assert kwargs['port']=='/TEST_ONLY/commissioning'
        assert kwargs['exclusive'] is True
        opened.append(kwargs);return serial
    monkeypatch.setattr(uart.serial,'Serial',fake_open)
    key=tmp_path/'MOCK.key';key.write_bytes(KEY);key.chmod(0o600)
    hardware=tmp_path/'MOCK_commission.json';motion=tmp_path/'MOCK_motion.json'
    rclpy.init(args=['--ros-args','-p','port:=/TEST_ONLY/commissioning','-p','publish_odom_tf:=false',
        '-p','ultrasonic_hardware_verified:=true','-p','commissioning_key_path:='+str(key),
        '-p','commissioning_certificate_path:='+str(hardware),'-p','motion_certificate_path:='+str(motion)],domain_id=181)
    node=None
    try:
        node=CmdVelUSB();assert len(opened)==1
        publishers=dict(node.get_publisher_names_and_types_by_node(node.get_name(),'/'))
        assert '/cmd_vel' not in publishers and '/tf' not in publishers
        assert node.ultrasonic_guard.hardware_verified is False
        assert not node.set_parameters([rclpy.parameter.Parameter('commissioning_key_path',value='different')])[0].successful
        now=[100.];wall=[1000.]
        monkeypatch.setattr(usb.time,'monotonic',lambda:now[0])
        node.ultrasonic_guard.clock=lambda:now[0]
        node.commissioning_gate.clock=lambda:now[0];node.commissioning_gate.wall=lambda:wall[0]
        # Gate was constructed with the real host wall clock; this is only a synthetic fixture epoch.
        node.commissioning_gate.epoch_wall=1000.
        node.commissioning_gate.last_now=None
        for i in range(5):
            now[0]=100+i*.25;wall[0]=1000+i*.25
            fields=(10000+i*250,400,1,100,400,1,100,400,1,100)
            node.handle_serial_line(encode_frame('UST',1+i*5,fields).decode())
        node.handle_serial_line(encode_frame('ACK',node._stop_ack_sequence,('OK',)).decode())
        node._commissioning_stationary={'at':now[0],'rpm_left':0.,'rpm_right':0.,'pwm_left':0,'pwm_right':0,'safety_stop':True}
        save(hardware,token(node.commissioning_gate))
        assert node.commissioning_activate(None,NS()).success
        assert not node.ultrasonic_guard.hardware_verified and node.ultrasonic_guard.latched
        node.handle_serial_line(encode_frame('ACK',node._stop_ack_sequence,('OK',)).decode())
        save(motion,token(node.commissioning_gate,'MOTION_TEST'))
        assert node.commissioning_authorize_motion(None,NS()).success
        assert node.ultrasonic_guard.hardware_verified and node.ultrasonic_guard.latched
        assert not node.ultrasonic_acknowledge(None,NS()).success
        assert all(decode_frame(x).fields[:2]==('0.0000','0.0000') for x in serial.writes)
        assert node.commissioning_revoke(None,NS()).success
        assert not node.ultrasonic_guard.hardware_verified and not node.commissioning_gate.motion_authorized
    finally:
        if node is not None:node.destroy_node()
        rclpy.shutdown()


def test_request_while_not_stopped_does_not_load_operator_files(gate,tmp_path,monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as usb
    node,g,clock,_=prepare(gate,tmp_path);monkeypatch.setattr(usb.time,'monotonic',lambda:clock[0])
    node._commissioning_stationary['safety_stop']=False
    g.key=None;node._commissioning_key_path='/TEST_ONLY/must_not_be_read'
    def forbidden(*args):raise AssertionError('FileIO before verified stationary STOP')
    monkeypatch.setattr(usb,'read_private_file',forbidden)
    monkeypatch.setattr(usb,'read_token',forbidden)
    assert not node.commissioning_activate(None,NS()).success
