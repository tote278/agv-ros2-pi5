"""Initial-pose regressions through existing API; in-memory ROS adapters ONLY."""
import math
import time
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient
from live_web_fixture import Fixture


@pytest.fixture
def localizer(monkeypatch):
    f = Fixture()
    f.runtime.config['safety']['live_commands_enabled'] = True
    monkeypatch.setenv('TOTE_FIXTURE_PIN', 'fixture-only-pin')
    f.state.update(on=True, map=True, localization_active=True)
    f.tick()
    f.bridge.send_goal = lambda *args: pytest.fail('Initial pose must never send a goal')
    f.bridge._publish_twist = lambda *args: pytest.fail('Initial pose must never publish velocity')
    with TestClient(f.app) as c:
        token = c.post('/api/v1/control/session', json={'pin':'fixture-only-pin'}).json()['token']
        yield f, c, {'X-AGV-Token':token}


def plan(c, headers, kind='initial_pose', yaw=90):
    response = c.post('/api/v1/control/preview', headers=headers,
        json={'kind':kind,'points':[{'x':.125,'y':.45,'yaw_deg':yaw,'wait_sec':0}]})
    assert response.status_code == 200, response.text
    assert response.json()['valid']
    value=response.json()
    return {**value['points'][0],'preview_id':value['preview_id'],'confirmed':True}


def test_localization_does_not_require_nav_controller(localizer):
    f,c,h=localizer
    s=c.get('/api/v1/status').json()
    assert s['lifecycle_states']['amcl']=='active'
    assert s['lifecycle_states']['controller_server']!='active'
    assert not s['navigation_ready'] and not s['pose']['available']
    gate=c.get('/api/v1/localization/readiness').json()
    assert gate['ready'],gate
    assert not f.initial_messages
    result=c.post('/api/v1/localization/initial_pose',headers=h,json=plan(c,h))
    assert result.status_code==200,result.text
    assert result.json()['published'] and not result.json()['converged']
    assert len(f.initial_messages)==1
    assert f.bridge.localization_required
    assert not c.get('/api/v1/status').json()['pose']['available']


@pytest.mark.parametrize('yaw',[0,90,-90,180,-180,270])
def test_initial_message_frame_quaternion_covariance(localizer,yaw):
    f,c,h=localizer
    response=c.post('/api/v1/localization/initial_pose',headers=h,json=plan(c,h,yaw=yaw))
    assert response.status_code==200,response.text
    msg=f.initial_messages[0]
    assert msg.header.frame_id=='map'
    assert msg.header.stamp.sec>0 and msg.pose.pose.position.x==.125
    q=msg.pose.pose.orientation
    expected=math.radians(((yaw+180)%360)-180)/2
    assert math.isclose(abs(q.z),abs(math.sin(expected)),abs_tol=1e-12)
    assert math.isclose(q.z*q.z+q.w*q.w,1,abs_tol=1e-12)
    actual_yaw=math.degrees(math.atan2(2*q.w*q.z,1-2*q.z*q.z))
    assert abs((actual_yaw-yaw+180)%360-180)<1e-10
    assert len(msg.pose.covariance)==36
    assert msg.pose.covariance[0]==msg.pose.covariance[7]==.25
    assert math.isclose(msg.pose.covariance[35],math.radians(15)**2)


def test_preview_and_no_confirmation_never_publish(localizer):
    f,c,h=localizer
    body=plan(c,h);assert not f.initial_messages
    body['confirmed']=False
    assert c.post('/api/v1/localization/initial_pose',headers=h,json=body).status_code==409
    assert not f.initial_messages


def test_goal_preview_cannot_publish_initial_pose(localizer):
    f,c,h=localizer
    assert c.post('/api/v1/localization/initial_pose',headers=h,json=plan(c,h,'goal')).status_code==409
    assert not f.initial_messages


def test_initial_preview_cannot_be_goal(localizer):
    f,c,h=localizer
    response=c.post('/api/v1/nav/goal',headers=h,json=plan(c,h))
    assert response.status_code in (409,503)
    assert not f.initial_messages and f.bridge.active_goal is None


def test_amcl_alone_never_confirms_and_new_tf_is_required(localizer):
    f,c,h=localizer
    c.post('/api/v1/localization/initial_pose',headers=h,json=plan(c,h))
    old=f.header('map',age=2)
    msg=NS(header=old,pose=NS(pose=f.pose(),covariance=[.1]*36))
    f.bridge._amcl_callback(msg)
    assert f.bridge.localization_required
    msg.header=f.header('map');f.bridge._amcl_callback(msg)
    f.bridge._pose_timer()
    assert f.bridge.localization_required and not c.get('/api/v1/status').json()['pose']['available']
    f.state['pose_confirmed']=True;f.tick()
    s=c.get('/api/v1/status').json()
    assert not f.bridge.localization_required
    assert s['pose']['available'] and s['localization_state']=='LOCALIZED'
    assert s['localization_confirmation']['state']=='CONFIRMED'
    assert not s['navigation_ready']  # Still NO controller/BT lifecycle.


def test_confirmation_timeout_never_fakes_robot(localizer):
    f,c,h=localizer
    f.bridge.localization_required=True
    f.bridge.initial_pose_requested_at=time.time()-11
    f.bridge.localization_confirmation={'requested_at':f.bridge.initial_pose_requested_at}
    s=c.get('/api/v1/status').json()
    assert s['localization_confirmation']['state']=='UNCONFIRMED'
    assert not s['pose']['available'] and not s['navigation_ready']


def test_moving_wheels_block_initial_pose(localizer):
    f,c,h=localizer
    body=plan(c,h)
    f.bridge._telemetry_callback('rpm_left',NS(data=2.))
    assert c.post('/api/v1/localization/initial_pose',headers=h,json=body).status_code==409
    assert not f.initial_messages


def test_unavailable_map_and_amcl_block_not_nav2(localizer):
    f,c,h=localizer
    f.state['localization_active']=False;f.tick()
    f.bridge.lifecycle_states['amcl']='unavailable'
    gate=c.get('/api/v1/localization/readiness').json()
    assert not gate['ready'] and any('AMCL' in r for r in gate['reasons'])
    assert not any('Controller' in r or 'Planner' in r for r in gate['reasons'])


def test_no_robot_on_zero_quaternion(localizer):
    f,c,h=localizer
    p=f.pose();p.orientation=NS(x=0,y=0,z=0,w=0)
    f.bridge._amcl_callback(NS(header=f.header('map'),pose=NS(pose=p,covariance=[.1]*36)))
    assert not f.bridge.amcl_pose['available']


def test_invalid_amcl_covariance_does_not_confirm(localizer):
    f,c,h=localizer
    c.post('/api/v1/localization/initial_pose',headers=h,json=plan(c,h))
    covariance=[.1]*36;covariance[35]=float('nan')
    f.bridge._amcl_callback(NS(header=f.header('map'),pose=NS(pose=f.pose(),covariance=covariance)))
    f.bridge._confirm_localization({'available':True,'timestamp':time.time()},time.time())
    assert f.bridge.localization_required and not f.bridge.amcl_pose['available']


def test_future_amcl_stamp_does_not_confirm(localizer):
    f,c,h=localizer
    c.post('/api/v1/localization/initial_pose',headers=h,json=plan(c,h))
    f.bridge._amcl_callback(NS(header=f.header('map',age=-20),pose=NS(pose=f.pose(),covariance=[.1]*36)))
    f.bridge._confirm_localization({'available':True,'timestamp':time.time()},time.time())
    assert f.bridge.localization_required
