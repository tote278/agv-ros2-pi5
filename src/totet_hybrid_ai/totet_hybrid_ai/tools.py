"""Offline evidence and explicit bounded observer lifecycle; no robot control."""
import argparse
from contextlib import contextmanager
import fcntl
import importlib
import json
import math
import os
from pathlib import Path
import resource
import secrets
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

NODE_MODULE = 'totet_hybrid_ai.node'
OWNER_ENV = 'TOTET_HYBRID_OWNER_TOKEN'
DEFAULT_STATE = Path.home()/'.cache/totet-hybrid-ai/owner.json'
THREAD_ENV = {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
              'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}


def boot_id():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def process_identity(pid):
    """Linux start ticks distinguish reused PIDs; never emit environment secrets."""
    try:
        base = Path('/proc')/str(int(pid))
        stat = (base/'stat').read_text().rsplit(')', 1)[1].split()
        command = [v.decode(errors='replace') for v in (base/'cmdline').read_bytes().split(b'\0') if v]
        return {'pid': int(pid), 'starttime': stat[19], 'alive': stat[0] != 'Z',
                'command': command, 'cpu_sec': (int(stat[11])+int(stat[12]))/os.sysconf('SC_CLK_TCK')}
    except (OSError, ValueError, IndexError):
        return None


def _owned(record):
    try:
        identity = process_identity(record['pid'])
        token = record['token']
        if (not identity or not identity['alive'] or not isinstance(token, str) or len(token) < 32
                or record['boot_id'] != boot_id() or identity['starttime'] != record['starttime']
                or identity['command'] != record['command']):
            return False
        env = (Path('/proc')/str(record['pid'])/'environ').read_bytes().split(b'\0')
        return f'{OWNER_ENV}={token}'.encode() in env
    except (OSError, KeyError, TypeError):
        return False


def _read_record(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as stream:
            data = stream.read(16385)
        if len(data) > 16384: raise ValueError('OWNER_RECORD_TOO_LARGE')
        value = json.loads(data)
        if not isinstance(value, dict): raise ValueError('INVALID_OWNER_RECORD')
        return value
    except FileNotFoundError:
        return None


@contextmanager
def _state_lock(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(str(path)+'.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _launch_owned(state_path, command, log_path=None):
    """Internal exact-subprocess owner. Public start always fixes the node module."""
    state_path = Path(state_path)
    with _state_lock(state_path):
        previous = _read_record(state_path)
        if previous:
            identity = process_identity(previous.get('pid', -1))
            if identity and identity['alive']:
                raise RuntimeError('ALREADY_RUNNING_OR_UNVERIFIED_OWNER_RECORD')
        token = secrets.token_hex(32)
        env = dict(os.environ, **THREAD_ENV, **{OWNER_ENV: token})
        log = None
        try:
            if log_path:
                log = open(log_path, 'ab')
            child = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                stdout=log or subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
            identity = process_identity(child.pid)
            if not identity or child.poll() is not None:
                raise RuntimeError('OBSERVER_START_FAILED')
            record = {'pid': child.pid, 'starttime': identity['starttime'], 'boot_id': boot_id(),
                      'token': token, 'command': command}
            fd, temporary = tempfile.mkstemp(prefix=state_path.name+'.', dir=state_path.parent)
            try:
                with os.fdopen(fd, 'w') as stream:
                    json.dump(record, stream)
                    stream.flush(); os.fsync(stream.fileno())
                os.replace(temporary, state_path)
            finally:
                if Path(temporary).exists(): Path(temporary).unlink()
            return child, record
        except BaseException:
            if 'child' in locals() and child.poll() is None:
                child.terminate(); child.wait(2)
            raise
        finally:
            if log: log.close()


def stop_owned(state_path=DEFAULT_STATE, timeout=3.):
    if not .1 <= timeout <= 10: raise ValueError('INVALID_STOP_TIMEOUT')
    path = Path(state_path)
    with _state_lock(path):
        record = _read_record(path)
        if not record: return {'stopped': False, 'reason': 'NO_OWNED_PROCESS'}
        identity = process_identity(record.get('pid', -1))
        if not identity or not identity['alive']:
            path.unlink(missing_ok=True)
            return {'stopped': False, 'reason': 'ALREADY_EXITED'}
        # Open pidfd before identity verification, closing the PID-reuse race.
        try: fd = os.pidfd_open(record['pid'])
        except ProcessLookupError:
            return {'stopped': False, 'reason': 'ALREADY_EXITED'}
        try:
            if not _owned(record):
                return {'stopped': False, 'reason': 'OWNERSHIP_MISMATCH'}
            signal.pidfd_send_signal(fd, signal.SIGTERM)
            if not select.select([fd], [], [], timeout)[0]:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
                if not select.select([fd], [], [], 1.)[0]:
                    return {'stopped': False, 'reason': 'OWNED_PROCESS_EXIT_TIMEOUT'}
            path.unlink(missing_ok=True)
            return {'stopped': True, 'pid': record['pid'], 'reason': 'OWNED_PROCESS_EXITED'}
        finally:
            os.close(fd)


def _label(command):
    if NODE_MODULE in command or any(Path(c).name=='hybrid_observer' for c in command): return 'HYBRID_SHADOW_NODE'
    if any('ai_research' in c for c in command): return 'AI_RESEARCH_PROCESS'
    return 'OTHER_OR_UNVERIFIED_PROCESS'


def dashboard_ownership(ports=(8785, 8787)):
    """Read-only /proc socket attribution. Unattributable listeners stay occupied."""
    sockets = {}
    for file in ('/proc/net/tcp', '/proc/net/tcp6'):
        try:
            for line in Path(file).read_text().splitlines()[1:]:
                fields = line.split()
                port = int(fields[1].rsplit(':', 1)[1], 16)
                if port in ports and fields[3] == '0A':
                    sockets[fields[9]] = port
        except OSError: pass
    result = {str(p): {'listening': p in sockets.values(), 'owners': []} for p in ports}
    for base in Path('/proc').iterdir():
        if not base.name.isdigit(): continue
        try:
            held = {os.readlink(p)[8:-1] for p in (base/'fd').iterdir()
                    if os.readlink(p).startswith('socket:[')}
            identity = process_identity(int(base.name))
            if not identity: continue
            for inode in held & sockets.keys():
                entry = {'pid': identity['pid'], 'starttime': identity['starttime'],
                         'label': _label(identity['command'])}
                result[str(sockets[inode])]['owners'].append(entry)
        except OSError: continue
    return result


def active_ai_processes():
    result = []
    for base in Path('/proc').iterdir():
        if not base.name.isdigit(): continue
        identity = process_identity(int(base.name))
        if identity and identity['alive'] and _label(identity['command'])=='HYBRID_SHADOW_NODE':
            result.append({'pid': identity['pid'], 'starttime': identity['starttime'], 'label': 'HYBRID_SHADOW_NODE'})
    return result


def host_resources():
    memory = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, value = line.split(':', 1)
        memory[key] = int(value.strip().split()[0])
    try: model = Path('/proc/device-tree/model').read_bytes().decode().strip('\x00')
    except OSError: model = 'UNKNOWN_HOST'
    try: temperature = float(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
    except (OSError, ValueError): temperature = None
    cpus = os.cpu_count() or 1
    return {'host_model': model, 'cpu_count': cpus, 'load_1min': os.getloadavg()[0],
            'load_per_cpu': os.getloadavg()[0]/cpus, 'available_ram_mib': memory.get('MemAvailable', 0)/1024,
            'total_ram_mib': memory['MemTotal']/1024, 'free_disk_mib': shutil.disk_usage(Path.cwd()).free/2**20,
            'temperature_c': temperature, 'process_peak_rss_mib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024}


def resource_failures(resources):
    failures = []
    for field, minimum, reason in [('available_ram_mib', 256, 'AVAILABLE_RAM_BELOW_256_MIB'),
                                  ('free_disk_mib', 256, 'FREE_DISK_BELOW_256_MIB')]:
        if resources.get(field, 0) < minimum: failures.append(reason)
    temp = resources.get('temperature_c')
    if temp is not None and temp >= 80: failures.append('TEMPERATURE_AT_OR_ABOVE_80_C')
    if resources.get('load_per_cpu', 0) >= .9: failures.append('HOST_LOAD_AT_OR_ABOVE_90_PERCENT_CAPACITY')
    return failures


def dependency_status():
    report = {}
    for name in ('numpy', 'onnx', 'onnxruntime', 'rclpy'):
        try:
            module = importlib.import_module(name)
            report[name] = {'available': True, 'version': getattr(module, '__version__', 'ROS_JAZZY_PACKAGE')}
            if name == 'onnxruntime':
                report[name]['cpu_provider'] = 'CPUExecutionProvider' in module.get_available_providers()
        except (ImportError, OSError) as error:
            report[name] = {'available': False, 'reason': str(error)[:160]}
    report['ros'] = {'available': os.environ.get('ROS_DISTRO') == 'jazzy',
                     'distro': os.environ.get('ROS_DISTRO', 'UNSOURCED'),
                     'domain_id': os.environ.get('ROS_DOMAIN_ID', 'DEFAULT')}
    return report


def preflight(dl_manifest=None, rl_manifest=None):
    deps = dependency_status(); resources = host_resources(); ownership = dashboard_ownership()
    processes = active_ai_processes()
    failures = resource_failures(resources)
    failures += [f'DEPENDENCY_UNAVAILABLE:{k}' for k, v in deps.items() if not v['available']]
    if not deps.get('onnxruntime', {}).get('cpu_provider', False): failures.append('ONNX_CPU_PROVIDER_UNAVAILABLE')
    if ownership['8787']['listening']: failures.append('DASHBOARD_8787_ALREADY_OCCUPIED')
    if processes: failures.append('HYBRID_SHADOW_NODE_ALREADY_RUNNING')
    models = {}
    for kind, path in (('dl', dl_manifest), ('rl', rl_manifest)):
        if not path:
            models[kind] = {'state': 'MODEL_BLOCKED', 'reason': 'NO_COMPATIBLE_PRETRAINED_MANIFEST'}
            continue
        try:
            from .models import load_manifest
            spec = load_manifest(path)  # Live validation: TEST_ONLY always rejected.
            if spec.metadata['kind'] != kind: raise ValueError('MANIFEST_KIND_MISMATCH')
            models[kind] = {'state': 'VERIFIED_ARTIFACT', 'sha256': spec.metadata['sha256']}
        except (ValueError, OSError, ImportError) as error:
            models[kind] = {'state': 'MODEL_BLOCKED', 'reason': str(error)[:240]}
    return {'software_ready': not failures, 'ready_shadow': False,
            'readiness_reason': 'SENSOR_TF_RUNTIME_EVIDENCE_REQUIRED', 'blockers': failures,
            'dependencies': deps, 'resources': resources, 'dashboard_ownership': ownership,
            'active_ai_processes': processes, 'models': models, 'motion_permission': False,
            'budget': {'cpu_threads_per_worker': 1, 'available_ram_min_mib': 256,
                       'temperature_max_exclusive_c': 80, 'inflight_per_worker': 1,
                       'provisional_inference_deadline_ms': 80}}


def health(state_path=DEFAULT_STATE):
    record = _read_record(Path(state_path))
    process = {'alive': bool(record and _owned(record)), 'ownership_verified': bool(record and _owned(record))}
    if record: process['pid'] = record.get('pid')
    return {'owned_process': process, 'resources': host_resources(),
            'dashboard_ownership': dashboard_ownership(), 'motion_permission': False}


def start_owned(state_path=DEFAULT_STATE, duration=30., log_path=None):
    if not 1 <= duration <= 300: raise ValueError('OBSERVER_DURATION_MUST_BE_1_TO_300_SECONDS')
    report = preflight()
    if not report['software_ready']: return {'started': False, 'reason': 'PREFLIGHT_BLOCKED', 'preflight': report}
    command = [sys.executable, '-m', NODE_MODULE, '--ros-args', '-p', 'dashboard_port:=8787',
               '-p', f'run_duration_sec:={float(duration)}']
    child, record = _launch_owned(state_path, command, log_path)
    time.sleep(.2)
    if child.poll() is not None:
        stop_owned(state_path)
        return {'started': False, 'reason': 'OBSERVER_EARLY_EXIT', 'exit_code': child.returncode}
    return {'started': True, 'pid': record['pid'], 'duration_sec': duration,
            'dashboard_url': 'http://127.0.0.1:8787', 'motion_permission': False,
            'readiness': 'UNKNOWN_UNTIL_RUNTIME_SNAPSHOT'}


def percentiles(values):
    import numpy as np
    if not values: raise ValueError('NO_LATENCY_SAMPLES')
    return {f'p{p}_ms': float(np.percentile(values, p)) for p in (50, 95, 99)}


def naive_geometry_risk(points, coverage):
    """Scalar reference for the same measured-point padded-body clearance workload."""
    distance = min((math.hypot(max(abs(float(x))-.09, 0.), max(abs(float(y))-.15, 0.))
                    for x, y in points), default=None)
    state = ('DANGER' if distance is not None and distance < .05 else
             'WARNING' if distance is not None and distance < .20 else
             'UNKNOWN' if coverage < .8 or distance is None else 'LOW_OBSERVED_RISK')
    return {'state': state, 'min_clearance_m': distance}


def _test_fixture(directory, kind):
    """Temporary constant graph, zero trained/random weights; never live acceptable."""
    import numpy as np
    import onnx
    from onnx import helper, TensorProto
    from .models import SCHEMAS, digest, load_manifest
    directory.mkdir()
    schema, normalization, output_schema, shape = SCHEMAS[kind]
    output = np.full((1, 12), .25, np.float32) if kind == 'dl' else np.array([[.04, -.1]], np.float32)
    graph = helper.make_graph([helper.make_node('Constant', [], ['output'],
        value=helper.make_tensor('value', TensorProto.FLOAT, output.shape, output.ravel()))],
        'TEST_ONLY_CONSTANT_NOT_TRAINED', [helper.make_tensor_value_info('observation', TensorProto.FLOAT, shape)],
        [helper.make_tensor_value_info('output', TensorProto.FLOAT, output.shape)])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid('', 17)], ir_version=10)
    artifact = directory/'TEST_ONLY_CONSTANT.onnx'; onnx.save(model, str(artifact))
    manifest = {'manifest_version': 1, 'name': 'TEST_ONLY_CONSTANT', 'version': 'test-1',
        'kind': kind, 'artifact': artifact.name, 'sha256': digest(artifact), 'framework': 'onnx',
        'license': 'MIT', 'weights_license': 'MIT', 'provenance': 'SYNTHETIC_TEST_ONLY',
        'source_url': 'https://example.invalid/test-only', 'test_only': True,
        'compatibility_reviewed': False, 'observation_schema': schema, 'normalization': normalization,
        'input_name': 'observation', 'output_name': 'output', 'output_schema': output_schema,
        'sensor_mounting_verified': False, 'required_sensors': ['scan'] if kind == 'dl' else
            ['scan', 'odom', 'imu', 'plan', 'sonar_left', 'sonar_center', 'sonar_right']}
    path = directory/'manifest.json'; path.write_text(json.dumps(manifest))
    return load_manifest(path, allow_test=True)


def _await_idle(engine):
    while engine.state == 'WARMING':
        reply = engine.poll()
        if reply: raise RuntimeError(reply['reason'])
        time.sleep(.001)
    if engine.state != 'IDLE': raise RuntimeError(engine.reason or 'WORKER_NOT_IDLE')


def _poll_result(engine):
    while True:
        reply = engine.poll()
        if reply is not None: return reply
        time.sleep(.001)


def _bench_model(spec, samples):
    import numpy as np
    from .models import IsolatedInference
    runtime, endtoend, rss, cpu = [], [], [], []
    with IsolatedInference(spec, deadline_sec=.2, startup_deadline=3., max_attempts=3) as engine:
        start = time.perf_counter(); _await_idle(engine)
        startup = (time.perf_counter()-start)*1000
        x = np.zeros(spec.shape, np.float32)
        for _ in range(samples):
            begin = time.perf_counter(); result = engine.infer(x, timeout=4.)
            elapsed = (time.perf_counter()-begin)*1000
            if not result.get('valid'): raise RuntimeError(result.get('reason', 'INFERENCE_FAILED'))
            runtime.append(result['latency_ms']); endtoend.append(elapsed)
            identity = process_identity(engine.process.pid)
            if identity: cpu.append(identity['cpu_sec'])
            status = (Path('/proc')/str(engine.process.pid)/'status').read_text()
            rss.append(int(next(l.split()[1] for l in status.splitlines() if l.startswith('VmRSS:')))/1024)
        accepted = engine.submit(x); rejected = not engine.submit(x)
        queued = _poll_result(engine)
        if not accepted or not rejected or not queued.get('valid'): raise RuntimeError('BACKPRESSURE_FAILURE')
        engine.process.kill(); engine.process.join(1.)
        crashed = _poll_result(engine)
        crash_recovery = engine.infer(x, timeout=4.)
        engine.deadline = .02; engine.submit(x); time.sleep(.03)
        expired = engine.poll()
        engine.deadline = .2
        timeout_recovery = engine.infer(x, timeout=4.)
        if crashed.get('valid') or expired.get('valid') or not crash_recovery.get('valid') or not timeout_recovery.get('valid'):
            raise RuntimeError('ISOLATION_OR_RECOVERY_FAILED')
    return {'provider': 'CPUExecutionProvider', 'threads': 1, 'trained': False,
            'artifact': 'TEMPORARY_TEST_ONLY_CONSTANT', 'sha256': spec.metadata['sha256'],
            'startup_load_warmup_ms': startup, 'runtime': percentiles(runtime),
            'end_to_end': percentiles(endtoend), 'raw_runtime_ms': runtime, 'raw_end_to_end_ms': endtoend,
            'successful_inferences': len(runtime), 'worker_peak_sampled_rss_mib': max(rss),
            'worker_cpu_sec_after_startup_and_samples': max(cpu, default=0),
            'queue': {'max_inflight': 1, 'second_submission_rejected': rejected},
            'crash': {'result_withheld': not crashed['valid'], 'reason': crashed['reason'],
                      'recovered': crash_recovery['valid']},
            'timeout': {'result_withheld': not expired['valid'], 'reason': expired['reason'],
                        'recovered': timeout_recovery['valid']}}


@contextmanager
def _bounded_benchmark(seconds):
    if threading.current_thread() is not threading.main_thread():
        raise ValueError('BENCHMARK_REQUIRES_MAIN_THREAD_FOR_HARD_TIMEOUT')
    def timeout(_signal, _frame): raise TimeoutError('BENCHMARK_WALL_TIME_LIMIT')
    previous = signal.getsignal(signal.SIGALRM)
    signal.signal(signal.SIGALRM, timeout)
    previous_timer = signal.setitimer(signal.ITIMER_REAL, seconds)
    if previous_timer[0]:
        signal.setitimer(signal.ITIMER_REAL, *previous_timer)
        signal.signal(signal.SIGALRM, previous)
        raise ValueError('EXISTING_PROCESS_ALARM_REFUSED')
    try: yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def benchmark(samples=120, beams=1080, inference_samples=24, max_seconds=30.):
    if (not 1 <= samples <= 1000 or not 1 <= beams <= 8192 or
            not 1 <= inference_samples <= 200 or not 5 <= max_seconds <= 30):
        raise ValueError('INVALID_BENCHMARK_BOUNDS')
    os.environ.update(THREAD_ENV)
    began = time.monotonic(); before = host_resources()
    usage_before = resource.getrusage(resource.RUSAGE_SELF)
    children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with _bounded_benchmark(max_seconds):
        import numpy as np
        from .geometry import scan_features, geometry_risk
        # Deterministic synthetic LiDAR fixture: no bag/live/ground-truth claim.
        rr = (1.5+.2*np.sin(np.arange(beams, dtype=np.float32)*.03)).astype(np.float32)
        rr[::19] = np.inf
        scan = scan_features(rr, -math.pi, 2*math.pi/beams, .05, 8., math.pi)
        points, coverage = scan['points'], scan['coverage']
        naive, vectorized = [], []
        agrees = True
        for _ in range(samples):
            begin = time.perf_counter(); scalar = naive_geometry_risk(points, coverage)
            naive.append((time.perf_counter()-begin)*1000)
            begin = time.perf_counter(); vector = geometry_risk(points, coverage)
            vectorized.append((time.perf_counter()-begin)*1000)
            agrees &= (scalar['state'] == vector['state'] and
                       math.isclose(scalar['min_clearance_m'], vector['min_clearance_m'], abs_tol=1e-9))
        if not agrees: raise RuntimeError('GEOMETRY_WORKLOAD_RESULTS_DIFFER')
        with tempfile.TemporaryDirectory(prefix='totet-hybrid-TEST_ONLY-') as temporary:
            models = {kind: _bench_model(_test_fixture(Path(temporary)/kind, kind), inference_samples)
                      for kind in ('dl', 'rl')}
        after = host_resources()
        usage_after = resource.getrusage(resource.RUSAGE_SELF)
        children_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    elapsed = time.monotonic()-began
    cpu = sum([usage_after.ru_utime-usage_before.ru_utime, usage_after.ru_stime-usage_before.ru_stime,
               children_after.ru_utime-children_before.ru_utime, children_after.ru_stime-children_before.ru_stime])
    return {'provenance': 'SYNTHETIC_TEST_ONLY', 'motion_permission': False,
            'model_quality': 'NOT_EVALUATED', 'navigation_improvement': 'NOT_TESTED',
            'real_time_certificate': False, 'elapsed_sec': elapsed, 'max_seconds': max_seconds,
            'temporary_artifacts_removed': not Path(temporary).exists(), 'models': models,
            'geometry': {'workload': 'padded-body point clearance (scan transform excluded from timings)',
                         'beams': beams, 'valid_points': len(points), 'samples': samples,
                         'identical_workload': True, 'results_agree': bool(agrees),
                         'naive': percentiles(naive), 'vectorized': percentiles(vectorized),
                         'raw_naive_ms': naive, 'raw_vectorized_ms': vectorized,
                         'p50_speedup': float(np.median(naive)/np.median(vectorized))},
            'resources': {'before': before, 'after': after, 'cpu_sec_parent_plus_reaped_workers': cpu,
                          'average_cpu_percent_of_one_core': cpu/elapsed*100,
                          'reaped_worker_peak_rss_mib': children_after.ru_maxrss/1024,
                          'threads_per_ort_session': 1,
                          'measurement_note': 'RSS peak/sample and 1min host load; no realtime or full thermal peak certificate'}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    check = commands.add_parser('preflight'); check.add_argument('--dl-manifest'); check.add_argument('--rl-manifest')
    bench = commands.add_parser('benchmark')
    bench.add_argument('--samples', type=int, default=120); bench.add_argument('--beams', type=int, default=1080)
    bench.add_argument('--inference-samples', type=int, default=24); bench.add_argument('--max-seconds', type=float, default=30.)
    bench.add_argument('--output', type=Path)
    for name in ('health', 'start', 'stop'):
        command = commands.add_parser(name); command.add_argument('--state', type=Path, default=DEFAULT_STATE)
        if name == 'start':
            command.add_argument('--duration', type=float, default=30.); command.add_argument('--log', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'preflight': result = preflight(args.dl_manifest, args.rl_manifest)
        elif args.command == 'benchmark':
            result = benchmark(args.samples, args.beams, args.inference_samples, args.max_seconds)
            if args.output: args.output.write_text(json.dumps(result, indent=2)+'\n')
        elif args.command == 'health': result = health(args.state)
        elif args.command == 'start': result = start_owned(args.state, args.duration, args.log)
        else: result = stop_owned(args.state)
        print(json.dumps(result, indent=2, allow_nan=False))
        if args.command == 'preflight' and not result['software_ready']: return 2
        if args.command == 'start' and not result['started']: return 2
        if args.command == 'stop' and result['reason'] == 'OWNERSHIP_MISMATCH': return 2
        return 0
    except (ValueError, RuntimeError, OSError, TimeoutError) as error:
        print(json.dumps({'error': str(error), 'motion_permission': False})); return 2




_RESOURCE_PREVIOUS = None
_RESOURCE_LOCK = threading.Lock()


def resource_snapshot():
    """Host CPU delta, system RAM usage and this observer RSS; unavailable stays null."""
    global _RESOURCE_PREVIOUS
    counters = [int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
    total, idle = sum(counters), counters[3]+counters[4]
    with _RESOURCE_LOCK:
        previous = _RESOURCE_PREVIOUS
        _RESOURCE_PREVIOUS = (total, idle)
    cpu = None
    if previous and total > previous[0]:
        cpu = 100.*(1.-(idle-previous[1])/(total-previous[0]))
    mem = {line.split(':')[0]: int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()}
    rss = next(int(line.split()[1])/1024 for line in Path('/proc/self/status').read_text().splitlines() if line.startswith('VmRSS:'))
    try: temperature = float(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
    except (OSError,ValueError): temperature = None
    return {'cpu_percent':cpu,'ram_mb':rss,'ram_percent':100.*(1.-mem['MemAvailable']/mem['MemTotal']),
            'system_ram_used_mb':(mem['MemTotal']-mem['MemAvailable'])/1024,
            'temperature_c':temperature,'cpu_scope':'HOST_DELTA','ram_scope':'OBSERVER_RSS_MIB'}


if __name__ == '__main__':
    raise SystemExit(main())
