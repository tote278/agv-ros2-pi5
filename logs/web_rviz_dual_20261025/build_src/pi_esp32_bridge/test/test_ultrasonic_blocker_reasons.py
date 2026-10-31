"""SYNTHETIC_TEST_ONLY; guard/authorization diagnostics, no ROS/serial/approval."""
from types import SimpleNamespace as NS
from pi_esp32_bridge.ultrasonic_guard import UltrasonicGuard
from pi_esp32_bridge.commissioning_authorization import AuthorizationGate


def healthy_uncommissioned():
    clock=[100.];g=UltrasonicGuard(lambda:clock[0])
    for i in range(8):
        clock[0]=100.+i*.2
        g.update_measurements(NS(sequence=i+1,uptime_ms=10000+i*200,values_mm=(606.,444.,275.),ages_ms=(20,40,60),states=('VALID',)*3))
    return g,clock


def test_valid_sensors_are_separate_from_hardware_permission_and_stop_latch():
    g,clock=healthy_uncommissioned();s=g.snapshot()
    assert s['measurement_release_ready'] is True
    assert s['sensor_reason_codes']==[]
    assert 'COMMISSIONING_PENDING' in s['reason_codes']
    assert s['blocked'] and not s['releasable'] and not g.acknowledge() and not g.allow_motion()


def test_real_obstacle_invalid_stale_and_unavailable_have_distinct_codes():
    g,clock=healthy_uncommissioned()
    g.update((30.,444.,275.),(20,40,60),('VALID',)*3)
    assert 'OBSTACLE' in g.snapshot()['sensor_reason_codes'] and not g.allow_motion()
    g.update((-1.,444.,275.),(20,40,60),('TIMEOUT','VALID','VALID'))
    assert 'SENSOR_INVALID' in g.snapshot()['sensor_reason_codes']
    clock[0]+=.6
    assert 'STALE' in g.snapshot()['sensor_reason_codes']
    assert 'SENSOR_UNAVAILABLE' in UltrasonicGuard().snapshot()['sensor_reason_codes']


def test_release_band_and_recovery_keep_explicit_ack_requirement():
    g,clock=healthy_uncommissioned();g.hardware_verified=True
    g.update((210.,444.,275.),(20,40,60),('VALID',)*3)
    assert 'RELEASE_DISTANCE_PENDING' in g.snapshot()['reason_codes']
    assert not g.snapshot()['measurement_release_ready'] and not g.acknowledge()


def test_old_waiting_sensor_reason_cannot_hide_healthy_pending_commissioning():
    clock=[100.];gate=AuthorizationGate('SYNTHETIC_BOOT','a'*64,clock=lambda:clock[0])
    gate.observe({})
    guard,clock2=healthy_uncommissioned()
    for i in range(8):
        clock[0]=100.+i*.2
        s=guard.snapshot(clock2[0]);s.update(measurement_sequence=i+1,esp32_uptime_ms=10000+i*200)
        gate.observe(s)
    s=gate.snapshot()
    assert s['sensor_fresh_verified'] and s['measurement_release_ready']
    assert 'Waiting for three valid' not in s['reason']
    assert 'COMMISSIONING_PENDING' in s['blocker_codes']
    assert not s['commissioned'] and not s['motion_authorized']


def test_private_path_status_is_not_a_key_or_certificate_grant(tmp_path):
    from pi_esp32_bridge.commissioning_authorization import approval_file_status
    assert approval_file_status('',32)['state']=='PATH_UNCONFIGURED'
    p=tmp_path/'NOT_PROVISIONED.key'
    assert approval_file_status(str(p),32)['state']=='NOT_PROVISIONED'
    p.write_bytes(b'T'*32);p.chmod(0o644)
    assert approval_file_status(str(p),32)['state']=='INVALID_PRIVATE_FILE'
    p.chmod(0o600)
    assert approval_file_status(str(p),32,exact_size=32)['state']=='PRESENT_PRIVATE_UNVERIFIED'
