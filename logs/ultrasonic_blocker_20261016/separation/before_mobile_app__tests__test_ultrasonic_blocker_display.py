"""Pure SYNTHETIC_TEST_ONLY diagnostic adapter; never changes robot permissions."""
from web_ultrasonic import explain_blockers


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
