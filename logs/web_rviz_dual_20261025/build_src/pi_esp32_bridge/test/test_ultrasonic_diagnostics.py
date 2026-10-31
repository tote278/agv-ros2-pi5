"""Captured-frame/fixture tests only: no serial open, no ROS node/runtime."""
import json
from types import SimpleNamespace as NS

import pytest

from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from pi_esp32_bridge.protocol import decode_frame, encode_frame, parse_telemetry
from pi_esp32_bridge.ultrasonic_guard import UltrasonicGuard
from pi_esp32_bridge.ultrasonic_diagnostics import UltrasonicDiagnostics


def tel(values=(-1., -1., -1.), sequence=1, uptime=1000, extended=True):
    fields = (uptime, 101, -202, 0., 0., *values, 1, 500)
    if extended:
        fields += (0, 0, 120, 1000)
    return decode_frame(encode_frame('TEL', sequence, fields))


@pytest.mark.parametrize('enabled', [False, True])
def test_hello_feature_digits_not_decimal_or_disk_assumption(enabled):
    d = UltrasonicDiagnostics()
    d.accept_hello(decode_frame(encode_frame('HELLO', 0, ('esp32_robot', 2, '111' if enabled else '110', 1000, 8, 110, 120, 140))))
    d.accept_telemetry(parse_telemetry(tel()))
    identity = d.snapshot()['firmware_hello']
    assert identity['ultrasonic_enabled_at_boot'] is enabled
    assert not identity['pinout_verified'] and not identity['binary_identity_verified']
    if not enabled:
        assert d.snapshot()['evidence'] == 'ESP32_REPORTS_ULTRASONIC_DISABLED_AT_BOOT'


@pytest.mark.parametrize('extended', [False, True])
def test_tel_both_layouts_preserve_each_channel_and_units(extended):
    d = UltrasonicDiagnostics()
    d.accept_telemetry(parse_telemetry(tel((324., 186., 48.), extended=extended)))
    s = d.snapshot()
    assert [v['last_mm'] for v in s['channels'].values()] == [324., 186., 48.]
    assert s['raw_unit'] == 'mm' and s['firmware_hello'] is None
    assert not s['measurement_age_verified'] and not s['motion_permission_changed']


def test_missing_hello_sentinel_does_not_diagnose_wiring_or_disable():
    d = UltrasonicDiagnostics()
    d.accept_telemetry(parse_telemetry(tel()))
    assert d.snapshot()['firmware_hello'] is None
    assert d.snapshot()['evidence'].startswith('ALL_CHANNELS_SENTINEL')
    assert all(c['sentinel_minus_one'] == 1 for c in d.snapshot()['channels'].values())


def test_malformed_hello_stays_unknown_and_no_old_identity():
    d = UltrasonicDiagnostics()
    d.accept_hello(decode_frame(encode_frame('HELLO', 0, ('esp32_robot', 2, '110'))))
    d.accept_hello(decode_frame(encode_frame('HELLO', 0, ('unknown', 3, '7'))))
    assert d.snapshot()['firmware_hello'] is None
    assert d.snapshot()['hello_error'] == 'UNKNOWN_HELLO_LAYOUT'


def test_fresh_arrivals_are_not_fresh_measurement_or_commissioning():
    clock = [0.]
    d = UltrasonicDiagnostics(lambda: clock[0])
    g = UltrasonicGuard(lambda: clock[0])
    for n in range(30):
        clock[0] = n * .05
        frame = parse_telemetry(tel((1000., 1000., 1000.), n, n * 50))
        d.accept_telemetry(frame)
        g.update((1000., 1000., 1000.))
    assert d.snapshot()['telemetry_samples'] == 30
    assert not d.snapshot()['measurement_age_verified'] and not g.acknowledge()
    clock[0] += .501
    assert d.snapshot()['evidence'] == 'NO_CURRENT_TEL'


def test_uptime_decrease_invalidates_prior_hello_unless_new_boot_hello():
    d = UltrasonicDiagnostics()
    hello = decode_frame(encode_frame('HELLO', 0, ('esp32_robot', 2, '111')))
    d.accept_hello(hello)
    d.accept_telemetry(parse_telemetry(tel(uptime=1000)))
    d.accept_telemetry(parse_telemetry(tel(uptime=10)))
    assert d.snapshot()['firmware_hello'] is None and d.snapshot()['uptime_decreases'] == 1
    d.accept_hello(hello)
    d.accept_telemetry(parse_telemetry(tel(uptime=0)))
    assert d.snapshot()['firmware_hello']['ultrasonic_enabled_at_boot']


def test_sequence_repeat_gap_wrap_and_bounded_statistics():
    d = UltrasonicDiagnostics()
    for seq, uptime in [(65535, 100), (0, 150), (0, 200), (2, 250)]:
        d.accept_telemetry(parse_telemetry(tel(sequence=seq, uptime=uptime)))
    s = d.snapshot()
    assert s['sequence_repeats'] == 1 and s['sequence_discontinuous_pairs'] == 2
    assert s['telemetry_samples'] == 4 and len(s['channels']) == 3


def node_fixture():
    n = NS(ultrasonic_guard=UltrasonicGuard(), ultrasonic_diagnostics=UltrasonicDiagnostics(),
           get_logger=lambda: NS(warning=lambda *_: None, info=lambda *_: None),
           update_odometry=lambda *_: None, ser=None, latest_command=(0.,0.),
           last_cmd_time=None, watchdog_stop_sent=False)
    n.send_command = lambda v,w: CmdVelUSB.send_command(n,v,w)
    # All publishers are memory spies, never ROS.
    observed = {}
    for name in ('left_encoder', 'right_encoder', 'left_rpm', 'right_rpm',
                 'ultrasonic_left', 'ultrasonic_center', 'ultrasonic_right',
                 'safety', 'left_pwm', 'right_pwm', 'applied_mapping_pwm', 'pwm_frequency'):
        observed[name] = []
        setattr(n, name + '_publisher', NS(publish=lambda msg, name=name: observed[name].append(msg.data)))
    n.ultrasonic_stop_timer = lambda: None
    n.ultrasonic_si_publishers = {name: NS(publish=lambda msg, name=name:
        observed.setdefault('si_'+name, []).append(msg.data))
        for name in ('left', 'center', 'right')}
    n.handle_telemetry_frame = lambda frame: CmdVelUSB.handle_telemetry_frame(n, frame)
    return n, observed


def test_actual_adapter_parser_ros_guard_single_source_mm_and_critical():
    n, observed = node_fixture()
    CmdVelUSB.handle_serial_line(n, encode_frame('TEL', 1, (1000, 0, 0, 0., 0., 324., 186., 48., 1, 500, 0, 0, 120, 1000)).decode())
    assert [observed['ultrasonic_' + c][0] for c in ('left', 'center', 'right')] == [324., 186., 48.]
    assert n.ultrasonic_guard.snapshot()['channels']['right']['state'] == 'DANGER'
    assert n.ultrasonic_guard.snapshot()['channels']['right']['distance_m'] == .048
    response = CmdVelUSB.ultrasonic_status(n, None, NS())
    s = json.loads(response.message)
    assert s['blocked'] and s['telemetry_diagnostics']['channels']['right']['last_mm'] == 48.


def test_checksum_failure_does_not_accept_values_into_ros_or_guard():
    n, observed = node_fixture()
    raw = encode_frame('TEL', 1, (1000, 0, 0, 0., 0., 324., 186., 48., 1, 500)).decode()
    corrupt = raw.replace('324.', '924.')
    CmdVelUSB.handle_serial_line(n, corrupt)
    assert not any(observed.values())
    assert n.ultrasonic_diagnostics.snapshot()['telemetry_samples'] == 0
    assert all(c['state'] == 'UNAVAILABLE' for c in n.ultrasonic_guard.snapshot()['channels'].values())
