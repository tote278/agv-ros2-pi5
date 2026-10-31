import importlib
import importlib.util
import numpy as np
import pytest


def module():
    assert importlib.util.find_spec('totet_hybrid_ai.observations'), 'RL context adapter missing'
    return importlib.import_module('totet_hybrid_ai.observations')


def test_rl_observation_requires_complete_fresh_verified_inputs():
    m=module();features=np.zeros((2,144),np.float32);features[:,0]=[.5,1]
    samples={'odom':{'vx':.05,'wz':.15},'plan':{'x':2,'y':-2},'imu':{'gyro_z':.15},
        **{'sonar_'+k:{'distance_m':2} for k in ('left','center','right')}}
    health={k:{'valid':True,'header_age_sec':.1} for k in samples}
    x=m.rl_observation(features,samples,health)
    assert x.shape==(1,296) and x.dtype==np.float32
    assert x[0,288:].tolist()==pytest.approx([.5,.5,.5,-.5,.5,.5,.5,.5])
    health['sonar_left']['valid']=False
    with pytest.raises(ValueError):m.rl_observation(features,samples,health)


def test_rl_no_clipping_to_hide_out_of_schema():
    m=module();samples={'odom':{'vx':1,'wz':0},'plan':{'x':0,'y':0},'imu':{'gyro_z':0},
        **{'sonar_'+k:{'distance_m':1} for k in ('left','center','right')}}
    health={k:{'valid':True,'header_age_sec':.1} for k in samples}
    with pytest.raises(ValueError):m.rl_observation(np.zeros((2,144),np.float32),samples,health)


def test_inference_keeps_input_age_and_discards_superseded_jobs(tmp_path):
    from test_models import fixture
    from totet_hybrid_ai.models import load_manifest
    m=module();file,_=fixture(tmp_path);spec=load_manifest(file,allow_test=True)
    runner=m.ModelRunner({'dl':spec},deadline=.2)
    try:
        import time
        runner.offer('dl',np.zeros(spec.shape,np.float32),time.monotonic(),123.)
        end=time.monotonic()+10
        result=None
        while time.monotonic()<end:
            result=runner.results().get('dl',{})
            if result.get('valid'):break
            time.sleep(.01)
        assert result['valid'] and result['input_stamp_sec']==123.
        assert result['input_received_mono']<=result['received_mono']
    finally:runner.close()


def test_model_health_gates_expire_optional_inputs_even_without_new_scan():
    m=module()
    requirements={'dl':['scan'],'rl':['scan','odom','imu','plan','sonar_left','sonar_center','sonar_right']}
    health={k:{'valid':True,'header_age_sec':.1} for k in requirements['rl']}
    results={k:{'valid':True,'output':[.04,0],'received_mono':10} for k in ('dl','rl')}
    health['imu']['valid']=False
    gated=m.gate_model_inputs(results,requirements,health)
    assert gated['dl']['valid'] and not gated['rl']['valid'] and gated['rl']['output'] is None
    assert 'imu' in gated['rl']['reason']


def test_rl_observation_scan_and_aux_timestamps_must_align():
    m=module();samples={'odom':{'vx':.01,'wz':0},'plan':{'x':0,'y':0},'imu':{'gyro_z':0},
        **{'sonar_'+k:{'distance_m':1} for k in ('left','center','right')}}
    health={k:{'valid':True,'header_age_sec':.4} for k in samples}
    health['scan']={'valid':True,'header_age_sec':.01}
    with pytest.raises(ValueError):m.rl_observation(np.zeros((2,144),np.float32),samples,health)
