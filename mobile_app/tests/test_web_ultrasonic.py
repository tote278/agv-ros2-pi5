import time
import pytest
from types import SimpleNamespace as NS
from web_ultrasonic import channels_from_telemetry, guard_valid
from live_web_fixture import Fixture
from fastapi import HTTPException
from agv_mobile_api import yaw_to_quaternion, quaternion_to_yaw_deg, normalize_yaw_deg
from test_web_arm_goal import control, authenticate, arm


@pytest.mark.parametrize('value,age,state',[(324.,.01,'VALID'),(48.,.01,'DANGER'),(186.,.01,'CAUTION'),
    (-1.,.01,'INVALID'),(0.,.01,'INVALID'),(float('nan'),.01,'INVALID'),(324.,.51,'STALE')])
def test_real_topic_mm_to_m_no_invalid_clear(value,age,state):
    c=channels_from_telemetry({'ultrasonic_left_mm':{'value':value,'available':True,'age_sec':age}})
    assert c['left']['state']==state and c['right']['state']=='UNAVAILABLE'
    assert c['left']['distance_m']==(value/1000 if state in ('VALID','DANGER','CAUTION') else None)


def test_guard_rpc_rejects_false_clear_missing_or_malformed_channels():
    assert not guard_valid(None)
    assert not guard_valid({'blocked':False,'releasable':True,'channels':{}})
    f=Fixture();f.state.update(on=True,map=True,nav=True);f.tick()
    assert guard_valid(f.bridge.ultrasonic_guard)
    f.bridge.ultrasonic_guard['channels']['left']['state']='INVALID'
    assert not guard_valid(f.bridge.ultrasonic_guard)


@pytest.mark.parametrize('yaw',[0,5,-5,45,-45,90,-90,180,-180,5.037492])
def test_goal_orientation_quaternion_matches_ros_rviz(yaw):
    q=yaw_to_quaternion(yaw)
    assert abs(normalize_yaw_deg(quaternion_to_yaw_deg(*q)-yaw))<1e-9


def test_stop_can_preempt_ultrasonic_ack_and_no_late_arm(control,monkeypatch):
    import threading
    f,c,h,token,published=control
    def ack():
        acquired=threading.Event()
        def probe():
            with f.runtime.command_lock:acquired.set()
        thread=threading.Thread(target=probe);thread.start();thread.join(.3)
        assert acquired.is_set(), 'STOP lock must not be held during ROS acknowledgement'
        assert c.post('/api/v1/stop').status_code==200
        return True
    monkeypatch.setattr(f.bridge,'acknowledge_ultrasonic',ack)
    with c.websocket_connect('/ws/realtime') as ws:
        authenticate(ws,token)
        assert arm(c,h).status_code==409
        assert not f.runtime.motion_enabled and not published and not f.goal_messages


@pytest.mark.parametrize('fault',['missing','stale','danger','invalid','latch'])
def test_arm_motion_and_initialpose_separate_ultrasound_gates(fault):
    f=Fixture();f.runtime.config['safety']['live_commands_enabled']=True
    f.state.update(on=True,map=True,nav=True,localization_active=True);f.tick()
    f.runtime.auth.configured=lambda:True
    if fault=='missing':f.bridge.ultrasonic_guard=None;f.bridge.ultrasonic_guard_seen=None
    if fault=='stale':f.bridge.ultrasonic_guard_seen=time.monotonic()-1
    if fault in ('danger','invalid','latch'):
        f.bridge.ultrasonic_guard.update(blocked=True,releasable=False)
    assert not f.runtime.arm_gate()['ready']
    with pytest.raises(HTTPException):f.runtime.require_motion('no-pin')
    # Setting initial pose is stationary, must not depend on sonar/ARM/Nav lifecycle.
    f.state['nav']=False;f.tick()
    assert f.runtime.localization_gate()['ready']
