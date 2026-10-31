"""Analyze the single real retest; do not mistake unobserved backlog exposure for proof."""
import collections
import datetime
import json
from pathlib import Path
import statistics
import urllib.request

folder = Path(__file__).resolve().parent
destination = folder/'retest_analysis.json'
if destination.exists():
    raise SystemExit('Refuse overwrite')
rows = [json.loads(line) for line in (folder/'stale_retest.jsonl').read_text().splitlines()]
samples = [r for r in rows if r['event']=='STATUS']
pre = samples[0]; stop = next(r for r in rows if r['event']=='SIGSTOP')
summary = next(r for r in rows if r['event']=='SUMMARY')
post = [r for r in samples if r['phase']=='after']
fresh = [r for r in post if r['value']['guard_fresh'] and all(c['state'] in ('VALID','CAUTION','DANGER')
         for c in r['value']['channels'].values())]
violations = []; old_fresh_rpc = []
for r in post:
    g = r['value']['cached_guard']
    host_dt = r['elapsed_sec']-pre['elapsed_sec']
    device_dt = (g['esp32_uptime_ms']-pre['value']['cached_guard']['esp32_uptime_ms'])/1000
    if r['value']['guard_fresh'] and (g['transport_delay_sec']>.5 or host_dt-device_dt>.5):
        old_fresh_rpc.append(r)
        if any(c['state']!='STALE' or c['distance_m'] is not None for c in r['value']['channels'].values()):
            violations.append(r)
sonar = []
with (folder/'sonar_ros.jsonl').open() as input_file:
    for line in input_file:
        try: r = json.loads(line)
        except json.JSONDecodeError: continue
        if r['kind']=='guard': sonar.append(r)
transport_exposure = [r for r in sonar if r['value'].get('transport_delay_sec',0)>.5]
stats = {}
for channel in ('left','center','right'):
    values = [r['value']['channels'][channel] for r in sonar]
    distances = [v['distance_m'] for v in values if v['distance_m'] is not None]
    stats[channel] = {'n':len(values), 'states':dict(collections.Counter(v['state'] for v in values)),
                      'median_m':statistics.median(distances) if distances else None}
with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3) as response:
    web = json.load(response)
assert summary['passed'] and summary['guardian_resume_delay_sec']<=3
assert not violations and not web['control']['armed'] and web['active_goal'] is None
assert web['ultrasonic']['guard']['blocked'] and not web['ultrasonic']['guard']['hardware_verified']
assert 'transport_delay_sec' in web['ultrasonic']['guard']
result = {
    'captured_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'BRIDGE_RESTART_SINGLE_ATTEMPT':'PASS_REAL', 'PATCH_RUNTIME_LOADED':'PASS_REAL',
    'CONTROLLED_STALE_RECOVERY':'PASS_REAL_OBSERVED',
    'UART_BACKLOG_ON_FRESH_RPC':'PASS_OBSERVED' if old_fresh_rpc else 'UNVERIFIED_NOT_CAPTURED_IN_SINGLE_TRIAL',
    'pause_duration_sec':summary['guardian_resume_delay_sec'],
    'first_guard_fresh_false_and_all_stale_after_stop_sec':summary['first_stale_elapsed_sec']-stop['elapsed_sec'],
    'first_recovered_after_guardian_sec':fresh[0]['elapsed_sec']-stop['elapsed_sec']-summary['guardian_resume_delay_sec'],
    'false_fresh_violations':len(violations), 'post_resume_fresh_rpc_old_ust_samples':len(old_fresh_rpc),
    'ros_guard_transport_delay_over_half_second_samples':len(transport_exposure),
    'same_bridge_identity':summary['same_bridge_identity'], 'serial_owners':summary['serial_owners'],
    'uptime_before_pause':summary['uptime_before'], 'uptime_after_pause':summary['uptime_after'],
    'actual_hello':web['ultrasonic']['guard']['telemetry_diagnostics']['firmware_hello'],
    'hello_result':'NOT_OBSERVED_THIS_RESTART; uptime stayed monotonic; no extra reset to force HELLO',
    'sonar_read_only_stats':stats,
    'final':{'ultrasonic':web['ultrasonic'],'armed':web['control']['armed'], 'active_goal':web['active_goal'],
             'command_state':web['command_state'], 'safety_stop':web['safety_stop'],
             'pwm':{c:web['esp32']['telemetry'][f'pwm_{c}'] for c in ('left','right')}},
    'limits':['Single approved restart and single pause only; no retries',
              'The same >0.5s UART-backlog-in-fresh-RPC exposure from the old failure was not captured',
              'Offline real-trace replay remains proof for that exact old-frame scenario, not a new hardware trial',
              'Relative delay/clock drift and startup epoch require longer validation; no braking/avoidance certification']}
with destination.open('x') as output:json.dump(result,output,ensure_ascii=False,indent=2,allow_nan=False)
print(json.dumps({k:v for k,v in result.items() if k not in ('final','sonar_read_only_stats')},ensure_ascii=False,indent=2))
