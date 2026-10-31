"""Real bridge methods with fake serial/clock; no ROS node or device opened."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace as NS
import time

import pytest
from pi_esp32_bridge.cmd_vel_uart import CmdVelUART
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from pi_esp32_bridge.protocol import decode_frame, encode_frame
from pi_esp32_bridge.ultrasonic_guard import UltrasonicGuard
from pi_esp32_bridge.ultrasonic_diagnostics import UltrasonicDiagnostics


class FakeSerial:
    def __init__(self, partial=False):
        self.writes = []
        self.partial = partial
        self.closed = False

    def write(self, packet):
        self.writes.append(packet)
        return len(packet)-1 if self.partial else len(packet)

    def close(self):
        self.closed = True


def bridge():
    # Bypass Node construction entirely: every transport operation is fake.
    node = object.__new__(CmdVelUSB)
    clock = [0.]
    node.ultrasonic_guard = UltrasonicGuard(lambda: clock[0], hardware_verified=True)
    for i in range(25):
        clock[0] = i*.05
        node.ultrasonic_guard.update((800., 800., 800.))
    assert node.ultrasonic_guard.acknowledge()
    node.ser = FakeSerial()
    node.tx_sequence = 0
    node.mapping_pwm = 120
    node.latest_command = (.10, .0)
    node.last_cmd_time = time.monotonic()
    node.start_time = time.monotonic()-2
    node.command_timeout = .5
    node.watchdog_stop_sent = False
    node.rx_buffer = bytearray()
    node.next_open_attempt = 0.
    node.port = '/TEST_ONLY/never_a_real_device'
    node.baudrate = 115200
    node.ultrasonic_diagnostics = UltrasonicDiagnostics(lambda: clock[0])
    node.logs = []
    node.get_logger = lambda: NS(**{name: lambda msg: node.logs.append(msg)
        for name in ('debug', 'info', 'warning', 'error')})
    return node


@pytest.mark.parametrize('v,w,expected', [
    (1e100, 1e100, ('0.1000', '0.3000')),
    (-1e100, -1e100, ('-0.0800', '-0.3000')),
    (float('nan'), .1, ('0.0000', '0.0000')),
    (float('inf'), 0., ('0.0000', '0.0000')),
])
def test_usb_wire_boundary_clamps_before_encoding(v, w, expected):
    node = bridge()
    assert node.send_command(v, w)
    packet = node.ser.writes[-1]
    assert len(packet.rstrip(b'\n')) < 192  # Actual firmware RX buffer capacity.
    assert decode_frame(packet).fields[:2] == expected


def test_inherited_watchdog_sends_r1_stop_and_never_legacy_command():
    node = bridge()
    node.last_cmd_time = None
    node.check_command_watchdog()
    # Literal checksum manually derived from XOR of the documented R1 payload.
    assert node.ser.writes == [b'$R1,CMD,0,0.0000,0.0000,120*06\n']
    assert node.watchdog_stop_sent
    node.check_command_watchdog()
    assert len(node.ser.writes) == 1


def test_short_write_is_failure_and_locks_command_and_guard():
    node = bridge()
    serial = node.ser
    serial.partial = True
    assert not node.send_command(.1, .0)
    assert serial.closed and node.ser is None
    assert node.latest_command == (0., 0.) and node.last_cmd_time is None
    assert node.ultrasonic_guard.snapshot()['latched']


def test_err_too_long_requires_ack_and_emits_valid_stop():
    node = bridge()
    node.handle_serial_line(encode_frame('ERR', 0, ('TOO_LONG',)).decode())
    assert node.latest_command == (0., 0.) and node.last_cmd_time is None
    assert node.ultrasonic_guard.snapshot()['latched']
    assert node.ser.writes == [b'$R1,CMD,0,0.0000,0.0000,120*06\n']
    assert not node.ultrasonic_guard.acknowledge()


def test_repeated_firmware_errors_are_bounded_without_releasing_latch():
    node = bridge()
    error = encode_frame('ERR', 0, ('TOO_LONG',)).decode()
    for _ in range(50):
        node.handle_serial_line(error)
    assert len(node.ser.writes) <= 2
    assert len([msg for msg in node.logs if 'ESP32 error for' in msg]) <= 2
    assert node.ultrasonic_guard.snapshot()['latched']
    assert not node.ultrasonic_guard.acknowledge()


def test_status_exposes_wire_error_counter_and_reason_separately_from_sonar():
    import json
    node = bridge()
    for _ in range(3):
        node.handle_serial_line(encode_frame('ERR', 0, ('TOO_LONG',)).decode())
    response = node.ultrasonic_status(None, NS())
    status = json.loads(response.message)
    assert status['uart']['esp32_error_count'] == 3
    assert status['uart']['last_error'] == 'TOO_LONG'
    assert status['uart']['last_error_sequence'] == 0
    assert status['uart']['command_protocol'] == 'R1'


def test_rejected_stop_retries_by_timer_without_another_err(monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as usb
    now = [20.]
    monkeypatch.setattr(usb.time, 'monotonic', lambda: now[0])
    node = bridge()
    node.handle_serial_line(encode_frame('ERR', 0, ('TOO_LONG',)).decode())
    assert len(node.ser.writes) == 1
    now[0] += .01
    node.handle_serial_line(encode_frame('ERR', 0, ('BAD_FRAME',)).decode())
    assert len(node.ser.writes) == 1
    now[0] += .5
    node.check_command_watchdog()
    assert len(node.ser.writes) == 2
    assert decode_frame(node.ser.writes[-1]).fields[:2] == ('0.0000', '0.0000')


def test_stop_confirmation_requires_matching_cmd_ack_and_never_unlocks():
    node = bridge()
    node.handle_serial_line(encode_frame('ERR', 0, ('TOO_LONG',)).decode())
    for seq, detail in [(1, 'OK'), (0, 'PONG'), (0, 'CMD')]:
        node.handle_serial_line(encode_frame('ACK', seq, (detail,)).decode())
        assert node.ultrasonic_status(None, NS()).message
        import json
        assert json.loads(node.ultrasonic_status(None, NS()).message)['uart']['stop_confirmation_pending']
    # Actual approved firmware replies OK, not CMD, for an accepted command.
    node.handle_serial_line(encode_frame('ACK', 0, ('OK',)).decode())
    assert not json.loads(node.ultrasonic_status(None, NS()).message)['uart']['stop_confirmation_pending']
    assert node.ultrasonic_guard.snapshot()['latched'] and not node.ultrasonic_guard.acknowledge()


def test_timer_and_err_share_stop_retry_budget_and_alternating_errors_do_not_spam(monkeypatch):
    import pi_esp32_bridge.cmd_vel_usb as usb
    now = [20.]
    monkeypatch.setattr(usb.time, 'monotonic', lambda: now[0])
    node = bridge()
    node.handle_serial_line(encode_frame('ERR', 0, ('TOO_LONG',)).decode())
    now[0] += .5
    node.check_command_watchdog()
    assert len(node.ser.writes) == 2
    for i in range(10):
        now[0] += .001
        detail = 'BAD_FRAME' if i % 2 == 0 else 'TOO_LONG'
        node.handle_serial_line(encode_frame('ERR', 0, (detail,)).decode())
    assert len(node.ser.writes) == 2
    assert len([msg for msg in node.logs if 'ESP32 error for' in msg]) == 1
    assert node._esp32_error_count == 11
    assert node.ultrasonic_guard.snapshot()['latched']


def test_reconnect_never_replays_fresh_cached_motion(monkeypatch):
    import pi_esp32_bridge.cmd_vel_uart as uart
    node = bridge()
    node.ser = None
    serial = FakeSerial()
    monkeypatch.setattr(uart.serial, 'Serial', lambda **kwargs: serial)
    node.open_serial()
    assert serial.writes == [b'$R1,CMD,0,0.0000,0.0000,120*06\n']
    assert node.latest_command == (0., 0.) and node.last_cmd_time is None
    assert node.ultrasonic_guard.snapshot()['latched']


def test_firmware_hello_invalidates_prior_commissioning_epoch():
    node = bridge()
    node.handle_serial_line(encode_frame('HELLO', 0, ('esp32_robot', 2, '111')).decode())
    assert not node.ultrasonic_guard.hardware_verified
    assert node.ultrasonic_guard.snapshot()['latched']
    assert not node.ultrasonic_guard.acknowledge()


def test_keyboard_reverse_stays_inside_robot_reverse_limit():
    path = Path(__file__).resolve().parents[3]/'tools/safe_keyboard_teleop.py'
    spec = spec_from_file_location('mapping_keyboard_offline_test', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    lease = module.KeyLease()
    lease.press(',', 1.)
    assert lease.command(1.1) == (-.08, 0.)
    assert lease.command(1.25) == (0., 0.)


@pytest.mark.parametrize('initial_flag', ['false', 'true'])
def test_real_ros_adapter_isolated_has_one_owner_no_cmd_publisher_or_bridge_tf(monkeypatch, initial_flag):
    import rclpy
    import pi_esp32_bridge.cmd_vel_uart as uart
    opened = []
    serial = FakeSerial()
    def open_fake(**kwargs):
        assert kwargs['port'] == '/TEST_ONLY/never_a_real_device'
        assert kwargs['exclusive'] is True
        opened.append(kwargs)
        return serial
    monkeypatch.setattr(uart.serial, 'Serial', open_fake)
    # The whole ROS context is domain181. No production graph or serial exists here.
    rclpy.init(args=['--ros-args', '-p', 'publish_odom_tf:=false', '-p',
                    'port:=/TEST_ONLY/never_a_real_device', '-p',
                    'ultrasonic_hardware_verified:='+initial_flag], domain_id=181)
    node = None
    try:
        node = CmdVelUSB()
        publishers = dict(node.get_publisher_names_and_types_by_node(node.get_name(), '/'))
        assert '/cmd_vel' not in publishers and '/tf' not in publishers
        assert node.tf_broadcaster is None and len(opened) == 1
        assert node.ultrasonic_guard.hardware_verified is False
        assert node.ser.writes == [b'$R1,CMD,0,0.0000,0.0000,120*06\n']
        result = node.set_parameters([rclpy.parameter.Parameter('ultrasonic_hardware_verified', value=True)])
        assert not result[0].successful
        assert node.ultrasonic_guard.hardware_verified is False
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.shutdown()
