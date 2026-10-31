"""Offline command-health classification; no node, serial or sensor operation."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src/totet_command_arbiter'))
from totet_command_arbiter.client import LeaseInput

source = Path(os.environ.get('TOTET_KEYBOARD_CANDIDATE', ROOT / 'tools/safe_keyboard_teleop.py'))
spec = importlib.util.spec_from_file_location('keyboard_diagnostics_candidate', source)
teleop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(teleop)


def rig(*, healthy=True, authorized=True, control_mode='MANUAL_OPEN_LOOP'):
    now = time.monotonic()
    inputs = LeaseInput('KEYBOARD', lambda _: None)
    inputs.update(json.dumps({
        'version': 1, 'issued_at': time.time(), 'phase': 'SELECTED',
        'active_source': 'KEYBOARD', 'lease_id': 'a' * 32,
        'motion_authorized': authorized, 'control_mode': control_mode,
        'command_profile': 'MAPPING_020_V1', 'healthy': healthy,
        'armed': False, 'reason': 'STOP confirmation pending',
        'command_limits': {'linear_m_s': .20, 'reverse_m_s': .03, 'angular_rad_s': .05},
    }))
    owner = NS(node_name='totet_command_arbiter', node_namespace='/')
    node = NS(topic='/command/input/keyboard', require_bridge=True,
        lease_input=inputs, fault='Encoder counter discontinuity detected (TEST_ONLY warning)',
        control_fault=None, last_encoder={'left': now, 'right': now},
        count_publishers=lambda _: 1,
        get_publishers_info_by_topic=lambda _: [owner],
        get_subscriptions_info_by_topic=lambda _: [owner])
    node.health_issue = lambda: teleop.Keyboard.health_issue(node)
    return node


@pytest.mark.parametrize('reason', ['STOP confirmation pending', 'Core transport not fresh'])
def test_signed_open_loop_reports_real_safety_failure_instead_of_encoder(reason):
    node = rig(healthy=False)
    node.lease_input.state['reason'] = reason
    issue = teleop.Keyboard.health_issue(node)
    assert issue == ('MANUAL_SAFETY_NOT_READY', reason)
    assert not teleop.Keyboard.healthy(node)
    assert node.lease_input.send(.03, 0.) is False
    assert 'Encoder counter discontinuity' in node.fault


def test_transport_fault_stays_fatal_even_after_encoder_warning():
    node = rig()
    node.control_fault = 'UART read error: TEST_ONLY transport failure'
    issue = teleop.Keyboard.health_issue(node)
    assert issue == ('UART_READ_FAULT_LATCHED', node.control_fault)
    assert not teleop.Keyboard.healthy(node)


def test_unsigned_warning_reports_pending_and_never_sends_motion():
    node = rig(authorized=False)
    issue = teleop.Keyboard.health_issue(node)
    assert issue[0] == 'MANUAL_APPROVAL_PENDING'
    assert node.lease_input.send(.03, 0.) is False
    assert node.fault is not None


def test_legacy_mode_keeps_encoder_fault_gate():
    node = rig(control_mode=None)
    assert teleop.Keyboard.health_issue(node)[0] == 'ENCODER_FAULT_LATCHED'


def test_valid_open_loop_retains_warning_without_authorizing_disarmed_motion():
    node = rig()
    assert teleop.Keyboard.health_issue(node) is None
    assert node.fault is not None
    assert node.lease_input.send(.03, 0.) is False
