"""Offline diagnostics only. No ROS node, serial, encoder tests or motion."""
from types import SimpleNamespace as NS
import pytest
import safe_keyboard_teleop as teleop


def rig(monkeypatch):
    monkeypatch.setattr(teleop.time, 'monotonic', lambda: 10.)
    owner = NS(node_name='totet_command_arbiter', node_namespace='/')
    node = NS(topic='/command/input/keyboard', require_bridge=True, fault=None,
              lease_input=NS(seen=9.95), last_encoder={'left': 9.95, 'right': 9.95},
              count_publishers=lambda _: 1,
              get_publishers_info_by_topic=lambda _: [owner],
              get_subscriptions_info_by_topic=lambda _: [owner])
    node.health_issue = lambda: teleop.Keyboard.health_issue(node)
    return node


def test_no_approval_is_standby_not_transport_or_sensor_fault(monkeypatch):
    n = rig(monkeypatch)
    assert n.health_issue() is None
    assert teleop.Keyboard.healthy(n)
    profile, pending = teleop.control_status({'phase': 'STOPPED', 'armed': False,
        'command_profile': None, 'motion_authorized': False})
    assert profile == 'NOT_GRANTED' and pending == 'MANUAL_APPROVAL_PENDING'


@pytest.mark.parametrize('cause,code', [
    ('publisher', 'KEYBOARD_PUBLISHER_COUNT'),
    ('owner', 'CMD_VEL_OWNER_MISMATCH'),
    ('subscription', 'MUX_SUBSCRIPTION_MISSING'),
    ('missing_status', 'COMMAND_STATUS_UNAVAILABLE'),
    ('old_status', 'COMMAND_STATUS_STALE'),
    ('old_input', 'CORE_INPUT_STALE'),
    ('fault', 'UART_WRITE_FAULT_LATCHED'),
])
def test_reports_exact_existing_health_gate_and_still_denies(monkeypatch, cause, code):
    n = rig(monkeypatch)
    if cause == 'publisher': n.count_publishers = lambda _: 2
    if cause == 'owner': n.get_publishers_info_by_topic = lambda _: []
    if cause == 'subscription': n.get_subscriptions_info_by_topic = lambda _: []
    if cause == 'missing_status': n.lease_input.seen = None
    if cause == 'old_status': n.lease_input.seen = 9.6
    if cause == 'old_input': n.last_encoder['left'] = 9.5
    if cause == 'fault': n.fault = 'UART write error: TEST_ONLY'
    issue = n.health_issue()
    assert issue[0] == code
    assert not teleop.Keyboard.healthy(n)
    assert teleop.describe_health_issue(issue).startswith(code + ': ')


def test_authorized_profile_does_not_imply_source_or_arm():
    state = {'command_profile': 'MAPPING_020_V1', 'motion_authorized': True,
             'phase': 'STOPPED', 'active_source': None, 'armed': False}
    assert teleop.control_status(state) == ('MAPPING_020_V1', 'KEYBOARD_LEASE_PENDING')
    state.update(phase='SELECTED', active_source='KEYBOARD')
    assert teleop.control_status(state)[1] == 'ARM_REQUIRED'
    state.update(armed=True, healthy=False)
    assert teleop.control_status(state)[1] == 'MUX_NOT_HEALTHY'
    state['healthy'] = True
    assert teleop.control_status(state)[1] == 'READY'


def test_unknown_unlatched_log_does_not_become_a_fault(monkeypatch):
    n = rig(monkeypatch)
    teleop.Keyboard.log(n, NS(name='other_node', msg='UART write error: TEST_ONLY'))
    teleop.Keyboard.log(n, NS(name='cmd_vel_usb', msg='ordinary diagnostic TEST_ONLY'))
    assert n.fault is None and n.health_issue() is None


def test_real_transport_fault_remains_latched_after_later_good_log(monkeypatch):
    n = rig(monkeypatch)
    teleop.Keyboard.log(n, NS(name='cmd_vel_usb', msg='UART read error: TEST_ONLY'))
    teleop.Keyboard.log(n, NS(name='cmd_vel_usb', msg='connected TEST_ONLY'))
    assert n.health_issue()[0] == 'UART_READ_FAULT_LATCHED'
    assert not teleop.Keyboard.healthy(n)
