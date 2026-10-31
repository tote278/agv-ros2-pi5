"""Approved <=3s SIGSTOP/SIGCONT of one existing Bridge; no serial/ROS writes.

Independent pidfd guardian resumes the same process even if this probe dies.
Only HTTP GET samples; commissioning remains false and ARM stays false.
"""
import argparse
import datetime
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--pid', type=int, required=True)
parser.add_argument('--operator-approved', action='store_true')
parser.add_argument('--motor-power-isolated', action='store_true')
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
if not args.operator_approved or not args.motor_power_isolated:
    raise SystemExit('Require explicit approval and physical motor power isolation')
if args.output.exists():
    raise SystemExit('Refuse overwrite')

root = Path('/home/nhomtote/robot_ws')
spec = importlib.util.spec_from_file_location('uart_startup_guard', root/'tools/uart_startup_guard.py')
ownership = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ownership)
port = Path('/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0').resolve(strict=True)
proc = Path(f'/proc/{args.pid}')
command = (proc/'cmdline').read_bytes().replace(b'\0', b' ').decode()
if '/pi_esp32_bridge/cmd_vel_usb ' not in command:
    raise SystemExit('PID is not the expected existing cmd_vel_usb executable')
if ownership.port_owners(port) != [args.pid]:
    raise SystemExit('Serial not exclusively owned by target Bridge')
pidfd = os.pidfd_open(args.pid)
baseline_identity = (proc/'stat').read_text().rsplit(')', 1)[1].split()[19]
log = args.output.open('x')
samples = []
started = time.monotonic()

def record(event, **fields):
    data = {'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'elapsed_sec': time.monotonic()-started, 'event': event, **fields}
    log.write(json.dumps(data, ensure_ascii=False, allow_nan=False)+'\n'); log.flush()
    return data

def get_status(phase):
    request_start = time.monotonic()
    try:
        with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status', timeout=.3) as response:
            web = json.load(response)
        state = (proc/'stat').read_text().rsplit(')', 1)[1].split()[0]
        value = {'channels': web['ultrasonic']['channels'],
                 'guard_fresh': web['ultrasonic']['guard_fresh'],
                 'cached_guard': web['ultrasonic']['guard'],
                 'armed': web['control']['armed'], 'command_state': web['command_state'],
                 'active_goal': web['active_goal'], 'safety_stop': web['safety_stop'],
                 'safety_available': web['safety_available'],
                 'pwm': {c: web['esp32']['telemetry'][f'pwm_{c}'] for c in ('left', 'right')},
                 'velocity': web['velocity'], 'bridge_process_state': state,
                 'request_duration_sec': time.monotonic()-request_start}
        item = record('STATUS', phase=phase, value=value)
        samples.append(item)
        return value
    except (OSError, ValueError, KeyError) as error:
        record('STATUS_ERROR', phase=phase, error=str(error))
        return None

guardian = None
stop_sent = None
try:
    record('PRECHECK', pid=args.pid, command=command, port=str(port), owners=ownership.port_owners(port))
    pre = get_status('before')
    if not pre or pre['armed'] or pre['active_goal'] is not None or pre['command_state'] != 'IDLE':
        raise RuntimeError('Not disarmed/idle/noGoal; no pause performed')
    if (not pre['guard_fresh'] or not pre['safety_available'] or not pre['safety_stop']
            or not pre['cached_guard']['blocked'] or pre['cached_guard']['hardware_verified']):
        raise RuntimeError('Fresh STOP/BLOCKED commissioning=false precheck failed')
    if any(not v['available'] or v['value'] != 0 or v['age_sec'] > .5 for v in pre['pwm'].values()):
        raise RuntimeError('Fresh zero PWM unavailable')
    if not pre['velocity']['available'] or any(pre['velocity'][k] != 0 for k in ('linear', 'angular')):
        raise RuntimeError('Not stationary in reported velocity')

    deadline = time.monotonic()+2.6
    guardian_code = (
        'import json,signal,sys,time; fd=int(sys.argv[1]); deadline=float(sys.argv[2]); '
        'time.sleep(max(0.,deadline-time.monotonic())); '
        'signal.pidfd_send_signal(fd,signal.SIGCONT); '
        'print(json.dumps({"guardian_sigcont_monotonic":time.monotonic()}),flush=True)')
    guardian = subprocess.Popen([sys.executable, '-c', guardian_code, str(pidfd), str(deadline)],
                                pass_fds=(pidfd,), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, start_new_session=True)
    if time.monotonic() > deadline-1:
        raise RuntimeError('Guardian setup too slow; no SIGSTOP')
    stop_sent = time.monotonic()
    signal.pidfd_send_signal(pidfd, signal.SIGSTOP)
    record('SIGSTOP', pid=args.pid, monotonic=stop_sent, guardian_deadline=deadline)
    try:
        while time.monotonic() < deadline:
            get_status('paused')
            time.sleep(.10)
    finally:
        signal.pidfd_send_signal(pidfd, signal.SIGCONT)
        record('FINALLY_SIGCONT', pid=args.pid, monotonic=time.monotonic())
    output, _ = guardian.communicate(timeout=2)
    record('GUARDIAN_RECEIPT', returncode=guardian.returncode, output=output.strip())
    recovered_until = time.monotonic()+5
    while time.monotonic() < recovered_until:
        get_status('after'); time.sleep(.15)

    same_identity = (proc/'stat').read_text().rsplit(')', 1)[1].split()[19] == baseline_identity
    owners = ownership.port_owners(port)
    stale = [r for r in samples if r['phase']=='paused' and not r['value']['guard_fresh']
             and all(c['state']=='STALE' and c['distance_m'] is None for c in r['value']['channels'].values())]
    final = samples[-1]['value']
    receipt = json.loads(output)
    actual_guardian_delay = receipt['guardian_sigcont_monotonic']-stop_sent
    no_arm = all(not r['value']['armed'] and r['value']['active_goal'] is None for r in samples)
    all_blocked = all(r['value']['cached_guard']['blocked'] for r in samples)
    uptime_before = pre['cached_guard']['esp32_uptime_ms']
    uptime_after = final['cached_guard']['esp32_uptime_ms']
    passed = (bool(stale) and actual_guardian_delay <= 3 and guardian.returncode == 0
              and same_identity and owners == [args.pid] and no_arm and all_blocked
              and final['guard_fresh'] and all(c['source_state']=='VALID' and c['state'] in ('VALID','CAUTION','DANGER')
                                              for c in final['channels'].values())
              and uptime_after > uptime_before and final['safety_available'] and final['safety_stop']
              and all(p['available'] and p['value']==0 and p['age_sec']<.5 for p in final['pwm'].values()))
    record('SUMMARY', passed=passed, guardian_resume_delay_sec=actual_guardian_delay,
           stale_samples=len(stale), first_stale_elapsed_sec=stale[0]['elapsed_sec'] if stale else None,
           same_bridge_identity=same_identity, serial_owners=owners, no_arm_or_goal=no_arm,
           all_cached_guards_blocked=all_blocked, uptime_before=uptime_before, uptime_after=uptime_after,
           final_channels=final['channels'], final_guard_fresh=final['guard_fresh'],
           limitations=['STALE during Bridge pause is observed at Web; Bridge RPC is unavailable while stopped',
                        'No motion/braking test or UART backlog age correctness certification'])
    print('STALE_PAUSE_PROBE_PASS' if passed else 'STALE_PAUSE_PROBE_FAIL', flush=True)
    if not passed: raise SystemExit(2)
finally:
    # Same kernel process handle, not an unchecked reused numerical PID.
    if stop_sent is not None:
        try: signal.pidfd_send_signal(pidfd, signal.SIGCONT)
        except ProcessLookupError: pass
    if guardian is not None and guardian.poll() is None:
        guardian.wait(timeout=4)
    os.close(pidfd); log.close()
