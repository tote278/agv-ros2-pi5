"""Recorded-only audit regressions; never create ROS entities or open serial."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src/pi_esp32_bridge'))
from pi_esp32_bridge.protocol import encode_frame


def analyzer():
    path = ROOT / 'tools/encoder_telemetry_audit.py'
    assert path.is_file(), 'recorded-only encoder analyzer has not been implemented'
    spec = importlib.util.spec_from_file_location('encoder_audit', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def event(seq=1, uptime=50, left=0, right=0):
    raw = encode_frame('TEL', seq, (
        uptime, left, right, 0., 0., -1., -1., -1., 1,
        4294967295, 0, 0, 120, 1000)).decode().strip()
    return json.dumps({'utc': '2026-10-15T04:00:00+00:00', 'raw': raw})


def test_warning_parser_preserves_orphan_and_wrapped_timestamped_records():
    text = ('continuity detected (delta_left=-162, delta_right=0)\n'
            '[cmd_vel_usb-1] [WARN] [1792037555.684769279] [cmd_vel_usb]: '
            'Encoder counter dis\ncontinuity detected (delta_left=-161, '
            'delta_right=0); resetting baseline without\n changing pose\n')
    result = analyzer().analyze_warning_text(text)
    assert result['timestamped_warnings'] == 1
    assert result['untimestamped_delta_pairs'] == 1
    assert result['left_min_delta'] == -161
    assert result['first_utc'] == '2026-10-15T04:12:35.684769+00:00'
    assert result['raw_counter_samples_available'] is False


def test_ordinary_rollover_keeps_small_delta_and_sequence_wrap():
    result = analyzer().analyze_capture([
        event(65535, 4294967290, 2147483647, -2147483648),
        event(0, 44, -2147483648, 2147483647)])
    assert result['counter_rollover_pairs'] == 1
    assert result['uptime_rollovers'] == 1
    assert result['uptime_resets'] == 0
    assert result['sequence_discontinuous_pairs'] == 0
    assert result['left_min_delta'] == result['left_max_delta'] == 1
    assert result['right_min_delta'] == result['right_max_delta'] == -1
    assert result['over_threshold_pairs'] == 0


def test_reset_epoch_is_not_reported_as_motion():
    result = analyzer().analyze_capture([
        event(100, 5000, 180000, -100000), event(0, 74)])
    assert result['uptime_resets'] == 1
    assert result['same_epoch_pairs'] == 0
    assert result['over_threshold_pairs'] == 0


def test_checksum_corruption_is_rejected_and_preserved_as_error():
    bad = json.loads(event())
    bad['raw'] = bad['raw'].replace(',120,1000', ',121,1000')
    result = analyzer().analyze_capture([json.dumps(bad)])
    assert result['telemetry_samples'] == 0
    assert result['invalid_r1_frames'] == 1
    assert 'checksum mismatch' in result['errors'][0]


def test_left_only_fault_exists_in_raw_checked_frames_even_at_zero_pwm():
    result = analyzer().analyze_capture([event(), event(2, 100, -1478)])
    assert result['left_min_delta'] == -1478
    assert result['nonzero_left_pairs'] == 1
    assert result['nonzero_right_pairs'] == 0
    assert result['over_threshold_pairs'] == 1
    assert result['pwm_always_zero'] is True
    assert result['command_never_received'] is True
    assert result['root_cause'] == 'UNRESOLVED'


def test_sequence_gap_and_repeated_uptime_are_not_silently_continuous():
    result = analyzer().analyze_capture([event(), event(3, 50, 5)])
    assert result['sequence_discontinuous_pairs'] == 1
    assert result['uptime_repeats'] == 1


def test_empty_capture_does_not_vacuously_prove_safe_or_stationary():
    result = analyzer().analyze_capture([])
    assert result['pwm_always_zero'] is None
    assert result['safety_always_stop'] is None
    assert result['left_min_delta'] is None


def test_corrupt_json_is_counted_without_hiding_later_telemetry():
    result = analyzer().analyze_capture(['{broken', event()])
    assert result['invalid_json_lines'] == 1
    assert result['telemetry_samples'] == 1


def test_recorded_reader_refuses_fifo_without_opening_it(tmp_path):
    fifo = tmp_path / 'not-a-recording'
    os.mkfifo(fifo)
    with pytest.raises(ValueError, match='regular recorded file'):
        analyzer().read_recorded(fifo)


def test_cli_reproduces_capture_summary_with_source_digest(tmp_path):
    path = tmp_path / 'capture.jsonl'
    path.write_text(event() + '\n' + event(2, 100, -1478) + '\n')
    run = subprocess.run([sys.executable, str(ROOT / 'tools/encoder_telemetry_audit.py'),
                          '--capture', str(path)], check=True,
                         capture_output=True, text=True)
    result = json.loads(run.stdout)
    assert result['serial_opened'] is False
    assert result['robot_actions'] == 0
    assert result['captures'][0]['telemetry_samples'] == 2
    assert len(result['captures'][0]['sha256']) == 64


def test_xor_collision_cannot_be_called_sensor_integrity_proof():
    original = json.loads(event(left=12))
    original['raw'] = original['raw'].replace(',12,0,', ',21,0,')
    result = analyzer().analyze_capture([json.dumps(original)])
    assert result['invalid_r1_frames'] == 0
    assert result['left_start'] == 21
    assert result['root_cause'] == 'UNRESOLVED'
