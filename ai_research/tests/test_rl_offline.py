"""Real subprocess tests: malformed/unpaired inputs must never become validation."""
import copy
import json
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest


GROUPS = ['open_space', 'static_clutter', 'narrow_corridor', 'low_obstacle',
          'moving_obstacle', 'sensor_dropout_stale', 'ood_geometry']


def invoke(tmp_path, *args):
    return subprocess.run([sys.executable, '-m', 'ai_research.rl_offline', *map(str, args)],
                          capture_output=True, text=True, timeout=30)


def dataset():
    """Hand-controlled endpoint counts: baseline collides, candidate succeeds."""
    header = {
        'schema': 'TOTET_PAIRED_OFFLINE_V1', 'source': 'SIMULATION_ONLY',
        'protocol_status': 'PROPOSED_PROTOCOL_NOT_ORIGINAL_V23',
        'checkpoint_sha256': 'a' * 64, 'baseline_source_sha256': 'b' * 64,
        'environment_source_sha256': 'c' * 64, 'evaluation_source_sha256': 'd' * 64,
        'protocol_sha256': 'e' * 64,
        'artifact_paths': {'checkpoint': 'checkpoint.zip', 'baseline_source': 'baseline.py',
                           'environment_source': 'environment.py', 'evaluation_source': 'evaluate.py',
                           'adapter_evidence': 'compatibility.txt', 'protocol': 'protocol.json'},
        'checkpoint_label': 'TEST_FIXTURE_NOT_MODEL_VALIDATION',
        'adapter_compatibility': {'status': 'REVIEWED', 'reviewer': 'TEST_FIXTURE',
                                  'evidence_sha256': 'f' * 64},
        'splits': {'train': {'sessions': ['train-1'], 'seeds': [1]},
                   'validation': {'sessions': ['val-1'], 'seeds': [10001]},
                   'test': {'sessions': ['test-1'], 'seeds': list(range(20000, 20700))}},
    }
    records = []
    for group_index, group in enumerate(GROUPS):
        for index in range(100):
            for policy in ['candidate', 'baseline']:
                records.append({'group': group, 'seed': 20000 + 100 * group_index + index,
                                'policy': policy,
                                'scenario_sha256': hashlib.sha256(f'FIXTURE:{group}:{index}'.encode()).hexdigest(),
                                'success': policy == 'candidate',
                                'collision': policy == 'baseline', 'timeout': False,
                                'safe_stop': False, 'uncertainty': group_index == 5})
    return {'header': header, 'records': records}


def analyze(tmp_path, payload):
    input_path = tmp_path / 'input.json'
    output = tmp_path / 'output.json'
    for artifact, name in payload['header']['artifact_paths'].items():
        data = ('TEST_FIXTURE_NOT_CHECKPOINT:' + artifact).encode()
        (tmp_path / name).write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        if artifact == 'adapter_evidence':
            payload['header']['adapter_compatibility']['evidence_sha256'] = digest
        else:
            payload['header'][artifact + '_sha256'] = digest
    input_path.write_text(json.dumps(payload))
    result = invoke(tmp_path, '--input', input_path, '--output', output, '--artifacts-root', tmp_path)
    return result, json.loads(output.read_text()) if output.exists() else None


def test_protocol_writes_no_results_or_checkpoint_claim(tmp_path):
    path = tmp_path / 'protocol.json'
    result = invoke(tmp_path, '--write-protocol', path)
    assert result.returncode == 0, result.stderr
    protocol = json.loads(path.read_text())
    assert protocol['planned_pairs'] == 700
    assert protocol['execution_status'] == 'NOT_RUN'
    assert protocol['original_v23_protocol_verified'] is False
    assert len(protocol['groups']) == 7
    assert protocol['checkpoint_status'] == 'MISSING_V23_ARTIFACT'


def test_complete_pairs_compute_rates_and_paired_discordance(tmp_path):
    result, report = analyze(tmp_path, dataset())
    assert result.returncode == 0, result.stderr
    assert report['status'] == 'OFFLINE_RECORDS_ANALYZED_NOT_MODEL_APPROVAL'
    assert report['paired_episodes'] == 700
    assert report['deployment_approved'] is False
    success = report['overall']['candidate']['success']
    assert success['count'] == 700 and success['rate'] == 1
    assert .99 < success['ci95_wilson'][0] < 1
    assert report['overall']['baseline']['collision']['rate'] == 1
    delta = report['overall']['paired']['success']
    assert delta['candidate_minus_baseline'] == 1
    assert delta['candidate_only'] == 700 and delta['baseline_only'] == 0
    assert delta['bootstrap_degenerate'] is True
    assert delta['mcnemar_exact_two_sided_p'] < 1e-100
    assert report['groups']['sensor_dropout_stale']['candidate']['uncertainty']['count'] == 100


@pytest.mark.parametrize('mutation', ['missing_pair', 'duplicate', 'leakage', 'missing_metric',
                                     'string_bool', 'conflicting_endpoint', 'unreviewed_adapter',
                                     'test_seed_overlap', 'wrong_group_seed', 'nonfinite'])
def test_invalid_or_unpaired_data_fails_closed(tmp_path, mutation):
    payload = dataset()
    if mutation == 'missing_pair':
        payload['records'].pop()
    elif mutation == 'duplicate':
        payload['records'].append(copy.deepcopy(payload['records'][0]))
    elif mutation == 'leakage':
        payload['header']['splits']['test']['sessions'].append('train-1')
    elif mutation == 'missing_metric':
        del payload['records'][0]['safe_stop']
    elif mutation == 'string_bool':
        payload['records'][0]['collision'] = 'false'
    elif mutation == 'conflicting_endpoint':
        payload['records'][0]['collision'] = True
    elif mutation == 'unreviewed_adapter':
        payload['header']['adapter_compatibility']['status'] = 'NOT_CHECKED'
    elif mutation == 'test_seed_overlap':
        payload['header']['splits']['train']['seeds'].append(20000)
    elif mutation == 'wrong_group_seed':
        payload['records'][0]['seed'] = 99999
    else:
        payload['header']['extra'] = float('nan')
    result, report = analyze(tmp_path, payload)
    assert result.returncode == 2, (mutation, result.stdout, result.stderr)
    assert report is None
    assert 'INVALID_OFFLINE_RECORDS' in result.stderr


def test_output_never_overwrites_existing_evidence(tmp_path):
    output = tmp_path / 'protocol.json'
    output.write_text('previous evidence\n')
    result = invoke(tmp_path, '--write-protocol', output)
    assert result.returncode == 2
    assert output.read_text() == 'previous evidence\n'


def test_hash_mismatch_never_produces_analysis(tmp_path):
    payload = dataset()
    result, report = analyze(tmp_path, payload)
    assert result.returncode == 0, result.stderr
    output = tmp_path / 'new-output.json'
    (tmp_path / 'checkpoint.zip').write_bytes(b'changed artifact')
    result = invoke(tmp_path, '--input', tmp_path / 'input.json', '--output', output,
                    '--artifacts-root', tmp_path)
    assert result.returncode == 2 and not output.exists()
    assert 'SHA256 mismatch' in result.stderr


def test_equal_paired_outcomes_have_zero_delta_despite_varying_rates(tmp_path):
    payload = dataset()
    for record in payload['records']:
        success = record['seed'] % 100 < 50
        record.update(success=success, collision=False, safe_stop=not success)
    result, report = analyze(tmp_path, payload)
    assert result.returncode == 0, result.stderr
    assert report['overall']['candidate']['success']['rate'] == .5
    assert report['overall']['paired']['success']['ci95_paired_bootstrap'] == [0., 0.]
    assert report['overall']['paired']['success']['mcnemar_exact_two_sided_p'] == 1
    assert 0 < report['overall']['candidate']['collision']['ci95_wilson'][1] < .006


def test_exponent_overflow_rejected_before_any_output_is_created(tmp_path):
    payload = dataset()
    result, _ = analyze(tmp_path, payload)
    assert result.returncode == 0, result.stderr
    input_path = tmp_path / 'input.json'
    raw = input_path.read_text().replace('"header": {', '"header": {"overflow": 1e309,', 1)
    input_path.write_text(raw)
    output = tmp_path / 'overflow-output.json'
    result = invoke(tmp_path, '--input', input_path, '--output', output,
                    '--artifacts-root', tmp_path)
    assert result.returncode == 2
    assert not output.exists(), 'invalid input must not leave a partial analysis artifact'


@pytest.mark.parametrize('mutation', ['missing', 'mismatch'])
def test_different_scenarios_never_count_as_a_pair(tmp_path, mutation):
    payload = dataset()
    if mutation == 'missing':
        del payload['records'][0]['scenario_sha256']
    else:
        payload['records'][0]['scenario_sha256'] = '9' * 64
    result, report = analyze(tmp_path, payload)
    assert result.returncode == 2 and report is None
    assert 'scenario' in result.stderr


def test_overall_bootstrap_preserves_frozen_group_quotas(tmp_path):
    payload = dataset()
    for record in payload['records']:
        if record['group'] == 'open_space':
            success = record['policy'] == 'candidate'
        elif record['group'] == 'static_clutter':
            success = record['policy'] == 'baseline'
        else:
            success = True
        record.update(success=success, collision=not success)
    result, report = analyze(tmp_path, payload)
    assert result.returncode == 0, result.stderr
    # Opposite effects in two fixed groups cancel in every within-group resample.
    assert report['overall']['paired']['success']['candidate_minus_baseline'] == 0
    assert report['overall']['paired']['success']['ci95_paired_bootstrap'] == [0., 0.]
