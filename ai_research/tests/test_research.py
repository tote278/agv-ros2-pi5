"""Offline-only regression; no ROS process, network, serial or motor commands."""
import ast
import math
from pathlib import Path
import subprocess
import sys
import numpy as np
import pytest
from ai_research.data import preprocess, session_split
from ai_research.env import TotetEnv, reactive_baseline, HALF_X, HALF_Y
from ai_research.common import BINS, SECTORS


@pytest.mark.parametrize('bad',[float('nan'),float('inf'),0.,-1.])
def test_invalid_scan_unknown_not_clear(bad):
    x,y,q=preprocess([bad]*720,-math.pi,2*math.pi/720,.01,4.)
    assert q['valid_fraction']==0 and (x[1]==0).all() and (y==-1).all()


@pytest.mark.parametrize('yaw',[0.,math.pi/2,-math.pi/2,math.pi,-math.pi])
def test_extrinsic_angle_exactly_once(yaw):
    r=np.ones(720)*2
    r[360]=.1  # laser0
    x,y,_=preprocess(r,-math.pi,2*math.pi/720,.01,4.,yaw)
    index=int(math.floor(((yaw+math.pi)%(2*math.pi))/(2*math.pi)*BINS))
    assert x[0,index]==pytest.approx(.1/4)
    assert y[index//(BINS//SECTORS)]==1


@pytest.mark.parametrize('amin,inc,rmin,rmax',[(float('nan'),.01,.01,4),(0,0,.01,4),(0,.01,-1,4),(0,.01,4,1)])
def test_metadata_rejected(amin,inc,rmin,rmax):
    with pytest.raises(ValueError):
        preprocess(np.ones(720),amin,inc,rmin,rmax)


def test_session_split_not_adjacent_frame():
    s=['a']*100+['b']*100+['c']*100+['d']*100
    mapping=session_split(s)
    assert set(mapping.values())=={'train','validation','test'}
    assert mapping==session_split(s)
    with pytest.raises(ValueError):
        session_split(['real1','real2'])


def test_partial_gap_not_fabricated_clear():
    r=np.ones(720)
    r[0:70]=np.nan
    _,y,_=preprocess(r,-math.pi,2*math.pi/720,.01,4.)
    assert (y<0).any()


def test_env_gym_api():
    from gymnasium.utils.env_checker import check_env
    check_env(TotetEnv(),skip_render_check=True)


def test_seed_repeatable():
    e1,e2=TotetEnv(),TotetEnv()
    a,b=e1.reset(seed=71)[0],e2.reset(seed=71)[0]
    np.testing.assert_array_equal(a,b)
    for action in [[1,.1],[.5,-.3],[0,0]]:
        aa,ra,ta,xa,ia=e1.step(action)
        bb,rb,tb,xb,ib=e2.step(action)
        np.testing.assert_array_equal(aa,bb)
        assert (ra,ta,xa,ia)==(rb,tb,xb,ib)


@pytest.mark.parametrize('action',[[-2,-2],[-1,1],[0,0],[1,-1],[2,2]])
def test_velocity_limits(action):
    env=TotetEnv();env.reset(seed=1,options={'scene':'open'})
    info=env.step(action)[-1]
    assert -.0800001<=info['linear_mps']<=.1000001
    assert abs(info['angular_radps'])<=.3000001


def test_forward_body_projection():
    env=TotetEnv();env.reset(seed=4,options={'scene':'open'})
    p=env.pose.copy()
    env.step([1,0])
    forward=(env.pose[:2]-p[:2])@np.array([math.cos(p[2]),math.sin(p[2])])
    assert forward==pytest.approx(.02)


def test_rectangular_collision_not_visual_point():
    env=TotetEnv();env.reset(seed=2,options={'scene':'open'})
    env.pose[:]=0
    env.obstacles=[(0,HALF_Y+.01,.02,False)]
    assert env.collision()
    env.obstacles=[(HALF_X+.03,0,.01,False)]
    assert not env.collision()


def test_low_obstacle_sonar_only_simulation():
    env=TotetEnv();env.reset(seed=2,options={'scene':'open'})
    env.pose[:]=0
    env.obstacles=[(.22,0,.03,True)]
    lidar=env.rays(np.array([0]))[0]
    assert lidar>1. and env.sonar()[1]<.2


@pytest.mark.parametrize('action',[[float('nan'),0],[1],[float('inf'),0]])
def test_bad_action_rejected(action):
    env=TotetEnv();env.reset(seed=3)
    with pytest.raises(ValueError):
        env.step(action)


def test_timeout_and_terminal_need_reset():
    env=TotetEnv(max_steps=1);env.reset(seed=3)
    assert env.step([0,0])[3]
    with pytest.raises(RuntimeError):
        env.step([0,0])


def test_baseline_action_valid():
    e=TotetEnv();e.reset(seed=1)
    assert e.action_space.contains(reactive_baseline(e))


def test_shadow_no_actuator_api():
    source=(Path(__file__).resolve().parents[1]/'shadow.py').read_text()
    tree=ast.parse(source)
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
    pubs=[n for n in calls if n.func.attr=='create_publisher']
    assert len(pubs)==1 and pubs[0].args[1].value.startswith('/ai/')
    assert not any(n.func.attr in {'create_client','send_goal_async','create_service'} for n in calls)
    # Default invocation exits BEFORE importing rclpy or constructing a node.
    result=subprocess.run([sys.executable,'-m','ai_research.shadow','--model-run','missing'],capture_output=True,text=True)
    assert result.returncode!=0 and 'explicit operator approval required' in result.stderr


@pytest.fixture(scope='module')
def inference(tmp_path_factory):
    import torch
    from ai_research.dl import RiskCNN,export_and_benchmark
    from ai_research.common import registry,save_json
    from ai_research.inference import RiskInference
    torch.set_num_threads(1)
    path=tmp_path_factory.mktemp('model')
    m=RiskCNN().eval()
    export_and_benchmark(m,path)
    save_json(path/'metrics.json',{'fixture':True})
    registry(path,'TOTET-DL-V1',[path/'model.onnx',path/'metrics.json'],{'source':'TEST_FIXTURE','threshold':.5})
    return RiskInference(path)


@pytest.mark.parametrize('age',[.51,-.1,float('nan')])
def test_stale_inference_unknown(inference,age):
    r=inference.features(np.ones((2,BINS),np.float32),age_sec=age)
    assert r['state']=='UNKNOWN' and r['risk_score'] is None and r['motion_permission'] is False


def test_frame_unknown(inference):
    r=inference.features(np.ones((2,BINS),np.float32),frame_verified=False)
    assert r['state']=='UNKNOWN'


def test_missing_returns_unknown(inference):
    x=np.ones((2,BINS),np.float32);x[1]=0
    assert inference.features(x)['state']=='UNKNOWN'


def test_known_output_not_permission(inference):
    r=inference.features(np.ones((2,BINS),np.float32))
    assert len(r['sectors'])==12 and r['motion_permission'] is False
    assert 'UNCALIBRATED' in r['confidence_kind']


def test_metrics_no_positives_not_fake_recall():
    from ai_research.dl import metrics
    m=metrics(np.zeros((2,12)),np.zeros((2,12)),.5)
    assert m['recall'] is None and m['false_negative_rate'] is None
