"""Only fake R1 transport/clock. No ROS nodes, devices, physical approval or motor."""
import pytest
from pi_esp32_bridge.protocol import encode_frame,decode_frame
from pi_esp32_bridge.commissioning_authorization import sign_payload
from test_manual_bridge_policy import manual_bridge
from test_local_keyboard_policy import fixture,KEY

@pytest.fixture
def rig(monkeypatch):
    now=[100.]
    monkeypatch.setattr('pi_esp32_bridge.cmd_vel_usb.time.monotonic',lambda:now[0])
    n,_=manual_bridge();g,p,_,_=fixture()
    p.update(command_profile='MAPPING_020_V2',limits={'linear_m_s':.2,'reverse_m_s':.03,'angular_rad_s':.15})
    assert g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    n.commissioning_gate=g
    return n,now


def ack(n,seq):
    n.handle_serial_line(encode_frame('ACK',seq,('OK',)).decode().strip())


def clear_after_ack(n,now):
    seq=decode_frame(n.ser.writes[-1]).sequence
    now[0]+=.01;ack(n,seq)
    now[0]+=.04
    n._commissioning_stationary.update(at=now[0],safety_stop=False,pwm_left=0,pwm_right=0,command_age_ms=40)


def test_first_request_primes_only_zero_and_queued_old_stop_cannot_be_called_motion(rig):
    n,now=rig
    assert n.send_command(.2,0)
    assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
    assert not n._manual_in_motion
    now[0]+=.01;n._commissioning_stationary.update(at=now[0],safety_stop=True)
    n.refresh_commissioning()
    assert n.commissioning_gate.manual_permission()
    n.send_command(.2,0)
    assert len(n.ser.writes)==1 # no retry storm and no replay of nonzero


def test_wrong_ack_or_stop_after_ack_never_releases_nonzero(rig):
    n,now=rig;n.send_command(.2,0)
    now[0]+=.01;ack(n,999)
    now[0]+=.04;n._commissioning_stationary.update(at=now[0],safety_stop=False,command_age_ms=40)
    n.send_command(.2,0);assert len(n.ser.writes)==1
    ack(n,decode_frame(n.ser.writes[-1]).sequence)
    now[0]+=.01;n._commissioning_stationary.update(at=now[0],safety_stop=True)
    n.send_command(.2,0);assert len(n.ser.writes)==1


def test_new_key_frame_after_zero_ack_and_fresh_clear_may_move_but_real_stop_still_revokes(rig):
    n,now=rig;n.send_command(.2,0);clear_after_ack(n,now)
    assert len(n.ser.writes)==1 # observing ready state never emits cached velocity
    now[0]+=.01;n.send_command(.2,.15)
    assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.2000','0.1500')
    assert n._manual_in_motion
    now[0]+=.01;n._commissioning_stationary.update(at=now[0],safety_stop=True)
    n.send_command(.2,0)
    assert not n.commissioning_gate.manual_permission()
    assert n.commissioning_gate.reason=='MCU_STOP_DURING_MOTION'
    assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')


def test_start_handshake_timeout_is_zero_and_revokes_without_auto_resume(rig):
    n,now=rig;n.send_command(.2,0)
    now[0]+=.3;n.check_command_watchdog()
    assert not n.commissioning_gate.manual_permission()
    assert n.commissioning_gate.reason=='MCU_START_ZERO_HANDSHAKE_TIMEOUT'
    assert all(decode_frame(p).fields[:2]==('0.0000','0.0000') for p in n.ser.writes)


def test_explicit_stop_cancels_pending_start_and_old_ack_cannot_resume_it(rig):
    n,now=rig;n.send_command(.2,0);seq=decode_frame(n.ser.writes[-1]).sequence
    n.send_command(0,0);ack(n,seq)
    assert getattr(n,'_motion_zero_barrier',None) is None
    assert not n._manual_in_motion
    assert all(decode_frame(p).fields[:2]==('0.0000','0.0000') for p in n.ser.writes)


def test_fake_wire_replay_old_stop_before_zero_ack_clear_then_real_stop(rig):
    import json
    from types import SimpleNamespace as NS
    n,now=rig
    # Dummy message sinks only; no ROS Node/publishers or odometry execution.
    for name in ('left_encoder_publisher','right_encoder_publisher','left_rpm_publisher','right_rpm_publisher',
                 'ultrasonic_left_publisher','ultrasonic_center_publisher','ultrasonic_right_publisher','safety_publisher','left_pwm_publisher','right_pwm_publisher','applied_mapping_pwm_publisher','pwm_frequency_publisher'):
        setattr(n,name,NS(publish=lambda _:None))
    n.ultrasonic_si_publishers={k:NS(publish=lambda _:None) for k in ('left','center','right')}
    n.update_odometry=lambda *args:None
    def tel(seq,stop,age):
        n.handle_serial_line(encode_frame('TEL',seq,(int(now[0]*1000),0,0,0,0,1000,1000,1000,stop,age,0,0,120,1000)).decode().strip())
    n.send_command(.2,0)
    now[0]+=.01;tel(100,1,700) # real parser receives old idle STOP before primer ACK
    assert n.commissioning_gate.manual_permission() and not n._manual_in_motion
    ack(n,decode_frame(n.ser.writes[-1]).sequence)
    now[0]+=.04;tel(101,0,40)
    assert len(n.ser.writes)==1 # receipt/ACK/TEL alone never auto-emits nonzero
    n.send_command(.2,0)
    assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.2000','0.0000')
    now[0]+=.51;tel(102,1,501) # a genuine new watchdog STOP still revokes immediately
    assert not n.commissioning_gate.manual_permission()
    assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
    assert n._motion_stop_evidence['sample']['command_age_ms']==501
    print('SYNTHETIC_TEST_ONLY_WIRE_EVIDENCE',json.dumps(n._motion_stop_evidence))
