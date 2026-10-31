"""Only TestClient(create_app(mock=True)); never connects to the Pi service."""
import os
from pathlib import Path
import sys

os.environ['AGV_MOBILE_MOCK']='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'backend'))
from fastapi.testclient import TestClient
from agv_mobile_api import build_sample_map, create_app


def client():
    app=create_app(mock=True,start_runtime=False)
    assert app.state.runtime.mock is True
    app.state.runtime.auth.enabled=False
    build_sample_map(app.state.runtime.map_cache)
    return TestClient(app)


def test_read_contract():
    with client() as c:
        assert c.get('/api/v1/status').json()['mock'] is True
        assert c.get('/api/v1/map/meta').json()['resolution']>0
        assert c.get('/api/v1/map/image.png').headers['content-type']=='image/png'
        assert c.get('/api/v1/control/capabilities').json()['mapping_remote_start'] is False


def test_teleop_stop_mock_only():
    with client() as c:
        response=c.post('/api/v1/teleop',json={'linear':.1,'angular':0,'ttl_ms':300,'takeover':False})
        assert response.status_code==200 and response.json()['deadman'] is True
        assert c.post('/api/v1/stop',json={}).status_code==200


def test_preview_then_goal_and_cancel_mock_only():
    with client() as c:
        point={'x':0,'y':0,'yaw_deg':90,'wait_sec':0}
        res=c.post('/api/v1/control/preview',json={'kind':'goal','points':[point]}).json()
        assert res['valid'] is True
        assert c.post('/api/v1/nav/goal',json={'x':0,'y':0,'yaw_deg':90,'preview_id':res['preview_id']}).status_code==202
        assert c.post('/api/v1/nav/cancel').status_code==200


def test_initial_pose_mock_confirmation_payload():
    with client() as c:
        res=c.post('/api/v1/control/preview',json={'kind':'initial_pose','points':[{'x':0,'y':0,'yaw_deg':0}]}).json()
        assert res['valid']
        r=c.post('/api/v1/localization/initial_pose',json={'x':0,'y':0,'yaw_deg':0,'preview_id':res['preview_id']})
        assert r.status_code==200 and r.json()['converged'] is False


def test_disabled_features_are_not_faked():
    with client() as c:
        for path in ['/api/v1/mapping/save','/api/v1/mode/mapping','/api/v1/lidar/on','/api/v1/lidar/off']:
            res=c.post(path,json={})
            assert res.status_code==503 and res.json()['detail']['code']=='NOT_READY'


def test_invalid_numeric_request_rejected():
    with client() as c:
        assert c.post('/api/v1/teleop',json={'linear':'invalid','angular':0}).status_code==422
