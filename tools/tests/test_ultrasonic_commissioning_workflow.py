"""SYNTHETIC_TEST_ONLY: offline approval simulation never grants robot rights."""
import copy
import hashlib
import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def modules():
    path = ROOT/'tools/ultrasonic_commissioning_workflow.py'
    assert path.exists(), 'versioned commissioning workflow not implemented'
    spec = importlib.util.spec_from_file_location('commissioning_workflow', path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    fixtures_path = ROOT/'src/pi_esp32_bridge/test/test_commissioning_evidence.py'
    spec2 = importlib.util.spec_from_file_location('saved_mock_evidence_fixture', fixtures_path)
    fixtures = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(fixtures)
    return mod, fixtures


@pytest.fixture
def session(modules, tmp_path):
    mod, fixtures = modules
    doc = fixtures.evidence.__wrapped__(tmp_path)
    identity = {'host_boot_id': 'MOCK_HOST_BOOT', 'esp_boot_id': 'mock-boot',
                'firmware_sha256': doc['firmware']['binary_sha256'],
                'hardware_sha256': hashlib.sha256(b'MOCK hardware geometry').hexdigest(),
                'source_sha256': hashlib.sha256(b'MOCK reviewed implementation').hexdigest()}
    doc['workflow_binding'] = {'version': 1, 'identity': identity}
    now = [100.]
    review = mod.CommissioningReview(clock=lambda: now[0])
    return review, doc, identity, now, tmp_path, fixtures.NOW


def submit(session):
    review, doc, identity, now, path, utc = session
    return review.submit(doc, path, identity, now_utc=utc)


def healthy(seq=1, uptime=1000):
    return {'hardware_verified': False, 'measurement_age_verified': True,
            'blocked': True, 'latched': True, 'measurement_sequence': seq,
            'esp32_uptime_ms': uptime, 'channels': {name: {
                'state': 'VALID', 'source_state': 'VALID', 'distance_m': .4,
                'age_sec': .1} for name in ('left', 'center', 'right')}}


def ready(session):
    review, doc, identity, now, path, utc = session
    receipt = submit(session)
    assert receipt['state'] == 'EVIDENCE_READY'
    assert review.observe(healthy(), identity, stopped=True, armed=False)
    for i in range(1, 5):
        now[0] += .25
        assert review.observe(healthy(1+5*i, 1000+250*i), identity, stopped=True, armed=False)
    return review.approve('MOCK_OPERATOR', receipt['evidence_sha256'],
                          scope='COMMISSIONING_REVIEW_ONLY')


def test_review_approval_is_not_robot_commissioning_or_motion(session):
    state = ready(session)
    assert state['state'] == 'REVIEW_APPROVED'
    assert state['version'] == 1
    assert state['operator'] == 'MOCK_OPERATOR'
    assert state['grants'] == {'hardware_verified': False, 'arm': False, 'motion': False}
    assert state['runtime_activation_connected'] is False


def test_no_approval_on_startup_or_before_stable_new_measurements(session):
    review = session[0]
    assert review.status()['state'] == 'PENDING'
    receipt = submit(session)
    result = review.approve('MOCK_OPERATOR', receipt['evidence_sha256'], scope='COMMISSIONING_REVIEW_ONLY')
    assert result['state'] != 'REVIEW_APPROVED'


@pytest.mark.parametrize('event', ['HELLO', 'RECONNECT', 'UART_FAULT', 'EMERGENCY_STOP',
                                  'HARDWARE_CHANGED', 'OPERATOR_REVOKE', 'UNKNOWN'])
def test_fault_events_revoke_and_recovery_cannot_resume(session, event):
    ready(session); review, _, identity, now, _, _ = session
    review.event(event)
    assert review.status()['state'] == 'REVOKED'
    now[0] += .1
    assert not review.observe(healthy(23, 2100), identity, stopped=True, armed=False)
    assert review.status()['state'] == 'REVOKED'


@pytest.mark.parametrize('field', ['host_boot_id','esp_boot_id','firmware_sha256','hardware_sha256','source_sha256'])
def test_epoch_or_identity_change_revokes(session, field):
    ready(session);review, _, identity, _, _, _ = session
    other = dict(identity);other[field] = 'changed'
    assert not review.observe(healthy(22, 2050), other, stopped=True, armed=False)
    assert review.status()['state'] == 'REVOKED'


@pytest.mark.parametrize('mutation', ['missing', 'stale', 'invalid', 'timeout', 'unavailable',
                                     'close', 'nan', 'armed', 'not_stopped', 'duplicate', 'reordered'])
def test_sensor_or_stationary_condition_loss_revokes(session, mutation):
    ready(session);review, _, identity, _, _, _ = session
    status = healthy(22, 2050); stopped=True;armed=False
    c=status['channels']['center']
    if mutation=='missing': del status['channels']['center']
    elif mutation=='stale':c['age_sec']=.501
    elif mutation in ('invalid','timeout','unavailable'):c['source_state']=mutation.upper();c['distance_m']=None
    elif mutation=='close':c['distance_m']=.114
    elif mutation=='nan':c['age_sec']=float('nan')
    elif mutation=='armed':armed=True
    elif mutation=='not_stopped':stopped=False
    elif mutation=='duplicate':status=healthy(21,2000)
    elif mutation=='reordered':status=healthy(20,1950)
    assert not review.observe(status, identity, stopped=stopped, armed=armed)
    assert review.status()['state']=='REVOKED'


def test_expiry_and_backward_clock_revoke_without_restore(session):
    ready(session);review, _, _, now, _, _ = session
    now[0] += 1801.
    assert review.status()['state']=='EXPIRED'
    now[0] = 101.
    assert review.status()['state']!='REVIEW_APPROVED'


def test_status_poll_expires_stale_health_and_never_renews_it(session):
    ready(session);review, _, _, now, _, _ = session
    now[0]+=.501
    assert review.status()['state']=='REVOKED'


@pytest.mark.parametrize('scope,operator,digest', [('ARM','MOCK_OPERATOR',None),
    ('COMMISSIONING_REVIEW_ONLY','',None),('COMMISSIONING_REVIEW_ONLY','MOCK_OPERATOR','a'*64)])
def test_wrong_scope_operator_or_digest_never_approve(session, scope, operator, digest):
    ready(session);review = session[0]
    receipt=review.status()
    result=review.approve(operator, digest or receipt['evidence_sha256'], scope=scope)
    assert result['state']=='REVOKED'


def test_evidence_validation_is_real_and_does_not_trust_claimed_go(session):
    review, doc, identity, _, path, utc = session
    doc['decision']='GO_FOR_OPERATOR_REVIEW'
    doc['hardware']['mounting']['center']['pitch_rad']=None
    assert review.submit(doc,path,identity,now_utc=utc)['state']=='EVIDENCE_REJECTED'


def test_binding_missing_malformed_or_wrong_version_rejected(session):
    review, doc, identity, _, path, utc = session
    doc['workflow_binding']['version']=2
    assert review.submit(doc,path,identity,now_utc=utc)['state']=='EVIDENCE_REJECTED'


def test_mutating_source_document_after_submit_does_not_mutate_receipt(session):
    result=ready(session);session[1]['workflow_binding']['identity']['host_boot_id']='tampered'
    assert session[0].status()['evidence_sha256']==result['evidence_sha256']
    assert session[0].status()['identity']['host_boot_id']=='MOCK_HOST_BOOT'


def test_audit_bounded_and_all_states_have_false_grants(session):
    review=session[0]
    for i in range(300):review.event('HELLO')
    state=review.status()
    assert len(state['audit'])<=64
    assert not any(state['grants'].values())


def test_host_esp_elapsed_backlog_cannot_create_fresh_approval_window(session):
    review, _, identity, now, _, _=session
    submit(session)
    assert review.observe(healthy(),identity,stopped=True,armed=False)
    now[0]+=.25
    assert review.observe(healthy(2,1001),identity,stopped=True,armed=False)
    now[0]+=.25
    assert not review.observe(healthy(3,1002),identity,stopped=True,armed=False)
    assert review.status()['state']=='REVOKED'


@pytest.mark.parametrize('after_approval',[False,True])
def test_unrepresentable_clock_returns_revoked_receipt_instead_of_crashing(session,after_approval):
    if after_approval:ready(session)
    review, _, _, now, _, _=session
    now[0]=10**400
    assert review.status()['state']=='REVOKED'
    assert not any(review.status()['grants'].values())


@pytest.mark.parametrize('operation',['status','approve'])
def test_source_age_keeps_advancing_between_observation_and_review(session,operation):
    receipt=ready(session);review, _, _, now, _, _=session
    now[0]+=.401  # .1 source age +.401 host wait exceeds .5, despite .401 RPC age.
    result=(review.status() if operation=='status' else review.approve(
        'MOCK_OPERATOR',receipt['evidence_sha256'],scope='COMMISSIONING_REVIEW_ONLY'))
    assert result['state']=='REVOKED'
