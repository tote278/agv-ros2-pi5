"""Verified optional ONNX models in a bounded, killable CPU worker process."""
from collections import deque
from dataclasses import dataclass
import hashlib
import json
import multiprocessing as mp
import resource
from pathlib import Path
import time
import numpy as np

SCHEMAS = {'dl': ('totet.scan.v1', 'range_m_div_4_mask_v1', 'sector_scores.v1', (1, 2, 144)),
           'rl': ('totet.context.v1', 'scan_mask288_vw_goal_sonar_gyro_v1', 'totet.action.si.v1', (1, 296))}
LICENSES = {'MIT', 'BSD-3-Clause', 'Apache-2.0', 'GPL-3.0-only', 'GPL-3.0-or-later'}


@dataclass(frozen=True)
class ModelSpec:
    path: str
    metadata: dict
    shape: tuple


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for part in iter(lambda: stream.read(1024*1024), b''): h.update(part)
    return h.hexdigest()


def load_manifest(path, allow_test=False):
    path = Path(path).resolve()
    if path.stat().st_size > 65536: raise ValueError('MANIFEST_TOO_LARGE')
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or data.get('manifest_version') != 1:
        raise ValueError('MANIFEST_VERSION_MISMATCH')
    kind = data.get('kind')
    if kind not in SCHEMAS or data.get('framework') != 'onnx': raise ValueError('UNSUPPORTED_MODEL')
    schema, normalization, output, shape = SCHEMAS[kind]
    if (data.get('observation_schema') != schema or data.get('normalization') != normalization
            or data.get('output_schema') != output): raise ValueError('SCHEMA_OR_NORMALIZATION_MISMATCH')
    if data.get('license') not in LICENSES or data.get('weights_license') not in LICENSES:
        raise ValueError('UNVERIFIED_CODE_OR_WEIGHTS_LICENSE')
    for key in ('name', 'version', 'input_name', 'output_name', 'source_url'):
        if not isinstance(data.get(key), str) or not 0 < len(data[key]) <= 256:
            raise ValueError('MISSING_MODEL_PROVENANCE')
    if not data['source_url'].startswith('https://'): raise ValueError('UNVERIFIED_SOURCE')
    test = data.get('test_only') is True or data.get('provenance') == 'SYNTHETIC_TEST_ONLY'
    if test and not allow_test: raise ValueError('TEST_ONLY_MODEL_REJECTED_ON_LIVE')
    if not test and (data.get('compatibility_reviewed') is not True or
        data.get('provenance') not in ('PRETRAINED_VERIFIED', 'OPERATOR_REVIEWED_RESEARCH')):
        raise ValueError('MODEL_COMPATIBILITY_NOT_REVIEWED')
    if 'V2.2' in data['name'] or 'V2.3' in data['name'] or data.get('purpose') == 'TECHNICAL_SMOKE':
        raise ValueError('UNQUALIFIED_HISTORICAL_POLICY')
    requirements = data.get('required_sensors')
    minimum = {'scan'} if kind == 'dl' else {'scan', 'odom', 'imu', 'plan',
                                              'sonar_left', 'sonar_center', 'sonar_right'}
    if not isinstance(requirements, list) or set(requirements) != minimum:
        raise ValueError('SENSOR_REQUIREMENTS_MISMATCH')
    if kind == 'rl' and not test and data.get('sensor_mounting_verified') is not True:
        raise ValueError('RL_SENSOR_GEOMETRY_UNVERIFIED')
    artifact = data.get('artifact')
    if not isinstance(artifact, str) or Path(artifact).name != artifact or not artifact.endswith('.onnx'):
        raise ValueError('INVALID_ARTIFACT_PATH')
    model = (path.parent/artifact).resolve()
    if model.parent != path.parent or not model.is_file() or model.stat().st_size > 32*1024*1024:
        raise ValueError('ARTIFACT_OUTSIDE_REGISTRY_OR_TOO_LARGE')
    if digest(model) != data.get('sha256'): raise ValueError('MODEL_SHA_MISMATCH')
    import onnx
    raw = model.read_bytes()
    if hashlib.sha256(raw).hexdigest() != data['sha256']:
        raise ValueError('MODEL_CHANGED_AFTER_REVIEW')
    proto = onnx.load_model_from_string(raw)
    reject_external_tensors(proto)
    onnx.checker.check_model(proto)
    return ModelSpec(str(model), data, shape)


def reject_external_tensors(message):
    """Walk ALL populated protobuf messages, including sparse/functions/training."""
    import onnx
    if isinstance(message, onnx.TensorProto) and (message.external_data or
            message.data_location == onnx.TensorProto.EXTERNAL):
        raise ValueError('EXTERNAL_WEIGHTS_NOT_VERIFIED')
    for field, value in message.ListFields():
        if field.type == field.TYPE_MESSAGE:
            if field.is_repeated:
                for child in value: reject_external_tensors(child)
            else: reject_external_tensors(value)


def verified_model_bytes(spec):
    with open(spec.path, 'rb') as stream: raw = stream.read(32*1024*1024+1)
    if len(raw) > 32*1024*1024 or hashlib.sha256(raw).hexdigest() != spec.metadata['sha256']:
        raise ValueError('MODEL_CHANGED_AFTER_REVIEW')
    import onnx
    proto = onnx.load_model_from_string(raw)
    reject_external_tensors(proto)
    onnx.checker.check_model(proto)
    return raw


def apply_worker_limits(memory_limit_mib=768):
    """Hard address-space limit, installed inside the child before ORT allocation."""
    if isinstance(memory_limit_mib, bool) or not isinstance(memory_limit_mib, int) or not 128 <= memory_limit_mib <= 1024:
        raise ValueError('INVALID_WORKER_MEMORY_BUDGET')
    cap = memory_limit_mib*1024*1024
    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    if hard != resource.RLIM_INFINITY: cap = min(cap, hard)
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    return cap


def model_state(spec):
    return {'state': 'VERIFIED_ARTIFACT' if spec else 'MODEL_BLOCKED',
            'reason': '' if spec else 'NO_COMPATIBLE_PRETRAINED_MANIFEST',
            'valid': False, 'motion_permission': False}


def validate_input(spec, value):
    x = np.asarray(value)
    if x.shape != spec.shape or x.dtype != np.float32 or not np.isfinite(x).all():
        raise ValueError('INVALID_OBSERVATION_SHAPE_TYPE_OR_FINITE')
    if spec.metadata['kind'] == 'dl': ranges, mask = x[0, 0], x[0, 1]
    else: ranges, mask = x[0, :144], x[0, 144:288]
    if ((ranges < 0).any() or (ranges > 1).any() or
        not np.isin(mask, [0., 1.]).all() or np.any(ranges[mask == 0] != 0)):
        raise ValueError('INVALID_RANGE_NORMALIZATION_OR_MASK')
    if spec.metadata['kind'] == 'rl' and (np.abs(x[0, 288:]) > 1).any():
        raise ValueError('INVALID_AUXILIARY_NORMALIZATION')
    return x


def validate_output(kind, output):
    x = np.asarray(output)
    expected = (1, 12) if kind == 'dl' else (1, 2)
    if x.shape != expected or x.dtype != np.float32 or not np.isfinite(x).all(): raise ValueError('INVALID_MODEL_OUTPUT')
    if kind == 'dl' and ((x < 0).any() or (x > 1).any()): raise ValueError('INVALID_SECTOR_SCORE')
    if kind == 'rl':
        # Compare at the model tensor precision; convert accepted boundary values
        # back to exact SI limits to avoid float32 rounding beyond the limit.
        lower = np.array([-.08, -.30], dtype=x.dtype)
        upper = np.array([.10, .30], dtype=x.dtype)
        if (x[0] < lower).any() or (x[0] > upper).any():
            raise ValueError('ACTION_OUTSIDE_TOTET_SI_LIMITS')
        return [min(.10, max(-.08, float(x[0, 0]))), min(.30, max(-.30, float(x[0, 1])))]
    return x[0].tolist()


def _worker(connection, spec, memory_limit_mib=768):
    try:
        cap = apply_worker_limits(memory_limit_mib)
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        # Recheck immediately before runtime loading, not only at parent setup.
        raw = verified_model_bytes(spec)
        session = ort.InferenceSession(raw, sess_options=options, providers=['CPUExecutionProvider'])
        inputs, outputs = session.get_inputs(), session.get_outputs()
        if (len(inputs) != 1 or len(outputs) != 1 or tuple(inputs[0].shape) != spec.shape
            or inputs[0].type != 'tensor(float)' or inputs[0].name != spec.metadata['input_name']
            or outputs[0].name != spec.metadata['output_name']):
            raise ValueError('ONNX_RUNTIME_SCHEMA_MISMATCH')
        initial = np.zeros(spec.shape, dtype=np.float32)
        warm = session.run([spec.metadata['output_name']], {spec.metadata['input_name']: initial})[0]
        validate_output(spec.metadata['kind'], warm)
        connection.send({'type': 'READY', 'runtime': ort.__version__, 'provider': 'CPUExecutionProvider', 'memory_limit_bytes': cap})
        while True:
            request = connection.recv()
            if request is None: break
            request_id, x = request
            start = time.perf_counter()
            validate_input(spec, x)
            output = session.run([spec.metadata['output_name']], {spec.metadata['input_name']: x})[0]
            values = validate_output(spec.metadata['kind'], output)
            connection.send({'type': 'RESULT', 'request_id': request_id, 'valid': True,
                             'output': values, 'latency_ms': (time.perf_counter()-start)*1000})
    except (EOFError, BrokenPipeError): pass
    except Exception as error:
        try: connection.send({'type': 'ERROR', 'reason': str(error)[:400]})
        except (OSError, EOFError): pass
    finally: connection.close()


class IsolatedInference:
    def __init__(self, spec, deadline_sec=.08, startup_deadline=10., max_attempts=3, memory_limit_mib=768):
        if not .001 <= deadline_sec <= 2 or not .001 <= startup_deadline <= 30:
            raise ValueError('INVALID_MODEL_DEADLINE')
        if isinstance(memory_limit_mib, bool) or not isinstance(memory_limit_mib, int) or not 128 <= memory_limit_mib <= 1024:
            raise ValueError('INVALID_WORKER_MEMORY_BUDGET')
        self.memory_limit_mib = memory_limit_mib
        self.runtime_info = {}
        self.spec, self.deadline, self.startup_deadline = spec, deadline_sec, startup_deadline
        self.max_attempts, self.attempts = max_attempts, 0
        self.process = self.connection = None
        self.state, self.reason = 'UNLOADED', ''
        self.started = self.sent = self.failed_at = 0.
        self.sequence = 0
        self.latencies = deque(maxlen=300)

    @property
    def alive(self): return self.process is not None and self.process.is_alive()

    def start(self):
        if self.alive: return False
        if self.attempts >= self.max_attempts:
            self.state, self.reason = 'MODEL_BLOCKED', 'RECOVERY_BUDGET_EXHAUSTED'; return False
        self.close()
        ctx = mp.get_context('spawn'); parent, child = ctx.Pipe()
        self.process = ctx.Process(target=_worker, args=(child, self.spec, self.memory_limit_mib), daemon=True)
        self.connection = parent; self.process.start(); child.close()
        self.attempts += 1; self.started = time.monotonic(); self.state = 'WARMING'
        return True

    def submit(self, array):
        if self.state != 'IDLE': return False
        array = validate_input(self.spec, array)
        self.sequence += 1; self.connection.send((self.sequence, array))
        self.sent = time.monotonic(); self.state = 'BUSY'; return True

    def failure(self, reason):
        self.close(); self.state, self.reason = 'ERROR', reason
        self.failed_at = time.monotonic()
        return {'valid': False, 'reason': reason, 'motion_permission': False,
                'received_mono': self.failed_at, 'provenance': self.spec.metadata['provenance']}

    def poll(self):
        now = time.monotonic()
        if self.state == 'WARMING' and now-self.started > self.startup_deadline:
            return self.failure('MODEL_STARTUP_TIMEOUT')
        if self.state == 'BUSY' and now-self.sent > self.deadline:
            return self.failure('INFERENCE_TIMEOUT')
        if self.state not in ('IDLE', 'WARMING', 'BUSY'): return None
        try:
            if self.connection.poll():
                reply = self.connection.recv()
                if reply['type'] == 'ERROR': return self.failure('MODEL_ERROR: '+reply['reason'])
                if reply['type'] == 'READY':
                    self.runtime_info = reply; self.state = 'IDLE'; return None
                if self.state != 'BUSY' or reply.get('request_id') != self.sequence:
                    return self.failure('STALE_WORKER_RESPONSE')
                self.state = 'IDLE'; self.latencies.append(reply['latency_ms'])
                return {**reply, 'received_mono': now, 'frame': 'base_link',
                        'provenance': self.spec.metadata['provenance'],
                        'confidence': None, 'confidence_valid': False, 'motion_permission': False}
            if not self.alive: return self.failure('MODEL_PROCESS_CRASHED')
        except (EOFError, OSError, KeyError) as error: return self.failure('WORKER_TRANSPORT: '+str(error))
        return None

    def infer(self, array, timeout=12):
        """Offline benchmark only; ROS node uses nonblocking submit/poll."""
        if not self.alive: self.start()
        end = time.monotonic()+timeout; submitted = False
        while time.monotonic() < end:
            reply = self.poll()
            if reply is not None: return reply
            if self.state == 'IDLE' and not submitted:
                self.submit(array); submitted = True
            if self.state in ('ERROR', 'MODEL_BLOCKED'):
                return {'valid': False, 'reason': self.reason, 'motion_permission': False}
            time.sleep(.001)
        return self.failure('OFFLINE_CALL_TIMEOUT')

    def close(self):
        if self.process is not None:
            if self.process.is_alive(): self.process.terminate()
            self.process.join(.1)
            if self.process.is_alive(): self.process.kill(); self.process.join(.1)
            if not self.process.is_alive(): self.process.close()
        if self.connection is not None: self.connection.close()
        self.process = self.connection = None

    def __enter__(self): self.start(); return self
    def __exit__(self, *args): self.close()
