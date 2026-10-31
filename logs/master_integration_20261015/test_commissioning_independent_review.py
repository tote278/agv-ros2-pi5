"""MOCK ONLY review reproducers: no real robot rights, ROS or serial access."""
from pathlib import Path
import importlib.util
import sys
import hashlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))


def setup_review(tmp_path):
    spec = importlib.util.spec_from_file_location(
        'fixtures', ROOT / 'src/pi_esp32_bridge/test/test_commissioning_evidence.py')
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    import ultrasonic_commissioning_workflow as workflow
    doc = fixtures.evidence.__wrapped__(tmp_path)
    identity = dict(host_boot_id='MOCK_HOST', esp_boot_id='mock-boot',
                    firmware_sha256=doc['firmware']['binary_sha256'],
                    hardware_sha256=hashlib.sha256(b'MOCKHW').hexdigest(),
                    source_sha256=hashlib.sha256(b'MOCKSOURCE').hexdigest())
    doc['workflow_binding'] = dict(version=1, identity=identity)
    clock = [100.]
    review = workflow.CommissioningReview(clock=lambda: clock[0])
    receipt = review.submit(doc, tmp_path, identity, now_utc=fixtures.NOW)
    assert receipt['state'] == 'EVIDENCE_READY'
    return review, clock, identity, receipt


def healthy(seq, uptime):
    return dict(hardware_verified=False, measurement_age_verified=True,
                blocked=True, latched=True, measurement_sequence=seq,
                esp32_uptime_ms=uptime, channels={c: dict(
                    state='VALID', source_state='VALID', distance_m=.4,
                    age_sec=.1) for c in ('left','center','right')})


def test_uart_backlog_cannot_make_offline_review_window_fresh(tmp_path):
    review, clock, identity, receipt = setup_review(tmp_path)
    for i in range(5):
        clock[0] = 100. + i*.25
        review.observe(healthy(i, 1000+i), identity, stopped=True, armed=False)
    state = review.approve('MOCK_OPERATOR', receipt['evidence_sha256'],
                           scope='COMMISSIONING_REVIEW_ONLY')
    assert state['state'] == 'REVOKED'
    assert not any(state['grants'].values())


def test_huge_integer_clock_is_rejected_without_exception():
    import ultrasonic_commissioning_workflow as workflow
    review = workflow.CommissioningReview(clock=lambda: 10**400)
    state = review.status()
    assert state['state'] == 'REVOKED'
    assert not any(state['grants'].values())
