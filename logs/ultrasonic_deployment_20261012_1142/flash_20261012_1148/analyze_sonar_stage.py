"""Save a specified static-test window: log reads and production HTTP GET only."""
import argparse
import collections
import datetime
import hashlib
import json
import statistics
import urllib.request
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--channel', choices=('left', 'center', 'right'), required=True)
parser.add_argument('--confirmation', required=True)
parser.add_argument('--start', required=True, help='UTC ISO prefix, inclusive')
parser.add_argument('--end', required=True, help='UTC ISO prefix, exclusive')
parser.add_argument('--log', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
if args.output.exists():
    raise SystemExit('Refuse overwrite')
blob = args.log.read_bytes()
rows = []
for line in blob.splitlines():
    try:
        r = json.loads(line)
    except json.JSONDecodeError:
        continue  # Possible incomplete last line of the running observer.
    if args.start <= r['utc'] < args.end:
        rows.append(r)
guards = [r for r in rows if r['kind'] == 'guard']
if not guards:
    raise SystemExit('No guard samples in window')
summary = {}
for channel in ('left', 'center', 'right'):
    values = [r['value']['channels'][channel] for r in guards]
    distances = [v['distance_m'] for v in values if v['distance_m'] is not None]
    summary[channel] = {'min_m': min(distances) if distances else None,
                        'median_m': statistics.median(distances) if distances else None,
                        'max_m': max(distances) if distances else None,
                        'states': dict(collections.Counter(v['state'] for v in values)),
                        'source_states': dict(collections.Counter(v['source_state'] for v in values)),
                        'max_age_sec': max(v['age_sec'] for v in values)}
with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status', timeout=4) as response:
    web = json.load(response)
result = {'captured_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'channel_tested': args.channel, 'operator_confirmation': args.confirmation,
          'first_utc': guards[0]['utc'], 'last_utc': guards[-1]['utc'], 'n': len(guards),
          'summary': summary, 'records': rows,
          'all_blocked': all(r['value']['blocked'] for r in guards),
          'all_latched': all(r['value']['latched'] for r in guards),
          'all_age_verified': all(r['value']['measurement_age_verified'] for r in guards),
          'source_log': str(args.log), 'source_prefix_bytes': len(blob),
          'source_prefix_sha256': hashlib.sha256(blob).hexdigest(),
          'web': {'ultrasonic': web['ultrasonic'], 'armed': web['control']['armed'],
                  'command_state': web['command_state'], 'active_goal': web['active_goal'],
                  'safety_stop': web['safety_stop'],
                  'pwm_left': web['esp32']['telemetry']['pwm_left'],
                  'pwm_right': web['esp32']['telemetry']['pwm_right']},
          'limitations': ['Exact physical placement/removal time and target distance not measured',
                          'No motion, braking, ARM or ACK test; guard already BLOCKED',
                          'Other channel responses do not establish separate physical tests']}
assert not result['web']['armed'] and result['web']['active_goal'] is None
assert result['all_blocked'] and result['all_latched']
with args.output.open('x') as output:
    json.dump(result, output, ensure_ascii=False, indent=2, allow_nan=False)
print(json.dumps({k: result[k] for k in ('captured_utc', 'first_utc', 'last_utc', 'n', 'summary', 'all_blocked')}, indent=2))
