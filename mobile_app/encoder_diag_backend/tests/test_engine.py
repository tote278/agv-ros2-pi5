import csv
import pytest

from mobile_app.encoder_diag_backend.engine import DiagnosticEngine, EVENT_FIELDS, SAMPLE_FIELDS
from mobile_app.encoder_diag_backend.tests.mock_adapter import FakeClock, MockAdapter


@pytest.fixture
def rig(tmp_path):
    clock, adapter = FakeClock(), MockAdapter()
    engine = DiagnosticEngine(adapter, tmp_path / 'logs', clock)
    adapter.attach(engine)
    adapter.start()
    return engine, adapter, clock


def run_for(rig, seconds, heartbeat=False):
    engine, adapter, clock = rig
    for _ in range(round(seconds / .05)):
        clock.advance(.05)
        adapter.feed()
        if heartbeat:
            engine.heartbeat('operator')
        engine.tick()


def arm_run(rig, speed=.05, angular=0):
    e, _, _ = rig
    e.arm('operator', True, True)
    e.press('operator', speed, angular)


def test_STATIONARY_PASS(rig):
    e, a, _ = rig
    e.start_stationary(30)
    run_for(rig, 30.05)
    assert e.stationary['status'] == 'PASS'
    assert a.commands == []
    assert not a.publisher


def test_STATIONARY_LEFT_JUMP(rig):
    e, a, _ = rig
    e.start_stationary(60)
    a.counts['left'] += 301
    run_for(rig, 60.05)
    assert e.stationary['status'] == 'FAIL'
    assert e.stationary['wheels']['left']['changes'] == 1
    assert e.stationary['wheels']['left']['discontinuities'] == 1
    assert e.stationary['wheels']['left']['span'] == 301
    assert a.commands == []


def test_RIGHT_JUMP(rig):
    e, a, _ = rig
    a.counts['right'] += 375
    a.feed()
    assert e.wheels['right']['discontinuities'] == 1
    assert e.events[-1]['delta'] == 375
    assert e.snapshot()['wheels']['right']['health'] == 'DISCONTINUITY'


@pytest.mark.parametrize('jump', [301, 375, 425, 547])
def test_POST_STOP_FALSE_TICK(rig, jump):
    e, a, _ = rig
    arm_run(rig)
    e.release('operator')
    run_for(rig, .6, heartbeat=True)
    a.counts['left'] += jump
    run_for(rig, .1, heartbeat=True)
    assert e.post_stop['wheels']['left']['delta'] == jump
    assert e.post_stop['wheels']['left']['false_ticks'] == jump
    assert any(v['kind'] == 'FALSE TICKS AFTER STOP' for v in e.events)
    run_for(rig, 9.4, heartbeat=True)
    assert e.post_stop['status'] == 'COMPLETE'
    assert a.commands[-1] == (0, 0)


def test_WS_DISCONNECT_ZERO(rig):
    e, a, _ = rig
    arm_run(rig)
    e.disconnect('operator')
    assert a.commands[-1] == (0, 0)
    assert not e.bench and not e.deadman and e.owner is None
    e.heartbeat('new-browser')
    with pytest.raises(ValueError):
        e.press('new-browser', .05)
    assert sum(bool(v or w) for v, w in a.commands) == 1


def test_DEADMAN_RELEASE_ZERO(rig):
    e, a, _ = rig
    arm_run(rig)
    e.release('operator')
    assert a.commands[-1] == (0, 0)
    assert not e.deadman
    assert e.post_stop['status'] == 'RUNNING'
    before = len(a.commands)
    run_for(rig, 1, heartbeat=True)
    assert len(a.commands) == before


def test_BENCH_MODE_LOCK(rig):
    e, a, _ = rig
    with pytest.raises(ValueError):
        e.press('operator', .05)
    run_for(rig, 1)
    assert a.commands == [] and not a.publisher


def test_WHEELS_OFF_CONFIRM_REQUIRED(rig):
    e, a, _ = rig
    e.arm('operator', True, False)
    with pytest.raises(ValueError):
        e.press('operator', .05)
    e.arm('operator', True, 'true')
    assert not e.bench and a.commands == [] and not a.publisher


def test_CMD_VEL_CONFLICT_BLOCK(rig):
    e, a, _ = rig
    a.conflicts = ['/agv_mobile_api']
    with pytest.raises(ValueError, match='CMD_VEL CONFLICT'):
        e.arm('operator', True, True)
    assert not a.publisher and a.commands == []


def test_CONFLICT_APPEARS_WHILE_RUNNING_ZERO(rig):
    e, a, _ = rig
    arm_run(rig)
    a.conflicts = ['/other_publisher']
    e.refresh()
    e.tick()
    assert a.commands[-1] == (0, 0)
    assert not e.bench
    assert e.last_reason == 'CMD_VEL CONFLICT'


@pytest.mark.parametrize('speed', [-10, 10])
def test_MAX_SPEED_CLAMP(rig, speed):
    e, a, _ = rig
    arm_run(rig, speed)
    assert abs(a.commands[-1][0]) == .10
    assert a.commands[-1][1] == 0


def test_MAX_DURATION_STOP(rig):
    e, a, _ = rig
    arm_run(rig)
    run_for(rig, 5.05, heartbeat=True)
    assert a.commands[-1] == (0, 0)
    assert not e.deadman and e.require_release
    with pytest.raises(ValueError, match='RELEASE DEADMAN'):
        e.press('operator', .05)
    e.release('operator')
    e.press('operator', .05)
    assert e.deadman


def test_BRIDGE_OFFLINE_LOCK(rig):
    e, a, _ = rig
    a.bridge = False
    with pytest.raises(ValueError, match='BRIDGE OFFLINE'):
        e.arm('operator', True, True)
    assert not e.snapshot()['wheels']['left']['available']
    assert e.snapshot()['wheels']['left']['raw'] is None
    assert a.commands == []


def test_CSV_EXPORT(rig):
    e, a, _ = rig
    e.start_recording()
    e.record_sample()
    a.counts['left'] += 425
    run_for(rig, .1)
    e.record_sample()
    e.record_sample()  # No repeated delta if telemetry raw did not change.
    samples = e.export_path('samples')
    e.stop_recording()
    with samples.open() as file:
        rows = list(csv.DictReader(file))
    assert list(rows[0]) == SAMPLE_FIELDS
    assert rows[1]['delta_left'] == '425'
    assert rows[2]['delta_left'] == '0'
    with e.export_path('events').open() as file:
        events = list(csv.DictReader(file))
    assert list(events[0]) == EVENT_FIELDS
    assert events[0]['delta'] == '425'
    assert (samples.parent / 'summary.json').exists()
    e.reset_session()
    assert samples.exists()  # CLEAR never deletes archives.
    assert a.commands == []


def test_HEARTBEAT_TIMEOUT_ZERO(rig):
    e, a, _ = rig
    arm_run(rig)
    run_for(rig, .4)
    assert a.commands[-1] == (0, 0)
    assert not e.bench
    assert e.last_reason == 'HEARTBEAT TIMEOUT'


def test_ROS_DISCONNECT_ZERO(rig):
    e, a, _ = rig
    arm_run(rig)
    a.connected = False
    e.refresh()
    e.tick()
    assert a.commands[-1] == (0, 0) and not e.bench


def test_BACKEND_FAILURE_ZERO(rig):
    e, a, _ = rig
    arm_run(rig)
    e.fail('BACKEND ERROR')
    assert a.commands[-1] == (0, 0) and not e.bench


def test_STATIONARY_TELEMETRY_LOSS_FAIL(rig):
    e, a, c = rig
    e.start_stationary(30)
    c.advance(1.1)
    e.tick()
    assert e.stationary['invalid']
    run_for(rig, 29)
    assert e.stationary['status'] == 'FAIL'
    assert a.commands == []


def test_DUPLICATE_NODE_BLOCK(rig):
    e, a, _ = rig
    a.duplicate_node = True
    with pytest.raises(ValueError, match='CONFLICT'):
        e.arm('operator', True, True)
    assert a.commands == []


def test_SECOND_BROWSER_CANNOT_DRIVE_OR_RELEASE_OWNER(rig):
    e, a, _ = rig
    arm_run(rig)
    with pytest.raises(ValueError):
        e.arm('second', True, True)
    e.disconnect('second')
    e.release('second')
    assert e.deadman
    assert a.commands[-1] != (0, 0)


def test_NAN_AND_COMBINED_COMMAND_BLOCK(rig):
    e, a, _ = rig
    e.arm('operator', True, True)
    for command in [(float('nan'), 0), (float('inf'), 0), (.1, .3)]:
        with pytest.raises(ValueError):
            e.press('operator', *command)
    assert a.commands == []


def test_DIFFERENTIAL_LIMIT(rig):
    e, a, _ = rig
    arm_run(rig, 0, 30)
    assert a.commands[-1] == (0, .30)


def test_POSTSTOP_REVERSAL_NET_ZERO_STILL_COUNTED(rig):
    e, a, _ = rig
    e.stop()
    run_for(rig, .6)
    a.counts['left'] += 10
    run_for(rig, .1)
    a.counts['left'] -= 10
    run_for(rig, .1)
    assert e.post_stop['wheels']['left']['delta'] == 0
    assert e.post_stop['wheels']['left']['ticks'] == 20
    assert e.post_stop['wheels']['left']['false_ticks'] == 20
    assert a.commands == []
