"""Regression contracts: cached/unverified input must never look fresh."""
import importlib
import importlib.util
import math
import pytest


def core():
    assert importlib.util.find_spec('totet_hybrid_ai.sensors'), 'Sensor adapter not implemented'
    return importlib.import_module('totet_hybrid_ai.sensors')


def test_sensor_adapter_exists():
    assert importlib.util.find_spec('totet_hybrid_ai'), 'Shadow package not implemented'


def test_absent_waiting_fresh_stale():
    m = core(); store = m.SensorStore()
    assert store.health('scan', 0, 10, 100)['state'] == 'ABSENT'
    assert store.health('scan', 1, 10, 100)['state'] == 'WAITING'
    store.update('scan', {'value': 3}, 100, 'laser', 10)
    assert store.health('scan', 1, 10.1, 100.1)['state'] == 'FRESH'
    assert store.health('scan', 1, 10.6, 100.1)['state'] == 'STALE'
    assert store.health('scan', 1, 10.1, 100.6)['state'] == 'STALE'


@pytest.mark.parametrize('stamp', [0, -1, math.nan, math.inf, 101])
def test_bad_header_never_fresh(stamp):
    store = core().SensorStore(); store.update('odom', {}, stamp, 'odom', 10)
    assert store.health('odom', 1, 10.01, 100)['state'] == 'INVALID'


def test_backlog_source_age_and_reorder():
    store = core().SensorStore()
    store.update('sonar_left', {'distance_m': .3}, None, '', 10, source_age=1.8)
    assert store.health('sonar_left', 1, 10.01, 100)['state'] == 'STALE'
    store.update('odom', {}, 100, 'odom', 10)
    store.update('odom', {}, 99, 'odom', 10.01)
    assert store.health('odom', 1, 10.02, 100.02)['state'] == 'INVALID'


def test_graph_type_and_qos_mismatch():
    store = core().SensorStore(); store.update('scan', {}, 100, 'laser', 10)
    store.set_graph('scan', 1, type_match=False)
    assert store.health('scan', None, 10.1, 100.1)['state'] == 'INVALID'
    store.set_graph('scan', 1, qos_compatible=False)
    assert 'QOS' in store.health('scan', None, 10.1, 100.1)['reason']


def test_temporal_sync_does_not_fill_missing_optional_fields():
    store = core().SensorStore()
    store.set_graph('scan', 1); store.set_graph('odom', 1)
    store.update('scan', {}, 100, 'laser', 10)
    store.update('odom', {}, 99.7, 'odom', 10)
    assert store.synchronized(['scan', 'odom'], 10, 100)['valid'] is False
    assert 'TEMPORAL' in store.synchronized(['scan', 'odom'], 10, 100)['reason']


def test_sonar_status_requires_verified_measurement_age():
    m = core()
    packet = {'measurement_age_verified': True, 'channels': {
        n: {'distance_m': .3, 'age_sec': .1, 'source_state': 'VALID', 'state': 'VALID'}
        for n in ('left', 'center', 'right')}}
    values = m.sonar_measurements(packet, .05)
    assert values['left']['age_sec'] == pytest.approx(.15)
    packet['channels']['left']['distance_m'] = -.001
    assert not m.sonar_measurements(packet, .05)['left']['valid']
    packet['measurement_age_verified'] = False
    assert not any(v['valid'] for v in m.sonar_measurements(packet, .05).values())


def test_unknown_sonar_missing_age_never_clear():
    m = core()
    for packet in ({}, {'measurement_age_verified': True, 'channels': {'left': {
            'distance_m': .8, 'source_state': 'VALID'}}}):
        assert not m.sonar_measurements(packet, .1)['left']['valid']


def test_quaternion_validation():
    m = core()
    assert m.planar_yaw((0, 0, 1, 0)) == pytest.approx(math.pi)
    for q in ((0, 0, 0, 0), (math.nan, 0, 0, 1), (.7, 0, 0, .7)):
        with pytest.raises(ValueError): m.planar_yaw(q)
