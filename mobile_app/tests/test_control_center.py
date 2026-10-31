"""Software-only tests. No ROS startup, publisher, goal or hardware access."""
import logging
import math
import time
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient
from agv_mobile_api import (
    CommandArbiter, ControlAuth, MapCache, RosBridge, StructuredEventLog,
    create_app, map_to_pixel, pixel_to_map,
)


@pytest.fixture
def mock_app():
    app = create_app(mock=True, start_runtime=False)
    app.state.runtime.bridge.start()
    return app


def point(x=0.0, y=0.0, yaw=0.0, wait=0.0):
    return {"x": x, "y": y, "yaw_deg": yaw, "wait_sec": wait}


def preview(client, points=None, kind="goal", headers=None):
    response = client.post("/api/v1/control/preview", json={
        "kind": kind, "points": points or [point()]}, headers=headers)
    assert response.status_code == 200
    return response.json()


def goal_body(plan):
    result = {**plan["points"][0], "preview_id": plan["preview_id"]}
    if len(plan["points"]) > 1 or result["wait_sec"]:
        result["waypoints"] = plan["points"]
    return result


def test_assets_and_existing_map_compatibility(mock_app):
    with TestClient(mock_app) as client:
        for url in ("/control", "/control-assets/app.js", "/control-assets/style.css",
                    "/map", "/web/coordinates.js", "/web/app.js"):
            assert client.get(url).status_code == 200
        assert client.get("/api/v1/control/capabilities").json()["waypoint_execution"]
        assert client.get("/api/v1/status").json()["mock"] is True


def test_production_is_hard_locked_even_with_pin(monkeypatch):
    monkeypatch.setenv("AGV_CONTROL_PIN", "test-only-pin")
    app = create_app(mock=False, start_runtime=False)
    r = app.state.runtime
    attempted = []
    r.bridge._publish_twist = lambda *args: attempted.append(args)
    r.bridge.send_goal = lambda *args: attempted.append(args)
    r.bridge.set_initial_pose = lambda *args: attempted.append(args)
    with TestClient(app) as client:
        token = client.post("/api/v1/control/session", json={"pin": "test-only-pin"}).json()["token"]
        for url, body in (("/api/v1/teleop", {"linear": .1}),
                          ("/api/v1/nav/goal", point()),
                          ("/api/v1/localization/initial_pose", point())):
            response = client.post(url, json=body, headers={"X-AGV-Token": token})
            assert response.status_code == 503
            assert response.json()["detail"]["code"] == "NOT_READY"
        assert not client.get("/api/v1/nav/readiness").json()["ready"]
        assert not client.get("/api/v1/control/capabilities").json()["manual_drive"]
        assert client.get("/api/v1/status").json()["control"]["live_locked"]
    assert attempted == []


def test_auth_fail_closed_session_ttl_and_attempt_limit(monkeypatch):
    config = {"auth": {"enabled": True, "pin_env": "TOTE_TEST_PIN"}}
    auth = ControlAuth(config)
    monkeypatch.delenv("TOTE_TEST_PIN", raising=False)
    assert auth.login("any") is None
    assert not auth.valid(None)
    monkeypatch.setenv("TOTE_TEST_PIN", "mã-pin")
    assert auth.valid(auth.login("mã-pin"))
    assert auth.login("unicode-sai") is None
    monkeypatch.setenv("TOTE_TEST_PIN", "test")
    token = auth.login("test")
    assert auth.valid(token)
    auth._tokens[token] = time.monotonic() - 1
    assert not auth.valid(token)
    for _ in range(10):
        auth.login("bad")
    assert auth.login("test") is None


def test_session_logout_revokes_server_token(mock_app, monkeypatch):
    r = mock_app.state.runtime
    r.auth.enabled = True
    monkeypatch.setenv("AGV_CONTROL_PIN", "unit-pin")
    with TestClient(mock_app) as client:
        token = client.post("/api/v1/control/session", json={"pin": "unit-pin"}).json()["token"]
        assert r.auth.valid(token)
        client.post("/api/v1/control/session/logout", headers={"X-AGV-Token": token})
        assert not r.auth.valid(token)


def test_command_auth_cannot_be_bypassed_by_header_omission(mock_app):
    r = mock_app.state.runtime
    r.auth.enabled = True
    with TestClient(mock_app) as client:
        for url, body in (("/api/v1/teleop", {"linear": .1}),
                          ("/api/v1/nav/goal", point()),
                          ("/api/v1/localization/initial_pose", point())):
            assert client.post(url, json=body).status_code == 401
        # Emergency stop remains accessible without credentials; it can only stop.
        assert client.post("/api/v1/stop").status_code == 200


def test_png_revision_cannot_mismatch_map_geometry(mock_app):
    r = mock_app.state.runtime
    with TestClient(mock_app) as client:
        revision = client.get("/api/v1/map/meta").json()["revision"]
        assert client.get(f"/api/v1/map/image.png?r={revision}").status_code == 200
        r.map_cache.meta["revision"] += 1
        assert client.get(f"/api/v1/map/image.png?r={revision}").status_code == 409
        assert client.get("/api/v1/map/image.png").status_code == 200


def test_preview_never_dispatches_and_is_single_use(mock_app):
    r = mock_app.state.runtime
    with TestClient(mock_app) as client:
        plan = preview(client)
        assert plan["valid"]
        assert r.bridge.nav_state == "IDLE"
        assert client.post("/api/v1/nav/goal", json=goal_body(plan)).status_code == 202
        r.bridge.nav_state = "SUCCEEDED"
        r.arbiter.canceled()
        assert client.post("/api/v1/nav/goal", json=goal_body(plan)).status_code == 409


@pytest.mark.parametrize("target", [point(100,100), point(-5.375,0), point(3.025,0)])
def test_preview_outside_occupied_unknown_or_footprint_collision(mock_app, target):
    with TestClient(mock_app) as client:
        plan = preview(client, [target])
        assert not plan["valid"]
        assert plan["errors"]
        assert plan["preview_id"] is None


def test_preview_expiry_map_revision_binding_and_changed_coordinates(mock_app):
    r = mock_app.state.runtime
    with TestClient(mock_app) as client:
        plan = preview(client)
        r.previews[plan["preview_id"]]["expires"] = time.monotonic() - 1
        assert client.post("/api/v1/nav/goal", json=goal_body(plan)).status_code == 409
        plan = preview(client)
        r.map_cache.revision += 1
        r.map_cache.meta["revision"] += 1
        assert client.post("/api/v1/nav/goal", json=goal_body(plan)).status_code == 409
        plan = preview(client)
        body = goal_body(plan)
        body["x"] += .2
        assert client.post("/api/v1/nav/goal", json=body).status_code == 409


def test_initial_pose_separate_kind_and_conflict_gate(mock_app):
    with TestClient(mock_app) as client:
        plan = preview(client)
        assert client.post("/api/v1/localization/initial_pose", json=goal_body(plan)).status_code == 409
        plan = preview(client, kind="initial_pose")
        result = client.post("/api/v1/localization/initial_pose", json=goal_body(plan))
        assert result.status_code == 200
        assert result.json()["converged"] is False
        client.post("/api/v1/teleop", json={"linear": .1})
        plan = preview(client, kind="initial_pose")
        assert client.post("/api/v1/localization/initial_pose", json=goal_body(plan)).status_code == 409


def test_arbiter_rejects_duplicate_goal_manual_takeover_and_nav_during_manual(mock_app):
    r = mock_app.state.runtime
    with TestClient(mock_app) as client:
        assert client.post("/api/v1/teleop", json={"linear": .1}).status_code == 200
        assert client.post("/api/v1/nav/goal", json=point()).status_code == 409
        client.post("/api/v1/stop")
        plan = preview(client)
        assert client.post("/api/v1/nav/goal", json=goal_body(plan)).status_code == 202
        assert client.post("/api/v1/nav/goal", json=point(.1)).status_code == 409
        assert client.post("/api/v1/teleop", json={"linear": .1, "takeover": True}).status_code == 409
        assert r.bridge.nav_state == "NAVIGATING"
        assert client.post("/api/v1/stop").status_code == 200
        assert r.bridge.nav_state == "CANCELED"


def test_two_sessions_cannot_overwrite_manual_drive(mock_app, monkeypatch):
    r = mock_app.state.runtime
    r.auth.enabled = True
    monkeypatch.setenv("AGV_CONTROL_PIN", "unit-pin")
    with TestClient(mock_app) as client:
        a = client.post("/api/v1/control/session", json={"pin":"unit-pin"}).json()["token"]
        b = client.post("/api/v1/control/session", json={"pin":"unit-pin"}).json()["token"]
        headers_a, headers_b = {"X-AGV-Token":a}, {"X-AGV-Token":b}
        assert client.post("/api/v1/teleop", json={"linear":.1}, headers=headers_a).status_code == 200
        assert client.post("/api/v1/teleop", json={"linear":-.1}, headers=headers_b).status_code == 409
        assert client.post("/api/v1/teleop", json={"linear":.1}, headers=headers_a).status_code == 200
        client.post("/api/v1/stop")
        assert r.manual_owner is None
        assert client.post("/api/v1/teleop", json={"linear":-.1}, headers=headers_b).status_code == 200
        r.command_tick(now=time.monotonic()+1)
        assert r.manual_owner is None


def test_manual_deadman_worker_and_transport_loss_without_ros(mock_app):
    r = mock_app.state.runtime
    published = []
    r.bridge.teleop._publish = lambda *args: published.append(args)
    with TestClient(mock_app) as client:
        client.post("/api/v1/teleop", json={"linear": .1})
        r.command_tick(now=time.monotonic() + 1)
        assert published[-1] == (0.0, 0.0)
        assert not r.bridge.teleop.active
        assert r.status()["command_state"] == "IDLE"
        client.post("/api/v1/teleop", json={"linear": .1})
        r.transport_lost()
        assert published[-1] == (0.0, 0.0)
        assert r.arbiter.state == "STOPPED"


def test_mock_waypoint_sequence_wait_pause_resume_and_stop(mock_app):
    r = mock_app.state.runtime
    with TestClient(mock_app) as client:
        plan = preview(client, [point(0,0,0,2), point(.5,.3,90)])
        assert client.post("/api/v1/nav/goal", json=goal_body(plan)).status_code == 202
        r.bridge.goal_deadline = 0
        r.command_tick(now=10)
        assert r.sequence_index == 0
        r.command_tick(now=11)
        assert r.sequence_index == 0
        r.command_tick(now=12)
        assert r.sequence_index == 1
        assert client.post("/api/v1/control/sequence/pause").json()["state"] == "PAUSED"
        assert client.post("/api/v1/teleop", json={"linear": .1}).status_code == 409
        assert client.post("/api/v1/control/sequence/resume").status_code == 200
        r.bridge.goal_deadline = 0
        r.command_tick(now=13)
        assert r.sequence == []
        assert r.arbiter.state == "IDLE"
        plan = preview(client, [point(), point(.5,.3)])
        client.post("/api/v1/nav/goal", json=goal_body(plan))
        client.post("/api/v1/stop")
        assert not r.sequence
        assert not r.bridge.teleop.active


def test_failed_waypoint_aborts_queue(mock_app):
    r = mock_app.state.runtime
    with TestClient(mock_app) as client:
        plan = preview(client, [point(), point(.4,.3)])
        client.post("/api/v1/nav/goal", json=goal_body(plan))
        r.bridge.nav_state = "FAILED"
        r.command_tick()
        assert not r.sequence


def test_websocket_telemetry_ping_malformed_and_disconnect_deadman(mock_app):
    r = mock_app.state.runtime
    with TestClient(mock_app) as client:
        with client.websocket_connect("/ws/realtime") as ws:
            packet = ws.receive_json()
            assert packet["type"] == "telemetry"
            assert packet["status"]["mock"]
            assert packet["visual"]["global_costmap"]["points"]
            assert len(packet["visual"]["scan"]["points"]) <= 360
            ws.send_json({"type": "ping", "client_time_ms": 123})
            pong = ws.receive_json()
            assert pong["type"] == "pong"
            assert pong["client_time_ms"] == 123
            ws.send_json([])
            assert ws.receive_json()["type"] == "telemetry"
            client.post("/api/v1/teleop", json={"linear": .1})
        assert not r.bridge.teleop.active
        assert r.arbiter.state == "STOPPED"


def test_slow_layers_are_throttled(mock_app):
    r = mock_app.state.runtime
    first = r.realtime()
    second = r.realtime()
    assert "global_costmap" in first["visual"]
    assert set(second["visual"]) == {"scan"}
    r._visual_slow_time -= .6
    assert "global_costmap" in r.realtime()["visual"]


def test_event_and_preview_bounds(mock_app):
    r = mock_app.state.runtime
    for index in range(1000):
        r.events.add("INFO", "TEST", str(index))
    assert len(r.events.snapshot(999)) == 200
    assert r.events.snapshot(1)[0]["message"] == "999"
    with TestClient(mock_app) as client:
        for _ in range(40):
            preview(client)
        assert len(r.previews) <= 32


def test_scan_callback_downsamples_discards_nonfinite_and_preserves_frame():
    bridge = RosBridge(logging.getLogger("test"), MapCache())
    scan = NS(header=NS(frame_id="laser", stamp=NS(sec=10,nanosec=0)),
              ranges=[1.0, float("inf"), float("nan"), -1.0]*720,
              range_min=.05, range_max=12, angle_min=0, angle_increment=.01)
    bridge._scan_callback(scan)
    assert bridge.scan_visual["frame"] == "laser"
    assert len(bridge.scan_visual["points"]) <= 360
    assert all(math.isfinite(v) for p in bridge.scan_visual["points"] for v in p)


def test_costmap_callback_rotated_origin_and_bounded_payload():
    bridge = RosBridge(logging.getLogger("test"), MapCache())
    grid = NS(header=NS(frame_id="odom",stamp=NS(sec=10,nanosec=0)),
              info=NS(width=100,height=100,resolution=.1,
                      origin=NS(position=NS(x=2,y=3),orientation=NS(x=0,y=0,z=math.sqrt(.5),w=math.sqrt(.5)))),
              data=[80]*10000)
    bridge._costmap_callback(grid,"local")
    value=bridge.local_costmap
    assert len(value["points"]) <= bridge.max_costmap_points
    assert value["points"][0] == [1.95,3.05,80]
    assert value["frame"] == "odom"


def test_tf_layer_conversion_uses_message_time_and_hides_missing_tf(monkeypatch):
    import sys
    bridge = RosBridge(logging.getLogger("test"), MapCache())
    calls = []
    class Time:
        def __init__(self, nanoseconds):
            self.nanoseconds = nanoseconds
    monkeypatch.setitem(sys.modules, "rclpy.time", NS(Time=Time))
    class Buffer:
        def lookup_transform(self, target, source, stamp):
            calls.append((target, source, stamp.nanoseconds))
            return NS(transform=NS(translation=NS(x=2,y=3),
                rotation=NS(x=0,y=0,z=math.sqrt(.5),w=math.sqrt(.5))))
    bridge.tf_buffer = Buffer()
    bridge.local_path = {"frame":"odom", "points":[[1,0]], "timestamp":10}
    value = bridge.visual_snapshot()["local_path"]
    assert value["frame"] == "map"
    assert value["points"] == [[2.0,4.0]]
    assert calls == [("map","odom",10_000_000_000)]
    def missing(*args):
        raise ValueError("no TF")
    bridge.tf_buffer.lookup_transform = missing
    assert bridge.visual_snapshot()["local_path"]["points"] == []
    assert bridge.local_path["frame"] == "odom"  # original ROS layer retained


def test_existing_goal_ready_script_is_used_not_duplicate_gate(mock_app, monkeypatch):
    import agv_mobile_api as module
    r = mock_app.state.runtime
    r.mock = False
    r.config["safety"]["live_commands_enabled"] = True
    r.auth.enabled = True
    monkeypatch.setenv("AGV_CONTROL_PIN", "unit-pin")
    # Pure in-memory status + subprocess stub: no ROS/hardware command is created.
    value = {"selected_map":{"valid":True}, "map_loaded":True,
             "localization_state":"LOCALIZED", "nav2_active":True,"ros_ready":True,
             "map_identity_verified":True}
    monkeypatch.setattr(r,"status",lambda:value)
    calls=[]
    def run(args, **kwargs):
        calls.append((args,kwargs))
        return NS(returncode=1,stdout="READY FOR FIRST GOAL: NO",stderr="")
    monkeypatch.setattr(module.subprocess,"run",run)
    assert not r.goal_gate()["ready"]
    assert calls[0][0] == [str(module.WORKSPACE/"tools/goal_ready.sh")]
    assert calls[0][1]["timeout"] == 20
    assert "shell" not in calls[0][1]
    monkeypatch.setattr(module.subprocess,"run",lambda *a,**k:NS(returncode=0,stdout="PASS",stderr=""))
    assert r.goal_gate()["ready"]
    assert time.monotonic()-r._goal_gate_pass_time < 1


def test_saved_fallback_does_not_claim_live_map_loaded(mock_app):
    mock_app.state.runtime.map_cache.meta["source"]="saved"
    assert not mock_app.state.runtime.status()["map_loaded"]


def test_health_states_and_missing_battery_truth(mock_app):
    r = mock_app.state.runtime
    value = r.status()
    assert set(value["health"].values()) <= {"OK", "WARN", "FAIL", "OFF"}
    assert value["battery"]["percent"] is None  # sampler not started, never fake live percent


def test_arbiter_pause_fault_and_deadman_transition():
    arbiter=CommandArbiter(StructuredEventLog())
    arbiter.state="PAUSED"
    assert not arbiter.request_manual("IDLE")[0]
    assert not arbiter.request_navigation()[0]
    arbiter.state="FAULT"
    assert not arbiter.request_manual("IDLE")[0]
    arbiter.stopped()
    assert arbiter.sync("FAILED", False) == "STOPPED"  # explicit STOP acknowledges software fault
    assert arbiter.request_manual("IDLE")[0]
    assert arbiter.sync("IDLE",False)=="IDLE"


def test_shared_assets_no_icons_and_responsive_rules():
    root=Path(__file__).resolve().parents[1]
    for folder in ("web_control","web_map"):
        for path in (root/folder).glob("*"):
            if path.suffix not in (".js", ".css", ".html"):
                continue  # Historical backups are immutable, not served UI assets.
            text=path.read_text()
            assert "<svg" not in text
            assert "font-awesome" not in text.lower()
            assert "material-icons" not in text.lower()
            assert not any(0x1F300 <= ord(char) <= 0x1FAFF for char in text)
    css=(root/"web_control/style.css").read_text()
    assert "max-width:900px" in css
    assert "max-width:480px" in css
    assert "min-height:44px" in css
    assert "minmax(0,1fr)" in css
    for script in ("web_control/app.js","web_map/app.js"):
        text=(root/script).read_text()
        assert "ToteCoordinates" in text
        assert "localX / m.resolution" not in text


def test_control_center_v2_demo_controls_and_default_pause_contract():
    root = Path(__file__).resolve().parents[1]
    html = (root / "web_control/index.html").read_text(encoding="utf-8")
    js = (root / "web_control/app.js").read_text(encoding="utf-8")
    for text in (
        "DỮ LIỆU MÔ PHỎNG", "KHÔNG ĐIỀU KHIỂN ROBOT THẬT",
        "CHẠY MÔ PHỎNG", "TẠM DỪNG", "ĐẶT LẠI DEMO",
    ):
        assert text in html
    assert "running:false" in js
    assert "if(d.running) d.elapsed+=" in js
    assert "d.running=false;d.elapsed=0" in js
    assert 'if(demo) return;' in js  # no production WebSocket in browser demo
    assert 'if(demo) return demoAPI(path,body);' in js  # no production command API


def test_control_center_v2_live_missing_data_is_explicit_and_not_demo():
    root = Path(__file__).resolve().parents[1]
    html = (root / "web_control/index.html").read_text(encoding="utf-8")
    js = (root / "web_control/app.js").read_text(encoding="utf-8")
    assert "KHÔNG CÓ DỮ LIỆU ROBOT" in html
    assert "LIVE MODE KHÔNG DÙNG POSE GIẢ" in js
    assert "hasLiveRobot" in js
    app = create_app(mock=False, start_runtime=False)
    with TestClient(app) as client:
        value = client.get("/api/v1/status").json()
        assert value["mock"] is False
        assert value["pose"]["available"] is False
        assert value["localization_state"] != "LOCALIZED"
        assert value["navigation_ready"] is False


def test_control_center_v2_industrial_sections_and_command_lock_visible():
    root = Path(__file__).resolve().parents[1]
    html = (root / "web_control/index.html").read_text(encoding="utf-8")
    required = (
        "LỆNH ROBOT THẬT: KHÓA", "ĐIỀU KHIỂN TAY", "MỤC TIÊU TỌA ĐỘ",
        "DI CHUYỂN TƯƠNG ĐỐI", "VỊ TRÍ ĐÃ LƯU", "WAYPOINTS",
        "TRẠNG THÁI HỆ THỐNG", "CHẨN ĐOÁN", "NHẬT KÝ SỰ KIỆN",
        "VẬN HÀNH", "KỸ THUẬT", "TOÀN MÀN HÌNH",
    )
    for value in required:
        assert value in html


def test_control_center_v2_canvas_layers_and_touch_layout_contract():
    root = Path(__file__).resolve().parents[1]
    html = (root / "web_control/index.html").read_text(encoding="utf-8")
    css = (root / "web_control/style.css").read_text(encoding="utf-8")
    js = (root / "web_control/app.js").read_text(encoding="utf-8")
    for layer in ("ROBOT", "LASER", "GLOBAL PATH", "LOCAL PATH",
                  "GLOBAL COSTMAP", "LOCAL COSTMAP", "GOAL"):
        assert layer in html
    assert "drawGrid" in js
    assert "requestAnimationFrame(draw)" in js
    assert "touch-action: none" in css
    assert "overflow-x: hidden" in css
    assert "390" not in css  # responsive behavior is not tied to one phone model
