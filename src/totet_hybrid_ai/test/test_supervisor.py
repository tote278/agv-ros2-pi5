import importlib
import importlib.util
import pytest


def core():
    assert importlib.util.find_spec('totet_hybrid_ai.supervisor'), 'Supervisor not implemented'
    return importlib.import_module('totet_hybrid_ai.supervisor')


def good():
    return {n:{'state':'FRESH','valid':True,'age_sec':.1} for n in ('scan','odom')}


def test_offline_sensors_priority_over_model_missing():
    m=core();s=m.Supervisor()
    r=s.evaluate({'scan':{'state':'ABSENT','valid':False}}, False, {}, 10)
    assert r['state']=='WAITING_FOR_SENSORS'
    assert r['motion_permission'] is False


def test_fresh_sensors_missing_tf():
    assert core().Supervisor().evaluate(good(), False, {}, 10)['state']=='WAITING_FOR_TF'


def test_missing_model_not_ready():
    r=core().Supervisor().evaluate(good(),True,{},10)
    assert r['state']=='MODEL_BLOCKED'
    assert r['fallback']=='AI_RESULTS_WITHHELD_NAV2_UNCHANGED'


def test_expired_inference_never_survives_sensor_loss():
    s=core().Supervisor();result={'valid':True,'received_mono':10,'provenance':'LIVE','output':[0]*12}
    r=s.evaluate(good(),True,{'dl':result,'rl':result},11)
    assert r['state']=='DEGRADED'
    assert not r['models']['dl']['valid']


def test_ready_is_shadow_only_and_history_is_bounded():
    s=core().Supervisor(history_limit=3)
    for now in range(20):
        results={k:{'valid':True,'received_mono':now,'provenance':'LIVE','output':[.05,0]} for k in ('dl','rl')}
        r=s.evaluate(good(),True,results,now)
    assert r['state']=='READY_SHADOW'
    assert r['motion_permission'] is False
    assert len(s.history)==3


def test_disagreement_requires_comparable_fresh_nav2_command():
    m=core();rl={'valid':True,'output':[.05,.1],'frame':'base_link','received_mono':10}
    assert m.disagreement(rl,None,10)['valid'] is False
    assert m.disagreement(rl,{'linear':.03,'angular':-.1,'frame':'odom','received_mono':10},10)['valid'] is False
    r=m.disagreement(rl,{'linear':.03,'angular':-.1,'frame':'base_link','received_mono':10},10.1)
    assert r['delta_linear_m_s']==pytest.approx(.02)
    assert r['delta_angular_rad_s']==pytest.approx(.2)


def test_fresh_reply_with_expired_input_withheld():
    r=core().Supervisor().evaluate(good(),True,{k:{'valid':True,'received_mono':10,
        'input_received_mono':9,'output':[.04,0]} for k in ('dl','rl')},10)
    assert r['state']=='DEGRADED' and not r['models']['rl']['valid']


def test_invalid_nav_sample_not_compared():
    rl={'valid':True,'output':[.04,0],'frame':'base_link','received_mono':10}
    nav={'valid':False,'linear':.02,'angular':0,'frame':'base_link','received_mono':10}
    assert not core().disagreement(rl,nav,10)['valid']
