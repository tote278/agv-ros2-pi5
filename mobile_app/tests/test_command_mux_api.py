import math
from types import SimpleNamespace
from agv_mobile_api import RosBridge


def test_nonfinite_web_velocity_stops_instead_of_becoming_clamped_motion():
    sent=[];stops=[]
    bridge=RosBridge(SimpleNamespace(debug=lambda *a:None),None)
    bridge.motion_allowed=lambda:True
    bridge.command_mux=SimpleNamespace(send=lambda x,z:sent.append((x,z)),stop=lambda:stops.append(True))
    bridge._publish_twist(math.nan,.1)
    assert not sent and stops==[True]


def test_web_private_boundary_preserves_reverse_and_pi_speed_limits():
    sent=[]
    bridge=RosBridge(SimpleNamespace(debug=lambda *a:None),None)
    bridge.motion_allowed=lambda:True
    bridge.command_mux=SimpleNamespace(send=lambda x,z:sent.append((x,z)))
    bridge._publish_twist(-.1,.5)
    assert sent==[(-.08,.30)]


def test_source_route_requires_pin_and_current_epoch_before_selection():
    from fastapi.testclient import TestClient
    from agv_mobile_api import create_app
    app=create_app(mock=True,start_runtime=False);r=app.state.runtime
    r.auth.valid=lambda token:token=='SYNTHETIC_TEST_ONLY'
    r.bridge.command_mux=SimpleNamespace(snapshot=lambda:{'available':True,'key_available':True,'graph_errors':[]},stop=lambda:None)
    selected=[];r.bridge.select_command_source=lambda source:(selected.append(source) or True,'TEST_ONLY')
    with TestClient(app) as c:
        body={'source':'KEYBOARD','command_epoch':r.command_epoch}
        assert c.post('/api/v1/control/source',json=body).status_code==403
        assert c.post('/api/v1/control/source',json={**body,'command_epoch':99},headers={'x-agv-token':'SYNTHETIC_TEST_ONLY'}).status_code==409
        assert not selected
        assert c.post('/api/v1/control/source',json=body,headers={'x-agv-token':'SYNTHETIC_TEST_ONLY'}).status_code==200
        assert selected==['KEYBOARD'] and r.arm_owner is None


def test_source_selection_disarms_before_transport_and_monitor_releases_authority():
    from fastapi.testclient import TestClient
    from agv_mobile_api import create_app
    app=create_app(mock=True,start_runtime=False);r=app.state.runtime
    r.auth.valid=lambda token:True;r.arm_owner='SYNTHETIC_TEST_ONLY'
    r.bridge.command_mux=SimpleNamespace(snapshot=lambda:{'available':True,'key_available':True,'graph_errors':[]},stop=lambda:None)
    order=[]
    def select(source):
        assert r.arm_owner is None
        order.append(source);return True,'TEST_ONLY'
    r.bridge.select_command_source=select
    with TestClient(app) as c:
        result=c.post('/api/v1/control/source',json={'source':'WEB','command_epoch':0})
        assert result.status_code==200 and result.json()['armed'] is False
        assert c.post('/api/v1/control/source',json={'source':None,'command_epoch':r.command_epoch}).status_code==200
    assert order==['WEB',None]


def test_unmigrated_transport_refuses_without_legacy_fallback():
    from fastapi.testclient import TestClient
    from agv_mobile_api import create_app
    app=create_app(mock=True,start_runtime=False);app.state.runtime.auth.valid=lambda _:True
    with TestClient(app) as c:
        assert c.post('/api/v1/control/source',json={'source':'WEB','command_epoch':0}).status_code==409


def test_filtered_scan_takes_priority_and_raw_fallback_retains_source_label():
    import time
    b=RosBridge(SimpleNamespace(debug=lambda *a:None),None)
    b._rate=lambda _:None
    msg=SimpleNamespace(ranges=[1.,float('nan'),.01],range_min=.05,range_max=10.,angle_min=0.,angle_increment=.1,
                        header=SimpleNamespace(frame_id='laser',stamp=SimpleNamespace(sec=1,nanosec=0)))
    b._filtered_scan_callback(msg)
    assert b.scan_visual['source_topic']=='/scan_filtered' and b.scan_visual['points']==[[1.,0.]]
    msg.ranges=[2.];b._scan_callback(msg)
    assert b.scan_visual['points']==[[1.,0.]]
    b.filtered_scan_seen=time.monotonic()-1.;b._scan_callback(msg)
    assert b.scan_visual['source_topic']=='/scan' and b.scan_visual['points']==[[2.,0.]]
