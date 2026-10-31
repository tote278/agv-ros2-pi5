import importlib
import importlib.util
import json
import hashlib
import time
from pathlib import Path
import numpy as np
import pytest


def core():
    assert importlib.util.find_spec('totet_hybrid_ai.models'), 'Model subsystem not implemented'
    return importlib.import_module('totet_hybrid_ai.models')


def fixture(tmp_path, kind='dl'):
    import onnx
    from onnx import helper, TensorProto
    shape = [1, 2, 144] if kind == 'dl' else [1, 296]
    output = np.full((1, 12), .25, np.float32) if kind == 'dl' else np.array([[.04, -.1]], np.float32)
    graph = helper.make_graph([helper.make_node('Constant', [], ['output'],
        value=helper.make_tensor('value', TensorProto.FLOAT, output.shape, output.ravel()))],
        'TEST_ONLY_CONSTANT_NOT_TRAINED', [helper.make_tensor_value_info('observation', TensorProto.FLOAT, shape)],
        [helper.make_tensor_value_info('output', TensorProto.FLOAT, list(output.shape))])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid('', 17)], ir_version=10)
    path = tmp_path/'model.onnx'; onnx.save(model, str(path))
    manifest = dict(manifest_version=1, name='TEST_ONLY_CONSTANT', version='test-1', kind=kind,
        artifact='model.onnx', sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        framework='onnx', license='MIT', weights_license='MIT', provenance='SYNTHETIC_TEST_ONLY',
        source_url='https://example.invalid/test-only', test_only=True, compatibility_reviewed=False,
        observation_schema='totet.scan.v1' if kind == 'dl' else 'totet.context.v1',
        normalization='range_m_div_4_mask_v1' if kind == 'dl' else
            'scan_mask288_vw_goal_sonar_gyro_v1',
        input_name='observation', output_name='output',
        output_schema='sector_scores.v1' if kind == 'dl' else 'totet.action.si.v1',
        sensor_mounting_verified=False, required_sensors=['scan'] if kind=='dl' else
            ['scan','odom','imu','plan','sonar_left','sonar_center','sonar_right'])
    file = tmp_path/'manifest.json'; file.write_text(json.dumps(manifest))
    return file, manifest


@pytest.mark.parametrize('field,value', [('sha256','0'*64),('observation_schema','legacy.80'),
    ('normalization','range_mm'),('framework','pickle'),('weights_license','UNKNOWN'),
    ('artifact','../model.onnx'),('output_schema','cmd_vel'),('kind','image'),('manifest_version',2)])
def test_incompatible_manifest_rejected(tmp_path, field, value):
    m=core(); file, value0=fixture(tmp_path); value0[field]=value;file.write_text(json.dumps(value0))
    with pytest.raises(ValueError): m.load_manifest(file, allow_test=True)


def test_live_rejects_test_weights(tmp_path):
    m=core(); file,_=fixture(tmp_path)
    with pytest.raises(ValueError, match='TEST_ONLY'): m.load_manifest(file)


def test_empty_manifest_means_blocked_not_random_model():
    assert core().model_state(None)['state'] == 'MODEL_BLOCKED'


@pytest.mark.parametrize('kind,shape', [('dl',(1,2,144)),('rl',(1,296))])
def test_actual_cpu_onnx_fixture(tmp_path,kind,shape):
    m=core(); file,_=fixture(tmp_path,kind);spec=m.load_manifest(file,allow_test=True)
    with m.IsolatedInference(spec, deadline_sec=.2) as engine:
        result=engine.infer(np.zeros(shape,np.float32), timeout=12)
        assert result['valid'] is True
        assert result['provenance']=='SYNTHETIC_TEST_ONLY'
        assert result['motion_permission'] is False
        assert result['latency_ms']>=0
        assert len(result['output']) == (12 if kind=='dl' else 2)


@pytest.mark.parametrize('values', [[.101,0],[-.081,0],[0,.301],[float('nan'),0],[0,float('inf')]])
def test_rl_actions_outside_bounds_rejected(values):
    with pytest.raises(ValueError): core().validate_output('rl',np.array([values],np.float32))


def test_dl_scores_not_calibrated_probability():
    assert core().validate_output('dl',np.full((1,12),.25,np.float32)) == [.25]*12
    with pytest.raises(ValueError): core().validate_output('dl',np.full((1,12),1.1,np.float32))


def test_wrong_normalization_input_rejected(tmp_path):
    m=core(); file,_=fixture(tmp_path);spec=m.load_manifest(file,allow_test=True)
    with pytest.raises(ValueError): m.validate_input(spec,np.ones((1,2,144),np.float32)*1000)
    x=np.zeros((1,2,144),np.float32);x[0,0,0]=.3
    with pytest.raises(ValueError): m.validate_input(spec,x)  # value present under unknown mask


def test_deadline_failure_has_no_result_and_worker_is_reaped(tmp_path):
    m=core();file,_=fixture(tmp_path);spec=m.load_manifest(file,allow_test=True)
    engine=m.IsolatedInference(spec, deadline_sec=.1, startup_deadline=.001)
    engine.start();time.sleep(.02);result=engine.poll()
    assert result['valid'] is False and 'TIMEOUT' in result['reason']
    assert not engine.alive
    engine.close()


@pytest.mark.parametrize('values', [[.1,.3],[-.08,-.3]])
def test_float32_exact_action_endpoints_accepted(values):
    assert core().validate_output('rl',np.array([values],np.float32)) == pytest.approx(values)


def test_worker_crash_recovery_and_no_busy_backlog(tmp_path):
    m=core();file,_=fixture(tmp_path);spec=m.load_manifest(file,allow_test=True)
    with m.IsolatedInference(spec,deadline_sec=.2) as engine:
        assert engine.infer(np.zeros(spec.shape,np.float32))['valid']
        assert engine.submit(np.zeros(spec.shape,np.float32))
        assert not engine.submit(np.zeros(spec.shape,np.float32))
        engine.process.kill();engine.process.join(1)
        result=None
        for _ in range(20):
            result=engine.poll()
            if result: break
            time.sleep(.01)
        assert not result['valid']
        assert engine.infer(np.zeros(spec.shape,np.float32))['valid']


def test_expired_busy_result_discarded_before_pipe_read(tmp_path):
    m=core();file,_=fixture(tmp_path);spec=m.load_manifest(file,allow_test=True)
    with m.IsolatedInference(spec,deadline_sec=.02) as engine:
        assert engine.infer(np.zeros(spec.shape,np.float32))['valid']
        engine.submit(np.zeros(spec.shape,np.float32));time.sleep(.03)
        r=engine.poll()
        assert not r['valid'] and r['reason']=='INFERENCE_TIMEOUT'
        assert not engine.alive


@pytest.mark.parametrize('kind,shape',[('dl',(1,12)),('rl',(1,2))])
def test_nonfloat_output_schema_rejected(kind,shape):
    with pytest.raises(ValueError):core().validate_output(kind,np.zeros(shape,np.int32))
