"""Separate real pause result from real resume-age failure and offline patch replay."""
import json
from pathlib import Path
import sys

root = Path('/home/nhomtote/robot_ws')
sys.path.insert(0, str(root/'src/pi_esp32_bridge'))
from pi_esp32_bridge.ultrasonic_guard import UltrasonicGuard
from pi_esp32_bridge.ultrasonic_measurements import UltrasonicMeasurements

folder = Path(__file__).resolve().parent
destination = folder/'stale_result_analysis.json'
if destination.exists():
    raise SystemExit('Refuse overwrite')
rows = [json.loads(line) for line in (folder/'stale_pause_20261012_1239.jsonl').read_text().splitlines()]
samples = [r for r in rows if r['event']=='STATUS']
pre = samples[0]
stop = next(r for r in rows if r['event']=='SIGSTOP')
receipt = next(r for r in rows if r['event']=='SUMMARY')
post = [r for r in samples if r['phase']=='after']
first = post[0]
host_progress = first['elapsed_sec']-pre['elapsed_sec']
fw_progress = (first['value']['cached_guard']['esp32_uptime_ms']-pre['value']['cached_guard']['esp32_uptime_ms'])/1000

clock = [0.]
guard = UltrasonicGuard(lambda:clock[0])  # Offline instance, no ROS/serial.
def packet(record):
    g = record['value']['cached_guard']
    channels = [g['channels'][c] for c in ('left','center','right')]
    return UltrasonicMeasurements(g['measurement_sequence'], g['esp32_uptime_ms'],
        tuple(c['distance_m']*1000 if c['distance_m'] is not None else -1 for c in channels),
        tuple(c['source_state'] for c in channels),
        tuple((g['esp32_uptime_ms']-c['sampled_uptime_ms'])&0xffffffff for c in channels))
assert guard.update_measurements(packet(pre))
clock[0] = host_progress
assert guard.update_measurements(packet(first))
corrected = guard.snapshot()
assert all(c['state']=='STALE' and c['distance_m'] is None for c in corrected['channels'].values())
assert corrected['blocked'] and not guard.acknowledge()
observed_states = {c:s['state'] for c,s in first['value']['channels'].items()}
result = {
    'CONTROLLED_WEB_STALE_DURING_PAUSE':'PASS_REAL',
    'MEASUREMENT_FRESHNESS_AFTER_RESUME':'FAIL_REAL_BEFORE_FIX',
    'PATCH_OFFLINE_REAL_TRACE_REPLAY':'PASS',
    'PATCH_LIVE_DEPLOYMENT':'NOT_APPLIED_PENDING_APPROVED_BRIDGE_RESTART',
    'pause_duration_sec':receipt['guardian_resume_delay_sec'],
    'first_all_stale_after_sigstop_sec':next(r['elapsed_sec']-stop['elapsed_sec'] for r in samples
        if all(c['state']=='STALE' for c in r['value']['channels'].values())),
    'first_guard_fresh_false_after_sigstop_sec':next(r['elapsed_sec']-stop['elapsed_sec'] for r in samples if not r['value']['guard_fresh']),
    'first_resume_snapshot':{'utc':first['utc'], 'host_progress_sec':host_progress,
        'source_progress_sec':fw_progress, 'relative_lag_sec':host_progress-fw_progress,
        'reported_guard_fresh':first['value']['guard_fresh'], 'reported_states':observed_states},
    'offline_corrected_snapshot':corrected,
    'actual_summary':receipt,
    'transport_warning':'One frame-too-long warning and one telemetry sequence-discontinuous pair after the approved pause',
    'safety':'ARM=false, commissioning=false, all snapshots BLOCKED, PWM=0; no motion/Goal/ACK',
    'limitations':['Offline replay of recorded snapshots is not an after-patch live test',
                   'Relative arrival-lag estimator is not absolute Pi/ESP clock synchronization',
                   'Positive clock drift may overestimate delay fail-closed; needs long-running validation',
                   'First-ever UST arrival cannot establish absolute transport latency by itself']}
with destination.open('x') as output:
    json.dump(result, output, ensure_ascii=False, indent=2, allow_nan=False)
print(json.dumps({k:v for k,v in result.items() if k not in ('offline_corrected_snapshot','actual_summary')},ensure_ascii=False,indent=2))
