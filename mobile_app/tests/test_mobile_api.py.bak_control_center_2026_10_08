import math

from fastapi.testclient import TestClient

from agv_mobile_api import (
    MapCache,
    TeleopSafety,
    build_sample_map,
    clamp_teleop,
    create_app,
    default_status,
    map_to_pixel,
    normalize_yaw_deg,
    pixel_to_map,
    quaternion_to_yaw_deg,
    serialize_battery,
    selected_map_info,
    yaw_to_quaternion,
)


def test_map_coordinate_round_trip_with_rotated_origin():
    geometry = dict(
        width=640, height=480, resolution=0.05,
        origin_x=-8.4, origin_y=2.1, origin_yaw=math.radians(17.0),
    )
    for point in ((-2.3, 7.4), (0.0, 0.0), (6.25, 10.1)):
        pixel = map_to_pixel(*point, **geometry)
        restored = pixel_to_map(*pixel, **geometry)
        assert math.dist(point, restored) < geometry["resolution"] * 1e-6


def test_pixel_map_round_trip_uses_top_left_y_inversion():
    geometry = dict(
        width=100, height=80, resolution=0.1,
        origin_x=-5.0, origin_y=-4.0, origin_yaw=0.0,
    )
    bottom_left = pixel_to_map(0, 79, **geometry)
    top_left = pixel_to_map(0, 0, **geometry)
    assert top_left[1] > bottom_left[1]
    pixel = map_to_pixel(*bottom_left, **geometry)
    assert math.isclose(pixel[0], 0.0, abs_tol=1e-12)
    assert math.isclose(pixel[1], 79.0, abs_tol=1e-12)


def test_yaw_quaternion_conversion_and_normalization():
    for angle in (-179.5, -90.0, 0.0, 90.0, 179.5):
        x, y, z, w = yaw_to_quaternion(angle)
        assert math.isclose(
            quaternion_to_yaw_deg(x, y, z, w), angle, abs_tol=1e-9)
    assert normalize_yaw_deg(370.0) == 10.0
    assert normalize_yaw_deg(-190.0) == 170.0
    assert normalize_yaw_deg(180.0) == 180.0


def test_teleop_clamp():
    assert clamp_teleop(9.0, -9.0) == (0.30, -0.80)
    assert clamp_teleop(-9.0, 9.0) == (-0.30, 0.80)


def test_deadman_publishes_one_zero_after_expiry():
    published = []
    deadman = TeleopSafety(lambda linear, angular: published.append((linear, angular)))
    linear, angular, ttl = deadman.command(0.2, 0.5, 350, now=10.0)
    assert (linear, angular, ttl) == (0.2, 0.5, 350)
    assert deadman.tick(now=10.34) is False
    assert deadman.tick(now=10.36) is True
    assert deadman.tick(now=11.0) is False
    assert published == [(0.2, 0.5), (0.0, 0.0)]


def test_status_serialization_shape():
    status = default_status()
    assert status["connected"] is True
    assert status["ros_ready"] is False
    assert set(status["rates"]) == {
        "odom_hz", "scan_hz", "scan_filtered_hz", "imu_hz",
        "filtered_odom_hz", "map_hz",
    }
    assert status["nav_state"] == "NOT_READY"
    assert status["navigation_ready"] is False
    assert status["map_loaded"] is False


def test_missing_selected_map_is_explicit(tmp_path):
    result = selected_map_info(tmp_path / "missing.yaml")
    assert result["selected"] is False
    assert result["valid"] is False
    assert "not found" in result["error"]


def test_battery_serialization():
    class Reading:
        state = "AVAILABLE"
        voltage = 11.03
        percent = 56.0
        current = 0.13
        power = 1.5
        detail = "INA219 bus=1 address=0x41"

    value = serialize_battery(Reading())
    assert value == {
        "available": True, "voltage": 11.03, "percent": 56.0,
        "current": 0.13, "power": 1.5,
        "detail": "INA219 bus=1 address=0x41",
    }


def test_map_metadata_and_png_cache():
    cache = MapCache()
    build_sample_map(cache)
    meta, png = cache.snapshot()
    assert meta["width"] == 240
    assert meta["height"] == 180
    assert meta["resolution"] == 0.05
    assert meta["source"] == "mock"
    assert png.startswith(b"\x89PNG\r\n\x1a\n")


def test_api_health_map_and_validation_errors():
    app = create_app(mock=True, start_runtime=False)
    app.state.runtime.bridge.start()
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json() == {
            "ok": True, "api": "TOTE AGV Mobile API", "version": "1.0",
            "ros_ready": False, "mock": True,
        }
        assert client.get("/api/v1/map/meta").status_code == 200
        assert client.get("/api/v1/map/image.png").headers["content-type"] == "image/png"
        assert client.post("/api/v1/teleop", json={"linear": "bad"}).status_code == 422
        assert client.post("/api/v1/teleop", json={
            "linear": 5.0, "angular": -5.0, "ttl_ms": 350,
        }).json()["linear"] == 0.30


def test_api_not_ready_errors_are_explicit():
    app = create_app(mock=False, start_runtime=False)
    with TestClient(app) as client:
        response = client.post("/api/v1/nav/goal", json={
            "x": 1.0, "y": 0.5, "yaw_deg": 90,
        })
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "NOT_READY"
        response = client.post("/api/v1/mode/navigation")
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "NOT_READY"
