"""Offline tool gates and ownership: no production ROS/control fixtures."""
import importlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pytest


def core():
    assert importlib.util.find_spec('totet_hybrid_ai.tools'), 'Offline tools not implemented'
    return importlib.import_module('totet_hybrid_ai.tools')


def test_missing_models_block_readiness_not_shadow_software():
    report = core().preflight()
    assert report['models']['dl']['state'] == 'MODEL_BLOCKED'
    assert report['models']['rl']['state'] == 'MODEL_BLOCKED'
    assert report['ready_shadow'] is False
    assert report['motion_permission'] is False
    assert report['dependencies']['onnxruntime']['cpu_provider'] is True
    assert 'dashboard_ownership' in report and 'resources' in report


def test_resource_budget_blocks_hot_or_memory_starved_host():
    resources = dict(available_ram_mib=100, free_disk_mib=1000,
                     temperature_c=85, load_per_cpu=.2)
    failures = core().resource_failures(resources)
    assert 'AVAILABLE_RAM_BELOW_256_MIB' in failures
    assert 'TEMPERATURE_AT_OR_ABOVE_80_C' in failures


def test_geometry_naive_and_vectorized_same_handchecked_points():
    points = np.array([[.09, .15], [.29, .15], [.09, .45]], np.float32)
    result = core().naive_geometry_risk(points, 1.)
    assert result['state'] == 'DANGER'
    assert result['min_clearance_m'] == pytest.approx(0, abs=1e-8)
    from totet_hybrid_ai.geometry import geometry_risk
    assert result['min_clearance_m'] == pytest.approx(geometry_risk(points, 1.)['min_clearance_m'])


def test_statistics_rejects_empty_and_reports_real_percentiles():
    assert core().percentiles([1, 2, 3, 4, 5])['p50_ms'] == 3
    with pytest.raises(ValueError): core().percentiles([])


def test_benchmark_is_bounded_test_only_and_uses_real_cpu_workers():
    result = core().benchmark(samples=5, beams=144, inference_samples=3, max_seconds=20)
    assert result['provenance'] == 'SYNTHETIC_TEST_ONLY'
    assert result['model_quality'] == 'NOT_EVALUATED'
    assert result['navigation_improvement'] == 'NOT_TESTED'
    assert result['elapsed_sec'] < 20
    assert result['geometry']['identical_workload'] is True
    assert result['geometry']['results_agree'] is True
    for kind in ('dl', 'rl'):
        model = result['models'][kind]
        assert model['provider'] == 'CPUExecutionProvider'
        assert model['threads'] == 1 and model['trained'] is False
        assert model['successful_inferences'] == 3
        assert model['startup_load_warmup_ms'] > 0
        assert model['runtime']['p99_ms'] >= 0
        assert model['end_to_end']['p99_ms'] >= model['runtime']['p99_ms']
        assert model['queue']['second_submission_rejected'] is True
        assert model['queue']['max_inflight'] == 1
        assert model['crash']['result_withheld'] is True
        assert model['crash']['recovered'] is True
        assert model['timeout']['result_withheld'] is True
        assert model['timeout']['recovered'] is True
    assert result['temporary_artifacts_removed'] is True


@pytest.mark.parametrize('kwargs', [dict(samples=0), dict(beams=9000),
                                   dict(max_seconds=31), dict(inference_samples=0)])
def test_benchmark_rejects_unbounded_or_empty_workload(kwargs):
    with pytest.raises(ValueError): core().benchmark(**kwargs)


def test_owned_stop_does_not_signal_unrelated_process(tmp_path):
    tool = core()
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'])
    try:
        record = tmp_path/'owner.json'
        record.write_text(json.dumps(dict(pid=child.pid, starttime=tool.process_identity(child.pid)['starttime'],
            boot_id=tool.boot_id(), token='invented', command=[sys.executable, '-c', 'import time; time.sleep(20)'])))
        result = tool.stop_owned(record)
        assert result['stopped'] is False and result['reason'] == 'OWNERSHIP_MISMATCH'
        assert child.poll() is None
    finally:
        child.terminate(); child.wait(2)


@pytest.mark.parametrize('tamper', ['starttime', 'token', 'command', 'boot_id'])
def test_owned_identity_rejects_stale_or_tampered_records(tmp_path, tamper):
    tool = core(); state = tmp_path/'owner.json'
    child, record = tool._launch_owned(state, [sys.executable, '-c', 'import time; time.sleep(20)'])
    try:
        altered = dict(record)
        altered[tamper] = 'wrong' if tamper != 'command' else ['other']
        state.write_text(json.dumps(altered))
        assert tool.stop_owned(state)['stopped'] is False
        assert child.poll() is None
        state.write_text(json.dumps(record))
        assert tool.stop_owned(state)['stopped'] is True
        child.wait(2)
        assert not state.exists()
    finally:
        if child.poll() is None: child.terminate(); child.wait(2)


def test_duplicate_owned_launch_rejected_and_secret_not_exposed(tmp_path):
    tool = core(); state = tmp_path/'owner.json'
    child, record = tool._launch_owned(state, [sys.executable, '-c', 'import time; time.sleep(20)'])
    try:
        with pytest.raises(RuntimeError, match='ALREADY_RUNNING'):
            tool._launch_owned(state, [sys.executable, '-c', 'pass'])
        report = tool.health(state)
        assert report['owned_process']['alive'] is True
        assert record['token'] not in json.dumps(report)
        assert state.stat().st_mode & 0o777 == 0o600
        assert tool.stop_owned(state)['stopped'] is True
        child.wait(2)
    finally:
        if child.poll() is None: child.terminate(); child.wait(2)


def test_cli_benchmark_invalid_bounds_returns_failure_without_artifacts(tmp_path):
    result = subprocess.run([sys.executable, '-m', 'totet_hybrid_ai.tools', 'benchmark',
                             '--max-seconds', '31'], capture_output=True, text=True)
    assert result.returncode != 0
    assert 'INVALID_BENCHMARK_BOUNDS' in result.stdout


def test_console_entrypoint_process_blocks_duplicate_start_without_dashboard(tmp_path):
    script=tmp_path/'hybrid_observer'
    script.write_text('import time; time.sleep(20)')
    child=subprocess.Popen([sys.executable,str(script)])
    try:
        ids={p['pid'] for p in core().active_ai_processes()}
        assert child.pid in ids
        assert 'HYBRID_SHADOW_NODE_ALREADY_RUNNING' in core().preflight()['blockers']
    finally:child.terminate();child.wait(2)
