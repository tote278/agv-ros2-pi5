"""Real operator workflow contracts, with in-memory ROS/service adapters only."""
import base64
from concurrent.futures import Future
import hashlib
import io
import json
import logging
import math
from types import SimpleNamespace as NS

from fastapi.testclient import TestClient
from PIL import Image
import pytest
import yaml

from agv_mobile_api import create_app, RosBridge, MapCache
from web_maps import MapLibrary
import web_maps


def upload_body(**changes):
    image=Image.new('L',(20,20),255); stream=io.BytesIO(); image.save(stream,format='PNG')
    config=dict(image='room.png',resolution=.05,origin=[-1,-2,.3],negate=0,free_thresh=.25,occupied_thresh=.65)
    value=dict(yaml_name='room.yaml',image_name='room.png',yaml_text=yaml.safe_dump(config),image_base64=base64.b64encode(stream.getvalue()).decode())
    value.update(changes);return value


@pytest.fixture
def client(tmp_path):
    app=create_app(mock=True,start_runtime=False);r=app.state.runtime;r.bridge.start()
    r.map_library.root=tmp_path
    with TestClient(app) as c:
        yield c,r


def test_upload_preserves_existing_and_never_loads(client):
    c,r=client
    a=c.post('/api/v1/maps/upload',json=upload_body()).json()
    b=c.post('/api/v1/maps/upload',json=upload_body()).json()
    assert a['map']['id']!=b['map']['id'] and not a['loaded']
    assert len(c.get('/api/v1/maps').json()['maps'])==2
    assert c.get('/api/v1/maps/preview',params={'id':a['map']['id']}).headers['content-type']=='image/png'
    assert r.bridge.active_goal is None


@pytest.mark.parametrize('changes',[
    {'yaml_name':'../escape.yaml'}, {'image_name':'../room.png'},
    {'image_base64':'invalid!'}, {'image_base64':base64.b64encode(b'not an image').decode()},
    {'yaml_text':'image: /etc/passwd'},
    {'yaml_text':yaml.safe_dump(dict(image='room.png',resolution=float('nan'),origin=[0,0,0],negate=0,free_thresh=.2,occupied_thresh=.6))},
    {'yaml_text':yaml.safe_dump(dict(image='room.png',resolution=.05,origin=[0,0,float('inf')],negate=0,free_thresh=.2,occupied_thresh=.6))},
])
def test_invalid_upload_rejected_without_files(client,changes):
    c,r=client;assert c.post('/api/v1/maps/upload',json=upload_body(**changes)).status_code==422
    assert list(r.map_library.root.iterdir())==[]


def test_path_escape_and_symlink_rejected(client,tmp_path):
    c,r=client
    assert c.get('/api/v1/maps/preview',params={'id':'../../etc/passwd'}).status_code==422
    outside=tmp_path.parent/'outside.yaml';outside.write_text('image: bad')
    (tmp_path/'symlink.yaml').symlink_to(outside)
    with pytest.raises(ValueError):r.map_library.resolve('symlink.yaml')


def test_load_blocked_while_navigating_or_canceling(client):
    c,r=client;info=c.post('/api/v1/maps/upload',json=upload_body()).json()['map']
    for nav,cancel in [('NAVIGATING',False),('IDLE',True),('UNKNOWN',False)]:
        original=r.bridge.snapshot
        r.bridge.snapshot=lambda orig=original,n=nav,k=cancel:{**orig(),'nav_state':n,'cancel_pending':k}
        assert c.post('/api/v1/maps/load',json={'id':info['id'],'confirmed':True}).status_code==409
        r.bridge.snapshot=original


def test_load_verified_persists_only_after_service_and_grid(client,monkeypatch):
    c,r=client;info=c.post('/api/v1/maps/upload',json=upload_body()).json()['map']
    writes=[];reset=[]
    monkeypatch.setattr(web_maps.selection,'store_selection',lambda p:writes.append(p))
    r.bridge.require_relocalization=lambda:reset.append(True)
    cells=[0]*400;digest=hashlib.sha256(bytes(v+1 for v in cells)).hexdigest()
    r.map_cache.meta['grid_digest']=digest
    f=Future();f.set_result(NS(result=0,map=NS(data=cells)))
    r.bridge.load_map=lambda _:f
    response=c.post('/api/v1/maps/load',json={'id':info['id'],'confirmed':True})
    assert response.status_code==200 and writes==[info['yaml']] and reset==[True]
    assert response.json()['localization']=='WAITING_FOR_INITIAL_POSE'


def test_failed_load_does_not_persist(client,monkeypatch):
    c,r=client;info=c.post('/api/v1/maps/upload',json=upload_body()).json()['map']
    monkeypatch.setattr(web_maps.selection,'store_selection',lambda p:pytest.fail('persisted failed map'))
    r.bridge.require_relocalization=lambda:None
    f=Future();f.set_result(NS(result=2));r.bridge.load_map=lambda _:f
    assert c.post('/api/v1/maps/load',json={'id':info['id'],'confirmed':True}).status_code==422
    assert not r.map_loading


def test_map_upload_requires_auth_and_no_ros_start():
    app=create_app(mock=False,start_runtime=False)
    with TestClient(app) as c:
        assert c.post('/api/v1/maps/upload',json=upload_body()).status_code==503
        assert c.get('/control?demo=1').status_code==410
        assert app.state.runtime.bridge.node is None


@pytest.mark.parametrize('status,state,phase',[(4,'SUCCEEDED','SUCCEEDED'),(5,'CANCELED','CANCELED'),(6,'FAILED','ABORTED')])
def test_action_result_is_authoritative_and_preserves_error(status,state,phase):
    b=RosBridge(logging.getLogger('test'),MapCache())
    f=Future();f.set_result(NS(status=status,result=NS(error_code=105,error_msg='Failed to make progress')))
    b._goal_result(f)
    assert b.nav_state==state and b.action_phase==phase
    assert b.nav_error_code==105 and b.nav_error_msg=='Failed to make progress'


def test_cancel_does_not_claim_stopped_or_allow_goal_overwrite():
    b=RosBridge(logging.getLogger('test'),MapCache())
    b.nav_state='NAVIGATING';b.node=NS();calls=[]
    b.goal_handle=NS(cancel_goal_async=lambda:calls.append(True))
    assert b.cancel()[0]
    assert calls and b.cancel_pending and b.nav_state=='NAVIGATING' and b.action_phase=='CANCELING'


def test_relocalization_requires_actual_new_amcl():
    b=RosBridge(logging.getLogger('test'),MapCache());b.require_relocalization()
    msg=NS(header=NS(frame_id='map',stamp=NS(sec=100,nanosec=0)),pose=NS(pose=NS(position=NS(x=1,y=2),orientation=NS(x=0,y=0,z=0,w=1))))
    b._amcl_callback(msg);assert b.localization_required
    b.initial_pose_requested_at=101;b._amcl_callback(msg);assert b.localization_required
    msg.header.stamp.sec=102;b._amcl_callback(msg);assert b.localization_required
    current={'available':True,'timestamp':102}
    b._confirm_localization(current,100);assert b.localization_required
    b._confirm_localization(current,102);assert not b.localization_required


def test_stop_uses_existing_script_and_requires_telemetry(monkeypatch):
    b=RosBridge(logging.getLogger('test'),MapCache());calls=[]
    monkeypatch.setattr('agv_mobile_api.subprocess.run',lambda args,**kw:(calls.append(args) or NS(returncode=0)))
    b.snapshot=lambda:{'esp32':{'telemetry':{k:{'available':True,'value':0} for k in ('rpm_left','rpm_right')}},'lifecycle_states':{k:'inactive' for k in ('bt_navigator','controller_server','velocity_smoother','behavior_server')}}
    b._safe_stop_worker()
    assert calls[0][0].endswith('/agv_stop.sh') and b.stop_status['confirmed']


def test_no_initial_goal_on_web_open(client):
    c,r=client;assert c.get('/control').status_code==200
    assert r.bridge.active_goal is None and not r.bridge.teleop.active


def test_live_requires_explicit_confirmation_before_any_action(client,monkeypatch):
    c,r=client;r.mock=False;r.config['safety']['live_commands_enabled']=True;r.auth.enabled=True
    monkeypatch.setenv('AGV_CONTROL_PIN','test-only-secret')
    token=c.post('/api/v1/control/session',json={'pin':'test-only-secret'}).json()['token']
    r.bridge.send_goal=lambda *args:pytest.fail('goal without confirmation')
    r.bridge.set_initial_pose=lambda *args:pytest.fail('initial pose without confirmation')
    for url in ('/api/v1/nav/goal','/api/v1/localization/initial_pose'):
        assert c.post(url,json={'x':0,'y':0,'yaw_deg':0},headers={'X-AGV-Token':token}).status_code==409


def test_action_server_loss_keeps_unknown_active_goal():
    b=RosBridge(logging.getLogger('test'),MapCache())
    b.node=NS(get_node_names=lambda:[],count_publishers=lambda _:0)
    b.action_client=NS(server_is_ready=lambda:False)
    b.nav_state='NAVIGATING';b.active_goal={'x':1,'y':2,'yaw_deg':0}
    b._graph_timer()
    assert b.nav_state=='UNKNOWN' and b.active_goal is not None


def test_stop_script_failure_never_claims_stopped(monkeypatch):
    b=RosBridge(logging.getLogger('test'),MapCache())
    def fail(*args,**kwargs):raise OSError('injected script error')
    monkeypatch.setattr('agv_mobile_api.subprocess.run',fail)
    b._safe_stop_worker()
    assert not b.stop_status['confirmed'] and b.stop_status['state']=='UNCONFIRMED'


def test_unconfigured_controller_not_queried_for_undeclared_tolerances():
    b=RosBridge(logging.getLogger('test'),MapCache())
    b.parameter_clients={k:NS(service_is_ready=lambda:False) for k in ('controller_server','map_server','bt_navigator')}
    b.lifecycle_states['controller_server']='unconfigured'
    b._parameter_timer();assert b._parameter_pending=={}
