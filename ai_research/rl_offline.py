"""Bounded, stdlib-only analysis of frozen SIM records; never loads a policy.

Run --write-protocol before evaluation. The seven groups are a NEW proposal,
not recovered V2.3 groups. Existing rl.py benchmark/train semantics stay intact.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import re

GROUPS = ('open_space', 'static_clutter', 'narrow_corridor', 'low_obstacle',
          'moving_obstacle', 'sensor_dropout_stale', 'ood_geometry')
METRICS = ('success', 'collision', 'timeout', 'safe_stop', 'uncertainty')
MAX_INPUT_BYTES = 8 * 1024 * 1024
MAX_ARTIFACT_BYTES = 1024 * 1024 * 1024


def protocol():
    return {
        'schema': 'TOTET_PAIRED_OFFLINE_V1', 'source': 'SIMULATION_ONLY',
        'protocol_status': 'PROPOSED_PROTOCOL_NOT_ORIGINAL_V23',
        'original_v23_protocol_verified': False, 'execution_status': 'NOT_RUN',
        'checkpoint_status': 'MISSING_V23_ARTIFACT', 'planned_pairs': 700,
        'planned_records': 1400, 'episodes_per_group_per_policy': 100,
        'groups': [{'name': group, 'test_seed_start': 20000 + 100 * i,
                    'test_seed_end_inclusive': 20099 + 100 * i,
                    'scenario_implementation': 'REQUIRES_V23_SOURCE_AND_REVIEW'}
                   for i, group in enumerate(GROUPS)],
        'splits': {'train_seed_range_inclusive': [0, 9999],
                   'validation_seed_range_inclusive': [10000, 19999],
                   'test_seed_range_inclusive': [20000, 20699],
                   'independent_sessions_required': True,
                   'real_bag_minimum_independent_sessions': 3,
                   'same_bag_adjacent_frame_split_forbidden': True},
        'frozen_before_test': ['checkpoint SHA256', 'baseline/source/environment SHA256',
                               'observation/action units and ordering', 'normalization statistics',
                               'reward and terminal definitions', 'map/scenario parameter distributions',
                               'horizon/dt/velocity limits/geometry', 'software versions and deterministic flags',
                               'adapter compatibility evidence SHA256', 'protocol SHA256',
                               'scenario SHA256 of canonical frozen geometry/initial pose/goal/fault schedule for every pair'],
        'compatibility_gate': 'Compare actual V23 source/manifest to checkpoint spaces, normalizer, '
                              'actions, dt, geometry and safety flags. Stop on mismatch. No blind V1 PPO.load.',
        'execution': 'Operator runs two deterministic policies on identical frozen scenarios/seeds; '
                     '700 pairs, no learning, no test reward/threshold/hyperparameter tuning. '
                     'Environment must implement all groups; V1 has no moving/stale group support.',
        'outcomes': {'terminal': 'Exactly one of success/collision/timeout/safe_stop is true; '
                                 'collision overrides success, timeout means horizon exhausted, '
                                 'safe_stop is an explicit terminal protective stop, not a successful arrival.',
                     'uncertainty': 'Boolean event flag may overlap terminal; missing/invalid/stale remains UNKNOWN; '
                                    'must be emitted from reviewed simulator instrumentation, never inferred as false.'},
        'analysis': 'Wilson 95% intervals per binary rate; paired candidate-minus-baseline deltas; '
                    'seed-paired group-stratified percentile bootstrap 2000 resamples (fixed RNG 823); exact two-sided '
                    'McNemar for discordant pairs. Bootstrap may degenerate at boundaries; consult Wilson '
                    'intervals. Intervals/tests are descriptive, unadjusted for multiple comparisons; '
                    'no automatic superiority/safety/deployment decision.',
        'required_input': {'header': ['schema', 'source', 'protocol_status', 'checkpoint_label',
                                      '*_sha256', 'artifact_paths', 'adapter_compatibility', 'splits'],
                           'record': ['group', 'seed', 'policy', 'scenario_sha256', *METRICS],
                           'policies': ['candidate', 'baseline'],
                           'artifact_paths': 'Relative paths beneath --artifacts-root: checkpoint, baseline_source, '
                                             'environment_source, evaluation_source, adapter_evidence, protocol; '
                                             'hashes verified as bytes only, no pickle/ZIP extraction.'},
        'controlled_ablations': [
            {'hypothesis': 'low-obstacle changes improve low-obstacle success without extra collisions',
             'control': 'same frozen checkpoint family, seeds and geometry; change only sonar-feature availability'},
            {'hypothesis': 'dropout/stale masking reduces unsafe continuation',
             'control': 'same seeds/fault schedule; vary only unknown-mask handling in offline simulator'},
            {'hypothesis': 'reward changes reduce timeout/spin tradeoff',
             'control': 'operator-trained matched-seed checkpoints differing only reward term; no training by Codex'},
            {'hypothesis': 'observed rolling improvements generalize beyond checkpoint selection seeds',
             'control': 'frozen 300032 checkpoint vs matched earlier checkpoint on untouched test sessions/seeds'}],
        'ablation_status': 'HYPOTHESES_NOT_PROVEN_NOT_RUN',
        'limits': ['No real robot validation', 'Reactive baseline is not Nav2',
                   'No RL V2.2/V2.3 quality claim from technical smoke',
                   'No training, ROS, serial, network, publisher, model deserialization or deployment'],
    }


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _sha256(path):
    _check(path.is_file(), f'missing artifact: {path}')
    _check(path.stat().st_size <= MAX_ARTIFACT_BYTES, f'artifact exceeds 1 GiB: {path}')
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _validate(payload, artifacts_root):
    _check(isinstance(payload, dict), 'input must be an object')
    header, records = payload.get('header'), payload.get('records')
    _check(isinstance(header, dict) and isinstance(records, list), 'header/records missing')
    _check(header.get('schema') == 'TOTET_PAIRED_OFFLINE_V1', 'unknown schema')
    _check(header.get('source') == 'SIMULATION_ONLY', 'SIMULATION_ONLY required; no real/SIM mixing')
    _check(header.get('protocol_status') == 'PROPOSED_PROTOCOL_NOT_ORIGINAL_V23', 'protocol status mismatch')
    _check(isinstance(header.get('checkpoint_label'), str) and header['checkpoint_label'].strip(), 'checkpoint label missing')
    compatibility = header.get('adapter_compatibility', {})
    _check(isinstance(compatibility, dict) and compatibility.get('status') == 'REVIEWED'
           and isinstance(compatibility.get('reviewer'), str) and compatibility['reviewer'].strip(),
           'adapter compatibility review missing')
    paths = header.get('artifact_paths', {})
    _check(isinstance(paths, dict), 'artifact_paths missing')
    root = Path(artifacts_root).resolve(strict=True)
    verified = {}
    for name in ('checkpoint', 'baseline_source', 'environment_source', 'evaluation_source',
                 'adapter_evidence', 'protocol'):
        relative = paths.get(name)
        _check(isinstance(relative, str) and relative and not Path(relative).is_absolute(), f'relative {name} path required')
        target = (root / relative).resolve(strict=True)
        _check(target.is_relative_to(root), f'artifact path escapes evidence root: {name}')
        expected = compatibility.get('evidence_sha256') if name == 'adapter_evidence' else header.get(name + '_sha256')
        _check(isinstance(expected, str) and re.fullmatch('[0-9a-f]{64}', expected), f'invalid SHA256: {name}')
        observed = _sha256(target)
        _check(observed == expected, f'SHA256 mismatch: {name}')
        verified[name] = {'path': str(target), 'sha256': observed, 'size_bytes': target.stat().st_size}
    splits = header.get('splits', {})
    _check(isinstance(splits, dict), 'splits missing')
    session_sets, seed_sets = [], []
    for name in ('train', 'validation', 'test'):
        split = splits.get(name, {})
        _check(isinstance(split, dict), f'invalid {name} split')
        sessions, seeds = split.get('sessions'), split.get('seeds')
        _check(isinstance(sessions, list) and sessions and all(isinstance(s, str) and s.strip() for s in sessions),
               f'{name} needs independent session identifiers')
        _check(len(sessions) == len(set(sessions)), f'duplicate {name} sessions')
        _check(isinstance(seeds, list) and seeds and all(type(s) is int and s >= 0 for s in seeds), f'invalid {name} seeds')
        _check(len(seeds) == len(set(seeds)), f'duplicate {name} seeds')
        session_sets.append(set(sessions)); seed_sets.append(set(seeds))
    for i in range(3):
        for j in range(i):
            _check(not session_sets[i] & session_sets[j], 'session leakage between splits')
            _check(not seed_sets[i] & seed_sets[j], 'seed leakage between splits')
    _check(seed_sets[2] == set(range(20000, 20700)), 'test split must contain exactly frozen 700 seeds')
    _check(all(0 <= s < 10000 for s in seed_sets[0]), 'train seeds outside frozen split')
    _check(all(10000 <= s < 20000 for s in seed_sets[1]), 'validation seeds outside frozen split')
    _check(len(records) == 1400, 'exactly 1400 records / 700 pairs required')
    paired = {}
    for record in records:
        _check(isinstance(record, dict), 'record must be object')
        group, seed, policy = record.get('group'), record.get('seed'), record.get('policy')
        _check(group in GROUPS and type(seed) is int and policy in ('candidate', 'baseline'), 'invalid record identity')
        group_index = GROUPS.index(group)
        _check(20000 + 100 * group_index <= seed < 20100 + 100 * group_index, 'seed/group differs from frozen plan')
        _check(all(type(record.get(metric)) is bool for metric in METRICS), 'all outcome flags must be explicit bool')
        _check(sum(record[metric] for metric in METRICS[:4]) == 1, 'terminal outcome flags must be mutually exclusive/exhaustive')
        scenario_hash = record.get('scenario_sha256')
        _check(isinstance(scenario_hash, str) and re.fullmatch('[0-9a-f]{64}', scenario_hash),
               'scenario_sha256 of frozen scenario required')
        key = (group, seed)
        _check(policy not in paired.get(key, {}), f'duplicate policy for pair {key}')
        paired.setdefault(key, {})[policy] = record
    _check(len(paired) == 700 and all(set(pair) == {'candidate', 'baseline'} for pair in paired.values()),
           'incomplete candidate/baseline pairing')
    _check(all(pair['candidate']['scenario_sha256'] == pair['baseline']['scenario_sha256']
               for pair in paired.values()), 'scenario mismatch between paired policies')
    return header, paired, verified


def _wilson(count, n):
    z = 1.959963984540054
    fraction = count / n
    denominator = 1 + z * z / n
    center = (fraction + z * z / (2 * n)) / denominator
    half = z * math.sqrt(fraction * (1 - fraction) / n + z * z / (4 * n * n)) / denominator
    return [max(0., center - half), min(1., center + half)]


def _summary(pairs, repeats=2000):
    n = len(pairs)
    result = {policy: {} for policy in ('candidate', 'baseline')}
    result['paired'] = {}
    rng = random.Random(823)
    # Resample complete pairs, never each policy independently.
    strata = {}
    for index, pair in enumerate(pairs):
        strata.setdefault(pair['candidate']['group'], []).append(index)
    resamples = []
    for _ in range(repeats):
        sample = []
        for indices in strata.values():
            sample.extend(rng.choices(indices, k=len(indices)))
        resamples.append(sample)
    for metric in METRICS:
        for policy in ('candidate', 'baseline'):
            count = sum(pair[policy][metric] for pair in pairs)
            result[policy][metric] = {'count': count, 'n': n, 'rate': count / n,
                                       'ci95_wilson': _wilson(count, n)}
        differences = [int(pair['candidate'][metric]) - int(pair['baseline'][metric]) for pair in pairs]
        candidate_only, baseline_only = differences.count(1), differences.count(-1)
        discordant = candidate_only + baseline_only
        p_value = min(1., 2 * sum(math.comb(discordant, i) for i in range(min(candidate_only, baseline_only) + 1))
                      / (2 ** discordant)) if discordant else 1.
        bootstrap = sorted(sum(differences[index] for index in sample) / n for sample in resamples)
        lower, upper = bootstrap[int(.025 * repeats)], bootstrap[math.ceil(.975 * repeats) - 1]
        result['paired'][metric] = {'candidate_minus_baseline': sum(differences) / n,
                                    'candidate_only': candidate_only, 'baseline_only': baseline_only,
                                    'mcnemar_exact_two_sided_p': p_value,
                                    'ci95_paired_bootstrap': [lower, upper],
                                    'bootstrap_degenerate': lower == upper}
    return result


def analyze(payload, artifacts_root, input_sha256):
    header, pairs, verified = _validate(payload, artifacts_root)
    ordered = [pairs[key] for key in sorted(pairs)]
    return {'status': 'OFFLINE_RECORDS_ANALYZED_NOT_MODEL_APPROVAL', 'source': 'SIMULATION_ONLY',
            'deployment_approved': False, 'real_robot_validated': False, 'paired_episodes': len(pairs),
            'input_sha256': input_sha256, 'header_claims': header, 'byte_verified_artifacts': verified,
            'provenance_limit': 'Byte hashes bind records to files; authorship, truthful instrumentation, '
                                'source compatibility review and historical split independence need human audit.',
            'statistics': {'confidence': .95, 'rate_interval': 'Wilson', 'paired_interval': 'group-stratified paired percentile bootstrap',
                           'bootstrap_repeats': 2000, 'bootstrap_seed': 823,
                           'multiplicity_adjusted': False, 'use': 'DESCRIPTIVE_NO_AUTOMATIC_PASS',
                           'boundary_warning': 'Degenerate bootstrap interval does not prove zero risk; use marginal Wilson intervals.'},
            'overall': _summary(ordered),
            'groups': {group: _summary([pairs[key] for key in sorted(pairs) if key[0] == group]) for group in GROUPS}}


def _reject_constant(value):
    raise ValueError(f'nonfinite JSON value: {value}')


def _finite_float(value):
    number = float(value)
    _check(math.isfinite(number), f'nonfinite JSON number: {value}')
    return number


def _unique_object(items):
    output = {}
    for key, value in items:
        _check(key not in output, f'duplicate JSON field: {key}')
        output[key] = value
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-protocol', type=Path)
    parser.add_argument('--input', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--artifacts-root', type=Path)
    args = parser.parse_args()
    try:
        if args.write_protocol:
            _check(not any((args.input, args.output, args.artifacts_root)), 'choose protocol export OR analysis')
            target, report = args.write_protocol, protocol()
        else:
            _check(all((args.input, args.output, args.artifacts_root)), '--input --output --artifacts-root are required')
            _check(args.input.stat().st_size <= MAX_INPUT_BYTES, 'input exceeds 8 MiB')
            # Parse the same bytes that are hashed (avoid a read/hash race).
            raw = args.input.read_bytes()
            _check(len(raw) <= MAX_INPUT_BYTES, 'input exceeds 8 MiB')
            payload = json.loads(raw, parse_constant=_reject_constant, parse_float=_finite_float,
                                 object_pairs_hook=_unique_object)
            target, report = args.output, analyze(payload, args.artifacts_root, hashlib.sha256(raw).hexdigest())
        # Exclusive creation preserves prior reports/checkpoints, including symlink targets.
        serialized = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        with target.open('x') as handle:
            handle.write(serialized)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f'INVALID_OFFLINE_RECORDS: {error}\n')


if __name__ == '__main__':
    main()
