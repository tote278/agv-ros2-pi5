"""Save real recovery evidence from existing subscriber log and HTTP GET only."""
import collections
import datetime
import hashlib
import json
import statistics
import urllib.request
from pathlib import Path

folder = Path(__file__).resolve().parent
destination = folder / 'left_recovery_20261012_1210.json'
if destination.exists():
    raise SystemExit('Refuse overwrite')
blob = (folder / 'static_sonar_ros_2.jsonl').read_bytes()
records = []
for line in blob.splitlines():
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        continue
    if r['kind'] == 'guard' and r['elapsed_sec'] <= 20:
        records.append(r)
assert records and records[-1]['elapsed_sec'] >= 19.5, 'Wait for full 20s window'
summary = {}
for channel in ('left', 'center', 'right'):
    values = [r['value']['channels'][channel] for r in records]
    distances = [v['distance_m'] for v in values if v['distance_m'] is not None]
    summary[channel] = {'min_m': min(distances), 'median_m': statistics.median(distances),
                        'max_m': max(distances), 'states': dict(collections.Counter(v['state'] for v in values)),
                        'source_states': dict(collections.Counter(v['source_state'] for v in values)),
                        'max_age_sec': max(v['age_sec'] for v in values)}
with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status', timeout=4) as response:
    web = json.load(response)
evidence = {'captured_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'operator_confirmation': 'ĐÃ NHẤC VẬT LEFT; exact removal time unavailable',
            'window_first_utc': records[0]['utc'], 'window_last_utc': records[-1]['utc'],
            'n': len(records), 'summary': summary,
            'all_blocked': all(r['value']['blocked'] for r in records),
            'all_latched': all(r['value']['latched'] for r in records),
            'all_age_verified': all(r['value']['measurement_age_verified'] for r in records),
            'guard_records': records, 'source_log': 'static_sonar_ros_2.jsonl',
            'source_prefix_bytes': len(blob), 'source_prefix_sha256': hashlib.sha256(blob).hexdigest(),
            'web': {'ultrasonic': web['ultrasonic'], 'armed': web['control']['armed'],
                    'command_state': web['command_state'], 'active_goal': web['active_goal'],
                    'safety_stop': web['safety_stop'],
                    'pwm_left': web['esp32']['telemetry']['pwm_left'],
                    'pwm_right': web['esp32']['telemetry']['pwm_right']},
            'limitations': ['Observer gap after first logger expired: no measured removal latency',
                            'Current distances not verified against ruler; transient INVALID retained',
                            'BLOCKED before and after; no ACK/ARM/motor/braking test']}
assert not evidence['web']['armed'] and evidence['web']['active_goal'] is None
assert evidence['all_blocked'] and evidence['all_latched']
with destination.open('x') as output:
    json.dump(evidence, output, ensure_ascii=False, indent=2, allow_nan=False)
print(json.dumps({k: evidence[k] for k in ('captured_utc', 'window_first_utc', 'window_last_utc', 'n', 'summary', 'all_blocked', 'all_latched')}, indent=2))
