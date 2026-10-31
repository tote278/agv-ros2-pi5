"""Pure SYNTHETIC_TEST_ONLY diagnostic adapter; never changes robot permissions."""
from web_ultrasonic import explain_blockers
import time
from agv_mobile_api import create_app


def guard():
    return {'hardware_verified':False,'releasable':False,'latched':True,'measurement_age_verified':True,
            'channels':{n:{'state':'VALID','source_state':'VALID','distance_m':d,'age_sec':.1} for n,d in zip(('left','center','right'),(.606,.444,.275))},
            'commissioning':{'commissioned':False,'motion_authorized':False,'operator_key_configured':False,
                'approval_files':{'key':{'state':'NOT_PROVISIONED'},'commissioning':{'state':'NOT_PROVISIONED'}}},
            'uart':{'stop_confirmation_pending':False}}


def test_valid_measurements_do_not_become_sensor_or_gpio_faults_for_missing_commissioning():
    d=explain_blockers(guard(),True)
    assert 'COMMISSIONING_PENDING' in d['codes'] and 'OPERATOR_KEY_NOT_PROVISIONED' in d['codes']
    assert not set(d['codes'])&{'SENSOR_INVALID','STALE','OBSTACLE','GPIO_UNVERIFIED'}
    assert d['gpio_verification']=='NOT_SEPARATELY_REPORTED'


def test_sensor_faults_and_stale_rpc_cannot_be_hidden_by_old_valid_distances():
    g=guard();g['channels']['center'].update(state='INVALID',source_state='TIMEOUT',distance_m=None)
    assert 'SENSOR_INVALID' in explain_blockers(g,True)['codes']
    assert 'STALE' in explain_blockers(guard(),False)['codes']
    g=guard();g['channels']['right'].update(state='CAUTION',distance_m=.15)
    assert 'OBSTACLE' in explain_blockers(g,True)['codes']


def test_commissioned_hardware_is_distinct_from_separate_motion_approval():
    g=guard();g['commissioning']['commissioned']=True
    d=explain_blockers(g,True)
    assert 'COMMISSIONING_PENDING' not in d['codes'] and 'MOTION_APPROVAL_PENDING' in d['codes']


def test_missing_guard_does_not_invent_a_commissioning_or_key_failure():
    d=explain_blockers(None,False)
    assert 'GUARD_UNAVAILABLE' in d['codes']
    assert not set(d['codes']) & {'COMMISSIONING_PENDING','OPERATOR_KEY_UNAVAILABLE','GPIO_UNVERIFIED'}
    assert d['commissioning_state']=='UNKNOWN'
    assert d['grants_motion'] is False and d['measurement_release_ready'] is False


def test_stale_guard_reports_approval_as_unknown_instead_of_currently_accepted():
    g=guard();g['commissioning'].update(commissioned=True,motion_authorized=True)
    g['measurement_release_ready']=True
    d=explain_blockers(g,False)
    assert d['commissioning_state']=='UNKNOWN'
    assert d['hardware_commissioned'] is False
    assert d['measurement_release_ready'] is False and 'STALE' in d['codes']


def test_obstacle_diagnostics_are_scoped_to_motion_without_granting_other_permissions():
    g=guard();g['channels']['center'].update(state='DANGER',distance_m=.04)
    d=explain_blockers(g,True)
    assert 'OBSTACLE' in d['codes']
    assert d['restriction_scope']=='MOTION'
    assert d['independent_operations']==['WEB_MONITOR','MUX_SOURCE_SELECTION','SLAM_OBSERVATION']
    assert d['grants_motion'] is False


def test_api_cached_measurement_age_prevents_false_release_ready():
    r=create_app(mock=False,start_runtime=False).state.runtime
    g=guard();g.update(blocked=True,measurement_release_ready=True)
    for c in g['channels'].values():c['age_sec']=.30
    r.bridge.ultrasonic_guard=g
    r.bridge.ultrasonic_guard_seen=time.monotonic()-.25
    us=r.status()['ultrasonic']
    assert us['guard_fresh'] is True
    assert all(c['state']=='STALE' for c in us['channels'].values())
    assert us['blocker_details']['measurement_release_ready'] is False
    assert 'STALE' in us['blocker_details']['codes']
