"""Replay real GET status schema, frozen observed clock; mutations are offline only."""
import copy,json,math,threading,sys
from pathlib import Path
from types import SimpleNamespace as N
import pytest
sys.path.insert(0,str(Path(__file__).parents[1]/'mobile_app/backend'))
from mission_api import RuntimePorts

RECORD=json.loads((Path(__file__).parent/'fixtures/mission_pose_status.json').read_text())
NOW=RECORD['status']['last_update_ms']/1000.

def ports(s=None,now=NOW):
    data=copy.deepcopy(RECORD['status'] if s is None else s)
    r=N(command_lock=threading.RLock(),status=lambda:data,bridge=N(node=N(get_clock=lambda:N(now=lambda:N(nanoseconds=int(now*1e9))))))
    return RuntimePorts(r,None,None,None,None),data

def test_live_status_replay_accepts_confirmed_stationary_localization():
    p,s=ports();result=p.pose()
    assert s['amcl_pose']['available'] is False and s['amcl_observed'] is True
    assert result['x']==s['pose']['x'] and result['timestamp']==s['pose']['timestamp']
    assert result['amcl_covariance']==s['amcl_diagnostics']['covariance']
    assert result['amcl_evidence']['mode']=='CONFIRMED_CACHED'
    assert result['amcl_evidence']['timestamp']==s['amcl_diagnostics']['timestamp']
    assert result['amcl_evidence']['age_sec']>600 # Must NOT pretend old AMCL is fresh.


def test_valid_negative_cross_covariance_is_not_negative_variance():
    p,s=ports();s['amcl_diagnostics']['covariance']['xy_covariance']=-.001
    assert p.pose()['amcl_covariance']['xy_covariance']==-.001

@pytest.mark.parametrize('mutate',[
 lambda s:s.update(localization_state='LOCALIZED_READY'),
 lambda s:s['pose'].update(frame='odom'),
 lambda s:s['pose'].update(source='/odom'),
 lambda s:s['pose'].update(timestamp=NOW-1),
 lambda s:s.update(amcl_observed=False),
 lambda s:s.update(localization_required=True),
 lambda s:s['localization_confirmation'].update(state='WAITING_FOR_AMCL'),
 lambda s:s['amcl_diagnostics'].update(frame='odom'),
 lambda s:s['amcl_diagnostics'].update(source='unknown'),
 lambda s:s['amcl_diagnostics'].update(available=False),
 lambda s:s['amcl_diagnostics']['covariance'].update(x_variance=-.01),
 lambda s:s['amcl_diagnostics']['covariance'].update(yaw_variance=.26),
 lambda s:s['amcl_diagnostics']['covariance'].update(x_variance=float('nan')),
 lambda s:s['amcl_diagnostics']['covariance'].pop('y_variance'),
 lambda s:s['amcl_diagnostics'].update(timestamp=s['localization_confirmation']['amcl_timestamp']-1),
 lambda s:s['lifecycle_states'].update(amcl='inactive'),
 lambda s:s['tf_health']['map_to_odom'].update(timestamp=NOW-2),
 lambda s:s['tf_health']['odom_to_base_link'].update(available=False),
 lambda s:s['pose'].update(x=s['amcl_diagnostics']['x']+.051),
 lambda s:s['pose'].update(yaw_deg=s['amcl_diagnostics']['yaw_deg']+math.degrees(.101)),
])
def test_real_schema_negative_cases_still_fail_closed(mutate):
    p,s=ports();mutate(s)
    with pytest.raises(ValueError,match='HOME_TF_AMCL_FRESH_CONFIDENCE_REQUIRED'):p.pose()


def test_clock_rewind_cannot_reuse_cached_localization():
    p,s=ports(now=RECORD['status']['amcl_diagnostics']['timestamp']-10)
    with pytest.raises(ValueError):p.pose()


def test_fresh_amcl_topic_path_retains_confidence_and_ros_stamp_checks():
    p,s=ports();s['amcl_pose']={**s['amcl_diagnostics'],'timestamp':NOW-.1,'available':True,'age_sec':.1}
    assert p.pose()['amcl_evidence']['mode']=='FRESH_TOPIC'
    s['amcl_pose']['timestamp']=NOW-2
    with pytest.raises(ValueError):p.pose()
