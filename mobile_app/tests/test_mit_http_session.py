"""SYNTHETIC_TEST_ONLY. No runtime.start(), ROS, serial, real PIN or robot requests."""
import time
from types import SimpleNamespace
from fastapi.testclient import TestClient
from agv_mobile_api import create_app


def rig():
    app=create_app(mock=True,start_runtime=False);r=app.state.runtime
    r.auth.valid=lambda t:t in ('phone','browser')
    r.bridge.command_mux=SimpleNamespace(snapshot=lambda:{'available':True,'key_available':True,'graph_errors':[]},stop=lambda:None)
    r.bridge.select_command_source=lambda source:(True,'test-only transport')
    return r,TestClient(app)


def link(c,token='phone',**body):
    return c.post('/api/v1/control/connection',headers={'X-AGV-Token':token},json={'action':'open',**body})


def test_pin_required_and_open_is_monitor_only():
    r,c=rig();assert link(c,'wrong').status_code==401
    a=link(c);assert a.status_code==200,a.text
    assert r.source_owner is None and r.arm_owner is None
    assert a.json()['grants_motion'] is False


def test_one_connection_per_pin_and_client_id():
    r,c=rig();a=link(c,client_id='phone-a').json()
    assert link(c,client_id='phone-a').status_code==409
    assert r.control_connections[a['connection_id']]['kind']=='HTTP_APP'


def test_ping_expiry_cannot_resurrect_lease():
    r,c=rig();ident=link(c).json()['connection_id']
    r.control_connections[ident]['ping']=time.monotonic()-1
    q=link(c,action='ping',connection_id=ident,sequence=1)
    assert q.status_code==409 and q.json()['detail']['code']=='CONNECTION_EXPIRED'
    assert ident not in r.control_connections


def test_ping_other_token_and_replay_rejected():
    r,c=rig();ident=link(c).json()['connection_id']
    assert link(c,'browser',action='ping',connection_id=ident,sequence=1).status_code==403
    assert link(c,action='ping',connection_id=ident,sequence=1).status_code==200
    assert link(c,action='ping',connection_id=ident,sequence=1).status_code==409


def test_no_source_theft_from_web_keyboard_or_nav2():
    r,c=rig();link(c)
    for owner in ('browser','LOCAL_KEYBOARD_OWNER','NAV2_OWNER'):
        r.source_owner=owner;r.source_connection='existing-owner'
        q=c.post('/api/v1/control/source',headers={'X-AGV-Token':'phone'},json={'source':'WEB','command_epoch':r.command_epoch})
        assert q.status_code==409,q.text
        assert q.json()['detail']['code']=='SOURCE_OWNED_BY_ANOTHER_SESSION'
        assert r.source_owner==owner


def test_close_owned_connection_disarms_without_new_motion():
    r,c=rig();ident=link(c).json()['connection_id']
    r.source_owner=r.arm_owner='phone';r.source_connection=r.arm_connection=ident
    assert link(c,action='close',connection_id=ident,sequence=1).status_code==200
    assert r.source_owner is None and r.arm_owner is None


def test_http_motion_requires_bound_connection_epoch_and_order_even_zero():
    r,c=rig();ident=link(c).json()['connection_id']
    headers={'X-AGV-Token':'phone'}
    def send(**kw):
        return c.post('/api/v1/teleop',headers=headers,json={'connection_id':ident,'command_epoch':r.command_epoch,'sequence':2,**kw})
    assert send(command_epoch=r.command_epoch+1).status_code==409
    assert send().status_code==200  # zero-only TestClient fixture
    assert send(sequence=1,linear=.2).status_code==409  # delayed motion after release
    assert c.post('/api/v1/teleop',headers=headers,json={'linear':.2}).status_code==409


def test_http_connection_does_not_grant_arm_or_manual_approval():
    r,c=rig();link(c)
    assert r.arm_owner is None
    assert r.local_keyboard is None
    assert r.source_owner is None
