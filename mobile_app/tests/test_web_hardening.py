"""Web-only regression. No ROS init, hardware, real RPC or production POST."""
import json
import time

import pytest
from fastapi.testclient import TestClient
from agv_mobile_api import create_app
from live_web_fixture import Fixture


@pytest.fixture
def fixture(monkeypatch):
    monkeypatch.delenv("AGV_CONTROL_PIN",raising=False)
    old=__import__('sys').modules.get('rclpy.time')
    f=Fixture()
    yield f
    if old is None: __import__('sys').modules.pop('rclpy.time',None)
    else: __import__('sys').modules['rclpy.time']=old


def test_LIVE_TOPIC_OFF_NO_FAKE_MAP_NO_FAKE_POSE(fixture):
    fixture.tick();s=fixture.runtime.status()
    assert not s['pose']['available']
    assert fixture.runtime.map_cache.snapshot()==(None,None)
    assert not s['mock'] and s['map_revision'] is None
    assert all(s['health'][k]=='OFF' for k in ['esp32','odometry','imu','ekf','lidar','map','amcl','nav2'])
    assert s['localization_display']=='WAITING' and s['navigation_display']=='NOT READY'


def test_LIVE_TOPIC_ON(fixture):
    fixture.state['on']=True
    fixture.tick();time.sleep(.01);fixture.tick()
    s=fixture.runtime.status()
    assert s['odom']['available'] and s['imu']['available'] and s['filtered_odom']['available']
    assert s['sensors']['lidar'] and s['esp32']['available']
    assert all(s['health'][k]=='OK' for k in ['esp32','odometry','imu','ekf','lidar'])
    assert s['pose']['frame']=='map' and not s['pose']['available']
    assert s['odom']['source']=='/odom'
    assert s['control']['live_locked']


def expire(f):
    for rate in f.bridge.rates.values(): rate.samples=[time.monotonic()-2.1]
    for field in f.bridge.esp32_data.values(): field['received']-=2.1
    if f.bridge.pose.get('timestamp'): f.bridge.pose['timestamp']-=2.1


def test_LIVE_TOPIC_RECOVERY(fixture):
    fixture.state['on']=True;fixture.tick();expire(fixture)
    s=fixture.runtime.status()
    assert not s['pose']['available'] and not s['esp32']['available']
    assert all(s['health'][k]=='OFF' for k in ['odometry','imu','ekf','lidar'])
    fixture.tick();time.sleep(.01);fixture.tick()
    s=fixture.runtime.status()
    assert s['odom']['available'] and s['imu']['available'] and s['filtered_odom']['available'] and s['sensors']['lidar']


def test_STALE_POSE(fixture):
    fixture.state.update(on=True,nav=True,map=True,stale_pose=True);fixture.tick()
    s=fixture.runtime.status()
    assert not s['pose']['available'] and s['pose']['x'] is None
    assert s['localization_display']=='WAITING' and not s['navigation_ready']


def test_STALE_SCAN(fixture):
    fixture.state.update(on=True,stale_scan=True);fixture.tick()
    s=fixture.runtime.status()
    assert not s['sensors']['lidar'] and s['health']['lidar']=='OFF'
    assert not s['ros_ready'] and not s['navigation_ready']


def test_STALE_ODOM(fixture):
    fixture.state.update(on=True,stale_odom=True);fixture.tick();time.sleep(.01);fixture.tick()
    s=fixture.runtime.status()
    assert not s['odom']['available'] and s['health']['odometry']=='OFF'
    assert not s['pose']['available'] and not s['ros_ready']
    message=fixture.odom();message.pose.pose.position.x=float('nan')
    fixture.bridge._odom_callback(message)
    assert not fixture.bridge.ros_ready()
    assert not fixture.runtime.status()['odom']['available']


def test_IMU_STALE_NOT_HEALTHY_AFTER_ONE_SECOND(fixture):
    fixture.state['on']=True;fixture.tick()
    fixture.bridge.rates['imu'].samples=[time.monotonic()-1.1]
    s=fixture.runtime.status()
    assert not s['imu']['available'] and not s['sensors']['imu'] and s['health']['imu']=='OFF'


def test_MAP_UNLOAD_RECOVERY_AND_BACKEND_EPOCH(fixture):
    fixture.state.update(on=True,map=True);fixture.tick()
    with TestClient(fixture.app) as c:
        meta=c.get('/api/v1/map/meta').json()
        assert meta['source']=='live' and meta['backend_id']==fixture.runtime.backend_id
        assert c.get('/api/v1/map/image.png',params={'r':meta['revision'],'e':meta['backend_id']}).status_code==200
        assert c.get('/api/v1/map/image.png',params={'r':meta['revision'],'e':'old-server'}).status_code==409
        fixture.state['map']=False;fixture.tick()
        assert c.get('/api/v1/map/meta').status_code==404
        assert fixture.runtime.realtime()['map_revision'] is None
        fixture.state['map']=True;fixture.tick()
        next_meta=c.get('/api/v1/map/meta').json()
        assert next_meta['revision']>meta['revision']
    assert create_app(mock=False,start_runtime=False).state.runtime.backend_id!=fixture.runtime.backend_id


def test_MAP_DISCOVERY_RACE_DOES_NOT_ERASE_NEW_GRID(fixture):
    before=time.monotonic();fixture.state['map']=True;fixture.tick()
    cache=fixture.runtime.map_cache
    cache.invalidate_live(before)
    assert cache.snapshot()[0]['source']=='live'
    # A latched map is not expired just because its callback rate is zero.
    cache.updated_at-=100
    fixture.tick();assert cache.snapshot()[0]
    fixture.state['map']=False;fixture.tick();assert cache.snapshot()==(None,None)


def test_NAV2_LIVE_PIPELINE_AND_LOSS(fixture):
    fixture.state.update(on=True,map=True,nav=True);fixture.tick();time.sleep(.01);fixture.tick()
    s=fixture.runtime.status()
    assert s['nav2_active'] and s['navigation_ready'] and s['control']['live_locked']
    assert all(s['lifecycle_states'][k]=='active' for k in ['map_server','amcl','planner_server','controller_server','bt_navigator','behavior_server'])
    fixture.state['nav']=False;fixture.tick()
    s=fixture.runtime.status()
    assert not s['navigation_ready'] and not s['nav2_active']
    assert all(v=='unavailable' for v in s['lifecycle_states'].values())


@pytest.mark.parametrize('name,url,body',[
 ('COMMAND_LOCK_NONZERO_REJECT','/api/v1/teleop',{'linear':.1,'angular':0}),
 ('COMMAND_LOCK_GOAL_REJECT','/api/v1/nav/goal',{'x':.125,'y':.45,'yaw_deg':0}),
 ('COMMAND_LOCK_INITIAL_POSE_REJECT','/api/v1/localization/initial_pose',{'x':.125,'y':.45,'yaw_deg':0}),
 ('COMMAND_LOCK_RELATIVE_REJECT','/api/v1/nav/goal',{'x':.225,'y':.55,'yaw_deg':0}),
 ('COMMAND_LOCK_METERS_REJECT','/api/v1/nav/goal',{'x':.625,'y':.45,'yaw_deg':0}),
 ('COMMAND_LOCK_STEPS_REJECT','/api/v1/nav/goal',{'x':.225,'y':.45,'yaw_deg':0}),
 ('COMMAND_LOCK_ROTATION_REJECT','/api/v1/nav/goal',{'x':.125,'y':.45,'yaw_deg':90}),
 ('COMMAND_LOCK_WAYPOINT_REJECT','/api/v1/nav/goal',{'x':.125,'y':.45,'yaw_deg':0,'waypoints':[{'x':.125,'y':.45,'yaw_deg':0,'wait_sec':0}]}),
],ids=lambda v:v if isinstance(v,str) and v.startswith('COMMAND_LOCK') else None)
def test_COMMAND_LOCK_all_modes(fixture,monkeypatch,name,url,body):
    fixture.state.update(on=True,map=True,nav=True);fixture.tick()
    calls=[]
    for obj,method in [(fixture.bridge.teleop,'command'),(fixture.bridge,'send_goal'),(fixture.bridge,'set_initial_pose')]:
        monkeypatch.setattr(obj,method,lambda *a:calls.append(a))
    with TestClient(fixture.app) as c:
        response=c.post(url,json=body)
        assert response.status_code==503 and response.json()['detail']['code']=='NOT_READY'
    assert not calls


def test_STOP_ALLOWED(fixture,monkeypatch):
    calls=[];monkeypatch.setattr(fixture.bridge.teleop,'_publish',lambda *a:calls.append(a))
    with TestClient(fixture.app) as c:
        assert c.post('/api/v1/stop').status_code==200
    assert calls and all(v==(0.,0.) for v in calls)


def test_WS_PAYLOAD_BOUNDED_FOR_FUTURE_LAYERS(fixture):
    fixture.state.update(on=True,map=True);fixture.tick()
    b=fixture.bridge
    with b.visual_lock:
        for field in ['global_costmap','local_costmap']:
            setattr(b,field,dict(frame='map',timestamp=time.time(),points=[[i*.01,i*.02,100] for i in range(b.max_costmap_points)]))
        for field in ['global_path','local_path']:
            setattr(b,field,dict(frame='map',timestamp=time.time(),points=[[i*.01,i*.02] for i in range(500)]))
    packet=fixture.runtime.realtime(include_slow=True)
    assert len(packet['visual']['scan']['points'])<=360
    assert all(len(packet['visual'][k]['points'])<=4000 for k in ['global_costmap','local_costmap'])
    assert len(json.dumps(packet).encode())<256*1024
    assert set(fixture.runtime.realtime(include_slow=False)['visual'])=={'scan'}


def test_WS_RECONNECT(fixture):
    with TestClient(fixture.app) as c:
        for _ in range(2):
            with c.websocket_connect('/ws/realtime') as ws:
                p=ws.receive_json()
                assert p['backend_id']==fixture.runtime.backend_id
                assert not p['status']['mock'] and p['status']['control']['live_locked']
