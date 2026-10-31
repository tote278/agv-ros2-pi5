"""MOCK-ONLY contract tests: fabricated records never certify real hardware.

The checker reads files and JSON only. No ROS, serial or robot action is used.
The positive fixture declares physical provenance to exercise validation; it
is deliberately fabricated and cannot establish authenticity or commissioning.
"""
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / 'tools/ultrasonic_commissioning_check.py'
NOW = datetime(2026, 10, 15, 5, 0, tzinfo=timezone.utc)
STAMP = '2026-10-15T04:59:00+00:00'


@pytest.fixture
def checker():
    assert TOOL.exists(), 'offline commissioning analyzer has not been implemented'
    spec = importlib.util.spec_from_file_location('commissioning_check', TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def evidence(tmp_path):
    # Entirely fabricated test-only bytes and statements. No real sonar claim.
    data = b'MOCK ONLY; NOT REAL FIRMWARE OR PHYSICAL COMMISSIONING\n'
    (tmp_path / 'mock-evidence.bin').write_bytes(data)
    (tmp_path / 'mock-readback.bin').write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    artifact = {'path': 'mock-evidence.bin', 'sha256': sha,
                'provenance': 'LIVE_RECORDED_PHYSICAL',
                'session_id': 'mock-session', 'boot_id': 'mock-boot'}
    ref = 'mock-record'
    channels = ('left', 'center', 'right')
    cases = {
        'critical': (.04, 'VALID', 'DANGER', .1),
        'early_stop': (.10, 'VALID', 'CAUTION', .1),
        'invalid': (None, 'INVALID', 'INVALID', .1),
        'timeout': (None, 'TIMEOUT', 'INVALID', .1),
        'stale': (None, 'VALID', 'STALE', .6),
        'recovery': (.30, 'VALID', 'VALID', .1),
        'new_ack': (.30, 'VALID', 'VALID', .1),
    }
    matrix = {c: {name: {'distance_m': d, 'source_state': src,
                         'guard_state': state, 'age_sec': age,
                         'blocked': True, 'latched': True,
                         'auto_resume': False, 'new_ack_required': True,
                         'artifact': ref, 'observed_at': STAMP}
                   for name, (d, src, state, age) in cases.items()}
              for c in channels}
    mounting = {c: {'xyz_m': [.1, 0., .1], 'yaw_rad': 0.,
                    'pitch_rad': 0., 'field_of_view_rad': .3,
                    'measured': True, 'coverage_validated': True,
                    'artifact': ref} for c in channels}
    records = []
    for i in range(3):
        records.append({'received_mono': 20.+i*.1,
                        'measurement_sequence': 100+i*2,
                        'esp32_uptime_ms': 10000+i*100,
                        'measurement_age_verified': True,
                        'hardware_verified': False, 'blocked': True,
                        'latched': True, 'armed': False,
                        'channels': {c: {'distance_m': .3,
                                         'state': 'VALID', 'source_state': 'VALID',
                                         'age_sec': .1} for c in channels}})
    return {'schema_version': 1, 'provenance': 'LIVE_RECORDED_PHYSICAL',
            'session': {'id': 'mock-session', 'boot_id': 'mock-boot',
                        'robot_id': 'mock-robot', 'captured_at': STAMP},
            'operator': {'name': 'MOCK_OPERATOR', 'approved': True,
                         'approved_at': STAMP, 'scope': 'REVIEW_ONLY'},
            'artifacts': {ref: artifact, 'mock-readback': dict(artifact, path='mock-readback.bin')},
            'firmware': {'binary_sha256': sha, 'boot_id': 'mock-boot',
                         'proof_kind': 'CURRENT_BOOT_READBACK_MATCH',
                         'image_artifact': ref, 'readback_artifact': 'mock-readback',
                         'hello': {'features': '111', 'artifact': ref}},
            'hardware': {'identity': 'mock-robot', 'operator_confirmed': True,
                         'artifact': ref, 'mounting': mounting},
            'fault_matrix': matrix,
            'reboot_validation': {'previous_boot_id': 'older-mock-boot',
                                  'boot_id': 'mock-boot', 'artifact': ref,
                                  'commissioning_invalidated': True,
                                  'firmware_revalidated': True,
                                  'hardware_revalidated': True,
                                  'auto_resume': False},
            'runtime': {'artifact': ref, 'boot_id': 'mock-boot',
                        'records': records}}


def check(checker, evidence, tmp_path):
    return checker.analyze(evidence, tmp_path, now=NOW)


def test_complete_claimed_evidence_only_allows_operator_review(checker, evidence, tmp_path):
    before = copy.deepcopy(evidence)
    report = check(checker, evidence, tmp_path)
    assert report['decision'] == 'GO_FOR_OPERATOR_REVIEW'
    assert report['errors'] == []
    assert report['grants'] == {'hardware_verified': False, 'arm': False, 'motion': False}
    assert 'authenticity' in report['limitations'].lower()
    assert evidence == before


def test_template_is_unverified_and_never_go(checker, tmp_path):
    report = check(checker, checker.template(), tmp_path)
    assert report['decision'] == 'NO_GO' and report['errors']
    assert not any(report['grants'].values())


@pytest.mark.parametrize('provenance', ['SYNTHETIC', 'SIM', 'TECHNICAL_SMOKE', None, ''])
def test_nonphysical_evidence_rejected(checker, evidence, tmp_path, provenance):
    evidence['provenance'] = provenance
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('field,value', [('approved', False), ('approved', 1),
    ('name', ''), ('scope', 'ARM'), ('approved_at', '2026-10-15T04:59:00')])
def test_operator_approval_requires_explicit_identity_scope_and_timezone(checker, evidence, tmp_path, field, value):
    evidence['operator'][field] = value
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('field,value', [('boot_id', 'another-boot'),
    ('binary_sha256', 'a'*64), ('proof_kind', 'DISK_SOURCE_ONLY')])
def test_firmware_evidence_must_match_current_boot_and_binary(checker, evidence, tmp_path, field, value):
    evidence['firmware'][field] = value
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


def test_missing_hello_does_not_infer_enabled_firmware(checker, evidence, tmp_path):
    evidence['firmware']['hello'] = None
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('fault', ['missing', 'tampered', 'foreign_boot', 'synthetic', 'escape', 'symlink'])
def test_artifact_integrity_provenance_and_regular_local_files(checker, evidence, tmp_path, fault):
    artifact = evidence['artifacts']['mock-record']
    if fault == 'missing':
        artifact['path'] = 'not-present.bin'
    elif fault == 'tampered':
        (tmp_path / artifact['path']).write_bytes(b'tampered')
    elif fault == 'foreign_boot':
        artifact['boot_id'] = 'another-boot'
    elif fault == 'synthetic':
        artifact['provenance'] = 'SYNTHETIC'
    elif fault == 'escape':
        artifact['path'] = '../outside.bin'
    elif fault == 'symlink':
        (tmp_path / 'alias.bin').symlink_to(tmp_path / 'mock-evidence.bin')
        artifact['path'] = 'alias.bin'
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('field,value', [('measured', False), ('coverage_validated', False),
    ('pitch_rad', None), ('yaw_rad', float('nan')), ('field_of_view_rad', 0),
    ('xyz_m', [0., 0.])])
def test_center_mounting_direction_fov_and_coverage_are_required(checker, evidence, tmp_path, field, value):
    evidence['hardware']['mounting']['center'][field] = value
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('case', ['critical', 'early_stop', 'invalid', 'timeout', 'stale', 'recovery', 'new_ack'])
def test_each_channel_requires_the_full_fault_matrix(checker, evidence, tmp_path, case):
    del evidence['fault_matrix']['right'][case]
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('case,field,value', [
    ('critical', 'distance_m', .05), ('early_stop', 'distance_m', .2),
    ('invalid', 'distance_m', .3), ('timeout', 'guard_state', 'VALID'),
    ('stale', 'age_sec', .1), ('recovery', 'auto_resume', True),
    ('new_ack', 'new_ack_required', False), ('recovery', 'latched', False)])
def test_fault_assertions_cannot_hide_invalids_or_auto_resume(checker, evidence, tmp_path, case, field, value):
    evidence['fault_matrix']['center'][case][field] = value
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('field,value', [('previous_boot_id', 'mock-boot'),
    ('boot_id', 'foreign-boot'), ('commissioning_invalidated', False),
    ('hardware_revalidated', False), ('firmware_revalidated', False), ('auto_resume', True)])
def test_reboot_requires_new_identity_revalidation_and_no_resume(checker, evidence, tmp_path, field, value):
    evidence['reboot_validation'][field] = value
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('fault', ['duplicate', 'reordered', 'uptime_reset', 'stale', 'caution', 'armed', 'already_verified'])
def test_runtime_order_freshness_safe_state_and_release_distance(checker, evidence, tmp_path, fault):
    records = evidence['runtime']['records']
    if fault == 'duplicate': records[1]['measurement_sequence'] = 100
    elif fault == 'reordered': records[1]['received_mono'] = 19.
    elif fault == 'uptime_reset': records[1]['esp32_uptime_ms'] = 2
    elif fault == 'stale': records[1]['channels']['left']['age_sec'] = .6
    elif fault == 'caution': records[1]['channels']['right']['distance_m'] = .1143
    elif fault == 'armed': records[1]['armed'] = True
    elif fault == 'already_verified': records[1]['hardware_verified'] = True
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


def test_sequence_rollover_is_valid_but_duplicate_rollover_is_not(checker, evidence, tmp_path):
    for row, seq in zip(evidence['runtime']['records'], (65534, 0, 2)):
        row['measurement_sequence'] = seq
    assert check(checker, evidence, tmp_path)['decision'] == 'GO_FOR_OPERATOR_REVIEW'


@pytest.mark.parametrize('stamp', ['2026-10-12T05:00:00Z', '2026-10-15T05:10:00Z'])
def test_old_or_future_session_is_not_current_evidence(checker, evidence, tmp_path, stamp):
    evidence['session']['captured_at'] = stamp
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


@pytest.mark.parametrize('value', [None, [], 7, {'schema_version': True}, {'schema_version': 42}])
def test_malformed_root_is_fail_closed(checker, tmp_path, value):
    assert check(checker, value, tmp_path)['decision'] == 'NO_GO'


def test_input_size_and_duplicate_json_keys_are_rejected(checker, tmp_path):
    p = tmp_path / 'input.json'
    p.write_text('{"schema_version":1,"schema_version":2}')
    with pytest.raises(ValueError): checker.load_json(p)
    p.write_bytes(b' '*(checker.MAX_JSON_BYTES+1))
    with pytest.raises(ValueError): checker.load_json(p)


def test_oversized_artifact_is_rejected_before_hashing(checker, evidence, tmp_path):
    p = tmp_path / 'mock-evidence.bin'
    with p.open('wb') as f: f.truncate(checker.MAX_ARTIFACT_BYTES+1)
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


def test_cli_emits_json_and_nonzero_for_invalid_input(checker, tmp_path, capsys):
    p = tmp_path / 'bad.json'; p.write_text('{')
    assert checker.main([str(p)]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report['decision'] == 'NO_GO' and not any(report['grants'].values())


def test_actual_readonly_snapshot_alone_is_not_commissioning(checker):
    path = ROOT/'logs/ultrasonic_uart_mapping_20261015/runtime_readonly.json'
    if not path.exists(): pytest.skip('optional saved hardware observation not present')
    report = checker.analyze(json.loads(path.read_text()), path.parent, now=NOW)
    assert report['decision'] == 'NO_GO'
    assert not any(report['grants'].values())


def test_relative_uart_backlog_cannot_be_hidden_by_small_reported_age(checker, evidence, tmp_path):
    evidence['runtime']['records'][1]['received_mono'] = 22.
    evidence['runtime']['records'][2]['received_mono'] = 22.1
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


def test_extremely_large_json_integer_is_rejected_without_exception(checker, evidence, tmp_path):
    evidence['hardware']['mounting']['center']['yaw_rad'] = 10**400
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


def test_actual_runtime_samples_do_not_become_review_ready_in_a_claimed_bundle(checker, evidence, tmp_path):
    path = ROOT/'logs/ultrasonic_uart_mapping_20261015/runtime_readonly.json'
    if not path.exists(): pytest.skip('optional saved hardware observation not present')
    raw = json.loads(path.read_text())
    # Use observed samples in a MOCK bundle; still cannot overcome CAUTION/TIMEOUT.
    evidence['runtime']['records'] = [dict(r['status'], received_mono=r['received_mono'], armed=False)
                                    for r in raw['records']]
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'


def test_disk_candidate_cannot_be_reused_as_device_readback(checker, evidence, tmp_path):
    evidence['firmware']['readback_artifact'] = evidence['firmware']['image_artifact']
    assert check(checker, evidence, tmp_path)['decision'] == 'NO_GO'
