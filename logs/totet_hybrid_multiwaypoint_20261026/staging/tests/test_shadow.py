import math,sys,time
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).parents[1]))

def test_85d_matches_original_encoder():
    from hybrid_ai.core import observation,scan_to_rays
    from hybrid_ai.observation import encode
    scan={'ranges':[2.]*360,'angle_min':-math.pi,'angle_increment':2*math.pi/360,'range_min':.05,'range_max':4.}
    ranges,valid=scan_to_rays(scan,(0,0,math.pi),True)
    path=np.array([[0.,0.],[1.,0.],[2.,0.]]);pose=[0,0,0]
    a=observation(ranges,valid,pose,[0,0],[-1,0],path)
    import json
    cfg=json.loads((Path(__file__).parents[1]/'hybrid_ai/model_config.json').read_text())
    assert a.shape==(85,) and np.array_equal(a,encode(ranges,valid,pose,[0,0],[-1,0],path,0,cfg))

@pytest.mark.parametrize('contract,translation',[(False,0),(True,.05)])
def test_unverified_projection_rejected(contract,translation):
    from hybrid_ai.core import scan_to_rays
    with pytest.raises(ValueError):scan_to_rays({'ranges':[2.]*360,'angle_min':-math.pi,'angle_increment':2*math.pi/360,'range_min':.05,'range_max':4.},(translation,0,0),contract)

def test_nan_inf_scan_unknown_not_clear():
    from hybrid_ai.core import scan_to_rays
    s={'ranges':[float('inf')]*360,'angle_min':-math.pi,'angle_increment':2*math.pi/360,'range_min':.05,'range_max':4.}
    r,m=scan_to_rays(s,(0,0,0),True);assert not m.any() and not r.any()

def test_stale_future_input_and_output_nan_rejected():
    from hybrid_ai.core import fresh,project
    for age in [-1,1,float('nan')]:
        with pytest.raises(ValueError):fresh(age,.5)
    for action in [[float('nan'),0],[2,0]]:
        with pytest.raises(ValueError):project([0,0,0],[0,0],action)

def grid():return {'frame':'map','resolution':.05,'width':80,'height':80,'origin':[-2.,-2.,0.], 'data':[0]*6400,'age':.1}

def test_costmap_lethal_unknown_inflation_and_thin_wall():
    from hybrid_ai.core import check_trajectory
    g=grid();tr=[[0,0,0],[.1,0,0]]
    for cost in [100,-1,75]:
        h=dict(g,data=list(g['data']));h['data'][40*80+40]=cost
        out=check_trajectory(tr,h,(0,0,0),.03);assert out['state']=='REJECTED'
    assert check_trajectory(tr,g,(0,0,0),.03)['state']=='CHECKED_CLEAR_ESTIMATE'


def test_costmap_frame_and_staleness_fail_closed():
    from hybrid_ai.core import check_trajectory
    for key,value in [('age',3),('frame','laser')]:
        g=grid();g[key]=value
        assert check_trajectory([[0,0,0]],g,(0,0,0),.03)['state']=='REJECTED'


def test_dynamics_within_production_limits():
    from hybrid_ai.core import project
    tr=project([0,0,0],[0,0],[1,1]);assert len(tr)>10
    assert max(p[3] for p in tr)<=.1 and max(abs(p[4]) for p in tr)<=.3
    assert tr[1][3]-tr[0][3]<=.25*.05+1e-9


def test_no_twist_action_or_authority_interfaces():
    import ast
    f=Path(__file__).parents[1]/'hybrid_ai/shadow_node.py';tree=ast.parse(f.read_text())
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call)]
    pubs=[n for n in calls if isinstance(n.func,ast.Attribute) and n.func.attr=='create_publisher']
    assert pubs and all(isinstance(n.args[0],ast.Name) and n.args[0].id in ('String','Path') for n in pubs)
    assert not any(isinstance(n.func,ast.Name) and n.func.id=='ActionClient' for n in calls)


def hung_worker(conn):
    conn.send('READY');time.sleep(5)


def test_inference_hang_terminated_and_never_reused():
    from hybrid_ai.inference import IsolatedInference
    w=IsolatedInference(hung_worker,(),startup=3)
    begin=time.monotonic()
    with pytest.raises(TimeoutError):w.predict([0]*85,timeout=.05)
    assert time.monotonic()-begin<2 and not w.process.is_alive()
    with pytest.raises(RuntimeError):w.predict([0]*85)
