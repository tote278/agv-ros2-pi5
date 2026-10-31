"""Live adapter acceptance with in-memory messages/transport; NEVER start ROS."""
import hashlib
import logging
import math
import sys
import time
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from agv_mobile_api import BatterySampler, MapCache, RateCounter, RosBridge, create_app


@pytest.fixture
def live_app(tmp_path):
    # Explicit nonexistent TEST selection override, not production map selection.
    return create_app(mock=False, map_yaml=tmp_path / "not_selected.yaml", start_runtime=False)


@pytest.fixture
def bridge():
    return RosBridge(logging.getLogger("live-adapter-test"), MapCache())


def header(frame="map", stamp=None):
    stamp = time.time() if stamp is None else stamp
    sec = int(stamp)
    return NS(frame_id=frame, stamp=NS(sec=sec, nanosec=int((stamp-sec)*1e9)))


def pose(x=1.23, y=-.45, yaw=90):
    a=math.radians(yaw)/2
    return NS(position=NS(x=x,y=y,z=0), orientation=NS(x=0,y=0,z=math.sin(a),w=math.cos(a)))


def odometry(frame="odom", stamp=None):
    return NS(header=header(frame,stamp), pose=NS(pose=pose()),
              twist=NS(twist=NS(linear=NS(x=0),angular=NS(z=0))))


def fake_node(now=None):
    clock=NS(now=lambda:NS(nanoseconds=int((time.time() if now is None else now)*1e9)))
    return NS(get_clock=lambda:clock, get_node_names=lambda:[], count_publishers=lambda _:0)


def install_time(monkeypatch):
    class Time:
        def __init__(self,nanoseconds=0):
            self.nanoseconds=nanoseconds
    monkeypatch.setitem(sys.modules,"rclpy.time",NS(Time=Time))


def test_LIVE_NO_DEMO_POSE(live_app):
    with TestClient(live_app) as client:
        status=client.get("/api/v1/status").json()
        assert not status["mock"]
        assert status["pose"]["available"] is False
        assert status["pose"]["x"] is None and status["pose"]["y"] is None
        assert not status["navigation_ready"]
        assert status["localization_display"] == "WAITING"
        assert status["navigation_display"] == "NOT READY"
        assert not status["odom"]["available"]
        assert not status["amcl_pose"]["available"]


def test_LIVE_NO_DEMO_MAP(live_app):
    with TestClient(live_app) as client:
        assert client.get("/api/v1/map/meta").status_code == 404
        assert client.get("/api/v1/map/image.png").status_code == 404
        status=client.get("/api/v1/status").json()
        assert status["map_state"] == "NOT SELECTED"
        assert not status["selected_map"]["valid"]
        assert not status["map_loaded"]
        assert live_app.state.runtime.map_cache.png is None


def test_LIVE_UNAVAILABLE_SENSOR(live_app):
    with TestClient(live_app) as client:
        status=client.get("/api/v1/status").json()
        assert all(v == 0 for v in status["rates"].values())
        assert all(not status["sensors"][key] for key in ("lidar","imu","encoder"))
        assert all(status["health"][key] == "OFF" for key in (
            "esp32","lidar","imu","odometry","ekf","map","amcl","nav2","safety"))
        assert status["safety_available"] is False
        assert status["safety_text"] == "SAFETY: UNAVAILABLE"
        assert all(not v["available"] for v in status["tf_health"].values())


def test_LIVE_REAL_BATTERY_provider_adapter_not_demo(live_app):
    sampler=live_app.state.runtime.battery
    # Distinct provider reading, no hardware access from unit tests.
    class Reading:
        state="AVAILABLE"
        voltage=12.341
        percent=92.17
        current=-.012
        power=.148
        detail="INA219 provider fixture"
    def sample():
        sampler._stop.set()  # one iteration only
        return Reading()
    sampler.provider=NS(sample=sample)
    sampler._loop()
    with TestClient(live_app) as client:
        battery=client.get("/api/v1/battery").json()
        assert battery["available"]
        assert battery["voltage"] == Reading.voltage
        assert battery["percent"] == Reading.percent
        assert battery["current"] == Reading.current
        assert battery["power"] == Reading.power
        assert battery["detail"] == Reading.detail
        assert battery["age_sec"] < 1
    sampler.sampled_at-=4
    assert not sampler.snapshot()["available"]
    assert sampler.snapshot()["percent"] is None


def test_LIVE_WS(live_app):
    with TestClient(live_app) as client:
        with client.websocket_connect("/ws/realtime") as ws:
            message=ws.receive_json()
            assert message["status"]["mock"] is False
            assert message["map_revision"] is None
            assert all(not layer["points"] for layer in message["visual"].values())
            assert not message["status"]["pose"]["available"]
            assert message["status"]["control"]["live_locked"]
            ws.send_json({"type":"ping","client_time_ms":123})
            assert ws.receive_json()["client_time_ms"] == 123


@pytest.mark.parametrize("url,body", [
    ("/api/v1/teleop", {"linear":.1,"angular":0}),
    ("/api/v1/nav/goal", {"x":1,"y":0,"yaw_deg":0}),
    ("/api/v1/localization/initial_pose", {"x":1,"y":0,"yaw_deg":0}),
    ("/api/v1/control/sequence/resume", {}),
], ids=["COMMAND_LOCK_REJECTS_NONZERO","COMMAND_LOCK_REJECTS_GOAL",
        "COMMAND_LOCK_REJECTS_INITIAL_POSE","COMMAND_LOCK_REJECTS_WAYPOINT"])
def test_COMMAND_LOCK_REJECTS_ALL(live_app, url, body, monkeypatch):
    r=live_app.state.runtime
    dispatched=[]
    monkeypatch.setattr(r.bridge.teleop,"command",lambda *a:dispatched.append(a))
    monkeypatch.setattr(r.bridge,"send_goal",lambda *a:dispatched.append(a))
    monkeypatch.setattr(r.bridge,"set_initial_pose",lambda *a:dispatched.append(a))
    with TestClient(live_app) as client:
        result=client.post(url,json=body)
        assert result.status_code == 503
        assert result.json()["detail"]["code"] == "NOT_READY"
    assert dispatched == []
    assert r.config["safety"]["live_commands_enabled"] is False


def test_STOP_ALLOWED_AND_ZERO_ALLOWED_WITH_LOCK(live_app):
    published=[]
    live_app.state.runtime.bridge.teleop._publish=lambda *args:published.append(args)
    with TestClient(live_app) as client:
        assert client.post("/api/v1/stop").status_code == 200
        assert client.post("/api/v1/teleop",json={"linear":0,"angular":0}).status_code == 200
        assert client.post("/api/v1/nav/cancel").status_code == 200
    assert published and all(p == (0.0,0.0) for p in published)


def test_lock_defense_at_real_adapter_boundary(bridge):
    calls=[]
    bridge.node=fake_node()
    bridge.twist_pub=NS(publish=lambda _:calls.append("twist"))
    # No action client/publisher required: locked adapter must return before them.
    bridge._publish_twist(.1,.3)
    assert bridge.send_goal(1,0,0)[0] is False
    assert bridge.set_initial_pose(0,0,0) is False
    assert calls == []


def test_live_odom_filtered_imu_amcl_callbacks_and_expiry(bridge):
    bridge._odom_callback(odometry())
    bridge._filtered_callback(odometry())
    bridge._amcl_callback(NS(header=header(),pose=NS(pose=pose(2,3,0))))
    bridge._imu_callback(NS(header=header("imu_link"),angular_velocity=NS(x=0,y=0,z=.001),
                            linear_acceleration=NS(x=0,y=0,z=9.81)))
    status=bridge.snapshot()
    assert status["odom"]["available"] and status["odom"]["x"] == 1.23
    assert status["filtered_odom"]["available"]
    assert status["amcl_pose"]["available"] and status["amcl_pose"]["x"] == 2
    assert status["imu"]["angular_velocity"] == [0,0,.001]
    for name in ("odom","filtered_odom","amcl","imu"):
        bridge.rates[name].samples=[time.monotonic()-2]
    status=bridge.snapshot()
    assert all(not status[key]["available"] for key in ("odom","filtered_odom","amcl_pose","imu"))
    assert status["velocity"]["available"] is False


def test_odom_fallback_cannot_be_drawn_as_map_and_expires(bridge, monkeypatch):
    install_time(monkeypatch)
    def missing(*args):
        raise ValueError("Missing TF")
    bridge.tf_buffer=NS(lookup_transform=missing)
    bridge.node=fake_node()
    bridge._odom_callback(odometry())
    bridge._pose_timer()
    assert bridge.snapshot()["pose"]["frame"] == "odom"
    assert bridge.snapshot()["pose"]["available"]
    bridge.rates["odom"].samples=[time.monotonic()-2]
    bridge._pose_timer()
    assert bridge.snapshot()["pose"]["available"] is False


def test_tf_health_measures_individual_links_not_lidar_or_pose(bridge, monkeypatch):
    install_time(monkeypatch)
    now=time.time()
    bridge.node=fake_node(now)
    def lookup(target,source,_):
        if (target,source)==("map","odom"):
            raise ValueError("AMCL not initialized")
        stamp=0 if source=="laser" else now
        return NS(header=header(target,stamp),transform=NS(
            translation=NS(x=0,y=0,z=.15 if source=="laser" else 0),
            rotation=pose(yaw=0).orientation))
    bridge.tf_buffer=NS(lookup_transform=lookup)
    bridge._tf_health_timer()
    health=bridge.snapshot()["tf_health"]
    assert not health["map_to_odom"]["available"]
    assert health["odom_to_base_link"]["available"]
    assert health["base_link_to_laser"]["available"]
    assert health["base_link_to_laser"]["translation"][2] == .15
    assert not bridge.snapshot()["sensors"]["lidar"]  # static TF != scan readiness
    bridge.node=fake_node(now+5)
    bridge._tf_health_timer()
    assert bridge.tf_health["odom_to_base_link"]["status"] == "STALE"
    assert bridge.tf_health["base_link_to_laser"]["available"]


def test_live_grid_png_comes_from_occupancy_not_demo(bridge):
    grid=NS(header=header(),info=NS(width=3,height=2,resolution=.1,
        origin=pose(-1,2,90)),data=[0,100,-1,100,0,0])
    bridge._map_callback(grid)
    meta,png=bridge.map_cache.snapshot()
    assert meta["source"] == "live"
    assert (meta["width"],meta["height"]) == (3,2)
    assert meta["origin_x"] == -1
    assert math.isclose(meta["origin_yaw"],math.pi/2)
    import io
    from PIL import Image
    with Image.open(io.BytesIO(png)) as image:
        assert list(image.getdata()) == [20,245,245,245,20,127]


def test_sensor_rate_is_measured_and_goes_zero_on_stale():
    rate=RateCounter()
    now=time.monotonic()
    for i in range(21):
        rate.add(now-1+i*.05)
    assert math.isclose(rate.hz(now),20,rel_tol=1e-6)
    assert rate.hz(now+1.1) == 0
    assert rate.age(now+1.1) > 1


def test_esp32_safety_raw_telemetry_not_inferred_from_odom(bridge):
    bridge._odom_callback(odometry())
    assert not bridge.snapshot()["esp32"]["available"]
    assert not bridge.snapshot()["safety_available"]
    bridge._telemetry_callback("encoder_left",NS(data=123))
    bridge._telemetry_callback("rpm_left",NS(data=0.0))
    bridge._telemetry_callback("pwm_left",NS(data=0))
    bridge._safety_callback(NS(data=True))
    status=bridge.snapshot()
    assert status["esp32"]["telemetry"]["encoder_left"]["value"] == 123
    assert status["esp32"]["telemetry"]["pwm_left"]["value"] == 0
    assert status["safety_available"] and status["safety_stop"]
    bridge.rates["safety"].samples=[time.monotonic()-2]
    for value in bridge.esp32_data.values():
        value["received"]-=2
    status=bridge.snapshot()
    assert not status["esp32"]["available"]
    assert not status["safety_available"]
    assert all(v["value"] is None for v in status["esp32"]["telemetry"].values())


def test_nav_lifecycle_disappearance_and_late_reply_cannot_resurrect(bridge):
    bridge.node=fake_node()
    ready=[True]
    future=Future()
    bridge.types={"GetState":NS(Request=lambda:NS())}
    bridge.lifecycle_clients={"amcl":NS(service_is_ready=lambda:ready[0],call_async=lambda _:future)}
    bridge._lifecycle_timer()
    future.set_result(NS(current_state=NS(label="active")))
    assert bridge.snapshot()["lifecycle_states"]["amcl"] == "active"
    ready[0]=False
    bridge._lifecycle_timer()
    assert bridge.snapshot()["lifecycle_states"]["amcl"] == "unavailable"
    bridge._lifecycle_result("amcl",future)
    assert bridge.snapshot()["lifecycle_states"]["amcl"] == "unavailable"
    ready[0]=True
    pending=Future()
    bridge.lifecycle_clients["amcl"].call_async=lambda _:pending
    bridge._lifecycle_timer()
    bridge.lifecycle_sent["amcl"]-=4
    bridge._lifecycle_timer()
    assert pending.cancelled()
    assert not bridge.lifecycle_pending["amcl"]


def test_nav_action_server_discovery_loss_resets_cached_ready(bridge):
    bridge.node=fake_node()
    ready=[True]
    bridge.action_client=NS(server_is_ready=lambda:ready[0])
    bridge._graph_timer()
    assert bridge.snapshot()["action_server_available"]
    assert bridge.nav_state == "IDLE"
    ready[0]=False
    bridge._graph_timer()
    assert bridge.nav_state == "NOT_READY"
    assert not bridge.snapshot()["action_server_available"]


def test_STOP_before_goal_acceptance_cancels_late_handle(bridge):
    # Emulated asynchronous action acceptance only; no send_goal or ROS startup.
    canceled=[]
    result=Future()
    handle=NS(accepted=True,cancel_goal_async=lambda:canceled.append(True),get_result_async=lambda:result)
    bridge.nav_state="NAVIGATING"
    bridge.cancel_pending=True
    reply=Future();reply.set_result(handle)
    bridge._goal_response(reply)
    assert canceled == [True]
    result.set_result(NS(status=5))
    assert bridge.nav_state == "CANCELED"
    assert not bridge.cancel_pending


def test_map_loaded_requires_actual_publisher_not_cached_grid(live_app):
    b=live_app.state.runtime.bridge
    grid=NS(header=header(),info=NS(width=3,height=2,resolution=.1,origin=pose()),data=[0]*6)
    b._map_callback(grid)
    b.node_names={"amcl"}
    assert not live_app.state.runtime.status()["map_loaded"]
    b.topic_publishers["/map"]=1
    assert live_app.state.runtime.status()["map_loaded"]
    b.topic_publishers["/map"]=0
    assert not live_app.state.runtime.status()["map_loaded"]


def test_message_serialization_to_fake_ros_transport_only():
    # No ROS node/context/transport is created and production config stays locked.
    # The injected callback enables only this in-memory adapter contract test.
    b=RosBridge(logging.getLogger("fake-transport"),MapCache(),lambda:True)
    b.node=fake_node()
    b.node.get_clock=lambda:NS(now=lambda:NS(to_msg=lambda:"FAKE_STAMP"))
    def stamped_pose():
        return NS(header=NS(frame_id="",stamp=None),pose=NS(
            position=NS(x=0,y=0,z=0),orientation=NS(x=0,y=0,z=0,w=0)))
    goals=[]
    def send(goal,**kwargs):
        goals.append(goal)
        future=Future();future.set_result(NS(accepted=False))
        return future
    b.types={"NavigateToPose":NS(Goal=lambda:NS(pose=stamped_pose()))}
    b.action_client=NS(wait_for_server=lambda _:True,send_goal_async=send)
    assert b.send_goal(1.2,-.4,90)[0]
    goal=goals[0]
    assert goal.pose.header.frame_id == "map"
    assert goal.pose.header.stamp == "FAKE_STAMP"
    assert goal.pose.pose.position.x == 1.2 and goal.pose.pose.position.y == -.4
    assert math.isclose(goal.pose.pose.orientation.z,math.sqrt(.5))
    assert math.isclose(goal.pose.pose.orientation.w,math.sqrt(.5))
    initial=[]
    def initial_message():
        msg=stamped_pose()
        msg.pose=NS(pose=msg.pose,covariance=[0.0]*36)
        return msg
    b.types["PoseWithCovarianceStamped"]=initial_message
    b.initial_pose_pub=NS(publish=initial.append)
    assert b.set_initial_pose(2,3,-90)
    assert initial[0].header.frame_id == "map"
    assert initial[0].pose.pose.position.x == 2
    assert math.isclose(initial[0].pose.pose.orientation.z,-math.sqrt(.5))
    assert initial[0].pose.covariance[0] == .25


def test_direct_zero_twist_serialization_works_while_lock_is_closed(bridge):
    values=[]
    bridge.node=fake_node()
    bridge.types={"Twist":lambda:NS(linear=NS(x=0,y=0,z=0),angular=NS(x=0,y=0,z=0))}
    bridge.twist_pub=NS(publish=values.append)
    bridge._publish_twist(0,0)
    assert len(values) == 1
    assert values[0].linear.x == 0 and values[0].angular.z == 0


def test_stale_scan_and_zero_stamp_paths_are_cleared(bridge):
    bridge.scan_visual={"frame":"map","points":[[1,2]],"timestamp":0,
                        "_received":time.monotonic()-1}
    bridge.local_path={"frame":"map","points":[[1,2]],"timestamp":0,
                       "_received":time.monotonic()-16}
    visual=bridge.visual_snapshot()
    assert visual["scan"]["points"] == []
    assert visual["local_path"]["points"] == []
    assert visual["scan"]["unavailable_reason"] == "STALE"
    assert "_received" not in visual["scan"]


def test_nonfinite_pose_never_becomes_fake_valid_pose(bridge):
    message=odometry()
    message.pose.pose.position.x=float("nan")
    bridge._odom_callback(message)
    assert bridge.snapshot()["odom"]["available"] is False
    assert bridge.snapshot()["odom"]["x"] is None


def test_stop_invalidates_preview_and_readiness_lease(live_app):
    r=live_app.state.runtime
    r.previews["obsolete"]={"expires":time.monotonic()+60}
    r._goal_gate_pass_time=time.monotonic()
    with TestClient(live_app) as client:
        assert client.post("/api/v1/stop").status_code == 200
    assert not r.previews
    assert r._goal_gate_pass_time == 0
    assert r.command_epoch == 1


def test_old_terminal_action_status_does_not_complete_new_waypoint(bridge):
    bridge.nav_state="NAVIGATING"
    bridge.active_goal={"x":1,"y":2,"yaw_deg":0}
    old=NS(status=4,goal_info=NS(stamp=NS(sec=1,nanosec=0)))
    bridge._nav_status_callback(NS(status_list=[old]))
    assert bridge.nav_state == "NAVIGATING"
    bridge.active_goal=None
    bridge._nav_status_callback(NS(status_list=[old]))
    assert bridge.nav_state == "SUCCEEDED"  # external goal monitor still works


def test_each_ws_client_receives_slow_layers(live_app):
    with TestClient(live_app) as client:
        with client.websocket_connect("/ws/realtime") as a:
            first=a.receive_json()
            with client.websocket_connect("/ws/realtime") as b:
                second=b.receive_json()
            assert "global_path" in first["visual"]
            assert "global_costmap" in second["visual"]


def test_DEMO_STILL_ISOLATED_and_visual_files_frozen():
    root=Path(__file__).resolve().parents[1]
    expected={"index.html":"0bfc0f37234d15115415de163ecc8c1da630dca0932490df77d98db9d4f17a37",
              "style.css":"cc5ef718d9827aed793234915034cd4e138fce733e616a8d036828fc5ab3000a"}
    for name,value in expected.items():
        assert hashlib.sha256((root/"web_control"/name).read_bytes()).hexdigest()==value
    after=(root/"web_control/app.js").read_text()
    # Golden engine/control hashes captured from the approved V2 (no backup dependency).
    spans=[("  function demoTick()", "  async function api(",
            "a7a75acd44dc81d668a66f97a80eba358d34f4df37b4aefd5206e0d48f082dbd"),
           ('  $("demoPlay").onclick', '  const pressedKeys=', "6191db7f56d41825a02cab61063b09f9933b53a6fcd91c6181c2909cd806a331")]
    for start,end,expected_hash in spans:
        block=after[after.index(start):after.index(end)]
        assert hashlib.sha256(block.encode()).hexdigest()==expected_hash
    assert "if(demo) return demoAPI(path,body);" in after
    assert 'if(demo) return;' in after
