#!/usr/bin/env python3
"""Safe FastAPI/ROS 2 bridge for the TOTE AGV mobile controller.

The HTTP server deliberately remains available when ROS is absent.  It never
starts or stops a robot stack, and mode-changing endpoints are disabled until
the final map and the operational switching procedure have been validated.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import deque
from contextlib import asynccontextmanager
from functools import wraps
import hmac
import hashlib
import getpass
import io
import json
import logging
from logging.handlers import RotatingFileHandler
import math
import os
from pathlib import Path
import secrets
import socket
import stat
import subprocess
import threading
import time
from typing import Any, Callable, Literal

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from PIL import Image
import psutil
import yaml
from web_ultrasonic import channels_from_telemetry, guard_valid, explain_blockers
from command_mux_client import MuxAuthority, private_key, verify_local_keyboard
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from commissioning_operator_approval import local_keyboard_session_payload, write_private_new
from pi_esp32_bridge.commissioning_authorization import sign_payload, canonical


API_NAME = "TOTE AGV Mobile API"
API_VERSION = "1.0"
MAX_LINEAR = 0.10
MAX_ANGULAR = 0.30
DEFAULT_TTL_MS = 350
MIN_TTL_MS = 100
MAX_TTL_MS = 1000
WORKSPACE = Path(__file__).resolve().parents[2]
MOBILE_ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = MOBILE_ROOT / "web_map"
CONTROL_ROOT = MOBILE_ROOT / "web_control"
CONTROL_CONFIG_PATH = MOBILE_ROOT / "config" / "control_center.yaml"
MAP_SELECTION_FILE = WORKSPACE / "config" / "final_map_path.txt"
BATTERY_PROVIDER_PATH = (
    WORKSPACE / "src" / "pi_esp32_bridge" / "tools" / "battery_provider.py"
)
BATTERY_CONFIG_PATH = (
    WORKSPACE / "src" / "pi_esp32_bridge" / "config" / "oled_battery.yaml"
)


def load_control_config() -> dict[str, Any]:
    defaults = {
        "safety": {"live_commands_enabled": False},
        "auth": {"enabled": True, "pin_env": "AGV_CONTROL_PIN"}, 
        "realtime": {"rate_hz": 10.0, "max_scan_points": 360,
                     "max_costmap_points": 4000},
    }
    try:
        loaded = yaml.safe_load(CONTROL_CONFIG_PATH.read_text(encoding="utf-8")) or {}
        for section, values in loaded.items():
            if isinstance(values, dict) and isinstance(defaults.get(section), dict):
                defaults[section].update(values)
            else:
                defaults[section] = values
    except (OSError, yaml.YAMLError):
        pass
    return defaults


class StructuredEventLog:
    def __init__(self, maximum: int = 200):
        self._items: deque[dict[str, Any]] = deque(maxlen=maximum)
        self._lock = threading.Lock()

    def add(self, level: str, source: str, message: str) -> None:
        item = {
            "timestamp": time.time(), "level": level.upper(),
            "source": source, "message": message,
        }
        with self._lock:
            self._items.append(item)

    def snapshot(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._items)[-max(1, min(200, int(limit))):]


class ControlAuth:
    """Server-side PIN sessions; live commands fail closed until configured."""

    def __init__(self, config: dict[str, Any]):
        auth = config.get("auth", {})
        self.enabled = bool(auth.get("enabled", False))
        self.pin_env = str(auth.get("pin_env", "AGV_CONTROL_PIN"))
        self.ttl = max(60, min(3600, int(auth.get("session_ttl_sec", 1800))))
        self._tokens: dict[str, float] = {}
        self._attempts: deque[float] = deque(maxlen=10)
        self._lock = threading.Lock()

    def configured(self) -> bool:
        return bool(os.getenv(self.pin_env, "") or self._stored_pin())

    def _stored_pin(self) -> dict[str, str] | None:
        try:
            return json.loads((MOBILE_ROOT / 'config/control_pin.json').read_text())
        except (OSError, ValueError):
            return None

    def login(self, pin: str) -> str | None:
        expected = os.getenv(self.pin_env, "")
        now = time.monotonic()
        with self._lock:
            if len(self._attempts) == 10 and now - self._attempts[0] < 60:
                return None
            self._attempts.append(now)
        if not self.enabled:
            return "AUTH_DISABLED"
        stored = self._stored_pin() if not expected else None
        match = bool(expected and hmac.compare_digest(str(pin).encode(), expected.encode()))
        if stored:
            try:
                digest = hashlib.pbkdf2_hmac('sha256', pin.encode(), bytes.fromhex(stored['salt']), 200000).hex()
                match = hmac.compare_digest(digest, stored['digest'])
            except (KeyError, ValueError):
                match = False
        if not match:
            return None
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._tokens = {key: expiry for key, expiry in self._tokens.items()
                            if expiry > now}
            if len(self._tokens) >= 16:
                del self._tokens[next(iter(self._tokens))]
            self._tokens[token] = now + self.ttl
        return token

    def revoke(self, token: str | None) -> None:
        with self._lock:
            self._tokens.pop(token or "", None)

    def valid(self, token: str | None) -> bool:
        if not self.enabled:
            return True
        with self._lock:
            return bool(token and self._tokens.get(token, 0) > time.monotonic())

    def session_status(self, token: str | None) -> dict[str, Any]:
        with self._lock:
            remaining = max(0., self._tokens.get(token or '', 0.)-time.monotonic())
        return {'valid':not self.enabled or remaining>0.,
                'expires_in_sec':remaining if self.enabled else None}


class CommandArbiter:
    VALID = {"IDLE", "MANUAL", "NAVIGATING", "PAUSED", "STOPPED", "FAULT"}

    def __init__(self, events: StructuredEventLog):
        self.state = "IDLE"
        self.events = events
        self.lock = threading.Lock()

    def request_manual(self, nav_state: str, takeover: bool = False) -> tuple[bool, str]:
        with self.lock:
            if nav_state in ('NAVIGATING', 'UNKNOWN') or self.state == "NAVIGATING":
                return False, "Navigation is active; cancel or explicitly take over first"
            if self.state in ("FAULT", "PAUSED"):
                return False, f"Command conflict: {self.state}"
            self.state = "MANUAL"
        return True, "Manual control accepted"

    def request_navigation(self) -> tuple[bool, str]:
        with self.lock:
            if self.state in ("FAULT", "MANUAL", "NAVIGATING", "PAUSED"):
                return False, f"Command conflict: {self.state}; stop/cancel and wait first"
            self.state = "NAVIGATING"
        return True, "Navigation control accepted"

    def stopped(self, message: str = "Emergency stop") -> None:
        with self.lock:
            self.state = "STOPPED"
        self.events.add("WARN", "SAFETY", message)

    def canceled(self) -> None:
        with self.lock:
            self.state = "IDLE"

    def sync(self, nav_state: str, manual_active: bool) -> str:
        with self.lock:
            if manual_active:
                self.state = "MANUAL"
            elif nav_state in ('NAVIGATING', 'UNKNOWN'):
                self.state = "NAVIGATING"
            elif nav_state == "FAILED" and self.state != "STOPPED":
                self.state = "FAULT"
            elif nav_state in ("SUCCEEDED", "CANCELED") and self.state == "NAVIGATING":
                self.state = "IDLE"
            elif not manual_active and self.state == "MANUAL":
                self.state = "IDLE"
            return self.state


def selected_map_info(explicit_map: Path | None = None) -> dict[str, Any]:
    """Read the same explicit map selection used by agv-nav."""
    try:
        yaml_path = explicit_map
        if yaml_path is None:
            if not MAP_SELECTION_FILE.is_file():
                raise FileNotFoundError("no final map selected")
            selected = MAP_SELECTION_FILE.read_text(encoding="utf-8").strip()
            if not selected:
                raise ValueError("final map selection file is empty")
            yaml_path = Path(selected)
        yaml_path = yaml_path.expanduser().resolve()
        if not yaml_path.is_file():
            raise FileNotFoundError(f"map YAML not found: {yaml_path}")
        config = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
        image_path = Path(str(config["image"])).expanduser()
        if not image_path.is_absolute():
            image_path = yaml_path.parent / image_path
        image_path = image_path.resolve()
        if not image_path.is_file():
            raise FileNotFoundError(f"map image not found: {image_path}")
        with Image.open(image_path) as image:
            width, height = image.size
        return {
            "selected": True, "valid": True,
            "yaml": str(yaml_path), "image": str(image_path),
            "resolution": float(config["resolution"]),
            "width": int(width), "height": int(height),
            "origin": [float(value) for value in config["origin"][:3]],
        }
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as error:
        return {
            "selected": False, "valid": False, "yaml": None,
            "image": None, "error": str(error),
        }


def _finite(value: float, name: str) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def normalize_yaw_deg(angle: float) -> float:
    """Normalize degrees to [-180, 180), preserving an exact positive 180."""
    value = (_finite(angle, "yaw") + 180.0) % 360.0 - 180.0
    if math.isclose(value, -180.0, abs_tol=1e-12) and angle > 0.0:
        return 180.0
    return value


def yaw_to_quaternion(yaw_deg: float) -> tuple[float, float, float, float]:
    half = math.radians(_finite(yaw_deg, "yaw_deg")) / 2.0
    return 0.0, 0.0, math.sin(half), math.cos(half)


def quaternion_to_yaw_deg(x: float, y: float, z: float, w: float) -> float:
    yaw = math.atan2(
        2.0 * (w * z + x * y),
        1.0 - 2.0 * (y * y + z * z),
    )
    return normalize_yaw_deg(math.degrees(yaw))


def pixel_to_map(
    px: float,
    py: float,
    width: int,
    height: int,
    resolution: float,
    origin_x: float,
    origin_y: float,
    origin_yaw: float,
) -> tuple[float, float]:
    """Convert top-left image pixel coordinates to a ROS map coordinate."""
    if width <= 0 or height <= 0 or resolution <= 0.0:
        raise ValueError("invalid map geometry")
    local_x = (float(px) + 0.5) * resolution
    local_y = (height - float(py) - 0.5) * resolution
    cosine = math.cos(origin_yaw)
    sine = math.sin(origin_yaw)
    return (
        origin_x + cosine * local_x - sine * local_y,
        origin_y + sine * local_x + cosine * local_y,
    )


def map_to_pixel(
    x: float,
    y: float,
    width: int,
    height: int,
    resolution: float,
    origin_x: float,
    origin_y: float,
    origin_yaw: float,
) -> tuple[float, float]:
    """Convert a ROS map coordinate to top-left image pixel coordinates."""
    if width <= 0 or height <= 0 or resolution <= 0.0:
        raise ValueError("invalid map geometry")
    dx = float(x) - origin_x
    dy = float(y) - origin_y
    cosine = math.cos(origin_yaw)
    sine = math.sin(origin_yaw)
    local_x = cosine * dx + sine * dy
    local_y = -sine * dx + cosine * dy
    return (
        local_x / resolution - 0.5,
        height - local_y / resolution - 0.5,
    )


def clamp_teleop(linear: float, angular: float, limits=None) -> tuple[float, float]:
    linear = _finite(linear, "linear")
    angular = _finite(angular, "angular")
    return (
        max(-(limits['reverse_m_s'] if limits else MAX_LINEAR), min(limits['linear_m_s'] if limits else MAX_LINEAR, linear)),
        max(-(limits['angular_rad_s'] if limits else MAX_ANGULAR), min(limits['angular_rad_s'] if limits else MAX_ANGULAR, angular)),
    )


class TeleopSafety:
    """Server-side command clamp and deadman, independent of ROS for tests."""

    def __init__(self, publish: Callable[[float, float], None]):
        self._publish = publish
        self._lock = threading.Lock()
        self._active = False
        self._deadline = 0.0

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    def command(
        self,
        linear: float,
        angular: float,
        ttl_ms: int = DEFAULT_TTL_MS,
        now: float | None = None,
        limits=None,
    ) -> tuple[float, float, int]:
        linear, angular = clamp_teleop(linear, angular, limits)
        ttl_ms = max(MIN_TTL_MS, min(MAX_TTL_MS, int(ttl_ms)))
        now = time.monotonic() if now is None else float(now)
        with self._lock:
            self._active = True
            self._deadline = now + ttl_ms / 1000.0
            self._publish(linear, angular)
        return linear, angular, ttl_ms

    def tick(self, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else float(now)
        expired = False
        with self._lock:
            if self._active and now >= self._deadline:
                self._active = False
                expired = True
                self._publish(0.0, 0.0)
        return expired

    def stop(self) -> None:
        with self._lock:
            self._active = False
            self._deadline = 0.0
            self._publish(0.0, 0.0)


def empty_battery(detail: str = "not sampled") -> dict[str, Any]:
    return {
        "available": False,
        "voltage": None,
        "percent": None,
        "current": None,
        "power": None,
        "detail": detail,
    }


def serialize_battery(reading: Any) -> dict[str, Any]:
    available = str(getattr(reading, "state", "")).upper().endswith("AVAILABLE")
    # UNAVAILABLE also ends with AVAILABLE, so check it explicitly.
    if "UNAVAILABLE" in str(getattr(reading, "state", "")).upper():
        available = False
    def safe(name: str) -> float | None:
        value = getattr(reading, name, None)
        if value is None:
            return None
        value = float(value)
        return value if math.isfinite(value) else None
    return {
        "available": available,
        "voltage": safe("voltage") if available else None,
        "percent": safe("percent") if available else None,
        "current": safe("current") if available else None,
        "power": safe("power") if available else None,
        "detail": str(getattr(reading, "detail", "")),
    }


def default_status(mock: bool = False, selection: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "connected": True,
        "ros_ready": False,
        "mock": bool(mock),
        "mode": "IDLE",
        "pose": {"available": False, "frame": "map", "x": None, "y": None,
                 "yaw_deg": None},
        "heading": {"yaw_from_x_deg": None, "angle_to_y_deg": None,
                    "relative_yaw_deg": None},
        "velocity": {"linear": 0.0, "angular": 0.0},
        "nav_state": "NOT_READY",
        "navigation_ready": False,
        "localization_state": "NAVIGATION_NOT_ACTIVE",
        "map_loaded": False,
        "selected_map": selection if selection is not None else selected_map_info(),
        "nav_feedback": {"message": "Nav2 is not ready",
                         "distance_remaining": None,
                         "navigation_time_sec": None},
        "active_goal": None,
        "safety_stop": True,
        "rates": {"odom_hz": 0.0, "scan_hz": 0.0,
                  "scan_filtered_hz": 0.0, "imu_hz": 0.0,
                  "filtered_odom_hz": 0.0, "map_hz": 0.0},
        "sensors": {"lidar": False, "imu": False, "encoder": False,
                    "ina219": False},
        "system": {"pi_temp_c": None, "cpu_percent": 0.0,
                   "ram_percent": 0.0},
        "battery": empty_battery(),
    }


class RateCounter:
    def __init__(self, window: float = 3.0):
        self.window = window
        self.samples: list[float] = []

    def add(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        self.samples.append(now)
        self._trim(now)

    def _trim(self, now: float) -> None:
        cutoff = now - self.window
        while self.samples and self.samples[0] < cutoff:
            self.samples.pop(0)

    def hz(self, now: float | None = None) -> float:
        now = time.monotonic() if now is None else now
        self._trim(now)
        if len(self.samples) < 2 or not self.fresh(age=1.0, now=now):
            return 0.0
        duration = self.samples[-1] - self.samples[0]
        return (len(self.samples) - 1) / duration if duration > 0 else 0.0

    def age(self, now: float | None = None) -> float | None:
        now = time.monotonic() if now is None else now
        return max(0.0, now - self.samples[-1]) if self.samples else None

    def fresh(self, age: float = 2.0, now: float | None = None) -> bool:
        value = self.age(now)
        return value is not None and value <= age


class MapCache:
    def __init__(self):
        self.lock = threading.Lock()
        self.meta: dict[str, Any] | None = None
        self.png: bytes | None = None
        self.revision = 0
        self.updated_at = 0.0

    def invalidate_live(self, observed_at: float) -> None:
        """Discard an unloaded visualization, without expiring latched live maps."""
        with self.lock:
            if (self.meta and self.meta.get("source") == "live"
                    and self.updated_at <= observed_at):
                self.meta = None
                self.png = None
                self.revision += 1

    def update_grid(self, message: Any) -> None:
        width = int(message.info.width)
        height = int(message.info.height)
        if width <= 0 or height <= 0 or len(message.data) != width * height:
            return
        origin = message.info.origin
        origin_yaw = math.radians(quaternion_to_yaw_deg(
            origin.orientation.x, origin.orientation.y,
            origin.orientation.z, origin.orientation.w,
        ))
        stamp = message.header.stamp.sec + message.header.stamp.nanosec / 1e9
        pixels = bytearray(width * height)
        for image_y in range(height):
            source_y = height - 1 - image_y
            source = source_y * width
            target = image_y * width
            for x in range(width):
                occupancy = int(message.data[source + x])
                if occupancy < 0:
                    gray = 127
                elif occupancy >= 65:
                    gray = 20
                elif occupancy <= 25:
                    gray = 245
                else:
                    gray = int(245 - occupancy * 2.25)
                pixels[target + x] = max(0, min(255, gray))
        image = Image.frombytes("L", (width, height), bytes(pixels))
        output = io.BytesIO()
        image.save(output, format="PNG", optimize=True)
        with self.lock:
            self.revision += 1
            self.updated_at = time.monotonic()
            self.meta = {
                "available": True,
                "source": "live",
                "width": width,
                "height": height,
                "resolution": float(message.info.resolution),
                "origin_x": float(origin.position.x),
                "origin_y": float(origin.position.y),
                "origin_yaw": origin_yaw,
                "timestamp": stamp,
                "revision": self.revision,
                "grid_digest": hashlib.sha256(bytes(int(v)+1 for v in message.data)).hexdigest(),
            }
            self.png = output.getvalue()

    def update_saved(self, yaml_path: Path) -> bool:
        try:
            stat = yaml_path.stat()
            signature = f"{yaml_path}:{stat.st_mtime_ns}:{stat.st_size}"
            with self.lock:
                if self.meta and self.meta.get("signature") == signature:
                    return True
            with yaml_path.open("r", encoding="utf-8") as stream:
                config = yaml.safe_load(stream) or {}
            image_path = Path(str(config["image"]))
            if not image_path.is_absolute():
                image_path = yaml_path.parent / image_path
            image = Image.open(image_path).convert("L")
            output = io.BytesIO()
            image.save(output, format="PNG", optimize=True)
            origin = [float(item) for item in config["origin"]]
            with self.lock:
                self.revision += 1
                self.meta = {
                    "available": True,
                    "source": "saved",
                    "width": image.width,
                    "height": image.height,
                    "resolution": float(config["resolution"]),
                    "origin_x": origin[0],
                    "origin_y": origin[1],
                    "origin_yaw": origin[2],
                    "timestamp": stat.st_mtime,
                    "revision": self.revision,
                    "signature": signature,
                }
                self.png = output.getvalue()
            return True
        except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError):
            return False

    def snapshot(self) -> tuple[dict[str, Any] | None, bytes | None]:
        with self.lock:
            meta = dict(self.meta) if self.meta else None
            if meta:
                meta.pop("signature", None)
            return meta, self.png


def build_sample_map(cache: MapCache) -> None:
    width, height = 240, 180
    image = Image.new("L", (width, height), 242)
    pixels = image.load()
    for x in range(12, width - 12):
        pixels[x, 12] = pixels[x, height - 13] = 18
    for y in range(12, height - 12):
        pixels[12, y] = pixels[width - 13, y] = 18
    for x in range(55, 180):
        pixels[x, 78] = 35
    for y in range(78, 145):
        pixels[180, y] = 35
    output = io.BytesIO()
    image.save(output, format="PNG")
    with cache.lock:
        cache.revision += 1
        cache.meta = {
            "available": True, "source": "mock", "width": width,
            "height": height, "resolution": 0.05, "origin_x": -6.0,
            "origin_y": -4.5, "origin_yaw": 0.0,
            "timestamp": time.time(), "revision": cache.revision,
        }
        cache.png = output.getvalue()


class BatterySampler:
    def __init__(self, logger: logging.Logger, mock: bool = False):
        self.logger = logger
        self.mock = mock
        self.value = empty_battery("initializing")
        self.sampled_at = 0.0
        self.provider: Any = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.mock:
            self.value = {"available": True, "voltage": 11.7,
                          "percent": 75.0, "current": 0.13, "power": 1.52,
                          "detail": "MOCK INA219"}
            self.sampled_at = time.monotonic()
        else:
            self._load_provider()
        self._thread = threading.Thread(
            target=self._loop, name="battery-sampler", daemon=True)
        self._thread.start()

    def _load_provider(self) -> None:
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "agv_existing_battery_provider", BATTERY_PROVIDER_PATH)
            if spec is None or spec.loader is None:
                raise ImportError("provider spec unavailable")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.provider = module.load_battery_provider(
                str(BATTERY_CONFIG_PATH), self.logger)
            self.logger.info("Using existing battery provider: %s",
                             BATTERY_PROVIDER_PATH)
        except Exception as error:  # provider failure must not stop API
            self.value = empty_battery(f"provider load error: {error}")
            self.logger.warning("Battery provider unavailable: %s", error)

    def _loop(self) -> None:
        while not self._stop.is_set():
            if self.provider is not None:
                try:
                    self.value = serialize_battery(self.provider.sample())
                    self.sampled_at = time.monotonic()
                except Exception as error:
                    self.value = empty_battery(f"sample error: {error}")
                    self.sampled_at = time.monotonic()
            self._stop.wait(1.0)  # API sampling only; provider/calibration unchanged.

    def snapshot(self) -> dict[str, Any]:
        age = max(0.0, time.monotonic() - self.sampled_at) if self.sampled_at else None
        if not self.mock and self.value["available"] and (age is None or age > 3):
            return {**empty_battery("INA219 sample stale"), "age_sec": age}
        return {**dict(self.value), "age_sec": age}

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.5)


def optional_manual_status(value):
    robot = value.get('robot_safety') or {}
    sonar = value.get('ultrasonic') or {}
    status = robot.get('status') if isinstance(robot, dict) else {}
    guard = sonar.get('guard') if isinstance(sonar, dict) else {}
    status = status if isinstance(status, dict) else {}
    guard = guard if isinstance(guard, dict) else {}
    return status.get('ultrasonic_role')=='OPTIONAL_TELEMETRY' or guard.get('ultrasonic_role')=='OPTIONAL_TELEMETRY'


def initial_pose_comparison(requested, estimated):
    """Reported AMCL offset, never a physical accuracy certification."""
    valid = (isinstance(requested, dict) and isinstance(estimated, dict)
        and requested.get('frame') == estimated.get('frame') == 'map'
        and estimated.get('available') is True
        and all(type(p.get(k)) in (int,float) and math.isfinite(p[k])
                for p in (requested,estimated) for k in ('x','y','yaw_deg')))
    if not valid:return {'available':False,'requested':requested}
    dx,dy=estimated['x']-requested['x'],estimated['y']-requested['y']
    return {'available':True,'requested':dict(requested),'estimated':dict(estimated),
            'dx_m':dx,'dy_m':dy,'distance_m':math.hypot(dx,dy),
            'yaw_delta_deg':normalize_yaw_deg(estimated['yaw_deg']-requested['yaw_deg'])}


def manual_open_loop_status(status):
    """Bridge-validated signed mode; never infer this policy from PWM or RPM."""
    if not isinstance(status,dict):return False
    a=status.get('manual_approval') or {}
    if isinstance(a,dict) and a.get('scope')=='WEB_MANUAL_SESSION':
        from pi_esp32_bridge.commissioning_authorization import WEB_PROFILES,WEB_020_PROFILE
        limits=WEB_PROFILES.get(a.get('command_profile'));reviewed=a.get('command_profile')==WEB_020_PROFILE
        session=a.get('web_session_id')
        return bool(a.get('authorized') is True and a.get('operation_mode')=='MAPPING_MANUAL'
            and a.get('control_mode')=='MANUAL_OPEN_LOOP' and a.get('acceptance_stage')=='WEB_SESSION'
            and limits is not None and a.get('allowed_sources')==['WEB']
            and a.get('operator_stationary_observed') is reviewed and a.get('odometry_trusted') is False
            and a.get('physical_verification')==('SIGNED_OPERATOR_REVIEW' if reviewed else 'NOT_ASSERTED_BY_WEB_AUTH')
            and isinstance(session,str) and len(session)==32 and all(c in '0123456789abcdef' for c in session)
            and a.get('limits')==limits)
    if isinstance(a,dict) and a.get('scope')=='LOCAL_KEYBOARD':
        session=a.get('local_session_id')
        limits={'MAPPING_020_V1':{'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05},
                'MAPPING_020_V2':{'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.15}}.get(a.get('command_profile'))
        return bool(a.get('authorized') is True and a.get('operation_mode')=='MAPPING_MANUAL'
            and a.get('control_mode')=='MANUAL_OPEN_LOOP' and a.get('acceptance_stage')=='LOCAL_SESSION'
            and limits is not None and a.get('allowed_sources')==['KEYBOARD']
            and a.get('operator_stationary_observed') is False and a.get('odometry_trusted') is False
            and a.get('physical_verification')=='NOT_ASSERTED_BY_LOCAL_AUTH'
            and isinstance(session,str) and len(session)==32 and all(c in '0123456789abcdef' for c in session)
            and a.get('limits')==limits)
    return bool(isinstance(a,dict) and a.get('authorized') is True
        and a.get('scope')=='MANUAL_SUPERVISED' and a.get('operation_mode')=='MAPPING_MANUAL'
        and a.get('control_mode')=='MANUAL_OPEN_LOOP' and a.get('acceptance_stage') in ('INITIAL_TRIAL','FULL_ACCEPTANCE')
        and a.get('command_profile')=='MAPPING_020_V1' and a.get('allowed_sources')==['KEYBOARD']
        and a.get('operator_stationary_observed') is True and a.get('odometry_trusted') is False
        and a.get('limits')=={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05})


def navigation_transport_ready(value, *, stationary=False):
    from pi_esp32_bridge.commissioning_authorization import NAV_SCOPE,NAV_PROFILES
    robot=value.get('robot_safety') or {};rs=robot.get('status') or {};a=rs.get('manual_approval') or {}
    tx=rs.get('stop_transaction') or {};u=rs.get('uart') or {};b=rs.get('command_boundary') or {}
    ready=bool(value.get('mode')=='NAVIGATION' and robot.get('fresh') is True and rs.get('core_telemetry_fresh') is True
        and rs.get('motion_permitted') is True and a.get('authorized') is True and a.get('scope')==NAV_SCOPE
        and a.get('operation_mode')=='NAVIGATION_AUTO' and a.get('allowed_sources')==['NAV2']
        and a.get('odometry_trusted') is True and a.get('command_profile') in NAV_PROFILES and a.get('limits')==NAV_PROFILES[a['command_profile']]
        and b.get('require_arbiter') is True and b.get('owner_fault') is False
        and u.get('command_protocol')=='R1' and u.get('stop_confirmation_pending') is False)
    return ready and (not stationary or tx.get('navigation_start_ready') is True)


def manual_transport_ready(value, *, stationary=False):
    """Consume the existing Bridge's signed-review result; no sonar or ARM action."""
    if not isinstance(value, dict):return False
    robot = value.get('robot_safety') or {}
    if not isinstance(robot, dict):return False
    status = robot.get('status') or {}
    if not isinstance(status, dict):return False
    approval = status.get('manual_approval') or {};uart = status.get('uart') or {}
    boundary = status.get('command_boundary') or {};tx = status.get('stop_transaction') or {}
    if not all(isinstance(x, dict) for x in (robot, status, approval, uart, boundary, tx)):return False
    sources = approval.get('allowed_sources')
    ready = bool(robot.get('fresh') is True and status.get('ultrasonic_role')=='OPTIONAL_TELEMETRY'
        and status.get('motion_permitted') is True and status.get('core_telemetry_fresh') is True
        and approval.get('authorized') is True and approval.get('scope') in ('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION')
        and approval.get('operation_mode')=='MAPPING_MANUAL'
        and approval.get('control_mode') in (None, 'MANUAL_OPEN_LOOP')
        and (approval.get('control_mode') is None or manual_open_loop_status(status))
        and isinstance(sources, list) and 1 <= len(sources) <= 2
        and all(x in ('WEB', 'KEYBOARD') for x in sources)
        and uart.get('command_protocol')=='R1' and uart.get('stop_confirmation_pending') is False
        and boundary.get('require_arbiter') is True and boundary.get('owner_fault') is False)
    if stationary:
        sent, ack = tx.get('last_stop_sent_mono'), tx.get('last_stop_ack_mono')
        observed_stop = tx.get('manual_start_ready') is True if manual_open_loop_status(status) else tx.get('stationary_verified') is True
        ready = bool(ready and observed_stop
            and all(type(x) in (int, float) and math.isfinite(x) for x in (sent, ack))
            and 0 < sent <= ack)
    return ready


class RosBridge:
    """Owns ROS entities while exposing thread-safe snapshots to FastAPI."""

    def __init__(self, logger: logging.Logger, map_cache: MapCache,
                 commands_allowed: Callable[[], bool] | None = None):
        self.logger = logger
        self.commands_allowed = commands_allowed or (lambda: False)
        self.motion_allowed = self.commands_allowed
        self.map_cache = map_cache
        self.lock = threading.RLock()
        self.node: Any = None
        self.executor: Any = None
        self.thread: threading.Thread | None = None
        self.started = False
        self.ros_error = "ROS not started"
        self.pose = {"available": False, "frame": "map", "x": None,
                     "y": None, "yaw_deg": None}
        self.odom_pose: dict[str, Any] | None = None
        self.filtered_pose: dict[str, Any] | None = None
        self.amcl_pose: dict[str, Any] | None = None
        self.imu_data: dict[str, Any] | None = None
        self.esp32_data: dict[str, dict[str, Any]] = {}
        self.ultrasonic_guard = None
        self.ultrasonic_guard_seen = None
        self._ultrasonic_future = None
        self._ultrasonic_sent = 0.
        self.robot_safety = None
        self.robot_safety_seen = None
        self._robot_safety_future = None
        self._robot_safety_sent = 0.
        self.tf_health = {name: {"available": False, "status": "UNAVAILABLE"}
                          for name in ("map_to_odom", "odom_to_base_link", "base_link_to_laser")}
        self.action_server_available = False
        self.topic_publishers: dict[str, int] = {}
        self.cancel_pending = False
        self.lifecycle_states: dict[str, str] = {}
        self.action_phase = 'IDLE'
        self.nav_error_code = None
        self.nav_error_msg = None
        self.localization_required = False
        self.initial_pose_requested_at = None
        self.initial_pose_request = None
        self.initial_pose_requested_monotonic = None
        self.amcl_sequence = 0
        self.initial_amcl_sequence = 0
        self.initial_amcl_stamp = None
        self.amcl_request_candidate = False
        self.localization_timing: dict[str, Any] = {}
        self.localization_confirmation = {"state": "WAITING_FOR_INITIAL_POSE", "reason": "Chưa có vị trí AMCL và TF map hợp lệ"}
        self.stop_status = {'state': 'IDLE', 'confirmed': False}
        self.nav_parameters = {}
        self._parameter_pending = {}
        self._parameter_sent = {}
        self.lifecycle_pending: dict[str, bool] = {}
        self.lifecycle_sent: dict[str, float] = {}
        self.lifecycle_seen: dict[str, float] = {}
        self.lifecycle_futures: dict[str, Any] = {}
        self.velocity = {"linear": 0.0, "angular": 0.0}
        self.relative_origin: float | None = None
        self.safety_stop = True
        self.nav_state = "NOT_READY"
        self.nav_message = "Nav2 is not ready"
        self.distance_remaining: float | None = None
        self.estimated_time_remaining: float | None = None
        self.navigation_time: float | None = None
        self.active_goal: dict[str, float] | None = None
        self.goal_handle: Any = None
        self.goal_id: str | None = None
        self.stop_repeats = 0
        self.node_names: set[str] = set()
        self.rates = {name: RateCounter() for name in (
            "odom", "scan", "scan_filtered", "imu", "filtered_odom", "map",
            "encoder", "amcl", "safety",
        )}
        self.visual_lock = threading.Lock()
        realtime_config = load_control_config().get("realtime", {})
        self.max_scan_points = max(1, min(720, int(realtime_config.get("max_scan_points", 360))))
        self.max_costmap_points = max(1, min(8000, int(realtime_config.get("max_costmap_points", 4000))))
        self.scan_visual = {"frame": "base_link", "points": [], "timestamp": 0.0}
        self.global_path = {"frame": "map", "points": [], "timestamp": 0.0}
        self.local_path = {"frame": "map", "points": [], "timestamp": 0.0}
        self.global_costmap = {"frame": "map", "points": [], "timestamp": 0.0}
        self.local_costmap = {"frame": "odom", "points": [], "timestamp": 0.0}
        self.command_mux = None
        self.teleop = TeleopSafety(self._publish_twist)

    def start(self) -> None:
        try:
            import rclpy
            from action_msgs.msg import GoalStatusArray
            from action_msgs.srv import CancelGoal
            from geometry_msgs.msg import PoseWithCovarianceStamped, PoseStamped, Twist
            from lifecycle_msgs.srv import GetState
            from nav2_msgs.action import NavigateToPose, ComputePathToPose
            from nav2_msgs.srv import LoadMap
            from rcl_interfaces.msg import Log
            from rcl_interfaces.srv import GetParameters, SetParameters
            from nav_msgs.msg import OccupancyGrid, Odometry, Path as NavPath
            from rclpy.action import ActionClient
            from rclpy.executors import MultiThreadedExecutor
            from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
            from sensor_msgs.msg import Imu, LaserScan
            from std_msgs.msg import Bool, Float32, Int32, String
            from std_srvs.srv import Trigger
            from tf2_ros import Buffer, TransformListener

            self.types = {
                "rclpy": rclpy, "Twist": Twist,
                "PoseWithCovarianceStamped": PoseWithCovarianceStamped,
                "NavigateToPose": NavigateToPose, "CancelGoal": CancelGoal,
                "PoseStamped":PoseStamped,"ComputePathToPose":ComputePathToPose,
                "GetState": GetState,
                "LoadMap": LoadMap, "GetParameters": GetParameters, "SetParameters": SetParameters, "Trigger": Trigger,
            }
            if not rclpy.ok():
                rclpy.init(args=None)
            self.node = rclpy.create_node("agv_mobile_api")
            self.web_input_pub = self.node.create_publisher(String, "/command/input/web", 1)
            self.control_pub = self.node.create_publisher(String, "/command/control", 1)
            self.priority_stop_pub = self.node.create_publisher(Bool, "/command/stop", 1)
            key_path = load_control_config().get('command_arbiter', {}).get('operator_key_path', '')
            self.command_mux = MuxAuthority(key_path,
                lambda raw: self.control_pub.publish(String(data=raw)),
                lambda raw: self.web_input_pub.publish(String(data=raw)),
                lambda: self.priority_stop_pub.publish(Bool(data=True)))
            self.node.create_subscription(String, '/command/status',
                lambda msg: self.command_mux.observe(msg.data), 1)
            self.node.create_timer(.1, self._command_mux_tick)
            self.initial_pose_pub = self.node.create_publisher(
                PoseWithCovarianceStamped, "/initialpose", 10)
            self.action_client = ActionClient(
                self.node, NavigateToPose, "/navigate_to_pose")
            # RViz input is a passive proposal; it never calls send_goal here.
            self.node.create_subscription(PoseStamped,'/goal_pose',self._rviz_goal_callback,10)
            self.rviz_admitted_publisher=self.node.create_publisher(PoseStamped,'/navigation/rviz_goal_admitted',10)
            self.node.create_subscription(PoseWithCovarianceStamped,'/navigation/initialpose_request',lambda msg:getattr(self,'rviz_initial_admission',lambda _:False)(msg),10)
            self.compute_path_client=ActionClient(self.node,ComputePathToPose,'/compute_path_to_pose')
            self.rviz_path_pub=self.node.create_publisher(NavPath,'/navigation/rviz_preview_path',
                QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL))
            self.rviz_target_pub=self.node.create_publisher(PoseStamped,'/navigation/rviz_preview_goal',
                QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL))
            self.cancel_client = self.node.create_client(
                CancelGoal, "/navigate_to_pose/_action/cancel_goal")
            self.load_map_client = self.node.create_client(LoadMap, '/map_server/load_map')
            self.ultrasonic_status_client = self.node.create_client(Trigger, '/ultrasonic/status')
            self.ultrasonic_ack_client = self.node.create_client(Trigger, '/ultrasonic/acknowledge')
            self.node.create_timer(.25, self._ultrasonic_timer)
            self.robot_safety_client = self.node.create_client(Trigger, '/robot/safety_status')
            self.local_authorize_client = self.node.create_client(Trigger, '/robot/authorize_motion')
            self.web_revoke_client = self.node.create_client(Trigger, '/robot/revoke_motion')
            self.node.create_timer(.1, self._robot_safety_timer)
            self.parameter_clients = {name: self.node.create_client(GetParameters, f'/{name}/get_parameters')
                                      for name in ('bt_navigator', 'controller_server', 'map_server')}
            self.nav_speed_setters={name:self.node.create_client(SetParameters,f'/{name}/set_parameters') for name in ('controller_server','velocity_smoother')}
            self.nav_speed_getters={name:self.node.create_client(GetParameters,f'/{name}/get_parameters') for name in self.nav_speed_setters}
            self.node.create_timer(5.0, self._parameter_timer)
            self.node.create_subscription(Log, '/rosout', self._navigation_log, QoSProfile(depth=20))
            regular = QoSProfile(depth=20)
            sensor_qos = QoSProfile(depth=5, reliability=ReliabilityPolicy.BEST_EFFORT)
            visual_qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
            map_qos = QoSProfile(
                history=HistoryPolicy.KEEP_LAST, depth=1,
                reliability=ReliabilityPolicy.RELIABLE,
                durability=DurabilityPolicy.TRANSIENT_LOCAL,
            )
            self.node.create_subscription(
                Odometry, "/odom", self._odom_callback, regular)
            self.node.create_subscription(
                Odometry, "/odometry/filtered", self._filtered_callback, regular)
            self.node.create_subscription(
                LaserScan, "/scan", self._scan_callback, sensor_qos)
            self.node.create_subscription(
                LaserScan, "/scan_filtered",
                self._filtered_scan_callback, visual_qos)
            self.node.create_subscription(
                Imu, "/imu/data_raw", self._imu_callback, sensor_qos)
            self.node.create_subscription(
                PoseWithCovarianceStamped, "/amcl_pose", self._amcl_callback, map_qos)
            self.node.create_subscription(
                OccupancyGrid, "/map", self._map_callback, map_qos)
            self.node.create_subscription(
                NavPath, "/plan",
                lambda msg: self._path_callback(msg, "global"), visual_qos)
            self.node.create_subscription(
                NavPath, "/local_plan",
                lambda msg: self._path_callback(msg, "local"), visual_qos)
            self.node.create_subscription(
                OccupancyGrid, "/global_costmap/costmap",
                lambda msg: self._costmap_callback(msg, "global"), visual_qos)
            self.node.create_subscription(
                OccupancyGrid, "/local_costmap/costmap",
                lambda msg: self._costmap_callback(msg, "local"), visual_qos)
            self.node.create_subscription(
                Bool, "/esp32_safety", self._safety_callback, regular)
            # Read the already-published ESP32 telemetry; no serial/hardware access.
            for key, topic, message_type in (
                ("encoder_left", "/encoder_left_raw", Int32),
                ("encoder_right", "/encoder_right_raw", Int32),
                ("rpm_left", "/wheel_rpm_left", Float32),
                ("rpm_right", "/wheel_rpm_right", Float32),
                ("pwm_left", "/motor_pwm_left", Int32),
                ("pwm_right", "/motor_pwm_right", Int32),
                ("ultrasonic_left_mm", "/ultrasonic_left", Float32),
                ("ultrasonic_center_mm", "/ultrasonic_center", Float32),
                ("ultrasonic_right_mm", "/ultrasonic_right", Float32),
            ):
                self.node.create_subscription(message_type, topic,
                    lambda msg, name=key: self._telemetry_callback(name, msg), sensor_qos)
            self.node.create_subscription(
                GoalStatusArray, "/navigate_to_pose/_action/status",
                self._nav_status_callback, regular)
            self.tf_buffer = Buffer()
            self.tf_listener = TransformListener(self.tf_buffer, self.node)
            lifecycle_names = (
                "map_server", "amcl", "planner_server", "controller_server",
                "behavior_server", "bt_navigator", "smoother_server",
                "velocity_smoother",
            )
            self.lifecycle_states = {name: "unknown" for name in lifecycle_names}
            self.lifecycle_pending = {name: False for name in lifecycle_names}
            self.lifecycle_clients = {
                name: self.node.create_client(GetState, f"/{name}/get_state")
                for name in lifecycle_names
            }
            self.node.create_timer(0.05, self._safety_timer)
            self.node.create_timer(0.10, self._pose_timer)
            self.node.create_timer(1.0, self._graph_timer)
            self.node.create_timer(1.0, self._lifecycle_timer)
            self.node.create_timer(0.5, self._tf_health_timer)
            self.executor = MultiThreadedExecutor(num_threads=3)
            self.executor.add_node(self.node)
            self.thread = threading.Thread(
                target=self.executor.spin, name="ros2-executor", daemon=True)
            self.thread.start()
            self.started = True
            self.ros_error = ""
            self.logger.info("ROS 2 bridge started; waiting for live topics")
        except Exception as error:
            self.ros_error = str(error)
            self.logger.exception("ROS 2 unavailable; HTTP API remains active")

    def _robot_safety_timer(self):
        now=time.monotonic()
        if self._robot_safety_future is not None:
            if now-self._robot_safety_sent>1:
                self._robot_safety_future.cancel();self._robot_safety_future=None
            else:return
        if not self.robot_safety_client.service_is_ready():return
        future=self.robot_safety_client.call_async(self.types['Trigger'].Request())
        self._robot_safety_future=future;self._robot_safety_sent=now
        def done(f):
            if f is not self._robot_safety_future:return
            self._robot_safety_future=None
            try:
                response=f.result()
                if not response.success or len(response.message.encode())>131072:return
                value=json.loads(response.message,parse_constant=lambda _:(_ for _ in ()).throw(ValueError()))
                if not isinstance(value,dict) or not isinstance(value.get('stop_transaction'),dict):return
                with self.lock:self.robot_safety=value;self.robot_safety_seen=time.monotonic()
            except (ValueError,TypeError,AttributeError,RuntimeError,RecursionError):pass
        future.add_done_callback(done)

    def _ultrasonic_timer(self):
        now=time.monotonic()
        if self._ultrasonic_future is not None:
            if now-self._ultrasonic_sent>1:
                self._ultrasonic_future.cancel()
                self._ultrasonic_future=None
            else:
                return
        if not self.ultrasonic_status_client.service_is_ready():
            return
        future=self.ultrasonic_status_client.call_async(self.types['Trigger'].Request())
        self._ultrasonic_future=future;self._ultrasonic_sent=now
        def done(f):
            if f is not self._ultrasonic_future:
                return
            self._ultrasonic_future=None
            try:
                response=f.result();value=json.loads(response.message)
                if not response.success or not guard_valid(value):return
                with self.lock:
                    self.ultrasonic_guard=value;self.ultrasonic_guard_seen=time.monotonic()
            except Exception:
                pass  # Snapshot expires fail-closed; never retains an old clear indefinitely.
        future.add_done_callback(done)

    def acknowledge_control(self):
        value = self.snapshot()
        if optional_manual_status(value):
            scope=((value.get('robot_safety') or {}).get('status') or {}).get('manual_approval',{}).get('scope')
            return navigation_transport_ready(value,stationary=True) if scope=='NAVIGATION_SUPERVISED' else manual_transport_ready(value, stationary=True)
        return self.acknowledge_ultrasonic()

    def acknowledge_ultrasonic(self):
        if not self.ultrasonic_ack_client.service_is_ready():
            return False
        future=self.ultrasonic_ack_client.call_async(self.types['Trigger'].Request())
        done=threading.Event();future.add_done_callback(lambda _:done.set())
        if not done.wait(.8):
            future.cancel();return False
        try:
            response=future.result();value=json.loads(response.message)
            if not response.success or not guard_valid(value) or value['blocked']:return False
            with self.lock:
                self.ultrasonic_guard=value;self.ultrasonic_guard_seen=time.monotonic()
            return True
        except Exception:
            return False

    def _navigation_log(self, message: Any) -> None:
        if message.level < 30 or not any(n in message.name for n in ('controller_server', 'planner_server', 'bt_navigator', 'behavior_server')):
            return
        text = message.msg[:600]
        with self.lock:
            self.nav_error_msg = text

    def _parameter_timer(self) -> None:
        checkers = self.nav_parameters.get('goal_checker_plugins', []) or []
        controller_keys = ['goal_checker_plugins'] + [f'{name}.{key}' for name in checkers[:8]
                          for key in ('xy_goal_tolerance','yaw_goal_tolerance')]
        requests = {'bt_navigator': ['default_nav_to_pose_bt_xml'],
                    'controller_server': controller_keys,
                    'map_server': ['yaml_filename']}
        for name, keys in requests.items():
            previous = self._parameter_pending.get(name)
            if previous is not None:
                if time.monotonic()-self._parameter_sent.get(name,0) > 4:
                    previous.cancel()
                    self._parameter_pending.pop(name, None)
                else:
                    continue
            if name == 'controller_server' and self.lifecycle_states.get(name) != 'active':
                continue
            if not self.parameter_clients[name].service_is_ready():
                continue
            request = self.types['GetParameters'].Request(); request.names = keys
            future = self.parameter_clients[name].call_async(request)
            self._parameter_pending[name] = future
            self._parameter_sent[name] = time.monotonic()
            def received(done, owner=name, names=keys):
                if self._parameter_pending.get(owner) is not done:
                    return
                try:
                    values = done.result().values
                    with self.lock:
                        for key, value in zip(names, values):
                            self.nav_parameters[key] = (value.double_value if value.type == 3 else
                                                        value.string_value if value.type == 4 else
                                                        list(value.string_array_value) if value.type == 9 else None)
                except Exception:
                    pass
                finally:
                    self._parameter_pending.pop(owner, None)
            future.add_done_callback(received)

    def require_relocalization(self) -> None:
        with self.lock:
            self.localization_required = True
            self.initial_pose_requested_at = None
            self.initial_pose_request = None
            self.initial_pose_requested_monotonic = None
            self.amcl_request_candidate = False
            self.localization_timing = {}
            self.amcl_pose = None
            self.localization_confirmation = {"state": "WAITING_FOR_INITIAL_POSE",
                "reason": "Bản đồ đã đổi; cần đặt lại vị trí AMCL"}

    def load_map(self, yaml_path: str) -> Any:
        if not self.load_map_client.service_is_ready():
            raise RuntimeError('Service /map_server/load_map chưa sẵn sàng')
        request = self.types['LoadMap'].Request(); request.map_url = yaml_path
        return self.load_map_client.call_async(request)

    def _rate(self, name: str) -> None:
        with self.lock:
            self.rates[name].add()

    @staticmethod
    def _stamp(message: Any) -> float:
        return float(message.header.stamp.sec) + float(message.header.stamp.nanosec) * 1e-9

    def _scan_callback(self, message: Any, count_raw=True) -> None:
        self._rate("scan") if count_raw else None
        if count_raw and time.monotonic()-getattr(self,'filtered_scan_seen',0.)<.7:return
        maximum = self.max_scan_points
        stride = max(1, math.ceil(len(message.ranges) / max(1, maximum)))
        points = []
        for index in range(0, len(message.ranges), stride):
            distance = float(message.ranges[index])
            if not math.isfinite(distance) or distance < message.range_min or distance > message.range_max:
                continue
            angle = float(message.angle_min + index * message.angle_increment)
            points.append([round(distance * math.cos(angle), 3),
                           round(distance * math.sin(angle), 3)])
        with self.visual_lock:
            self.scan_visual = {
                "frame": message.header.frame_id or "laser",
                "points": points, "timestamp": self._stamp(message),
                "source_topic": "/scan" if count_raw else "/scan_filtered",
                "_received": time.monotonic(),
            }

    def _path_callback(self, message: Any, kind: str) -> None:
        poses = message.poses
        stride = max(1, math.ceil(len(poses) / 500))
        points = [[round(float(pose.pose.position.x), 3),
                   round(float(pose.pose.position.y), 3)]
                  for pose in poses[::stride]]
        value = {"frame": message.header.frame_id or "map", "points": points,
                 "timestamp": self._stamp(message), "_received": time.monotonic()}
        with self.visual_lock:
            if kind == "global":
                self.global_path = value
            else:
                self.local_path = value

    def _costmap_callback(self, message: Any, kind: str) -> None:
        width, height = int(message.info.width), int(message.info.height)
        if width <= 0 or height <= 0 or len(message.data) != width * height:
            return
        maximum = self.max_costmap_points
        stride = max(1, math.ceil(math.sqrt((width * height) / max(1, maximum))))
        origin = message.info.origin
        origin_yaw = math.radians(quaternion_to_yaw_deg(
            origin.orientation.x, origin.orientation.y,
            origin.orientation.z, origin.orientation.w))
        cosine, sine = math.cos(origin_yaw), math.sin(origin_yaw)
        resolution = float(message.info.resolution)
        points = []
        for row in range(0, height, stride):
            for column in range(0, width, stride):
                value = int(message.data[row * width + column])
                if value <= 0:
                    continue
                local_x = (column + 0.5) * resolution
                local_y = (row + 0.5) * resolution
                x = origin.position.x + cosine * local_x - sine * local_y
                y = origin.position.y + sine * local_x + cosine * local_y
                points.append([round(float(x), 3), round(float(y), 3), value])
                if len(points) >= maximum:
                    break
            if len(points) >= maximum:
                break
        payload = {
            "frame": message.header.frame_id or ("map" if kind == "global" else "odom"),
            # Decimation is NOT dilation. One retained point is still one native cell.
            "points": points, "cell_size": resolution, "sample_stride": stride,
            "cell_yaw_deg": math.degrees(origin_yaw), "encoding": "nav2_occupancy_grid",
            "timestamp": self._stamp(message), "_received": time.monotonic(),
        }
        with self.visual_lock:
            if kind == "global":
                self.global_costmap = payload
            else:
                self.local_costmap = payload

    @staticmethod
    def _pose_from_ros(pose: Any, frame: str) -> dict[str, Any]:
        if not all(math.isfinite(float(v)) for v in (
                pose.position.x, pose.position.y, pose.orientation.x,
                pose.orientation.y, pose.orientation.z, pose.orientation.w)) or sum(
                    float(v) ** 2 for v in (pose.orientation.x, pose.orientation.y,
                                           pose.orientation.z, pose.orientation.w)) < 1e-12:
            return {"available": False, "frame": frame, "x": None, "y": None, "yaw_deg": None}
        return {
            "available": True, "frame": frame,
            "x": float(pose.position.x), "y": float(pose.position.y),
            "yaw_deg": quaternion_to_yaw_deg(
                pose.orientation.x, pose.orientation.y,
                pose.orientation.z, pose.orientation.w),
        }

    def _odom_callback(self, message: Any) -> None:
        with self.lock:
            self.rates["odom"].add()
            self.odom_pose = self._pose_from_ros(message.pose.pose, message.header.frame_id or "odom")
            self.odom_pose.update(timestamp=self._stamp(message), source="/odom")
            self.velocity = {
                "linear": float(message.twist.twist.linear.x),
                "angular": float(message.twist.twist.angular.z),
            }

    def _filtered_callback(self, message: Any) -> None:
        with self.lock:
            self.rates["filtered_odom"].add()
            self.filtered_pose = self._pose_from_ros(message.pose.pose, message.header.frame_id or "odom")
            self.filtered_pose.update(timestamp=self._stamp(message), source="/odometry/filtered")

    def _amcl_callback(self, message: Any) -> None:
        received = time.monotonic()
        with self.lock:
            self.amcl_sequence += 1
            self.rates["amcl"].add()
            self.amcl_pose = self._pose_from_ros(message.pose.pose, message.header.frame_id)
            self.amcl_pose.update(timestamp=self._stamp(message), source="/amcl_pose")
            covariance = list(getattr(message.pose, "covariance", []))
            self.amcl_pose["covariance"] = ({"x_variance": covariance[0],
                "y_variance": covariance[7], "yaw_variance": covariance[35]}
                if len(covariance) == 36 and all(math.isfinite(v) and v >= 0
                    for v in (covariance[0], covariance[7], covariance[35])) else None)
            if len(covariance) == 36 and self.amcl_pose["covariance"] is None:
                self.amcl_pose["available"] = False
                self.amcl_pose["error"] = "AMCL covariance không hợp lệ"
            # AMCL timestamps its pose with LaserScan acquisition, NOT request time.
            # Require a new measurement delivered after this request, fresh at receipt.
            requested = self.initial_pose_requested_at
            if requested is not None and self.initial_pose_requested_monotonic is not None:
                stamp = self.amcl_pose["timestamp"]
                self.amcl_request_candidate = bool(
                    self.amcl_pose.get("available") and self.amcl_pose.get("frame") == "map"
                    and received >= self.initial_pose_requested_monotonic
                    and self.amcl_sequence > self.initial_amcl_sequence
                    and (self.initial_amcl_stamp is None or stamp > self.initial_amcl_stamp)
                    and stamp >= requested - 1.0 and self._ros_stamp_fresh(self.amcl_pose))
                if self.amcl_request_candidate:
                    self._localization_stage("T4_AMCL", received)
        # Check immediately; the existing 100ms timer remains a TF-arrival fallback.
        if self.node is not None and self.amcl_request_candidate and self.localization_required:
            self._pose_timer()

    def _localization_stage(self, name: str, observed: float | None = None) -> None:
        if self.localization_timing and name not in self.localization_timing["stages"]:
            self.localization_timing["stages"][name] = time.monotonic() if observed is None else observed

    def localization_trace(self) -> dict[str, Any]:
        with self.lock:
            if not self.localization_timing:
                return {}
            trace = self.localization_timing
            start = trace["stages"]["T2_RECEIVED"]
            return {"request_id": trace["request_id"], "clock": "server_monotonic",
                    "elapsed_ms": {key: round((value-start)*1000, 3)
                                   for key, value in trace["stages"].items()}}

    def _confirm_localization(self, current: dict[str, Any], map_odom_stamp: float) -> None:
        """Called under lock: require post-request AMCL AND post-request fresh TF."""
        requested = self.initial_pose_requested_at
        if not self.localization_required or requested is None:
            return
        amcl = self.amcl_pose or {}
        causal = (self.amcl_request_candidate if self.initial_pose_requested_monotonic is not None
                  else self._ros_stamp_fresh(amcl) and amcl.get("timestamp", 0) >= requested)
        amcl_valid = (amcl.get("available") and amcl.get("frame") == "map" and causal
                      and all(isinstance(amcl.get(k), (int, float)) and math.isfinite(amcl[k])
                              for k in ("x", "y", "yaw_deg")))
        tf_valid = (current.get("available") and current.get("timestamp", 0) >= requested
                    and map_odom_stamp >= requested)
        if amcl_valid and tf_valid:
            self.localization_required = False
            self.localization_confirmation = {"state": "CONFIRMED", "requested_at": requested,
                "amcl_timestamp": amcl["timestamp"], "tf_timestamp": current["timestamp"],
                "reason": "Đã nhận AMCL mới và TF map hợp lệ; không chứng nhận độ chính xác vật lý"}
            self._localization_stage("T6_LOCALIZED")
        else:
            self.localization_confirmation = {"state": "WAITING_FOR_TF" if amcl_valid else "WAITING_FOR_AMCL",
                "requested_at": requested, "reason": "Chờ TF map mới" if amcl_valid else "Chưa nhận cập nhật AMCL sau yêu cầu"}

    def _imu_callback(self, message: Any) -> None:
        def vector(value: Any) -> list[float | None]:
            return [float(v) if math.isfinite(float(v)) else None
                    for v in (value.x, value.y, value.z)]
        with self.lock:
            self.rates["imu"].add()
            self.imu_data = {"timestamp": self._stamp(message), "frame": message.header.frame_id,
                             "angular_velocity": vector(message.angular_velocity),
                             "linear_acceleration": vector(message.linear_acceleration)}

    def _telemetry_callback(self, name: str, message: Any) -> None:
        value = float(message.data)
        if not math.isfinite(value):
            return
        with self.lock:
            if name == "encoder_left":
                self.rates["encoder"].add()
            self.esp32_data[name] = {"value": message.data, "received": time.monotonic(),
                                     "timestamp": time.time()}

    def _ros_stamp_fresh(self, value: dict[str, Any] | None, maximum: float = 1.0) -> bool:
        if not value or not value.get("timestamp"):
            return False
        if self.node is None:
            return True  # Unit-test callbacks without any ROS context.
        age = self.node.get_clock().now().nanoseconds * 1e-9 - value["timestamp"]
        return -0.25 <= age <= maximum

    def _topic_value(self, value: dict[str, Any] | None, rate: str, now: float) -> dict[str, Any]:
        available = self.rates[rate].fresh(age=1.0, now=now) and self._ros_stamp_fresh(value)
        return {"available": bool(available), "age_sec": self.rates[rate].age(now),
                **(dict(value) if available and value else {})}

    def _map_callback(self, message: Any) -> None:
        with self.lock:
            self.rates["map"].add()
        self.map_cache.update_grid(message)

    def _safety_callback(self, message: Any) -> None:
        with self.lock:
            self.safety_stop = bool(message.data)
            self.rates["safety"].add()
            self.esp32_data["safety_stop"] = {"value": self.safety_stop,
                "received": time.monotonic(), "timestamp": time.time()}

    def _tf_health_timer(self) -> None:
        if self.node is None:
            return
        from rclpy.time import Time
        values = {}
        for key, target, source in (("map_to_odom", "map", "odom"),
                                   ("odom_to_base_link", "odom", "base_link"),
                                   ("base_link_to_laser", "base_link", "laser")):
            try:
                tf = self.tf_buffer.lookup_transform(target, source, Time())
                stamp = self._stamp(tf)
                age = self.node.get_clock().now().nanoseconds * 1e-9 - stamp
                # AMCL map->odom may be future-dated by transform_tolerance.
                fresh = key == "base_link_to_laser" or (-1.25 <= age <= 1.0)
                trans, rot = tf.transform.translation, tf.transform.rotation
                values[key] = {"available": fresh, "status": "OK" if fresh else "STALE",
                    "timestamp": stamp, "age_sec": None if key == "base_link_to_laser" else age,
                    "translation": [float(trans.x), float(trans.y), float(trans.z)],
                    "yaw_deg": quaternion_to_yaw_deg(rot.x, rot.y, rot.z, rot.w)}
            except Exception:
                values[key] = {"available": False, "status": "UNAVAILABLE"}
        with self.lock:
            self.tf_health = values

    def _pose_timer(self) -> None:
        try:
            from rclpy.time import Time
            transform = self.tf_buffer.lookup_transform("map", "base_link", Time())
            trans = transform.transform.translation
            rot = transform.transform.rotation
            if sum(float(v) ** 2 for v in (rot.x, rot.y, rot.z, rot.w)) < 1e-12:
                raise ValueError("Invalid TF quaternion")
            current = {
                "available": True, "frame": "map", "x": float(trans.x),
                "y": float(trans.y),
                "yaw_deg": quaternion_to_yaw_deg(rot.x, rot.y, rot.z, rot.w),
                "timestamp": self._stamp(transform), "source": "TF map->base_link",
            }
            stamp_age = self.node.get_clock().now().nanoseconds * 1e-9 - current["timestamp"]
            if (not -0.25 <= stamp_age <= 1.0 or not all(math.isfinite(current[key])
                    for key in ("x", "y", "yaw_deg"))):
                raise ValueError("Stale/invalid map -> base_link TF")
            with self.lock:
                self.pose = current
                if (self.initial_pose_requested_at is not None
                        and current["timestamp"] >= self.initial_pose_requested_at):
                    self._localization_stage("T5_TF")
                if self.localization_required and self.initial_pose_requested_at is not None:
                    try:
                        map_odom = self.tf_buffer.lookup_transform("map", "odom", Time())
                        self._confirm_localization(current, self._stamp(map_odom))
                    except Exception as error:
                        self.localization_confirmation["reason"] = f"Chờ TF map->odom: {type(error).__name__}"
                if self.relative_origin is None:
                    self.relative_origin = current["yaw_deg"]
        except Exception:
            with self.lock:
                # Odom coordinates are exposed for diagnostics but are not drawn
                # over a map as if they were map coordinates.
                self.pose = {
                    "available": False, "frame": "map", "x": None,
                    "y": None, "yaw_deg": None,
                }

    def _graph_timer(self) -> None:
        observed_at = time.monotonic()
        try:
            names = set(self.node.get_node_names())
            publishers = {topic: self.node.count_publishers(topic) for topic in (
                "/map", "/scan", "/odom", "/imu/data_raw", "/odometry/filtered", "/amcl_pose")}
        except Exception:
            names, publishers = set(), {}
        if publishers.get("/map") == 0:
            self.map_cache.invalidate_live(observed_at)
        with self.lock:
            self.node_names = names
            self.topic_publishers = publishers
            ready = bool(self.action_client.server_is_ready())
            self.action_server_available = ready
            if not ready:
                self.nav_state = "UNKNOWN" if self.nav_state in ('NAVIGATING', 'UNKNOWN') else "NOT_READY"
                self.nav_message = "NavigateToPose action server is not ready"
            elif self.nav_state == "NOT_READY":
                self.nav_state = "IDLE"
                self.nav_message = "Nav2 ready; no active goal"

    def _lifecycle_timer(self) -> None:
        if self.node is None:
            return
        now = time.monotonic()
        for name, client in self.lifecycle_clients.items():
            with self.lock:
                pending = self.lifecycle_pending.get(name, False)
                expired = pending and now - self.lifecycle_sent.get(name, now) > 3.0
                service_ready = client.service_is_ready()
                if not service_ready or expired:
                    old = self.lifecycle_futures.pop(name, None)
                    self.lifecycle_pending[name] = False
                    self.lifecycle_states[name] = "unavailable"
                    if old is not None:
                        old.cancel()
                    continue
                if pending:
                    continue
                self.lifecycle_pending[name] = True
                self.lifecycle_sent[name] = now
                future = client.call_async(self.types["GetState"].Request())
                self.lifecycle_futures[name] = future
                future.add_done_callback(
                    lambda result, node_name=name: self._lifecycle_result(node_name, result))

    def _lifecycle_result(self, name: str, future: Any) -> None:
        try:
            state = str(future.result().current_state.label)
        except Exception:
            state = "unavailable"
        with self.lock:
            if self.lifecycle_futures.get(name) is not future:
                return  # Do not resurrect an expired/disappeared server from a late reply.
            self.lifecycle_states[name] = state
            self.lifecycle_seen[name] = time.monotonic()
            self.lifecycle_pending[name] = False
            self.lifecycle_futures.pop(name, None)

    def _safety_timer(self) -> None:
        self.teleop.tick()
        with self.lock:
            repeats = self.stop_repeats or self.stop_status['state'] in ('STOPPING','UNCONFIRMED')
            if self.stop_repeats:
                self.stop_repeats -= 1
        if repeats:
            self._publish_twist(0.0, 0.0)

    def _command_mux_tick(self):
        mux = self.command_mux
        if mux is None:return
        with self.lock:
            guard = self.ultrasonic_guard or {}
            fresh = self.ultrasonic_guard_seen is not None and 0<=time.monotonic()-self.ultrasonic_guard_seen<=.5
            context = (guard.get('commissioning') or {}).get('context', {}) if fresh else {}
            if self.robot_safety_seen is not None and 0<=time.monotonic()-self.robot_safety_seen<=.5:
                fresh=True
                context=self.robot_safety.get('context') or (self.robot_safety.get('commissioning') or {}).get('context',{})
        if mux.source is not None and not getattr(self,'source_lease_alive',lambda:False)():
            mux.stop();return
        binding = {k:context.get(k) for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')}
        local_session=getattr(self,'local_session_binding',lambda:None)()
        if local_session:binding['local_session_id']=local_session
        web_session=getattr(self,'web_session_binding',lambda:None)()
        if web_session:binding['web_session_id']=web_session
        nav_binding=getattr(self,'navigation_session_binding',lambda:{})()
        binding.update(nav_binding)
        mux.heartbeat(bool(fresh and self.motion_allowed()), binding)

    def select_command_source(self, source):
        if self.command_mux is None:return False,'Command arbiter transport unavailable'
        if source is None:self.command_mux.stop();return True,'STOP requested; no source selected'
        return self.command_mux.select(source)

    def _publish_twist(self, linear: float, angular: float) -> None:
        if (linear or angular) and not self.motion_allowed():return
        if self.command_mux is None:return
        try:
            linear,angular=float(linear),float(angular)
            if not math.isfinite(linear) or not math.isfinite(angular):self.command_mux.stop();return
            limits=self.command_mux.input.bounds()
            self.command_mux.send(max(-limits['reverse_m_s'],min(limits['linear_m_s'],linear)),max(-limits['angular_rad_s'],min(limits['angular_rad_s'],angular)))
        except Exception as error:self.logger.debug('Private command input unavailable: %s',error)

    def _filtered_scan_callback(self, message):
        self._rate('scan_filtered')
        self.filtered_scan_seen = time.monotonic()
        self._scan_callback(message, count_raw=False)

    def _nav_status_callback(self, message: Any) -> None:
        if not message.status_list:
            return
        latest = max(
            message.status_list,
            key=lambda item: (item.goal_info.stamp.sec,
                              item.goal_info.stamp.nanosec),
        )
        status = int(latest.status)
        with self.lock:
            if self.active_goal is not None:
                # Own goals are tracked by their acceptance/result futures; an
                # old terminal status array must not advance a newer waypoint.
                return
            goal_uuid=getattr(getattr(latest.goal_info,'goal_id',None),'uuid',None)
            if goal_uuid is not None:self.goal_id=bytes(goal_uuid).hex()
            if status in (1, 2, 3):
                self.nav_state = "NAVIGATING"
                self.nav_message = "NavigateToPose goal active"
                self.action_phase = 'CANCELING' if status == 3 else 'EXECUTING'
            elif status == 4:
                self.nav_state = "SUCCEEDED"
                self.nav_message = "NavigateToPose succeeded"
                self.action_phase = 'SUCCEEDED'
            elif status == 5:
                self.nav_state = "CANCELED"
                self.nav_message = "NavigateToPose canceled"
                self.cancel_pending = False
                self.action_phase = 'CANCELED'
            elif status == 6:
                self.nav_state = "FAILED"
                self.nav_message = "NavigateToPose aborted"
                self.cancel_pending = False
                self.action_phase = 'ABORTED'

    def mode(self) -> str:
        with self.lock:
            names = set(self.node_names)
        if any("slam_toolbox" in name for name in names):
            return "MAPPING"
        if any(name in names for name in (
            "/bt_navigator", "bt_navigator", "/amcl", "amcl",
            "/controller_server", "controller_server",
        )) or self.action_server_available:
            return "NAVIGATION"
        return "IDLE"

    def ros_ready(self) -> bool:
        now = time.monotonic()
        with self.lock:
            return (self.started and self.rates["odom"].fresh(age=1.0, now=now)
                    and self.rates["scan"].fresh(age=1.0, now=now)
                    and bool((self.odom_pose or {}).get("available"))
                    and self._ros_stamp_fresh(self.odom_pose)
                    and self._ros_stamp_fresh(self.scan_visual))

    def snapshot(self) -> dict[str, Any]:
        now = time.monotonic()
        with self.lock:
            pose = dict(self.pose)
            if pose.get("available") and not self._ros_stamp_fresh(pose):
                pose = {"available": False, "frame": pose.get("frame", "map"),
                        "x": None, "y": None, "yaw_deg": None}
            odom = self._topic_value(self.odom_pose, "odom", now)
            filtered = self._topic_value(self.filtered_pose, "filtered_odom", now)
            amcl = self._topic_value(self.amcl_pose, "amcl", now)
            imu = self._topic_value(self.imu_data, "imu", now)
            telemetry = {key: {"available": now - value["received"] <= 1.0,
                              "value": value["value"] if now - value["received"] <= 1.0 else None,
                              "timestamp": value["timestamp"],
                              "age_sec": max(0.0, now - value["received"])}
                         for key, value in self.esp32_data.items()}
            lifecycle = {key: value if now - self.lifecycle_seen.get(key, 0) <= 3.0 else "unavailable"
                         for key, value in self.lifecycle_states.items()}
            yaw = pose.get("yaw_deg") if pose.get("available") else None
            relative = (
                normalize_yaw_deg(yaw - self.relative_origin)
                if yaw is not None and self.relative_origin is not None else None
            )
            rates = {
                "odom_hz": self.rates["odom"].hz(now),
                "scan_hz": self.rates["scan"].hz(now),
                "scan_filtered_hz": self.rates["scan_filtered"].hz(now),
                "imu_hz": self.rates["imu"].hz(now),
                "filtered_odom_hz": self.rates["filtered_odom"].hz(now),
                "map_hz": self.rates["map"].hz(now),
            }
            return {
                "ros_ready": self.ros_ready(), "mode": self.mode(),
                "pose": pose,
                "heading": {
                    "yaw_from_x_deg": yaw,
                    "angle_to_y_deg": normalize_yaw_deg(90.0 - yaw)
                    if yaw is not None else None,
                    "relative_yaw_deg": relative,
                },
                "velocity": {**dict(self.velocity), "available": odom["available"]},
                "nav_state": self.nav_state,
                "nav_feedback": {
                    "message": self.nav_message,
                    "error_code": self.nav_error_code,
                    "error_message": self.nav_error_msg,
                    "distance_remaining": self.distance_remaining,
                    "navigation_time_sec": self.navigation_time,
                    "estimated_time_remaining_sec": self.estimated_time_remaining,
                },
                "active_goal": dict(self.active_goal) if self.active_goal else None,
                "goal_id": self.goal_id,
                "goal_generation": getattr(self,'goal_generation',0),
                "goal_terminal": dict(self.goal_terminal) if getattr(self,'goal_terminal',None) else None,
                "lifecycle_states": lifecycle,
                "action_server_available": self.action_server_available,
                "topic_publishers": dict(self.topic_publishers),
                "cancel_pending": self.cancel_pending,
                "action_phase": self.action_phase,
                "stop_status": dict(self.stop_status),
                "nav_parameters": dict(self.nav_parameters),
                "localization_required": self.localization_required,
                "localization_confirmation": dict(self.localization_confirmation),
                "initial_pose_comparison": initial_pose_comparison(getattr(self,"initial_pose_request",None), amcl if self.amcl_request_candidate else None),
                "localization_timing": self.localization_trace(),
                "localization_request_candidate": self.amcl_request_candidate,
                "localization_age_sec": (max(0.0, time.monotonic()-self.initial_pose_requested_monotonic)
                                         if self.initial_pose_requested_monotonic is not None else None),
                "amcl_observed": bool(self.amcl_pose and self.amcl_pose.get("available")
                                      and self.amcl_pose.get("frame") == "map"),
                "amcl_diagnostics": dict(self.amcl_pose) if self.amcl_pose else None,
                "tf_health": {key: dict(value) for key, value in self.tf_health.items()},
                "odom": odom, "filtered_odom": filtered, "amcl_pose": amcl, "imu": imu,
                "esp32": {"available": any(v["available"] for v in telemetry.values()),
                          "telemetry": telemetry},
                "ultrasonic": {"channels":channels_from_telemetry(
                    telemetry, self.ultrasonic_guard,
                    None if self.ultrasonic_guard_seen is None else now-self.ultrasonic_guard_seen),
                    "guard":dict(self.ultrasonic_guard) if self.ultrasonic_guard else None,
                    "guard_fresh":self.ultrasonic_guard_seen is not None and now-self.ultrasonic_guard_seen<=.5,
                    "measurement_age_verified":bool(self.ultrasonic_guard and self.ultrasonic_guard.get('measurement_age_verified'))},
                "robot_safety":{"status":dict(self.robot_safety) if self.robot_safety else None,
                    "fresh":self.robot_safety_seen is not None and 0<=now-self.robot_safety_seen<=.5},
                "topic_age_sec": {key: self.rates[key].age(now) for key in self.rates},
                "safety_available": self.rates["safety"].fresh(age=1.0, now=now),
                "safety_stop": self.safety_stop,
                "rates": rates,
                "sensors": {
                    "lidar": (self.rates["scan"].fresh(age=1.0, now=now)
                              and self._ros_stamp_fresh(self.scan_visual)),
                    "imu": bool(imu["available"]),
                    "encoder": self.rates["encoder"].fresh(age=1.0, now=now)
                    or bool(odom["available"]),
                    "ina219": False,
                },
                "ros_error": self.ros_error or None,
            }

    def visual_snapshot(self, include_slow: bool = True) -> dict[str, Any]:
        with self.visual_lock:
            values = {"scan": dict(self.scan_visual),
                      "global_path": dict(self.global_path),
                      "local_path": dict(self.local_path),
                      "global_costmap": dict(self.global_costmap),
                      "local_costmap": dict(self.local_costmap)}
        if not include_slow:
            values = {"scan": values["scan"]}
        # Transform each ROS layer using TF, never assume odom == map or laser == base.
        for kind, value in values.items():
            received = value.pop("_received", None)
            value["age_sec"] = max(0.0, time.monotonic() - received) if received is not None else None
            maximum_age = .7 if kind == "scan" else 3.0 if "costmap" in kind else 15.0
            if value["age_sec"] is not None and value["age_sec"] > maximum_age:
                value["points"] = []
                value["unavailable_reason"] = "STALE"
                continue
            frame = value["frame"]
            if frame == "map" or not value["points"]:
                continue
            try:
                from rclpy.time import Time
                stamp = float(value.get("timestamp", 0))
                transform = self.tf_buffer.lookup_transform(
                    "map", frame, Time(nanoseconds=int(stamp * 1e9)))
                trans, rot = transform.transform.translation, transform.transform.rotation
                yaw = math.radians(quaternion_to_yaw_deg(rot.x, rot.y, rot.z, rot.w))
                c, s = math.cos(yaw), math.sin(yaw)
                value["points"] = [[round(trans.x + c*p[0] - s*p[1], 3),
                                    round(trans.y + s*p[0] + c*p[1], 3), *p[2:]]
                                   for p in value["points"]]
                value["frame"] = "map"
                if "cell_yaw_deg" in value:
                    value["cell_yaw_deg"] = normalize_yaw_deg(value["cell_yaw_deg"] + math.degrees(yaw))
            except Exception:
                value["points"] = []
                value["unavailable_reason"] = f"TF map <- {frame} unavailable"
        return values

    def configure_navigation_profile(self, profile):
        """Disarmed grant handshake only. Async parameter set + exact readback.

        Do not change acceleration/deceleration or angular/reverse limits.
        Existing profile keeps .10; .20 requires its separately signed review.
        """
        from concurrent.futures import Future
        from rclpy.parameter import Parameter
        from pi_esp32_bridge.commissioning_authorization import NAV_PROFILES
        result=Future();limits=NAV_PROFILES.get(profile)
        if limits is None:result.set_result(False);return result
        m=self.command_mux.snapshot()
        if m.get('armed') is not False or m.get('last_output')!=[0.,0.]:result.set_result(False);return result
        settings={'controller_server':{'FollowPath.max_vel_x':limits['linear_m_s'],'FollowPath.max_speed_xy':limits['linear_m_s']},
                  'velocity_smoother':{'max_velocity':[limits['linear_m_s'],0.,limits['angular_rad_s']]}}
        remaining=set(settings)
        def fail():
            if not result.done():result.set_result(False)
        for name,values in settings.items():
            setter=self.nav_speed_setters[name];getter=self.nav_speed_getters[name]
            if not setter.service_is_ready() or not getter.service_is_ready():fail();break
            request=self.types['SetParameters'].Request();request.parameters=[Parameter(k,value=v).to_parameter_msg() for k,v in values.items()]
            def applied(f,owner=name,expected=values,reader=getter):
                try:
                    if not f.result().results or not all(x.successful for x in f.result().results):fail();return
                    query=self.types['GetParameters'].Request();query.names=list(expected)
                    def readback(done):
                        try:
                            actual=[v.double_value if v.type==3 else list(v.double_array_value) if v.type==8 else None for v in done.result().values]
                            if actual!=list(expected.values()):fail();return
                            remaining.discard(owner)
                            if not remaining and not result.done():result.set_result(True)
                        except Exception:fail()
                    reader.call_async(query).add_done_callback(readback)
                except Exception:fail()
            setter.call_async(request).add_done_callback(applied)
        return result

    def rviz_goal_isolated(self):
        if self.node is None:return False
        try:
            return not any(e.node_name=='bt_navigator'
                for e in self.node.get_subscriptions_info_by_topic('/goal_pose'))
        except Exception:return False

    def rviz_goal_direct(self):
        if self.node is None:return False
        try:
            return sum(e.node_name=='bt_navigator' for e in
                self.node.get_subscriptions_info_by_topic('/goal_pose'))==1
        except Exception:return False

    def rviz_goal_gated(self):
        if self.node is None:return False
        try:
            publishers=self.node.get_publishers_info_by_topic('/navigation/rviz_goal_admitted')
            return (not any(e.node_name=='bt_navigator' for e in self.node.get_subscriptions_info_by_topic('/goal_pose'))
                and sum(e.node_name=='bt_navigator' for e in self.node.get_subscriptions_info_by_topic('/navigation/rviz_goal_admitted'))==1
                and len(publishers)==1 and publishers[0].node_name=='agv_mobile_api' and publishers[0].node_namespace=='/')
        except Exception:return False

    def forward_rviz_goal(self,message):
        self.rviz_admitted_publisher.publish(message)

    def initial_pose_input_safe(self):
        if self.node is None:return False
        try:
            p=self.node.get_publishers_info_by_topic('/initialpose')
            return len(p)==1 and p[0].node_name=='agv_mobile_api' and p[0].node_namespace=='/'
        except Exception:return False

    def _rviz_goal_callback(self,msg):
        from rviz_goal_proposals import map_sha
        try:
            q=msg.pose.orientation;pos=msg.pose.position
            stamp=msg.header.stamp.sec+msg.header.stamp.nanosec*1e-9
            values=(pos.x,pos.y,pos.z,q.x,q.y,q.z,q.w,stamp)
            if (msg.header.frame_id!='map' or not all(math.isfinite(x) for x in values)
                    or abs(pos.z)>.01 or abs(q.x)>.001 or abs(q.y)>.001
                    or abs(q.x*q.x+q.y*q.y+q.z*q.z+q.w*q.w-1)>.001
                    or not 0<=time.time()-stamp<=1.):return
            p=self.rviz_proposals.offer(pos.x,pos.y,quaternion_to_yaw_deg(q.x,q.y,q.z,q.w),map_sha(),source_stamp=stamp,
                context=getattr(self,'rviz_proposal_context',lambda:None)(),source_age=max(0.,time.time()-stamp))
            # Native BT handles Goal dispatch/preemption. Count a real click,
            # never telemetry/heartbeat, against the existing bounded idle policy.
            getattr(self,'rviz_goal_admission',lambda _:False)(msg)
            self.logger.info('RVIZ_TARGET %s x=%.3f y=%.3f yaw=%.1f; API did not dispatch',
                p['proposal_id'],p['x'],p['y'],p['yaw_deg'])
        except (ValueError,TypeError,AttributeError):return

    def plan_rviz_path(self,point,start=None):
        # ComputePathToPose is a planner-only action. No NavigateToPose/ARM here.
        if self.node is None or not self.compute_path_client.wait_for_server(.2):
            return {'ready':False,'reason':'ComputePathToPose unavailable'}
        goal=self.types['ComputePathToPose'].Goal()
        goal.goal.header.frame_id='map';goal.goal.header.stamp=self.node.get_clock().now().to_msg()
        goal.goal.pose.position.x=point['x'];goal.goal.pose.position.y=point['y']
        goal.goal.pose.orientation.z,goal.goal.pose.orientation.w=yaw_to_quaternion(point['yaw_deg'])[2:]
        goal.planner_id='GridBased';goal.use_start=start is not None
        if start is not None:
            goal.start.header=goal.goal.header
            goal.start.pose.position.x=start['x'];goal.start.pose.position.y=start['y']
            goal.start.pose.orientation.z,goal.start.pose.orientation.w=yaw_to_quaternion(start['yaw_deg'])[2:]
        deadline=time.monotonic()+10.
        def wait(future):
            while not future.done() and time.monotonic()<deadline:time.sleep(.02)
            return future.done()
        try:
            sent=self.compute_path_client.send_goal_async(goal)
            if not wait(sent):return {'ready':False,'reason':'Planner acceptance timeout'}
            handle=sent.result()
            if not handle.accepted:return {'ready':False,'reason':'Planner rejected goal'}
            future=handle.get_result_async()
            if not wait(future):
                handle.cancel_goal_async() # Only cancels this planning-only action.
                return {'ready':False,'reason':'Planner result timeout'}
            response=future.result();result=response.result;path=result.path
            if response.status!=4 or getattr(result,'error_code',0)!=0 or path.header.frame_id!='map' or not path.poses:
                return {'ready':False,'reason':'Planner failed: '+str(getattr(result,'error_code',None))+' '+str(getattr(result,'error_msg',''))}
            points=[{'x':float(p.pose.position.x),'y':float(p.pose.position.y)} for p in path.poses]
            if len(points)>20000 or any(not all(math.isfinite(v) for v in p.values()) for p in points):
                return {'ready':False,'reason':'Planner path invalid'}
            length=sum(math.hypot(b['x']-a['x'],b['y']-a['y']) for a,b in zip(points,points[1:]))
            return {'ready':True,'path':points,'length_m':length,'_ros_path':path,'_ros_goal':goal.goal}
        except Exception as error:return {'ready':False,'reason':'Planner exception: '+str(error)[:180]}

    def publish_rviz_preview(self,result):
        if result.get('_ros_path') is not None:self.rviz_path_pub.publish(result['_ros_path'])
        if result.get('_ros_goal') is not None:self.rviz_target_pub.publish(result['_ros_goal'])

    def send_goal(self, x: float, y: float, yaw_deg: float) -> tuple[bool, str]:
        if self.command_mux is None or not self.command_mux.snapshot().get('available') or self.command_mux.input.state.get('active_source')!='NAV2':
            return False,'Select NAV2 lease explicitly before a navigation goal'
        if not self.motion_allowed():
            return False, "Real command lock is LOCKED"
        if self.node is None or not self.action_client.wait_for_server(0.2):
            return False, "NavigateToPose action server is not ready"
        if not self.motion_allowed():
            return False, "STOP/ARM changed while checking the Action server"
        with self.lock:
            if self.nav_state == "NAVIGATING":
                return False, "A navigation goal is already active"
            self.nav_state = "NAVIGATING"
            self.action_phase = 'SENDING'
            self.nav_error_code = None
            self.nav_error_msg = None
            self.cancel_pending = False
            self.nav_message = "Submitting goal"
            self.goal_generation=getattr(self,'goal_generation',0)+1
            generation=self.goal_generation
            self.goal_id=None
            self.goal_terminal=None
            self.active_goal = {"x": x, "y": y, "yaw_deg": yaw_deg}
            self.distance_remaining = None
            self.estimated_time_remaining = None
            self.navigation_time = None
        goal = self.types["NavigateToPose"].Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.header.stamp = self.node.get_clock().now().to_msg()
        goal.pose.pose.position.x = x
        goal.pose.pose.position.y = y
        _, _, goal.pose.pose.orientation.z, goal.pose.pose.orientation.w = (
            yaw_to_quaternion(yaw_deg)
        )
        if not self.motion_allowed():
            with self.lock:
                self.active_goal = None
                self.nav_state = "CANCELED"
                self.action_phase = "NOT_SENT"
                self.nav_message = "STOP/ARM changed before Action dispatch; no goal sent"
            return False, self.nav_message
        # Server-selected bounded WAIT recovery; no client-supplied BT or motion bypass.
        goal.behavior_tree = ""  # Use the same server-selected BT as native RViz.
        future = self.action_client.send_goal_async(
            goal, feedback_callback=lambda msg:self._goal_feedback(msg,generation))
        future.add_done_callback(lambda f:self._goal_response(f,generation))
        return True, "Goal request submitted"

    def _goal_feedback(self, message: Any, generation=None) -> None:
        feedback = message.feedback
        duration = feedback.navigation_time
        with self.lock:
            if generation is not None and generation!=getattr(self,"goal_generation",None):return
            if self.nav_state != 'NAVIGATING':return  # Late feedback cannot resurrect a terminal/canceled goal.
            self.distance_remaining = float(feedback.distance_remaining)
            self.navigation_time = duration.sec + duration.nanosec / 1e9
            estimate=getattr(feedback,"estimated_time_remaining",None)
            eta=(estimate.sec+estimate.nanosec/1e9) if estimate is not None else None
            self.estimated_time_remaining=eta if isinstance(eta,(int,float)) and math.isfinite(eta) and eta>=0 else None
            self.action_phase = 'CANCELING' if self.cancel_pending else 'EXECUTING'

    def _goal_response(self, future: Any, generation=None) -> None:
        try:
            handle = future.result()
            with self.lock:
                if generation is not None and generation!=getattr(self,"goal_generation",None):
                    if handle.accepted:handle.cancel_goal_async()
                    return
            if not handle.accepted:
                with self.lock:
                    if generation is not None and generation!=getattr(self,"goal_generation",None):return
                    self.nav_state = "FAILED"
                    self.nav_message = "Goal rejected by Nav2"
                    self.active_goal = None
                    self.cancel_pending = False
                    self.action_phase = 'REJECTED'
                return
            with self.lock:
                if generation is not None and generation!=getattr(self,"goal_generation",None):
                    handle.cancel_goal_async();return
                self.goal_handle = handle
                uuid = getattr(getattr(handle, "goal_id", None), "uuid", None)
                self.goal_id = bytes(uuid).hex() if uuid is not None else None
                self.action_phase = 'CANCELING' if self.cancel_pending else 'ACCEPTED'
                self.nav_message = "Goal accepted by Nav2"
                if self.cancel_pending:
                    handle.cancel_goal_async()  # STOP arrived before the acceptance reply.
            result_future = handle.get_result_async()
            result_future.add_done_callback(lambda f:self._goal_result(f,generation))
        except Exception as error:
            with self.lock:
                if generation is not None and generation!=getattr(self,"goal_generation",None):return
                self.nav_state = "FAILED"
                self.nav_message = f"Goal request failed: {error}"
                self.active_goal = None
                self.cancel_pending = False
                self.action_phase = 'FAILED'

    def _goal_result(self, future: Any, generation=None) -> None:
        if generation is not None and generation!=getattr(self,"goal_generation",None):return
        try:
            response = future.result()
            status = int(response.status)
            state = {4: "SUCCEEDED", 5: "CANCELED", 6: "FAILED"}.get(
                status, "FAILED")
            error_code = getattr(getattr(response, 'result', None), 'error_code', None)
            error_message = getattr(getattr(response, 'result', None), 'error_msg', '')
        except Exception:
            state = "FAILED"
        with self.lock:
            if generation is not None and generation!=getattr(self,"goal_generation",None):return
            self.nav_error_code=locals().get('error_code')
            self.nav_error_msg=locals().get('error_message') or getattr(self,'nav_error_msg',None)
            self.goal_terminal={'generation':generation,'goal_id':self.goal_id,'state':state,
                                'error_code':locals().get('error_code'),'error_message':locals().get('error_message')}
            self.nav_state = state
            self.action_phase = {4:'SUCCEEDED',5:'CANCELED',6:'ABORTED'}.get(locals().get('status'), 'FAILED')
            self.nav_message = f"NavigateToPose result: {state}"
            self.goal_handle = None
            self.active_goal = None
            self.cancel_pending = False

    def cancel(self) -> tuple[bool, str]:
        with self.lock:
            active = self.nav_state in ('NAVIGATING','UNKNOWN') or self.goal_handle is not None
            if active:
                self.cancel_pending = True
        if not active:
            return True, "No active goal"
        if self.node is None:
            return False, "ROS is not available"
        if self.goal_handle is not None:
            self.goal_handle.cancel_goal_async()
        elif self.cancel_client.service_is_ready():
            # A zero GoalInfo requests cancellation of all goals accepted before now.
            request = self.types["CancelGoal"].Request()
            self.cancel_client.call_async(request)
        else:
            return False, "Nav2 cancel service is not ready"
        with self.lock:
            self.nav_message = "Cancel requested"
            self.action_phase = 'CANCELING'
        return True, "Cancel requested"

    def stop(self) -> dict[str, Any]:
        if self.command_mux is not None:
            with self.lock:
                if self.stop_status['state'] != 'STOPPING':
                    rs=(self.snapshot().get('robot_safety') or {}).get('status') or {}
                    self.stop_mux_ack_baseline=(rs.get('stop_transaction') or {}).get('last_stop_ack_mono')
                    self.stop_mux_requested_at=time.monotonic()
            self.command_mux.stop()
        self.teleop.stop()
        with self.lock:
            self.stop_repeats = 5
        canceled, message = self.cancel()
        with self.lock:
            if self.stop_status['state'] != 'STOPPING':
                self.stop_status = {'state':'STOPPING','confirmed':False,'message':'Đang dừng nguồn lệnh Nav2'}
                threading.Thread(target=self._safe_stop_worker, name='web-safe-stop', daemon=True).start()
        return {"ok": True, "stopped": False, 'state':'STOPPING',
                "cancel_requested": canceled and message == "Cancel requested",
                "message": message}

    def _safe_stop_worker(self) -> None:
        try:
            if self.command_mux is not None:
                deadline=time.monotonic()+5
                confirmed=False
                while time.monotonic()<deadline:
                    s=self.snapshot();robot=s.get('robot_safety') or {};rs=robot.get('status') or {}
                    tx=rs.get('stop_transaction') or {};uart=rs.get('uart') or {};m=self.command_mux.snapshot()
                    sent,ack=tx.get('last_stop_sent_mono'),tx.get('last_stop_ack_mono')
                    baseline=getattr(self,'stop_mux_ack_baseline',None)
                    fresh_ack=bool(all(type(x) in (int,float) and math.isfinite(x) for x in (sent,ack))
                        and getattr(self,'stop_mux_requested_at',float('inf'))<=sent<=ack<=time.monotonic()
                        and time.monotonic()-ack<=5 and (baseline is None or ack>baseline))
                    confirmed=bool(fresh_ack and robot.get('fresh') is True and rs.get('core_telemetry_fresh') is True
                        and uart.get('command_protocol')=='R1' and uart.get('stop_confirmation_pending') is False and s.get('safety_stop') is True
                        and (rs.get('command_boundary') or {}).get('require_arbiter') is True
                        and (rs.get('command_boundary') or {}).get('owner_fault') is False
                        and m.get('available') and not m.get('graph_errors') and m.get('armed') is False
                        and m.get('last_output')==[0.,0.] and m.get('active_source') is None and m.get('requested_source') is None
                        and not s.get('active_goal') and not s.get('cancel_pending')
                        and all((s.get('esp32',{}).get('telemetry',{}).get(k) or {}).get('available') is True
                            and s['esp32']['telemetry'][k].get('value')==0 for k in ('pwm_left','pwm_right')))
                    if confirmed:break
                    time.sleep(.05)
                with self.lock:
                    self.stop_status={'state':'STOPPED' if confirmed else 'UNCONFIRMED','confirmed':confirmed,
                        'message':'MUX STOP/ACK và ZERO đã xác nhận; không chứng nhận dừng dưới tải' if confirmed else
                            'STOP đã gửi qua MUX; thiếu ACK/ZERO/cancel proof. Giữ khóa.'}
                return
            # A missing MUX cannot authorize a legacy /cmd_vel publisher or
            # shell script which switches the ROS domain. Fail closed honestly.
            with self.lock:
                self.stop_status={'state':'UNCONFIRMED','confirmed':False,
                    'message':'MUX unavailable; STOP output/ACK chưa xác nhận. Dùng cutoff vật lý nếu cần.'}
        except Exception as error:
            with self.lock:
                self.stop_status = {'state':'UNCONFIRMED','confirmed':False,'message':str(error)}

    def set_initial_pose(self, x: float, y: float, yaw_deg: float) -> bool:
        if not self.commands_allowed() or self.node is None:
            return False
        message = self.types["PoseWithCovarianceStamped"]()
        message.header.frame_id = "map"
        requested_time = self.node.get_clock().now()
        message.header.stamp = requested_time.to_msg()
        message.pose.pose.position.x = x
        message.pose.pose.position.y = y
        _, _, message.pose.pose.orientation.z, message.pose.pose.orientation.w = (
            yaw_to_quaternion(yaw_deg)
        )
        message.pose.covariance[0] = 0.25
        message.pose.covariance[7] = 0.25
        message.pose.covariance[35] = math.radians(15.0) ** 2
        with self.lock:
            self.initial_pose_request = {'frame':'map','x':float(x),'y':float(y),'yaw_deg':normalize_yaw_deg(yaw_deg)}
            self.localization_required = True
            self.initial_pose_requested_at = requested_time.nanoseconds * 1e-9
            self.initial_pose_requested_monotonic = time.monotonic()
            self.initial_amcl_sequence = self.amcl_sequence
            self.initial_amcl_stamp = (self.amcl_pose or {}).get("timestamp")
            self.amcl_request_candidate = False
            self.localization_confirmation = {"state": "WAITING_FOR_AMCL",
                "requested_at": self.initial_pose_requested_at,
                "reason": "Đã gửi /initialpose; chờ AMCL và TF, chưa xác nhận định vị"}
        self.initial_pose_pub.publish(message)
        with self.lock:
            self._localization_stage("T3_PUBLISHED")
        return True

    def shutdown(self) -> None:
        try:
            self.teleop.stop()
            if self.executor:
                self.executor.shutdown(timeout_sec=2.0)
            if self.node:
                self.node.destroy_node()
            if self.thread:
                self.thread.join(timeout=2.5)
        except Exception:
            self.logger.exception("ROS shutdown warning")


class MockBridge:
    def __init__(self, map_cache: MapCache):
        self.map_cache = map_cache
        self.started_at = time.monotonic()
        self.teleop = TeleopSafety(lambda linear, angular: None)
        self.nav_state = "IDLE"
        self.goal_deadline = 0.0
        self.active_goal = None

    def start(self) -> None:
        build_sample_map(self.map_cache)

    def snapshot(self) -> dict[str, Any]:
        if self.nav_state == "NAVIGATING" and time.monotonic() >= self.goal_deadline:
            self.nav_state = "SUCCEEDED"
        elapsed = time.monotonic() - self.started_at
        yaw = normalize_yaw_deg(25.0 + elapsed * 2.0)
        return {
            "ros_ready": False, "mode": "NAVIGATION",
            "pose": {"available": True, "frame": "map",
                     "x": 0.6 * math.cos(elapsed / 8.0),
                     "y": 0.4 * math.sin(elapsed / 8.0), "yaw_deg": yaw,
                     "timestamp": time.time()}, 
            "heading": {"yaw_from_x_deg": yaw,
                        "angle_to_y_deg": normalize_yaw_deg(90.0 - yaw),
                        "relative_yaw_deg": normalize_yaw_deg(yaw - 25.0)},
            "velocity": {"linear": 0.0, "angular": 0.0},
            "nav_state": self.nav_state,
            "nav_feedback": {"message": "MOCK MODE", "distance_remaining": None,
                             "navigation_time_sec": None},
            "active_goal": self.active_goal, "safety_stop": False,
            "lifecycle_states": {
                name: "active" for name in (
                    "map_server", "amcl", "planner_server", "controller_server",
                    "behavior_server", "bt_navigator", "smoother_server",
                    "velocity_smoother")},
            "rates": {"odom_hz": 20.0, "scan_hz": 10.0,
                      "scan_filtered_hz": 10.0, "imu_hz": 19.5,
                      "filtered_odom_hz": 20.0, "map_hz": 0.5},
            "sensors": {"lidar": True, "imu": True, "encoder": True,
                        "ina219": True},
            "ros_error": "mock mode; no live ROS data",
        }

    def visual_snapshot(self, include_slow: bool = True) -> dict[str, Any]:
        elapsed = time.monotonic() - self.started_at
        scan = []
        for index in range(120):
            angle = index * math.tau / 120.0
            radius = 2.1 + 0.18 * math.sin(index * 0.37 + elapsed)
            scan.append([round(radius * math.cos(angle), 3),
                         round(radius * math.sin(angle), 3)])
        global_path = [[-1.0 + index * 0.04, -0.4 + index * 0.018]
                       for index in range(76)]
        local_path = [[-0.1 + index * 0.025, -0.05 + index * 0.01]
                      for index in range(25)]
        cost = [[-1.5 + index * 0.08, 1.2, 80] for index in range(38)]
        now = time.time()
        return {
            "scan": {"frame": "base_link", "points": scan, "timestamp": now},
            "global_path": {"frame": "map", "points": global_path, "timestamp": now},
            "local_path": {"frame": "map", "points": local_path, "timestamp": now},
            "global_costmap": {"frame": "map", "points": cost,
                               "cell_size": 0.08, "timestamp": now},
            "local_costmap": {"frame": "map", "points": cost[8:24],
                              "cell_size": 0.06, "timestamp": now},
        }

    def send_goal(self, x: float, y: float, yaw_deg: float) -> tuple[bool, str]:
        self.nav_state = "NAVIGATING"
        self.active_goal = {"x": x, "y": y, "yaw_deg": yaw_deg}
        self.goal_deadline = time.monotonic() + 1.0
        return True, "Mock goal accepted (no robot command)"

    def cancel(self) -> tuple[bool, str]:
        self.nav_state = "CANCELED" if self.nav_state == "NAVIGATING" else "IDLE"
        return True, "Mock goal canceled"

    def stop(self) -> dict[str, Any]:
        self.teleop.stop()
        self.nav_state = "CANCELED" if self.nav_state == "NAVIGATING" else "IDLE"
        return {"ok": True, "stopped": True, "cancel_requested": False,
                "message": "Mock stop"}

    def set_initial_pose(self, x: float, y: float, yaw_deg: float) -> bool:
        return True

    def shutdown(self) -> None:
        self.teleop.stop()


def system_status() -> dict[str, Any]:
    temperature = None
    for path in (
        Path("/sys/class/thermal/thermal_zone0/temp"),
        Path("/sys/class/hwmon/hwmon0/temp1_input"),
    ):
        try:
            temperature = float(path.read_text(encoding="ascii").strip()) / 1000.0
            break
        except (OSError, ValueError):
            continue
    addresses = {}
    for interface, items in psutil.net_if_addrs().items():
        values = [item.address for item in items if item.family == socket.AF_INET]
        if values:
            addresses[interface] = values
    try:
        uptime = float(Path("/proc/uptime").read_text(encoding="ascii").split()[0])
    except (OSError, ValueError, IndexError):
        uptime = None
    wlan_addresses = addresses.get("wlan0", [])
    return {
        "pi_temp_c": temperature,
        "cpu_percent": float(psutil.cpu_percent(interval=None)),
        "ram_percent": float(psutil.virtual_memory().percent),
        "disk_percent": float(psutil.disk_usage(str(WORKSPACE)).percent),
        "uptime_sec": uptime,
        "network_ips": addresses,
        "wifi_ap_state": "ON" if "192.168.50.1" in wlan_addresses else "OFF", 
    }


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("agv_mobile_api")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(threadName)s %(message)s")
    log_dir = WORKSPACE / "logs" / "mobile_api"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_dir / "agv_mobile_api.log", maxBytes=2_000_000, backupCount=3,
        encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
    return logger


class TeleopRequest(BaseModel):
    connection_id: str | None = Field(default=None,max_length=64)
    command_epoch: int | None = Field(default=None,ge=0)
    sequence: int | None = Field(default=None,ge=0)
    linear: float = 0.0
    angular: float = 0.0
    ttl_ms: int = Field(default=DEFAULT_TTL_MS, ge=1, le=10000)
    takeover: bool = False

    @field_validator("linear", "angular")
    @classmethod
    def finite_values(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class PoseRequest(BaseModel):
    x: float
    y: float
    yaw_deg: float

    @field_validator("x", "y", "yaw_deg")
    @classmethod
    def finite_values(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class Waypoint(PoseRequest):
    wait_sec: float = Field(default=0, ge=0, le=3600, allow_inf_nan=False)


class GoalRequest(PoseRequest):
    confirmed: bool = False
    preview_id: str | None = None
    client_request_id: str | None = Field(default=None, max_length=64)
    waypoints: list[Waypoint] = Field(default_factory=list, max_length=50)


class PreviewRequest(BaseModel):
    kind: str = "goal"
    points: list[Waypoint] = Field(min_length=1, max_length=50)


class PinRequest(BaseModel):
    pin: str = Field(min_length=1, max_length=128)


class CommandSourceRequest(BaseModel):
    source: Literal['WEB','KEYBOARD','NAV2'] | None
    command_epoch: int = Field(ge=0)
    navigation_client: Literal['WEB','RVIZ'] = 'RVIZ'


class ArmRequest(BaseModel):
    confirmed: bool = False
    physical_stop_released: bool = False
    connection_id: str | None = Field(default=None, max_length=64)
    command_epoch: int | None = Field(default=None, ge=0)


class Runtime:
    def __init__(self, mock: bool, map_yaml: Path | None):
        self.mock = mock
        self.map_yaml = map_yaml
        self.backend_id = secrets.token_hex(12)
        self.logger = configure_logging()
        self.config = load_control_config()
        self.events = StructuredEventLog()
        if mock:
            self.config["auth"]["enabled"] = False
        self.auth = ControlAuth(self.config)
        self.command_lock = threading.RLock()
        self.source_owner = self.source_connection = None
        self.manual_owner: str | None = None
        self.command_epoch = 0
        self.arm_owner: str | None = None
        self.arm_connection: str | None = None
        self.arm_epoch: int | None = None
        self.arm_reason = 'Chưa ARM; cần PIN và MỞ KHÓA ĐIỀU KHIỂN'
        self.stop_requested = False
        self.acknowledged_failure = False
        self.control_connections: dict[str, dict[str, Any]] = {}
        self.local_keyboard = None
        self.web_manual = None
        self.local_ended = deque(maxlen=32)
        self.local_open_nonces: deque[str] = deque(maxlen=128)
        self.local_host_boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.local_keyboard_key = private_key(str(Path.home()/'.config/totet/ultrasonic_commissioning/operator.key'))
        from rviz_goal_proposals import ProposalBuffer
        self.rviz_proposals=ProposalBuffer()
        self.previews: dict[str, dict[str, Any]] = {}
        self.sequence: list[dict[str, Any]] = []
        self.sequence_index = 0
        self.sequence_wait_until: float | None = None
        self.sequence_paused = False
        self._worker_stop = threading.Event()
        self._worker: threading.Thread | None = None
        self.arbiter = CommandArbiter(self.events)
        self.map_cache = MapCache()
        self.bridge: RosBridge | MockBridge = (
            MockBridge(self.map_cache) if mock
            else RosBridge(self.logger, self.map_cache, lambda: self.commands_enabled)
        )
        self.bridge.rviz_proposals=self.rviz_proposals
        from rviz_goal_proposals import context as rviz_context
        self.bridge.rviz_proposal_context=lambda:rviz_context(self)
        self.bridge.rviz_goal_activity=self.record_rviz_goal_activity
        self.bridge.rviz_goal_admission=self.admit_rviz_goal
        self.bridge.rviz_initial_admission=self.admit_rviz_initial_pose
        if not mock:
            self.bridge.motion_allowed = lambda: self.motion_enabled
            self.bridge.source_lease_alive = lambda: self.source_selection_live()
            self.bridge.local_session_binding = lambda: (self.local_keyboard['ident']
                if self.local_keyboard and self.source_owner==self.local_keyboard['token'] else None)
        if not mock:
            self.bridge.web_session_binding = lambda: (self.web_manual['session'] if self.web_manual
                and self.web_manual.get('source','WEB')=='WEB' and self.source_owner==self.web_manual['token'] else None)
            self.bridge.navigation_session_binding=lambda: ({k:self.web_manual[k] for k in ('client_sha256','map_sha256')}
                | ({'navigation_session_id':self.web_manual['navigation_session_id']} if self.web_manual.get('source')=='NAV2' else {})
                if self.web_manual and (self.web_manual.get('source')=='NAV2' or self.web_manual.get('reviewed_web')) and self.source_owner==self.web_manual['token'] else {})
        self.battery = BatterySampler(self.logger, mock=mock)
        self._selection_signature: tuple[Any, ...] | None = None
        self._selection_cache: dict[str, Any] | None = None
        self._selection_cache_time = 0.0
        self._visual_slow_time = 0.0
        self._goal_gate_pass_time = 0.0
        self._goal_gate_selection: str | None = None
        self.loaded_map_yaml: str | None = None
        self._system_cache: dict[str, Any] = system_status()
        self._system_cache_time = time.monotonic()
        self._last_observed: tuple[str, str, str] | None = None

    def start(self) -> None:
        self.battery.start()
        self.bridge.start()
        self._worker = threading.Thread(target=self._command_worker, daemon=True,
                                        name="control-deadman")
        self._worker.start()
        self.events.add("INFO", "API", "Control Center backend started")
        self.logger.info("Mobile API runtime started (mock=%s)", self.mock)

    def stop(self) -> None:
        if getattr(self,'mission',None):self.mission.interrupt('BACKEND_SHUTDOWN',halt=False)
        if getattr(self,'mission_pulse',None):self.mission_pulse.close()
        self._worker_stop.set()
        if self._worker:
            self._worker.join(timeout=2)
        self.bridge.shutdown()
        self.battery.stop()

    @property
    def commands_enabled(self) -> bool:
        return self.mock or (bool(self.config["safety"].get("live_commands_enabled"))
                             and self.auth.enabled and self.auth.configured())

    @property
    def motion_enabled(self) -> bool:
        if self.mock:
            return True
        owner = self.arm_owner
        connection = self.control_connections.get(self.arm_connection or '', {})
        return bool(self.arm_epoch==self.command_epoch and not self.stop_requested and self.operator_commands_enabled(owner) and owner and self.operator_owner_valid(owner)
                    and connection.get('token') == owner
                    and self.connection_live(connection))

    def connection_live(self, connection):
        budget={'LOCAL_KEYBOARD':.3,'HTTP_APP':.5}.get(connection.get('kind'),3.)
        return 0<=time.monotonic()-connection.get('ping',0)<=budget

    def local_commands_enabled(self):
        return bool(self.config['safety'].get('live_commands_enabled')
                    and isinstance(self.local_keyboard_key,bytes) and len(self.local_keyboard_key)==32)

    def operator_commands_enabled(self, owner):
        local=getattr(self,'local_keyboard',None)
        if local and owner==local['token']:return self.local_commands_enabled()
        return self.commands_enabled

    def operator_owner_valid(self, token):
        local=getattr(self,'local_keyboard',None)
        if local and token==local['token']:
            return bool(time.monotonic()<local['expires'] and
                        self.connection_live(self.control_connections.get(local['ident'],{})))
        return self.auth.valid(token)

    def _local_terminal_valid(self, identity):
        """Current same-UID process, start identity and foreground PTY; no hardware IO."""
        try:
            p=Path('/proc')/str(identity['pid'])
            if p.stat().st_uid!=os.geteuid():return False
            fields=(p/'stat').read_text().rsplit(')',1)[1].split()
            if fields[19]!=identity['start_ticks']:return False
            tty=os.readlink(p/'fd/0')
            if tty!=identity['tty'] or not tty.startswith('/dev/pts/'):return False
            # TIOCGPGRP from systemd (another session) returns ENOTTY even for a
            # valid operator terminal. Kernel stat exposes this process's tty_nr
            # and foreground tpgid without opening/owning the peer terminal.
            return (stat.S_ISCHR((p/'fd/0').stat().st_mode) and int(fields[4])!=0
                    and int(fields[2])==int(fields[5]))
        except (OSError,ValueError,KeyError,IndexError):return False

    def expire_local_keyboard(self):
        with self.command_lock:
            local=self.local_keyboard
            if local and not self.operator_owner_valid(local['token']):
                code='LOCAL_SESSION_EXPIRED' if time.monotonic()>=local['expires'] else 'LOCAL_HEARTBEAT_TIMEOUT'
                self.local_ended.append((local['ident'],dict(local['identity']),code))
                self.events.add('WARN','AUTH',code+'; source released, no automatic renewal')
                self.connection_lost(local['ident'])
                self.local_keyboard=None

    def fail_local_keyboard(self, code, message):
        """One terminal fault transition, one STOP; no automatic regrant/retry."""
        local=self.local_keyboard
        if not local or local['grant_phase']=='FAILED':return
        local.update(grant_phase='FAILED',grant_error_code=code,grant_error=str(message).replace('\n',' ')[:180])
        if self.arm_owner==local['token']:self.disarm(code,stop_if_active=True)
        mux=getattr(self.bridge,'command_mux',None)
        if mux:mux.stop()
        self.events.add('WARN','AUTH',code+': '+local['grant_error'])

    def local_keyboard_action(self, envelope):
        p=verify_local_keyboard(envelope,self.local_keyboard_key,self.backend_id,
            self.local_host_boot,os.geteuid(),time.time())
        if p is None or not self._local_terminal_valid(p):
            raise HTTPException(403,detail={'code':'LOCAL_AUTH_REJECTED','message':'Signature/boot/API/UID/foreground TTY invalid'})
        local_arm_request=None
        with self.command_lock:
            if p['action']!='open' and self.local_keyboard is None:
                for ident,identity,code in self.local_ended:
                    if p['session_id']==ident and all(p[k]==v for k,v in identity.items()):
                        raise HTTPException(409,detail={'code':code,'message':'Session ended; reopen teleop, no automatic ARM retry'})
            old=self.local_keyboard
            if old and p['action']!='open' and p['session_id']==old['ident'] and not self.operator_owner_valid(old['token']):
                code='LOCAL_SESSION_EXPIRED' if time.monotonic()>=old['expires'] else 'LOCAL_HEARTBEAT_TIMEOUT'
                self.expire_local_keyboard()
                raise HTTPException(409,detail={'code':code,'message':'Session ended; reopen teleop, no automatic ARM retry'})
            self.expire_local_keyboard()
            mux=getattr(self.bridge,'command_mux',None)
            if mux is None:raise HTTPException(409,detail={'code':'MUX_UNAVAILABLE'})
            state=mux.snapshot()
            if p['action']=='open':
                if p['nonce'] in self.local_open_nonces or self.local_keyboard or self.web_manual:
                    raise HTTPException(409,detail={'code':'LOCAL_SESSION_ALREADY_USED'})
                if not (self.local_commands_enabled() and state.get('available') and state.get('key_available')
                        and not state.get('graph_errors') and state.get('last_output')==[0.,0.]
                        and state.get('armed') is False and state.get('active_source') is None
                        and state.get('requested_source') is None and self.arm_owner is None
                        and self.bridge.snapshot().get('mode') in ('MAPPING','NAVIGATION')
                        and self.bridge.snapshot().get('nav_state') not in ('NAVIGATING','UNKNOWN')
                        and not self.bridge.snapshot().get('active_goal')
                        and not self.bridge.snapshot().get('cancel_pending')
                        and not getattr(self,'map_loading',False)):
                    raise HTTPException(409,detail={'code':'LOCAL_SOURCE_BUSY_OR_NOT_READY','message':'STOP existing source/Goal; MAPPING or NAVIGATION at zero/disarmed/sole MUX required'})
                ident=secrets.token_hex(16);token='LOCAL_KEYBOARD:'+ident
                self.local_open_nonces.append(p['nonce'])
                self.local_keyboard={'ident':ident,'token':token,'expires':time.monotonic()+300,
                    'identity':{k:p[k] for k in ('uid','pid','start_ticks','tty','nonce')},'sequence':p['sequence'],
                    'grant_phase':'WAIT_STOP','grant_deadline':time.monotonic()+3.,
                    'stop_baseline':(((self.bridge.snapshot().get('robot_safety') or {}).get('status') or {}).get('stop_transaction') or {}).get('last_stop_ack_mono')}
                self.control_connections[ident]={'token':token,'ping':time.monotonic(),'kind':'LOCAL_KEYBOARD'}
                self.source_owner,self.source_connection=token,ident
                # Prime a new STOP, then load a capability asynchronously before SELECT.
                mux.stop()
                self.events.add('INFO','AUTH','LOCAL_KEYBOARD foreground session opened; no ARM')
            else:
                local=self.local_keyboard
                if (not local or p['session_id']!=local['ident'] or p['sequence']<=local['sequence']
                        or any(p[k]!=local['identity'][k] for k in local['identity'])):
                    raise HTTPException(409,detail={'code':'LOCAL_SESSION_STALE_OR_REPLAYED'})
                local['sequence']=p['sequence']
                self.control_connections[local['ident']]['ping']=time.monotonic()
                if p['action'] in ('stop','close'):
                    self.connection_lost(local['ident']);self.local_keyboard=None
                    return {'ok':True,'armed':False,'released':True}
                # MUX STOP/timeout/generation changes must never be silently retried.
                if self.source_owner!=local['token'] or self.source_connection!=local['ident']:
                    raise HTTPException(409,detail={'code':'LOCAL_AUTHORITY_LOST'})
                if p['action']=='pause' and local['grant_phase']!='FAILED':
                    value=self.bridge.snapshot();robot=value.get('robot_safety') or {};rs=robot.get('status') or {}
                    approval=rs.get('manual_approval') or {};bound=local.get('grant_context')
                    if (robot.get('fresh') is not True or rs.get('core_telemetry_fresh') is not True
                            or not state.get('available') or state.get('graph_errors')
                            or state.get('phase')=='STOPPED' and state.get('reason') not in ('Priority STOP','Command deadman expired','ARM withdrawn','STOP')
                            or not manual_open_loop_status(rs) or approval.get('scope')!='LOCAL_KEYBOARD'
                            or approval.get('local_session_id')!=local['ident']
                            or bound and any((rs.get('context') or {}).get(k)!=bound.get(k) for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce'))):
                        self.fail_local_keyboard('AUTH_REVOKED',approval.get('reason') or 'Safety/context lost; cannot treat as ordinary input pause')
                    elif local['grant_phase']!='PAUSED':
                        # Normal key deadman/STOP is not a physical fault. Keep
                        # the authenticated session deadline, never ARM or renew it.
                        if self.arm_owner==local['token']:self.disarm('LOCAL_INPUT_PAUSED',stop_if_active=True)
                        local['grant_phase']='PAUSED';mux.stop()
                        self.events.add('INFO','AUTH','LOCAL_INPUT_PAUSED; ZERO/WAIT_INPUT; original session TTL retained')
                if p['action'] in ('prepare','arm'):
                    if local['grant_phase'] not in ('READY','WAIT_ARM_STOP','READY_ARM','PAUSED'):
                        raise HTTPException(409,detail={'code':'LOCAL_AUTHORIZATION_PENDING',
                            'message':local.get('grant_error') or local['grant_phase']})
                    rs=(self.bridge.snapshot().get('robot_safety') or {}).get('status') or {}
                    if (not manual_open_loop_status(rs) or rs['manual_approval'].get('scope')!='LOCAL_KEYBOARD'
                            or rs['manual_approval'].get('local_session_id')!=local['ident']):
                        raise HTTPException(409,detail={'code':'MANUAL_APPROVAL_PENDING',
                            'message':'Current local capability/boot/connection binding lost; no automatic retry'})
                    if p['action']=='prepare':
                        # A real drive-key event may refresh STOP, never ARM or
                        # retain velocity for later replay. Heartbeats stay async.
                        tx=rs.get('stop_transaction') or {};ack=tx.get('last_stop_ack_mono')
                        if local['grant_phase']=='PAUSED':
                            bound=local.get('grant_context')
                            if bound and any((rs.get('context') or {}).get(k)!=bound.get(k) for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')):
                                raise HTTPException(409,detail={'code':'AUTH_CONTEXT_CHANGED'})
                            if (state.get('armed') is False and self.arm_owner is None and state.get('last_output')==[0.,0.]
                                    and (self.bridge.snapshot().get('robot_safety') or {}).get('fresh') is True
                                    and rs.get('core_telemetry_fresh') is True):
                                # Only this NEW key intent may refresh the consumed
                                # start proof through the existing issuer/service.
                                # expires is unchanged; no TTL extension or fault retry.
                                local.update(grant_phase='WAIT_STOP',grant_deadline=time.monotonic()+3.,stop_baseline=ack)
                                mux.stop()
                        prepared=(local['grant_phase']=='READY_ARM'
                            and tx.get('manual_start_ready') is True
                            and type(ack) in (int,float) and math.isfinite(ack)
                            and 0<=time.monotonic()-ack<=4. and state.get('phase')=='SELECTED')
                        if not prepared and local['grant_phase'] not in ('WAIT_ARM_STOP','WAIT_STOP','PAUSED'):
                            if state.get('armed') is not False or self.arm_owner is not None or state.get('last_output')!=[0.,0.]:
                                raise HTTPException(409,detail={'code':'LOCAL_STOP_REFRESH_REQUIRES_DISARMED_ZERO'})
                            ok,message=self.bridge.select_command_source('KEYBOARD')
                            if not ok:raise HTTPException(409,detail={'code':'LOCAL_STOP_REFRESH_FAILED','message':message})
                            local.update(grant_phase='WAIT_ARM_STOP',grant_deadline=time.monotonic()+3.,stop_baseline=ack)
                    else:
                        if local['grant_phase']!='READY_ARM':
                            raise HTTPException(409,detail={'code':'LOCAL_FRESH_STOP_REQUIRED'})
                        local_arm_request=(ArmRequest(confirmed=True,connection_id=local['ident'],
                            command_epoch=self.command_epoch),local['token'])
            local=self.local_keyboard
            approval=((self.bridge.snapshot().get('robot_safety') or {}).get('status') or {}).get('manual_approval') or {}
            response={'ok':True,'session_id':local['ident'],'authority':'LOCAL_KEYBOARD',
                'armed':bool(self.arm_owner==local['token'] and self.motion_enabled),
                'manual_authorized':approval.get('authorized') is True,
                'grant_phase':local['grant_phase'],'grant_error':local.get('grant_error'),
                'auth_status':('BLOCKED' if local['grant_phase']=='FAILED' else 'PAUSED' if local['grant_phase']=='PAUSED' else 'READY' if local['grant_phase'] in ('READY','READY_ARM') else 'PENDING'),
                'reason_code':local.get('grant_error_code'),
                'blocker':None if approval.get('authorized') is True else 'MANUAL_APPROVAL_PENDING',
                'command_epoch':self.command_epoch,'heartbeat_timeout_sec':.3,'session_ttl_sec':300,
                'grants_physical_approval':False}
        if local_arm_request:
            return {**response,**self.arm_control(*local_arm_request,local_terminal=True)}
        return response

    def advance_local_keyboard(self):
        """Bounded existing-service handshake; never ARM, claim standstill or renew in background."""
        with self.command_lock:
            local=self.local_keyboard
            if not local or local['grant_phase']=='FAILED':return
            if not self.operator_owner_valid(local['token']):return
            value=self.bridge.snapshot();robot=value.get('robot_safety') or {};rs=robot.get('status') or {}
            if local['grant_phase'] in ('READY','READY_ARM','WAIT_ARM_STOP','PAUSED'):
                approval=rs.get('manual_approval') or {}
                if robot.get('fresh') is not True:
                    self.fail_local_keyboard('CORE_STATUS_STALE','Bridge safety status no longer fresh');return
                if not manual_open_loop_status(rs) or approval.get('scope')!='LOCAL_KEYBOARD' or approval.get('local_session_id')!=local['ident']:
                    reason=str(approval.get('reason') or 'Current local capability rejected')
                    code='AUTH_EXPIRED' if ('expired' in reason.lower() or local.get('capability_expiry',float('inf'))<=time.time()) else 'AUTH_REVOKED'
                    self.fail_local_keyboard(code,reason);return
                context=rs.get('context') or {};bound=local.get('grant_context')
                if bound and any(context.get(k)!=bound.get(k) for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')):
                    self.fail_local_keyboard('AUTH_CONTEXT_CHANGED','Boot/source/epoch/connection changed');return
            if local['grant_phase'] in ('READY','READY_ARM','PAUSED'):return
            if time.monotonic()>local['grant_deadline']:
                self.fail_local_keyboard('AUTH_TIMEOUT','STOP/authorization handshake timed out');return
            tx=rs.get('stop_transaction') or {};uart=rs.get('uart') or {}
            if local['grant_phase'] in ('WAIT_STOP','WAIT_ARM_STOP'):
                sent,ack=tx.get('last_stop_sent_mono'),tx.get('last_stop_ack_mono');baseline=local['stop_baseline']
                proof=(robot.get('fresh') is True and rs.get('core_telemetry_fresh') is True
                    and value.get('safety_stop') is True
                    and all((value.get('esp32',{}).get('telemetry',{}).get(k) or {}).get('available') is True
                        and (value['esp32']['telemetry'][k].get('value')==0)
                        for k in ('pwm_left','pwm_right'))
                    and uart.get('command_protocol')=='R1' and uart.get('stop_confirmation_pending') is False
                    and all(type(x) in (int,float) and math.isfinite(x) for x in (sent,ack))
                    and 0<sent<=ack<=time.monotonic() and time.monotonic()-ack<=5
                    and (baseline is None or ack>baseline))
                if not proof:return
                if local['grant_phase']=='WAIT_ARM_STOP':
                    approval=rs.get('manual_approval') or {}
                    state=self.bridge.command_mux.snapshot()
                    if (not manual_open_loop_status(rs) or approval.get('scope')!='LOCAL_KEYBOARD'
                            or approval.get('local_session_id')!=local['ident']):
                        local.update(grant_phase='FAILED',grant_error='LOCAL_CAPABILITY_LOST');return
                    if (state.get('phase')=='SELECTED' and state.get('active_source')=='KEYBOARD'
                            and state.get('armed') is False and state.get('last_output')==[0.,0.]):
                        local['grant_phase']='READY_ARM'
                    return
                try:
                    payload=local_keyboard_session_payload(rs['context'],local['identity'],local['ident'],
                        ttl=min(300.,local['expires']-time.monotonic()))
                    local['grant_context']=dict(rs['context']);local['capability_expiry']=payload['expires_at_unix']
                    receipt=sign_payload(payload,self.local_keyboard_key)
                    private=Path.home()/'.config/totet/ultrasonic_commissioning'
                    target=private/'motion_approval.json';temporary=private/('local_'+local['ident']+'.tmp')
                    write_private_new(temporary,canonical(receipt)+b'\n')
                    if target.exists() or target.is_symlink():
                        if target.is_symlink():raise ValueError('Motion token symlink forbidden')
                        target.rename(private/('preserved_motion_'+str(time.time_ns())+'.json'))
                    os.replace(temporary,target)
                    client=self.bridge.local_authorize_client
                    if not client.service_is_ready():raise ValueError('AUTHORIZE_SERVICE_UNAVAILABLE')
                    local['authorize_future']=client.call_async(self.bridge.types['Trigger'].Request())
                    local['grant_phase']='WAIT_ACCEPT'
                except (OSError,ValueError,KeyError,RuntimeError) as error:
                    self.fail_local_keyboard('AUTH_ISSUE_FAILED',str(error))
            elif local['grant_phase']=='WAIT_ACCEPT':
                future=local['authorize_future']
                # Resume uses the same terminal identity. Its old cached grant
                # must not stand in for this NEW start-proof service response.
                if not future.done():return
                if future.done():
                    try:
                        response=future.result()
                        if not response.success:
                            try:
                                rejected=json.loads(response.message)
                                reason=(rejected.get('manual_approval') or {}).get('reason') or 'Bridge rejected local capability'
                                state=self.bridge.command_mux.snapshot()
                                if (rejected.get('reason_code')=='STOP_PROOF_NOT_READY'
                                        and not local.get('stop_proof_retried')
                                        and time.monotonic()<local['grant_deadline']
                                        and rs.get('context')==local.get('grant_context')
                                        and state.get('armed') is False and state.get('last_output')==[0.,0.]
                                        and state.get('active_source') is None and state.get('requested_source') is None):
                                    # One current-request STOP race, not a receipt
                                    # expiry/revoke retry. Keep session/deadline;
                                    # issue only after a NEW ACK, never ARM here.
                                    local.update(grant_phase='WAIT_STOP',stop_proof_retried=True,
                                        stop_baseline=tx.get('last_stop_ack_mono'))
                                    self.bridge.command_mux.stop()
                                    return
                            except (ValueError,TypeError,AttributeError):reason='Bridge rejected local capability'
                            self.fail_local_keyboard('AUTH_REJECTED',reason);return
                    except Exception as error:
                        self.fail_local_keyboard('AUTH_SERVICE_FAILED',str(error));return
                approval=rs.get('manual_approval') or {}
                if (approval.get('authorized') is True and approval.get('scope')=='LOCAL_KEYBOARD'
                        and approval.get('local_session_id')==local['ident']
                        and uart.get('stop_confirmation_pending') is False):
                    if self.source_owner!=local['token']:
                        local['grant_phase']='FAILED';local['grant_error']='LOCAL_OWNER_CHANGED';return
                    ok,message=self.bridge.select_command_source('KEYBOARD')
                    local['grant_phase']='READY' if ok else 'FAILED'
                    if not ok:local['grant_error']=message

    def disarm(self, reason: str, stop_if_active: bool = False) -> None:
        """Call under command_lock; no motion, no activation, no auto-resume."""
        was_armed = self.arm_owner is not None
        self.arm_owner = self.arm_connection = None
        self.arm_reason = reason
        if was_armed:
            self.command_epoch += 1
            self._goal_gate_pass_time = 0.0
            self.events.add('WARN', 'SAFETY', 'DISARM: '+reason)
        if stop_if_active and (self.bridge.teleop.active or self.sequence
                or self.bridge.snapshot()['nav_state'] in ('NAVIGATING','UNKNOWN')):
            self.cancel_sequence()
            self.arbiter.stopped(reason)
            self.bridge.stop()  # Original cancel + agv_stop.sh + repeated zero.

    def source_selection_gate(self, token=None):
        """Selecting a disarmed source never grants or requires motor ARM."""
        mux=getattr(self.bridge,'command_mux',None)
        state=mux.snapshot() if mux else {}
        available=bool(state.get('available') and state.get('key_available') and not state.get('graph_errors'))
        pin_valid=bool(self.auth.valid(token))
        with self.command_lock:
            links=[ident for ident,c in self.control_connections.items() if c['token']==token and self.connection_live(c)]
        connected=self.mock or len(links)==1
        reasons=[]
        if not pin_valid:reasons.append('Đăng nhập phiên PIN để chọn nguồn')
        if not available:reasons.append('MUX/key/graph chưa sẵn sàng')
        if not connected:reasons.append('Cần một kết nối của phiên PIN có heartbeat để giữ lease')
        return {'ready':pin_valid and available and connected,'transport_available':available,'pin_valid':pin_valid,
                'requires_arm':False,'grants_motion':False,'owner_connection_live':connected,'reasons':reasons}

    def source_selection_live(self):
        with self.command_lock:
            if self.web_manual and self.web_manual['phase'] in ('RELEASING','WAIT_REVOKE'):return False
            link=self.control_connections.get(self.source_connection)
            return bool(self.source_owner is not None and self.operator_owner_valid(self.source_owner) and link
                        and link['token']==self.source_owner and self.connection_live(link))

    @staticmethod
    def operation_mode(s):
        mux=(s.get('control') or {}).get('command_mux') or {}
        source=mux.get('active_source') or mux.get('requested_source')
        if source is None:return 'MONITOR_ONLY'
        if source in ('WEB','KEYBOARD') and s.get('mode') in ('MAPPING','NAVIGATION'):return 'MAPPING_MANUAL'
        if s.get('mode')=='NAVIGATION':return 'NAVIGATION_AUTO'
        return 'MONITOR_ONLY'

    def record_rviz_goal_activity(self):
        from mit_sessions import navigation_operator_activity
        if (not self.motion_enabled or self.arm_owner!=self.source_owner
                or self.arm_connection!=self.source_connection):return False
        return navigation_operator_activity(self,self.source_owner,'GOAL_EDIT')

    def require_navigation_client(self, client, token):
        from mit_sessions import web_idle_age,WEB_IDLE_SEC
        g=self.web_manual or {}
        if (g.get('navigation_client','RVIZ')!=client or g.get('source')!='NAV2'
                or time.monotonic()>=g.get('expires',0)
                or web_idle_age(self,g,time.monotonic())>=WEB_IDLE_SEC
                or self.source_owner!=token or not self.navigation_motion_ready(self.bridge.snapshot())):
            raise HTTPException(409,detail={'code':'NAVIGATION_CLIENT_MISMATCH',
                'message':'STOP/trả quyền trước khi chọn WEB NAVIGATION hoặc RVIZ NAVIGATION.'})
        if not getattr(self.bridge,'rviz_goal_gated',lambda:False)():
            raise HTTPException(409,detail={'code':'NATIVE_GOAL_ROUTE_NOT_GATED',
                'message':'Chưa cách ly input BT; không cho Web và RViz tranh Goal.'})
        if not getattr(self.bridge,'initial_pose_input_safe',lambda:False)():
            raise HTTPException(409,detail={'code':'RVIZ_INITIALPOSE_TOPIC_UNGUARDED'})

    def admit_rviz_goal(self, message):
        # Single admission point, no Action goal sender here. Native BT retains
        # preemption. Never queue/retry a rejected click across STOP/reconnect.
        with self.command_lock:
            try:
                g=self.web_manual or {};token=self.source_owner
                self.require_navigation_client('RVIZ',token)
                if (not token or not self.motion_enabled or time.monotonic()>=g.get('expires',0)
                        or not self.record_rviz_goal_activity()):
                    raise HTTPException(409,detail={'code':'RVIZ_ARM_OR_SESSION_REQUIRED'})
                self.require_motion(token)
                m=self.bridge.command_mux.snapshot()
                if m.get('armed') is not True or m.get('healthy') is not True:
                    raise HTTPException(409,detail={'code':'MUX_NOT_ARMED'})
                stamp=message.header.stamp.sec+message.header.stamp.nanosec*1e-9
                if not m.get('armed_at_unix') or not m['armed_at_unix']<=stamp<=time.time():
                    raise HTTPException(409,detail={'code':'RVIZ_CLICK_BEFORE_ARM'})
                self.bridge.forward_rviz_goal(message)
                self.events.add('INFO','NAV','RVIZ_GOAL_ADMITTED; native BT handles Goal/preemption')
                return True
            except HTTPException as error:
                self.events.add('WARN','NAV','RVIZ_GOAL_BLOCKED '+str(error.detail))
                return False

    def relocalization_stationary(self, value):
        m=self.bridge.command_mux.snapshot();t=value.get('esp32',{}).get('telemetry',{})
        return bool(self.source_owner is None and self.arm_owner is None and not self.web_manual
            and value.get('command_state','IDLE') in ('IDLE','STOPPED')
            and all(value.get(k,False) is False for k in ('hardware_stop','safety_fault'))
            and m.get('available') and m.get('armed') is False and m.get('last_output')==[0.,0.]
            and not m.get('active_source') and not m.get('requested_source')
            and not value.get('active_goal') and not value.get('cancel_pending')
            and value.get('nav_state') not in ('NAVIGATING','UNKNOWN')
            and value.get('stop_status',{}).get('state') not in ('STOPPING','UNCONFIRMED')
            and all(t.get(k,{}).get('available') and type(t[k].get('value')) in (int,float)
                and math.isfinite(t[k]['value']) and abs(t[k]['value'])<=.1
                and type(t[k].get('age_sec')) in (int,float) and 0<=t[k]['age_sec']<=.5
                for k in ('pwm_left','pwm_right','rpm_left','rpm_right')))

    def invalidate_for_relocalization(self):
        self.previews.clear();self.cancel_sequence();self.command_epoch+=1
        self._goal_gate_pass_time=0.;self._goal_gate_selection=None
        if hasattr(self,'bridge'):self.bridge.goal_generation=getattr(self.bridge,'goal_generation',0)+1

    def navigation_session_continuation(self, value):
        """Same ARMED session, not initial ARM admission or a new proof.

        The matched idle STOP is historical evidence only. Every subsequent
        nonzero still executes the existing fresh UART motion-zero ACK handshake
        in Bridge before PWM. No proof timestamp/authorization is manufactured.
        """
        if self.mock:return False
        g=self.web_manual or {};b=g.get('nav_arm_binding') or {}
        if not b or g.get('source')!='NAV2' or g.get('phase')!='READY':return False
        m=self.bridge.command_mux.snapshot()
        robot=value.get('robot_safety') or {};rs=robot.get('status') or {};tx=rs.get('stop_transaction') or {};u=rs.get('uart') or {}
        t=value.get('esp32',{}).get('telemetry',{});sent=tx.get('last_stop_sent_mono');ack=tx.get('last_stop_ack_mono')
        return bool(self.motion_enabled and self.arm_owner==self.source_owner and self.arm_connection==self.source_connection
            and self.navigation_motion_ready(value) and time.monotonic()<g.get('expires',0)
            and b=={'lease_id':m.get('lease_id'),'command_epoch':self.command_epoch,'connection_id':self.source_connection}
            and b.get('lease_id') and m.get('armed') is True and m.get('healthy') is True
            and m.get('last_output')==[0.,0.] and robot.get('fresh') is True and rs.get('core_telemetry_fresh') is True
            and u.get('command_protocol')=='R1' and u.get('stop_confirmation_pending') is False
            and all(type(v) in (int,float) and math.isfinite(v) for v in (sent,ack)) and 0<sent<=ack<=time.monotonic()
            and value.get('safety_stop') is True and not value.get('active_goal') and not value.get('cancel_pending')
            and all(value.get(k,False) is False for k in ('hardware_stop','safety_fault'))
            and value.get('nav_state') not in ('NAVIGATING','UNKNOWN')
            and (value.get('nav_state')!='FAILED' or self.acknowledged_failure and self.arbiter.state=='IDLE')
            and all(t.get(k,{}).get('available') and type(t[k].get('value')) in (int,float)
                and math.isfinite(t[k]['value']) and abs(t[k]['value'])<=.1
                and type(t[k].get('age_sec')) in (int,float) and 0<=t[k]['age_sec']<=.5
                for k in ('pwm_left','pwm_right','rpm_left','rpm_right')))

    def admit_rviz_initial_pose(self, message):
        with self.command_lock:
            s=self.status()
            if not self.relocalization_stationary(s) or not self.localization_gate(s)['ready']:
                self.events.add('WARN','AMCL','INITIAL_POSE_REQUIRES_STOP_RELEASE_ZERO')
                return False
            p=message.pose.pose;q=p.orientation
            values=(p.position.x,p.position.y,q.x,q.y,q.z,q.w)
            stamp=message.header.stamp.sec+message.header.stamp.nanosec*1e-9
            if (message.header.frame_id!='map' or not all(math.isfinite(x) for x in values)
                    or not 0<=time.time()-stamp<=1. or abs(q.x)>.001 or abs(q.y)>.001
                    or abs(q.z*q.z+q.w*q.w-1.)>.001):return False
            if stamp<=getattr(self,'last_rviz_initial_stamp',0.):return False
            yaw=quaternion_to_yaw_deg(q.x,q.y,q.z,q.w)
            if self.validate_points([{'x':p.position.x,'y':p.position.y,'yaw_deg':yaw,'wait_sec':0.}]):return False
            self.invalidate_for_relocalization()
            self.last_rviz_initial_stamp=stamp
            return self.bridge.set_initial_pose(p.position.x,p.position.y,yaw)

    def navigation_motion_ready(self, value):
        from pi_esp32_bridge.commissioning_authorization import selected_navigation_map_sha
        if not navigation_transport_ready(value):return False
        g=self.web_manual;rs=value['robot_safety']['status'];a=rs['manual_approval']
        mux=getattr(self.bridge,'command_mux',None);m=mux.snapshot() if mux else {}
        required=('map_server','amcl','planner_server','controller_server','smoother_server','behavior_server','bt_navigator','velocity_smoother')
        return bool(g and g.get('source')=='NAV2' and g['phase']=='READY' and self.source_owner==g['token']
            and self.source_selection_live() and a.get('navigation_session_id')==g['session']
            and a.get('client_sha256')==g['client_sha256'] and a.get('map_sha256')==selected_navigation_map_sha()
            and m.get('phase')=='SELECTED' and m.get('active_source')=='NAV2' and not m.get('graph_errors')
            and value.get('ros_ready') and value.get('pose',{}).get('available')
            and value.get('pose',{}).get('frame')=='map' and value.get('amcl_observed')
            and not value.get('localization_required') and value.get('action_server_available')
            and all(value.get('lifecycle_states',{}).get(k)=='active' for k in required)
            and not getattr(self,'map_loading',False))

    def manual_motion_ready(self, value):
        mux = (value.get('control') or {}).get('command_mux')
        if mux is None:
            transport = getattr(self.bridge, 'command_mux', None)
            mux = transport.snapshot() if transport else {}
        source = mux.get('active_source') or mux.get('requested_source')
        if source=='NAV2':return self.navigation_motion_ready(value)
        if source not in ('WEB','KEYBOARD') or not manual_transport_ready(value) or value.get('mode') not in ('MAPPING','NAVIGATION'):return False
        approval=value['robot_safety']['status']['manual_approval']
        if approval.get('scope')=='WEB_MANUAL_SESSION':
            web=self.web_manual
            if not (web and web['phase']=='READY' and self.source_owner==web['token']
                    and web['session']==approval.get('web_session_id') and self.source_selection_live()):return False
        if approval.get('scope')=='LOCAL_KEYBOARD':
            local=self.local_keyboard
            if not (local and self.source_owner==local['token']
                    and local['ident']==approval.get('local_session_id')
                    and self.source_selection_live()):return False
        source = mux.get('active_source')
        return source in ('WEB', 'KEYBOARD') and source in value['robot_safety']['status']['manual_approval']['allowed_sources']

    def web_cycle_valid(self, value):
        """Continuation of THIS already-ARMED WEB lease; never admission/ARM."""
        g=self.web_manual;cycle=(g or {}).get('motion_cycle') or {}
        m=self.bridge.command_mux.snapshot()
        rs=(value.get('robot_safety') or {}).get('status') or {}
        return bool(g and g.get('source','WEB')=='WEB' and g['phase']=='READY'
            and self.arm_owner==g['token'] and self.arm_connection==g['ident']
            and self.arm_epoch==self.command_epoch==cycle.get('command_epoch')
            and self.source_owner==g['token'] and self.source_connection==g['ident']
            and self.auth.valid(g['token']) and self.source_selection_live()
            and time.monotonic()<g['expires'] and time.monotonic()-g['activity']<30.
            and m.get('phase')=='SELECTED' and m.get('active_source')=='WEB'
            and m.get('armed') is True and m.get('healthy') is True
            and m.get('lease_id') is not None and m['lease_id']==cycle.get('lease_id')
            and self.manual_motion_ready(value)
            and all((rs.get('context') or {}).get(k)==g.get('context',{}).get(k)
                for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')))

    def web_cycle_stop_ready(self, value):
        """Fresh transport proof after explicit ZERO; not encoder stationary."""
        if not self.web_cycle_valid(value):return False
        cycle=self.web_manual['motion_cycle'];rs=value['robot_safety']['status']
        tx=rs.get('stop_transaction') or {};sent,ack=tx.get('last_stop_sent_mono'),tx.get('last_stop_ack_mono')
        now=time.monotonic();zero=cycle.get('zero_at');baseline=cycle.get('stop_baseline')
        return bool((value.get('robot_safety') or {}).get('fresh') is True
            and rs.get('core_telemetry_fresh') is True and value.get('safety_stop') is True
            and (rs.get('uart') or {}).get('command_protocol')=='R1'
            and (rs.get('uart') or {}).get('stop_confirmation_pending') is False
            and all(type(x) in (int,float) and math.isfinite(x) for x in (sent,ack,zero))
            and zero<=sent<=ack<=now and now-ack<=5.
            and (baseline is None or ack>baseline)
            and self.bridge.command_mux.snapshot().get('last_output')==[0.,0.]
            and all((value.get('esp32',{}).get('telemetry',{}).get(k) or {}).get('available') is True
                and value['esp32']['telemetry'][k].get('value')==0 for k in ('pwm_left','pwm_right')))

    def refresh_web_cycle_zero(self, token, connection_id):
        """Same armed lease: ZERO/ACK only, no re-sign/reselect/ARM/replay."""
        from mit_sessions import web_release,web_trace
        with self.command_lock:
            g=self.web_manual;s=self.bridge.snapshot();m=self.bridge.command_mux.snapshot()
            if not self.web_cycle_valid(s):return False
            if (g['token']!=token or g['ident']!=connection_id or self.bridge.teleop.active
                    or m.get('last_output')!=[0.,0.] or s.get('active_goal')):
                raise HTTPException(409,detail={'code':'WEB_ZERO_REQUIRES_IDLE_OWNER'})
            failed={c['code'] for c in self.arm_gate(s)['checks'] if c['state']=='FAIL'}
            if failed-{'UART_STOP_PROOF'}:raise HTTPException(409,detail={'code':'MANUAL_START_BLOCKED'})
            if self.web_cycle_stop_ready(s):return True
            if g.get('zero_refresh_pending'):raise HTTPException(409,detail={'code':'WEB_ZERO_REFRESH_PENDING'})
            cycle=g['motion_cycle'];tx=s['robot_safety']['status'].get('stop_transaction') or {}
            cycle.update(zero_at=time.monotonic(),stop_baseline=tx.get('last_stop_ack_mono'))
            g['zero_refresh_pending']=True;epoch=self.command_epoch;deadline=time.monotonic()+3.
            if not self.bridge.command_mux.send(0.,0.):
                g['zero_refresh_pending']=False
                raise HTTPException(409,detail={'code':'WEB_ZERO_TRANSPORT_NOT_SELECTED'})
            web_trace(self,g,'ZERO_REFRESH_REQUEST')
        try:
            while time.monotonic()<deadline:
                with self.command_lock:
                    if self.web_manual is not g or self.command_epoch!=epoch or not self.web_cycle_valid(self.bridge.snapshot()):
                        raise HTTPException(409,detail={'code':'WEB_ZERO_AUTH_CHANGED'})
                    if self.web_cycle_stop_ready(self.bridge.snapshot()):
                        web_trace(self,g,'ZERO_REFRESH_ACK');return True
                time.sleep(.02)
            with self.command_lock:web_release(self,'WEB_ZERO_REFRESH_TIMEOUT')
            raise HTTPException(409,detail={'code':'WEB_ZERO_REFRESH_TIMEOUT'})
        finally:
            with self.command_lock:g['zero_refresh_pending']=False

    def arm_gate(self, value: dict[str, Any] | None = None) -> dict[str, Any]:
        s = value or self.status()
        t = s.get('esp32', {}).get('telemetry', {})
        stop = s.get('stop_status', {})
        us=s.get('ultrasonic') or {};g=us.get('guard') or {}
        robot=s.get('robot_safety') or {};rs=robot.get('status') or {}
        optional_sonar=rs.get('ultrasonic_role')=='OPTIONAL_TELEMETRY'
        if optional_sonar:
            g=rs;us={'guard_fresh':robot.get('fresh',False)}
        comm=g.get('commissioning') or {};uart=g.get('uart') or {}
        tx=g.get('stop_transaction') or {};boundary=g.get('command_boundary') or {}
        mux=(s.get('control') or {}).get('command_mux') or {}
        source=mux.get('active_source') or mux.get('requested_source')
        mapping=source in ('WEB','KEYBOARD')  # Authority follows the selected source, never the ROS stack/registry presence.
        open_loop=bool(optional_sonar and mapping and source in ('KEYBOARD','WEB') and manual_open_loop_status(rs))
        sent,ack=tx.get('last_stop_sent_mono'),tx.get('last_stop_ack_mono')
        ack_ok=all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in (sent,ack))
        start_proof = tx.get('navigation_start_ready') is True if not mapping and optional_sonar else (tx.get('manual_start_ready') is True or self.web_cycle_stop_ready(s)) if open_loop else tx.get('stationary_verified') is True
        ack_ok=bool(ack_ok and 0<sent<=ack and start_proof)
        checks = [
            ('SENSOR_RELEASE',self.mock or us.get('guard_fresh') and g.get('releasable'), 'Guard release: '+('/'.join(explain_blockers(g,bool(us.get('guard_fresh')),channels=us.get('channels'))['codes']) or 'STOP_LATCHED / RELEASE_PENDING')),
            ('COMMISSIONING',self.mock or g.get('hardware_verified') is True and comm.get('commissioned') is True, 'Commissioning phần cứng chưa được nghiệm thu; không đồng nghĩa cảm biến hỏng'),
            ('MOTION_APPROVAL',self.mock or comm.get('motion_authorized') is True, 'Chưa có approval chuyển động cho boot/context hiện tại'),
            ('COMMANDS_ENABLED',self.operator_commands_enabled(self.source_owner), 'Chuyển động thật đang khóa trong cấu hình'),
            ('MUX_OWNER',self.mock or mux.get('available') and mux.get('key_available') and not mux.get('graph_errors') and mux.get('phase')=='SELECTED', 'Cần MUX/sole owner/key và lease SELECTED trước ARM'),
            ('MODE_SOURCE',self.mock or s.get('mode') in ('MAPPING','NAVIGATION') and (not mapping or source in ('WEB','KEYBOARD')), 'Nguồn không phù hợp chế độ: mapping chỉ WEB/KEYBOARD'),
            ('UART_R1',self.mock or us.get('guard_fresh') and uart.get('command_protocol')=='R1' and uart.get('stop_confirmation_pending') is False, 'UART R1 chưa có trạng thái mới hoặc STOP còn chờ ACK'),
            ('UART_STOP_PROOF',self.mock or ack_ok and us.get('guard_fresh'), 'STOP ACK/stationary chưa có chứng cứ hợp lệ'),
            ('STRICT_BOUNDARY',self.mock or boundary.get('require_arbiter') is True and boundary.get('owner_fault') is False, 'Bridge strict boundary/owner chưa hợp lệ'),
            ('ESP32_SAFETY',s.get('safety_available') and isinstance(s.get('safety_stop'), bool), 'Safety ESP32 không xác định/quá cũ'),
            ('ROS_TELEMETRY',s.get('ros_ready'), 'Odom/LiDAR chưa mới hoặc ROS mất kết nối'),
            ('NAV2_LOCALIZATION',mapping or s.get('navigation_ready'), 'Cần AMCL/TF/map và toàn bộ lifecycle Nav2 READY'),
            ('STOP_SERVER',stop.get('state') in ('IDLE','STOPPED') and (stop.get('state')!='STOPPED' or stop.get('confirmed')), 'STOP đang xử lý/chưa xác nhận'),
            ('STOP_LATCH',not self.stop_requested or stop.get('state')=='STOPPED' and stop.get('confirmed'), 'STOP chưa hoàn tất; không ARM'),
            ('PHYSICAL_FAULT',all(k not in s or s[k] is False for k in ('hardware_stop','safety_fault')), 'STOP vật lý/lỗi safety đang tác động hoặc chưa xác định'),
            ('ZERO_TELEMETRY',all(t.get(k, {}).get('available') and isinstance(t[k].get('value'), (int,float)) and math.isfinite(t[k]['value']) and abs(t[k]['value'])<=.1 for k in (('pwm_left','pwm_right') if open_loop else ('rpm_left','rpm_right','pwm_left','pwm_right'))), 'PWM chưa về 0; manual open-loop còn cần operator observation và STOP ACK' if open_loop else 'RPM/PWM chưa xác nhận bằng 0'),
            ('COMMAND_IDLE',not self.bridge.teleop.active and (not self.sequence or self.sequence_paused) and not s.get('active_goal') and s.get('nav_state') not in ('NAVIGATING','UNKNOWN') and not s.get('cancel_pending') and not getattr(self, 'map_loading', False), 'Lệnh/hủy lệnh/đổi map đang xử lý'),
            ('ARBITER_FAULT',self.arbiter.state!='FAULT' and (self.arbiter.state!='PAUSED' or self.sequence_paused), 'Command arbiter FAULT; cần xử lý và STOP'),
        ]
        if optional_sonar:
            authority_checks = [('MANUAL_APPROVAL',self.manual_motion_ready(s),
                      'Thiếu signed manual session hợp lệ cho boot/connection, nguồn hoặc transport hiện tại')]
            if source=='NAV2':
                # Autonomous acceptance belongs only to the NAV2 source.
                authority_checks = [
                    # navigation_motion_ready already requires trusted odometry,
                    # signed NAV2 scope, current context/map/session and transport.
                    ('NAVIGATION_AUTHORIZATION',self.navigation_motion_ready(s),
                     'NAVIGATION_APPROVAL_PENDING: cần receipt NAV2 đúng map/session/boot, odometry đã nghiệm thu và lease SELECTED')]
            elif source not in ('WEB','KEYBOARD'):
                authority_checks=[('SOURCE_AUTHORITY',False,'SOURCE_NOT_SELECTED: chưa có nguồn được cấp quyền; giữ STOP')]
            checks=authority_checks+checks[3:]
        return {'ready':all(bool(ok) for _,ok,_ in checks),'operation_mode':self.operation_mode(s),
                'control_mode':'MONITOR_ONLY' if source is None else 'NAVIGATION_SUPERVISED' if source=='NAV2' and optional_sonar else 'MANUAL_OPEN_LOOP' if open_loop else 'ENCODER_REQUIRED',
                'odometry_validation':'ENCODER_DEFERRED_NOT_VERIFIED' if open_loop else 'UNKNOWN',
                'reasons':[why for _,ok,why in checks if not ok],
                'checks':[{'code':code,'state':'NOT_REQUIRED_IN_MAPPING' if code=='NAV2_LOCALIZATION' and mapping else 'PASS' if ok else 'FAIL','reason':why if not ok else ''} for code,ok,why in checks],
                'physical_stop_feedback':'NOT_AVAILABLE: operator must check physical cutoff',
                'esp32_stop_semantics':'command watchdog; STOP at idle is expected, not an ARM latch'}

    def control_conditions(self, s, token=None):
        gate=s['control']['arm_gate'];checks=gate.get('checks',[]);selection=self.source_selection_gate(token)
        def group(code,label,codes):
            items=[c for c in checks if c['code'] in codes]
            if (code=='STOP_DEADMAN' and [c['code'] for c in items if c['state']=='FAIL']==['UART_STOP_PROOF']
                    and (s.get('control') or {}).get('command_mux',{}).get('last_output')==[0.,0.]
                    and not self.bridge.teleop.active and not s.get('active_goal')):
                return {'code':code,'label':label,'state':'START_PROOF_REQUIRED','details':items,
                        'reason':'Đang ZERO; cần STOP/ACK mới trước lệnh mới, không phải lỗi phiên PIN/STOP.'}
            return {'code':code,'label':label,'state':'PENDING' if not items else 'FAIL' if any(c['state']=='FAIL' for c in items) else 'PASS','details':items}
        pin=self.auth.session_status(token)
        conditions=[{'code':'WEB_ACCESS','label':'Truy cập Web / phiên PIN','state':'PASS','pin_state':'PASS' if pin['valid'] else 'PENDING','reason':'Giám sát: PASS; PIN chọn nguồn: '+('PASS' if pin['valid'] else 'PENDING'),'expires_in_sec':pin['expires_in_sec']},
                    {'code':'SOURCE_SELECTION','label':'Chọn nguồn WEB / KEYBOARD','state':'PASS' if selection['ready'] else 'PENDING','reasons':selection['reasons'],'requires_arm':False},
                    group('STOP_DEADMAN','STOP ACK / watchdog / deadman',{'UART_R1','UART_STOP_PROOF','STOP_SERVER','STOP_LATCH','ZERO_TELEMETRY'}),
                    group('HARDWARE_SAFETY','Commissioning / cảm biến / safety',{'MANUAL_APPROVAL','INDEPENDENT_STOP','SENSOR_RELEASE','COMMISSIONING','ESP32_SAFETY','ROS_TELEMETRY','PHYSICAL_FAULT','STRICT_BOUNDARY'}),
                    {'code':'ARM_MOTION','label':'Quyền ARM / chuyển động','state':'NOT_REQUIRED_IN_MONITOR' if self.operation_mode(s)=='MONITOR_ONLY' else 'PASS' if self.motion_enabled else 'PENDING' if gate['ready'] else 'FAIL','reasons':gate['reasons'],'armed':self.motion_enabled},
                    {'code':'NAVIGATION_AUTO','label':'Nav2 tự động / AMCL','state':'NOT_REQUIRED_IN_MANUAL' if self.operation_mode(s)=='MAPPING_MANUAL' else 'NOT_REQUIRED_IN_MAPPING' if s.get('mode')=='MAPPING' else 'NOT_REQUIRED_IN_MONITOR' if self.operation_mode(s)=='MONITOR_ONLY' else 'PASS' if s.get('navigation_ready') else 'FAIL','reason':'Giữ đầy đủ gate cho Goal/Nav2; không áp dụng cho mapping manual'}]
        return conditions

    def require_motion(self, token: str | None, allow_paused: bool = False) -> None:
        if self.mock:
            return
        s = self.bridge.snapshot()
        reasons = []
        if not self.motion_enabled or self.arm_owner != token:
            reasons.append('Chưa ARM cho phiên PIN/kết nối này; '+self.arm_reason)
        us=s.get('ultrasonic',{})
        rs=(s.get('robot_safety') or {}).get('status') or {}
        if optional_manual_status(s):
            if not self.manual_motion_ready(s):
                reasons.append('Manual approval/transport/source không hợp lệ; STOP và ARM lại sau nghiệm thu')
        elif not us.get('guard_fresh') or (us.get('guard') or {}).get('blocked',True):
            reasons.append('Ultrasonic mất dữ liệu/đang khóa bảo vệ; STOP và kiểm tra ba cảm biến')
        if not s.get('safety_available') or not isinstance(s.get('safety_stop'), bool):
            reasons.append('Safety ESP32 không xác định/quá cũ')
        if any(k in s and s[k] is not False for k in ('hardware_stop','safety_fault')):
            reasons.append('STOP vật lý/lỗi safety đang tác động')
        if s.get('stop_status', {}).get('state') != 'IDLE':
            reasons.append('STOP đang khóa lệnh mới; cần xác nhận dừng và ARM lại')
        if self.arbiter.state=='FAULT' or self.arbiter.state=='PAUSED' and not allow_paused:
            reasons.append('Command arbiter FAULT/PAUSED; xử lý lỗi và STOP trước')
        if reasons:
            raise HTTPException(409, detail={'code':'CONTROL_LOCKED','message':'; '.join(reasons),'reasons':reasons})

    def refresh_web_stop_for_arm(self, token, connection_id, *, prepare_only=False):
        """Explicit intent refreshes only the same valid owner's STOP proof.

        Never ARM here. Consumed WEB010 start proof uses the existing issuer
        after a NEW ACK, with the original session expiry; reviewed scopes are
        only reselected, never signed. No previous input is stored or replayed.
        """
        if prepare_only and self.refresh_web_cycle_zero(token,connection_id):return True
        with self.command_lock:
            g=self.web_manual
            if (not g or g['phase']!='READY' or g['token']!=token or g['ident']!=connection_id
                    or self.source_owner!=token or (self.arm_owner is not None and not prepare_only)
                    or not self.auth.valid(token) or not self.connection_live(self.control_connections.get(connection_id,{}))):return
            if prepare_only:
                m=self.bridge.command_mux.snapshot();s=self.bridge.snapshot()
                if (self.arm_owner not in (None,token) or self.bridge.teleop.active
                        or m.get('last_output')!=[0.,0.] or s.get('active_goal')
                        or m.get('active_source')!=g.get('source','WEB') or m.get('phase')!='SELECTED'):
                    raise HTTPException(409,detail={'code':'START_PROOF_REQUIRES_IDLE_OWNER'})
            failed={c['code'] for c in self.arm_gate()['checks'] if c['state']=='FAIL'}
            if failed!={'UART_STOP_PROOF'}:
                if prepare_only:raise HTTPException(409,detail={'code':'START_PROOF_BLOCKED','reasons':self.arm_gate()['reasons']})
                return
            tx=((self.bridge.snapshot().get('robot_safety') or {}).get('status') or {}).get('stop_transaction') or {}
            revalidate_start=bool(prepare_only and g.get('source','WEB')=='WEB'
                and ((self.bridge.snapshot().get('robot_safety') or {}).get('status') or {}).get('manual_approval',{}).get('command_profile')=='WEB_MAPPING_010_V1'
                and tx.get('manual_start_ready') is False)
            # Consumed start proof needs explicit re-admission, not a cached
            # receipt replay. WEB010 issuer preserves the original session expiry
            # and makes no physical claims; reviewed WEB020 is never re-signed.
            # Withdraw the old armed lease first. Selecting immediately races
            # the MUX generation change caused by ARM withdrawal/priority STOP.
            g.update(phase='WAIT_STOP_REFRESH',deadline=time.monotonic()+3.,
                     refresh_reauthorize=revalidate_start,refresh_retry=False,
                     stop_baseline=tx.get('last_stop_ack_mono'))
            if prepare_only:self.disarm('START_PROOF_REQUIRED: explicit new input, no motion replay')
            epoch=self.command_epoch
            self.bridge.command_mux.stop()
        from mit_sessions import web_release,web_trace
        # The state machine owns ONE bounded deadline, including ROS replies.
        # A separate 2s HTTP timer used to abort a valid 3s transaction.
        while time.monotonic()<g['deadline']:
            with self.command_lock:
                if self.command_epoch!=epoch or self.web_manual is not g or g['phase'] in ('RELEASING','WAIT_REVOKE'):
                    raise HTTPException(409,detail={'code':'WEB_AUTH_CHANGED_DURING_STOP',
                        'reason':g.get('reason'),'stage':g.get('failed_phase',g['phase'])})
                if g['phase']=='READY' and self.arm_gate()['ready']:return
            time.sleep(.02)
        with self.command_lock:
            stage=g.get('failed_phase',g['phase']) if g['phase'] in ('RELEASING','WAIT_REVOKE') else g['phase']
            web_trace(self,g,'REFRESH_TIMEOUT')
            web_release(self,'WEB_STOP_REFRESH_TIMEOUT')
        raise HTTPException(409,detail={'code':'WEB_STOP_REFRESH_TIMEOUT','stage':stage})

    def arm_control(self, request, x_agv_token, *, local_terminal=False):
        """Shared ARM gates; local identity replaces PIN/WS, never physical review."""
        if not self.operator_owner_valid(x_agv_token):
            raise HTTPException(403,detail={"code":"OPERATOR_SESSION_INVALID"})
        if self.source_owner is not None and self.source_owner!=x_agv_token:
            raise HTTPException(409,detail={'code':'SOURCE_OWNED_BY_ANOTHER_SESSION'})
        request_epoch = self.command_epoch
        if not request.confirmed or not local_terminal and not request.physical_stop_released:
            raise HTTPException(409, detail='Cần xác nhận ARM và đã kiểm tra công tắc STOP vật lý')
        if not local_terminal:self.refresh_web_stop_for_arm(x_agv_token,request.connection_id)
        with self.command_lock:
            gate = self.arm_gate()
            now = time.monotonic()
            links = [ident for ident,c in self.control_connections.items()
                     if c['token']==x_agv_token and self.connection_live(c)]
            if len(links)!=1 and not self.mock:
                gate['reasons'].append('Cần đúng một WebSocket xác thực đang có heartbeat cho phiên PIN')
            if not self.mock and (not request.connection_id or links!=[request.connection_id]):
                gate['reasons'].append('Kết nối đã thay đổi/ARM request cũ; cần xác nhận ARM lại')
            if self.arm_owner and self.arm_owner!=x_agv_token:
                gate['reasons'].append('Phiên khác đang giữ quyền điều khiển; STOP trước khi chuyển quyền')
            if request_epoch != self.command_epoch:
                gate['reasons'].append('STOP xảy ra trong lúc kiểm tra ARM; cần thao tác lại')
            if not self.mock and request.command_epoch != self.command_epoch:
                gate['reasons'].append('ARM request cũ sau STOP/thay đổi trạng thái; cần xác nhận lại')
            if gate['reasons']:
                raise HTTPException(409,detail={'code':'ARM_BLOCKED','message':'; '.join(gate['reasons']),'reasons':gate['reasons']})
        # Bounded ROS acknowledgement must NOT hold the STOP command lock.
        if not self.mock and not self.bridge.acknowledge_control():
            raise HTTPException(409,detail='Transport/approval chưa xác nhận an toàn; không ARM, không gửi chuyển động')
        with self.command_lock:
            if request_epoch != self.command_epoch:
                raise HTTPException(409,detail='STOP đã thu hồi quyền trong lúc xác nhận safety/transport')
            if self.source_owner is not None and self.source_owner!=x_agv_token:
                raise HTTPException(409,detail={'code':'SOURCE_OWNED_BY_ANOTHER_SESSION'})
            gate=self.arm_gate()
            connection=self.control_connections.get(request.connection_id or '',{})
            if not self.mock and (not self.operator_owner_valid(x_agv_token)
                    or connection.get('token')!=x_agv_token or not self.connection_live(connection)):
                gate['reasons'].append('PIN/heartbeat hết hạn trong lúc xác nhận safety/transport')
            if gate['reasons']:
                raise HTTPException(409,detail={'code':'ARM_BLOCKED','reasons':gate['reasons']})
            self.arm_owner = x_agv_token
            self.arm_connection = links[0] if links else None
            self.arm_epoch = request_epoch
            self.arm_reason = 'LOCAL_KEYBOARD drive intent accepted; physical verification not asserted by local authentication' if local_terminal else 'Đã ARM bằng PIN và xác nhận operator; không tự chạy'
            self.acknowledged_failure = self.bridge.snapshot()['nav_state']=='FAILED'
            self.stop_requested = False
            if not self.mock:
                with self.bridge.lock:
                    self.bridge.stop_status = {'state':'IDLE','confirmed':False,
                        'message':'Đã ARM cho lệnh tiếp theo; robot vẫn đứng yên'}
            self.arbiter.state='PAUSED' if self.sequence_paused else 'IDLE'
            self.events.add('INFO','SAFETY','ARM accepted; no goal or velocity sent')
            if self.web_manual and self.web_manual['token']==x_agv_token:
                self.web_manual.update(activity=time.monotonic(),activity_kind='ARM')
                if self.web_manual.get('source')=='NAV2':
                    self.web_manual['nav_arm_binding']={'lease_id':self.bridge.command_mux.snapshot().get('lease_id'),'command_epoch':self.command_epoch,'connection_id':self.source_connection}
        return {'ok':True,'armed':True,'message':self.arm_reason}


    def authenticate_socket(self, ident, token):
        """One live controlling link per PIN; repeated auth is idempotent."""
        with self.command_lock:
            if not self.auth.valid(token):return False
            current=self.control_connections.get(ident)
            if current:
                return current.get('token')==token and self.connection_live(current)
            if any(c.get('token')==token and self.connection_live(c)
                   for key,c in self.control_connections.items() if key!=ident):return False
            self.control_connections[ident]={'token':token,'ping':time.monotonic()}
            return True

    def connection_lost(self, ident: str) -> bool:
        with self.command_lock:
            if self.web_manual and self.web_manual['ident']==ident:
                from mit_sessions import web_release
                web_release(self,'WEB_CONNECTION_LOST')
                self.control_connections.pop(ident,None)
                return True
            owned=self.source_connection==ident or self.arm_connection==ident
            self.control_connections.pop(ident, None)
            if self.source_owner is not None and self.source_connection==ident:
                self.source_owner=self.source_connection=None
                mux=getattr(self.bridge,'command_mux',None)
                if mux:mux.stop()
            if self.arm_connection == ident:
                self.disarm('Mất kết nối phiên điều khiển; cần ARM lại', stop_if_active=True)
            return owned

    def localization_gate(self, value: dict[str, Any] | None = None) -> dict[str, Any]:
        """Initial pose does NOT require navigation planner/controller lifecycle."""
        value = value or self.status()
        if self.mock:
            return {"ready": True, "reasons": []}
        states = value.get("lifecycle_states", {})
        telemetry = value.get("esp32", {}).get("telemetry", {})
        checks = (
            (self.commands_enabled, "Lệnh thật đang khóa; kiểm tra PIN và cấu hình Web"),
            (value.get("mode") == "NAVIGATION", "Cần chế độ định vị AMCL, không phải SLAM mapping"),
            (value.get("map_loaded") and value.get("map_identity_verified"), "Bản đồ đang nạp chưa khớp lựa chọn"),
            (states.get("map_server") == "active", "Map Server chưa active"),
            (states.get("amcl") == "active", "AMCL chưa active"),
            (value.get("ros_ready"), "Thiếu dữ liệu odometry/LiDAR mới"),
            (not self.bridge.teleop.active and not self.sequence and
             value.get("nav_state") not in ("NAVIGATING", "UNKNOWN") and
             not value.get("cancel_pending") and not getattr(self, "map_loading", False),
             "Cần dừng/hủy và chờ hành trình trước khi đặt vị trí"),
            (value.get("stop_status", {}).get("state") not in ("STOPPING", "UNCONFIRMED") and
             all(telemetry.get(k, {}).get("available") and abs(telemetry[k]["value"]) <= .1
                 for k in ("rpm_left", "rpm_right")), "Chưa xác nhận bánh xe đã dừng"),
        )
        return {"ready": all(passed for passed, _ in checks),
                "reasons": [reason for passed, reason in checks if not passed]}

    def goal_gate(self) -> dict[str, Any]:
        epoch = self.command_epoch
        selected_yaml = self.selection().get("yaml")
        value = self.status()
        reasons = []
        for passed, reason in (
            (value["selected_map"]["valid"], "Chưa chọn bản đồ cuối"),
            (value["map_loaded"], "Chưa có map_server/map"),
            (value.get('map_identity_verified', False), 'Bản đồ /map chưa được xác nhận khớp lựa chọn'),
            (value["localization_state"] == "LOCALIZED", "Chưa định vị AMCL"),
            (value["nav2_active"], "Nav2 lifecycle chưa active"),
            (value["ros_ready"] or self.mock, "Odom/scan chưa sẵn sàng"),
        ):
            if not passed:
                reasons.append(reason)
        if not self.commands_enabled:
            reasons.append("Khóa an toàn phần mềm: không gửi lệnh thật")
        if (not reasons and not self.mock and epoch==getattr(self,'_goal_gate_pass_epoch',None)
                and selected_yaml==self._goal_gate_selection
                and 0<=time.monotonic()-self._goal_gate_pass_time<=5.):
            # Reuse only the existing5s preflight window, never renew it by
            # reading. Running the8s script again after ARM would stale STOP.
            return {'ready':True,'reasons':[],'gate':'agv-goal-ready','cached':True}
        if not reasons and not self.mock:
            # Fixed, existing passive gate; never accepts shell text from clients.
            try:
                result = subprocess.run([str(WORKSPACE / "tools" / "goal_ready.sh")],
                                        capture_output=True, text=True, timeout=20)
                if result.returncode:
                    reasons.append(result.stdout[-6000:] or result.stderr[-2000:])
            except (OSError, subprocess.TimeoutExpired) as error:
                reasons.append(f"agv-goal-ready: {error}")
        if epoch != self.command_epoch or selected_yaml != self.selection().get("yaml"):
            reasons.append("STOP/map selection changed during readiness check; recheck required")
        if not reasons:
            self._goal_gate_pass_time = time.monotonic()
            self._goal_gate_selection = self.selection().get("yaml")
            self._goal_gate_pass_epoch = epoch
        else:
            self._goal_gate_pass_time = 0.0
            self._goal_gate_selection = None
        return {"ready": not reasons, "reasons": reasons,
                "gate": "DEMO DATA" if self.mock else "agv-goal-ready"}

    def cancel_sequence(self) -> None:
        self.sequence = []
        self.sequence_index = 0
        self.sequence_wait_until = None
        self.sequence_paused = False

    def _command_worker(self) -> None:
        while not self._worker_stop.wait(0.05):
            from mit_sessions import expire_http_connections,advance_web
            expire_http_connections(self)
            advance_web(self)
            if (self.web_manual and self.web_manual.get('source')=='NAV2'
                    and self.web_manual.get('phase') not in ('RELEASING','WAIT_REVOKE')
                    and not getattr(self.bridge,'initial_pose_input_safe',lambda:False)()):
                from mit_sessions import web_release
                with self.command_lock:web_release(self,'UNGUARDED_INITIALPOSE_PUBLISHER')
            self.expire_local_keyboard()
            self.advance_local_keyboard()
            with self.command_lock:
                if self.arm_owner:
                    safety = self.bridge.snapshot()
                    rs=(safety.get('robot_safety') or {}).get('status') or {}
                    protection_lost=(not self.manual_motion_ready(safety) if optional_manual_status(safety) else
                        not safety.get('ultrasonic',{}).get('guard_fresh') or
                        (safety.get('ultrasonic',{}).get('guard') or {}).get('blocked',True))
                    causes=[]
                    if not self.motion_enabled:causes.append('CONTROL_SESSION_OR_EPOCH_LOST')
                    if not safety.get('ros_ready'):causes.append('ROS_TELEMETRY_STALE')
                    if not safety.get('safety_available'):causes.append('ESP32_SAFETY_STALE')
                    if protection_lost:causes.append('MANUAL_PROTECTION_LOST: '+str((rs.get('manual_approval') or {}).get('reason','guard/transport/source invalid')))
                    causes.extend(k.upper() for k in ('hardware_stop','safety_fault') if k in safety and safety[k] is not False)
                    if causes:self.disarm('; '.join(causes), stop_if_active=True)
            # Revalidate the existing passive gate before the next live waypoint.
            # Never hold command_lock during the bounded read-only subprocess:
            # STOP clears the queue immediately, so a late PASS cannot restart it.
            with self.command_lock:
                succeeded = (bool(self.sequence) and not self.sequence_paused
                             and self.bridge.snapshot()["nav_state"] == "SUCCEEDED")
                if succeeded and self.sequence_wait_until is None:
                    self.sequence_wait_until = time.monotonic() + self.sequence[self.sequence_index].get("wait_sec", 0)
                needs_gate = (not self.mock and succeeded
                    and self.sequence_index + 1 < len(self.sequence)
                    and time.monotonic() >= self.sequence_wait_until
                    and time.monotonic() - self._goal_gate_pass_time > 4)
            if needs_gate:
                self.goal_gate()
            self.command_tick()
            if getattr(self,'mission_pulse',None):self.mission_pulse.pulse()

    def command_tick(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self.command_lock:
            self.bridge.teleop.tick(now=now)
            if not self.bridge.teleop.active:
                self.manual_owner = None
            if not self.sequence or self.sequence_paused:
                return
            nav_state = self.bridge.snapshot()["nav_state"]
            if nav_state in ("FAILED", "CANCELED", "NOT_READY"):
                self.cancel_sequence()
                self.arbiter.stopped("Waypoint sequence aborted")
                return
            if nav_state != "SUCCEEDED":
                return
            point = self.sequence[self.sequence_index]
            if self.sequence_wait_until is None:
                self.sequence_wait_until = now + point.get("wait_sec", 0)
            if now < self.sequence_wait_until:
                return
            self.sequence_index += 1
            if self.sequence_index >= len(self.sequence):
                self.cancel_sequence()
                self.arbiter.canceled()
                self.events.add("INFO", "WAYPOINT", "Sequence completed")
                return
            next_point = self.sequence[self.sequence_index]
            # Never block emergency STOP on a subprocess while holding command_lock.
            status = self.status()
            ready = self.mock or (self.motion_enabled and status["navigation_ready"]
                                  and time.monotonic() - self._goal_gate_pass_time <= 5
                                  and self._goal_gate_selection == self.selection().get("yaml"))
            if not ready:
                self.cancel_sequence()
                self.arbiter.stopped("Waypoint readiness lost; run agv-goal-ready again")
                return
            errors = self.validate_points([next_point])
            if errors:
                self.cancel_sequence()
                self.arbiter.stopped("Waypoint target invalid: " + "; ".join(errors))
                return
            ok, message = self.bridge.send_goal(next_point["x"], next_point["y"], next_point["yaw_deg"])
            self.sequence_wait_until = None
            if not ok:
                self.cancel_sequence()
                self.arbiter.stopped(message)

    def validate_points(self, points: list[dict[str, Any]]) -> list[str]:
        meta, png = self.map_cache.snapshot()
        if not meta or not png:
            return ["Không có bản đồ để kiểm tra đích"]
        errors = []
        with Image.open(io.BytesIO(png)) as raw:
            image = raw.convert("L")
            for index, point in enumerate(points):
                yaw = math.radians(point["yaw_deg"])
                # Sample the whole footprint, not only its corners (bounded work).
                nx = max(2, min(32, math.ceil(.14 / (meta["resolution"] / 2))))
                ny = max(2, min(32, math.ceil(.26 / (meta["resolution"] / 2))))
                samples = [(0, 0)] + [(-.07 + .14*ix/nx, -.13 + .26*iy/ny)
                                      for ix in range(nx+1) for iy in range(ny+1)]
                for rx, ry in samples:
                    x = point["x"] + math.cos(yaw)*rx - math.sin(yaw)*ry
                    y = point["y"] + math.sin(yaw)*rx + math.cos(yaw)*ry
                    px, py = map_to_pixel(x, y, meta["width"], meta["height"], meta["resolution"],
                                          meta["origin_x"], meta["origin_y"], meta["origin_yaw"])
                    ix, iy = math.floor(px + .5), math.floor(py + .5)
                    if not (0 <= ix < image.width and 0 <= iy < image.height):
                        errors.append(f"P{index+1}: ngoài bản đồ")
                        break
                    if image.getpixel((ix, iy)) < 200:
                        errors.append(f"P{index+1}: ô chiếm chỗ/không rõ")
                        break
        return errors

    def consume_preview(self, preview_id: str | None, points: list[dict[str, Any]],
                        kind: str, token: str | None) -> None:
        if not preview_id and self.mock:
            return  # Legacy mock API compatibility only; live always needs preview.
        plan = self.previews.pop(preview_id or "", None)
        if (not plan or plan["expires"] < time.monotonic() or plan["kind"] != kind
                or plan["token"] != token or plan["points"] != points
                or plan["revision"] != (self.map_cache.snapshot()[0] or {}).get("revision")):
            raise HTTPException(409, detail={"code": "PREVIEW_REQUIRED",
                                           "message": "Preview hết hạn/thay đổi; xem trước và xác nhận lại"})
        binding=plan.get('session_binding')
        if binding and (binding['command_epoch']!=self.command_epoch or binding['connection_id']!=self.source_connection
                or binding['navigation_client']!=(self.web_manual or {}).get('navigation_client','RVIZ')):
            raise HTTPException(409,detail={'code':'PREVIEW_CONTEXT_CHANGED'})
        errors = self.validate_points(points)
        if errors:
            raise HTTPException(422, detail={"code": "INVALID_GOAL", "message": "; ".join(errors)})
        from rviz_goal_proposals import consume_binding
        consume_binding(self,plan,token)

    def ensure_saved_map(self) -> None:
        meta, _ = self.map_cache.snapshot()
        if meta is None or meta.get("source") == "saved":
            selection = self.selection()
            if selection["valid"]:
                self.map_cache.update_saved(Path(selection["yaml"]))
            elif meta and meta.get("source") == "saved":
                with self.map_cache.lock:
                    if self.map_cache.meta and self.map_cache.meta.get("source") == "saved":
                        self.map_cache.meta = None
                        self.map_cache.png = None

    def selection(self) -> dict[str, Any]:
        try:
            source = self.map_yaml or MAP_SELECTION_FILE
            stat = source.stat()
            signature = (str(source), stat.st_mtime_ns, stat.st_size)
        except OSError:
            signature = (str(self.map_yaml or MAP_SELECTION_FILE), None, None)
        if (signature != self._selection_signature or self._selection_cache is None
                or time.monotonic() - self._selection_cache_time >= 1.0):
            self._selection_cache = selected_map_info(self.map_yaml)
            self._selection_signature = signature
            self._selection_cache_time = time.monotonic()
        return dict(self._selection_cache)

    def system(self) -> dict[str, Any]:
        now = time.monotonic()
        if now - self._system_cache_time >= 1.0:
            self._system_cache = system_status()
            self._system_cache_time = now
        return dict(self._system_cache)

    def status(self) -> dict[str, Any]:
        status = default_status(mock=self.mock, selection=self.selection())
        status.update(self.bridge.snapshot())
        status["connected"] = True
        status["mock"] = self.mock
        status["backend_id"] = self.backend_id
        status["system"] = self.system()
        status["battery"] = self.battery.snapshot()
        status["sensors"]["ina219"] = bool(status["battery"]["available"])
        selection = self.selection()
        if self.mock:
            selection = {
                "selected": True, "valid": True, "yaml": "DEMO DATA",
                "image": "DEMO DATA", "resolution": 0.05,
                "width": 240, "height": 180, "origin": [-6.0, -4.5, 0.0],
            }
        status["selected_map"] = selection
        map_meta, _ = self.map_cache.snapshot()
        status["map_revision"] = (map_meta or {}).get("revision")
        status['map_load'] = getattr(self, 'map_load_status', {'state':'IDLE'})
        map_matches = bool(self.mock or (map_meta and selection.get('valid') and
            map_meta['width'] == selection.get('width') and map_meta['height'] == selection.get('height')
            and abs(map_meta['resolution']-selection['resolution']) < 1e-6
            and abs(map_meta['origin_x']-selection['origin'][0]) < 1e-5
            and abs(map_meta['origin_y']-selection['origin'][1]) < 1e-5
            and abs(map_meta['origin_yaw']-selection['origin'][2]) < 1e-5))
        status['selected_map_matches_live'] = map_matches
        loaded_yaml = self.loaded_map_yaml or status.get('nav_parameters', {}).get('yaml_filename')
        identity = bool(self.mock or (loaded_yaml and selection.get('yaml')
                         and Path(loaded_yaml).resolve() == Path(selection['yaml']).resolve()))
        status['loaded_map_yaml'] = loaded_yaml
        status['map_identity_verified'] = identity and map_matches
        navigation_mode = status["mode"] == "NAVIGATION"
        if navigation_mode and getattr(self, 'map_loading', False):
            status['raw_tf_pose'] = status['pose']
            status['pose'] = {'available':False,'frame':'map','x':None,'y':None,'yaw_deg':None}
        status["map_loaded"] = bool(
            map_meta is not None and map_meta.get("available", True)
            and map_meta.get("source") in ("live", "mock")
            and (self.mock or status.get("topic_publishers", {}).get("/map", 0) > 0)
            and status["mode"] in ("MAPPING", "NAVIGATION"))
        localized = bool(
            navigation_mode and status["pose"].get("available")
            and status["pose"].get("frame") == "map"
            and not status.get('localization_required', False)
            and (self.mock or status.get('amcl_observed', False))
            and not getattr(self, 'map_loading', False))
        if not navigation_mode:
            status["localization_state"] = "NAVIGATION_NOT_ACTIVE"
        elif localized:
            status["localization_state"] = "LOCALIZED"
        else:
            status["localization_state"] = "WAITING_FOR_INITIAL_POSE"
        pending = status.get("localization_confirmation", {})
        requested = pending.get("requested_at")
        if status.get("localization_required") and requested is not None:
            elapsed = status.get("localization_age_sec")
            if elapsed is None:
                elapsed = time.time() - requested  # Legacy diagnostics only; new requests are monotonic.
            observed = status.get("amcl_diagnostics") or {}
            received = status.get("localization_request_candidate", False)
            status["localization_confirmation"] = {**pending, "age_sec": max(0, elapsed),
                "state": "UNCONFIRMED" if elapsed > 10 else "WAITING_FOR_TF" if received else "WAITING_FOR_AMCL",
                "reason": "Chưa có TF map mới sau cập nhật AMCL" if received else "Chưa nhận AMCL mới sau /initialpose"}
        action_ready = self.mock or status.get("action_server_available", False)
        required_lifecycle = (
            "map_server", "amcl", "planner_server", "controller_server",
            "behavior_server", "bt_navigator", "smoother_server",
            "velocity_smoother",
        )
        lifecycle = status.get("lifecycle_states", {})
        status["nav2_active"] = bool(
            lifecycle and all(lifecycle.get(name) == "active"
                              for name in required_lifecycle))
        if status["nav2_active"] and hasattr(self.bridge, "_localization_stage"):
            with self.bridge.lock:
                self.bridge._localization_stage("T8_LIFECYCLE")
        status["navigation_ready"] = bool(
            selection["valid"] and identity and map_matches and navigation_mode and status["map_loaded"]
            and localized and action_ready and status["nav2_active"]
            and (self.mock or status["ros_ready"]) and not getattr(self, 'map_loading', False)
            and status.get('stop_status',{}).get('state') not in ('STOPPING','UNCONFIRMED'))
        status["localization_readiness"] = self.localization_gate(status)
        if status["navigation_ready"] and hasattr(self.bridge, "_localization_stage"):
            with self.bridge.lock:
                self.bridge._localization_stage("T8_NAV_READY")
            status["localization_timing"] = self.bridge.localization_trace()
        status["localization_phase"] = ("READY" if status["navigation_ready"] else "LOCALIZING"
            if status.get("localization_required") or localized else "PREVIEW")
        status["control"] = {"commands_enabled": self.commands_enabled,
                             "command_epoch": self.command_epoch,
                             "armed": self.motion_enabled, "arm_required": not self.mock,
                             "arm_reason": self.arm_reason,
                             "nav_continuation_ready": self.navigation_session_continuation(status),
                             "live_locked": not self.mock and not self.commands_enabled,
                             "sequence_count": len(self.sequence),
                             "sequence_index": self.sequence_index,
                             "sequence_paused": self.sequence_paused}
        status["navigation_message"] = (
            "READY" if status["navigation_ready"]
            else "NAVIGATION NOT READY")
        if status['nav_state'] in ('NAVIGATING','UNKNOWN'):
            self.acknowledged_failure = False
        # Explicit ARM after a confirmed STOP may acknowledge an old terminal
        # action failure. Preserve the real FAILED result/feedback in status.
        arbitration_state = ('IDLE' if status['nav_state']=='FAILED' and self.acknowledged_failure
                             else status['nav_state'])
        status["command_state"] = self.arbiter.sync(arbitration_state, self.bridge.teleop.active)
        status["auth"] = {
            "enabled": self.auth.enabled,
            "configured": self.auth.configured(),
        }
        status["health"] = {
            "api": "OK",
            "esp32": "OK" if (self.mock or status.get("esp32", {}).get("available")) else "OFF",
            "lidar": "OK" if status["sensors"]["lidar"] else "OFF",
            "imu": "OK" if status["sensors"]["imu"] else "OFF",
            "odometry": "OK" if (status["rates"]["odom_hz"] > 1.0
                and (self.mock or status.get("odom", {}).get("available"))) else "OFF",
            "ekf": "OK" if (status["rates"]["filtered_odom_hz"] > 1.0
                and (self.mock or status.get("filtered_odom", {}).get("available"))) else "OFF",
            "map": "OK" if status["map_loaded"] else "OFF",
            "amcl": "OK" if lifecycle.get("amcl") == "active" else "OFF",
            "nav2": "OK" if status["nav2_active"] else "OFF",
            "safety": ("WARN" if status["safety_stop"] else "OK")
                      if (self.mock or status.get("safety_available")) else "OFF",
            "pi": "WARN" if (status["system"]["pi_temp_c"] or 0) > 75 else "OK", 
            "battery": "OK" if status["battery"]["available"] else "OFF",
            "wifi": "OK" if status["system"]["network_ips"].get("wlan0") else "OFF",
        }
        observed = (status["mode"], status["localization_state"], status["nav_state"])
        if observed != self._last_observed:
            if self._last_observed and observed[2] != self._last_observed[2]:
                self.events.add('WARN' if observed[2] in ('FAILED','UNKNOWN') else 'INFO', 'NAV',
                                status.get('nav_feedback', {}).get('error_message') or observed[2])
            self.events.add("INFO", "STATE", " / ".join(observed))
            self._last_observed = observed
        def number(value: Any, digits: int = 1) -> str:
            return "—" if value is None else f"{float(value):.{digits}f}"
        pose = status["pose"]
        rates = status["rates"]
        system = status["system"]
        battery = status["battery"]
        status["pose_text"] = (
            f'POSE: X {number(pose["x"], 3)} · Y {number(pose["y"], 3)} · '
            f'YAW {number(pose["yaw_deg"], 1)}°'
        )
        status["rates_text"] = (
            f'ROS: ODOM {number(rates["odom_hz"])} Hz · LiDAR '
            f'{number(rates["scan_hz"])} · Filtered '
            f'{number(rates["scan_filtered_hz"])} · IMU '
            f'{number(rates["imu_hz"])} · EKF '
            f'{number(rates["filtered_odom_hz"])} · MAP '
            f'{number(rates["map_hz"])}'
        )
        status["system_text"] = (
            f'SYSTEM: Pi {number(system["pi_temp_c"])} °C · CPU '
            f'{number(system["cpu_percent"])}% · RAM '
            f'{number(system["ram_percent"])}%'
        )
        status["battery_text"] = (
            f'BATTERY: {number(battery["voltage"], 2)} V · '
            f'{number(battery["percent"], 1)}% · '
            f'{number(battery["current"], 3)} A · '
            f'{number(battery["power"], 2)} W'
            if battery["available"] else "BATTERY: N/A"
        )
        status["map_state"] = "SELECTED" if selection["valid"] else "NOT SELECTED"
        status["localization_display"] = "READY" if localized else "WAITING"
        status["navigation_display"] = "READY" if status["navigation_ready"] else "NOT READY"
        status["last_update_ms"] = int(time.time() * 1000)
        status["safety_text"] = (
            "SAFETY: UNAVAILABLE" if not self.mock and not status.get("safety_available")
            else "SAFETY: STOP" if status["safety_stop"] else "SAFETY: SAFE"
        )
        mux=getattr(self.bridge,'command_mux',None)
        status['control']['command_mux']=mux.snapshot() if mux else {'available':False,'phase':'UNAVAILABLE','reason':'Arbiter not migrated'}
        status['control']['source_selection_gate']=self.source_selection_gate()
        status['control']['arm_gate'] = self.arm_gate(status)
        status['control']['operation_mode'] = self.operation_mode(status)
        status['control']['conditions'] = self.control_conditions(status)
        status['ultrasonic']['blocker_details']=explain_blockers(status['ultrasonic'].get('guard'),status['ultrasonic'].get('guard_fresh',False),channels=status['ultrasonic'].get('channels'))
        return status

    def realtime(self, include_slow: bool | None = None) -> dict[str, Any]:
        status = self.status()
        now = time.monotonic()
        if include_slow is None:
            include_slow = now - self._visual_slow_time >= 0.5
        visual = self.bridge.visual_snapshot(include_slow=include_slow)
        trace = status.get("localization_timing", {})
        if trace:
            with self.bridge.lock:
                current_trace = self.bridge.localization_timing
                start = (current_trace.get("stages", {}).get("T2_RECEIVED")
                         if current_trace.get("request_id") == trace["request_id"] else None)
            if start is not None:
                trace["elapsed_ms"]["WS_SNAPSHOT"] = round((time.monotonic()-start)*1000, 3)
        if not include_slow:
            visual = {key: value for key, value in visual.items() if key == "scan"}
        else:
            self._visual_slow_time = now
        return {
            "type": "telemetry",
            "server_time_ms": int(time.time() * 1000),
            "backend_id": self.backend_id,
            "status": status,
            "visual": visual,
            "map_revision": (self.map_cache.snapshot()[0] or {}).get("revision"),
        }

    def transport_lost(self) -> None:
        with self.command_lock:
            if self.arbiter.state == "MANUAL" or self.bridge.teleop.active:
                self.bridge.teleop.stop()
                self.manual_owner = None
                self.arbiter.stopped("Realtime connection lost; manual deadman STOP")


def create_app(
    mock: bool | None = None,
    map_yaml: str | Path | None = None,
    start_runtime: bool = True,
) -> FastAPI:
    if mock is None:
        mock = os.getenv("AGV_MOBILE_MOCK", "0") == "1"
    configured_map = map_yaml or os.getenv("AGV_MOBILE_MAP_YAML")
    path = Path(configured_map).expanduser().resolve() if configured_map else None
    runtime = Runtime(bool(mock), path)
    missions_enabled = os.getenv('AGV_ENABLE_STAGED_MISSIONS','0')=='1'
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        runtime.start()
        try:
            yield
        finally:
            runtime.stop()

    app = FastAPI(
        title=API_NAME,
        version=API_VERSION,
        lifespan=lifespan if start_runtime else None,
    )
    app.state.runtime = runtime
    @app.middleware("http")
    async def initialpose_received_clock(request: Request, call_next: Callable) -> Any:
        if request.method == "POST" and request.url.path == "/api/v1/localization/initial_pose":
            request.state.initialpose_received = time.monotonic()
        return await call_next(request)
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_credentials=False,
        allow_methods=["GET", "POST"], allow_headers=["content-type", "x-agv-token"],
    )

    def require_auth(token: str | None) -> None:
        if not runtime.mock and not runtime.commands_enabled:
            raise HTTPException(503, detail={"code": "NOT_READY",
                "message": "Khóa an toàn: lệnh thật chưa được cho phép"})
        if not runtime.auth.valid(token):
            raise HTTPException(status_code=401, detail={
                "code": "AUTH_REQUIRED", "message": "Control PIN/session is required"})

    def serialized_command(function: Callable) -> Callable:
        @wraps(function)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            with runtime.command_lock:
                return function(*args, **kwargs)
        return wrapped

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "api": API_NAME, "version": API_VERSION,
                "ros_ready": runtime.bridge.snapshot()["ros_ready"],
                "mock": runtime.mock,"backend_id":runtime.backend_id,
                "features":{"multi_waypoint":{"supported":missions_enabled,"api_version":1}}}

    @app.get("/api/v1/status")
    def status() -> dict[str, Any]:
        return runtime.status()

    @app.post('/api/v1/control/local_keyboard')
    def local_keyboard(envelope: dict, request: Request):
        if not request.client or request.client.host not in ('127.0.0.1','::1'):
            raise HTTPException(403,detail={'code':'LOCAL_LOOPBACK_REQUIRED'})
        return runtime.local_keyboard_action(envelope)

    @app.post("/api/v1/control/session")
    def create_control_session(request: PinRequest) -> dict[str, Any]:
        token = runtime.auth.login(request.pin)
        if token is None:
            runtime.events.add("WARN", "AUTH", "Rejected Control Center login")
            raise HTTPException(status_code=401, detail={
                "code": "AUTH_FAILED", "message": "Invalid control PIN"})
        return {"ok": True, "auth_enabled": runtime.auth.enabled, "token": token, **runtime.auth.session_status(token)}

    @app.post("/api/v1/control/session/logout")
    def close_control_session(x_agv_token: str | None = Header(default=None)) -> dict[str, Any]:
        with runtime.command_lock:
            if runtime.arm_owner == x_agv_token and x_agv_token:
                runtime.disarm('Đã đóng phiên PIN', stop_if_active=True)
        if runtime.web_manual and runtime.web_manual['token']==x_agv_token:
            from mit_sessions import web_release
            with runtime.command_lock:web_release(runtime,'PIN_LOGOUT')
        runtime.auth.revoke(x_agv_token)
        return {"ok": True}

    @app.get('/api/v1/navigation/evidence')
    def navigation_evidence_manifest():
        from navigation_evidence import manifest
        from pi_esp32_bridge.commissioning_authorization import selected_navigation_map_sha
        return JSONResponse(manifest(selected_navigation_map_sha()), headers={'Cache-Control':'no-store'})

    @app.get('/api/v1/navigation/review')
    def navigation_review(source:Literal['NAV2','WEB']='NAV2',x_agv_token:str|None=Header(default=None)):
        require_auth(x_agv_token)
        from mit_sessions import navigation_review_context
        with runtime.command_lock:return navigation_review_context(runtime,x_agv_token,source)

    @app.post('/api/v1/navigation/review')
    def navigation_review_issue(request:dict[str,Any],x_agv_token:str|None=Header(default=None)):
        from mit_sessions import issue_navigation_review
        return issue_navigation_review(runtime,x_agv_token,request)

    @app.get('/api/v1/control/state')
    def control_state(x_agv_token: str | None = Header(default=None)) -> dict[str, Any]:
        gate = runtime.arm_gate()
        valid = runtime.auth.valid(x_agv_token) if not runtime.mock else True
        if not valid:
            gate['reasons'].insert(0, 'PIN/phiên điều khiển chưa hợp lệ hoặc hết hạn')
            gate['ready'] = False
        with runtime.command_lock:
            links=[ident for ident,c in runtime.control_connections.items()
                   if c['token']==x_agv_token and time.monotonic()-c['ping']<=3]
        from mit_sessions import web_state
        return {'web_authority':web_state(runtime,x_agv_token),'session_valid':valid, 'armed':runtime.motion_enabled,
                'command_epoch':runtime.command_epoch,
                'connection_id':links[0] if valid and len(links)==1 else None,
                'arm_owned':valid and runtime.motion_enabled and (runtime.mock or runtime.arm_owner==x_agv_token),
                'reason':runtime.arm_reason, 'arm_gate':gate,
                'source_selection_gate':runtime.source_selection_gate(x_agv_token),
                'session':runtime.auth.session_status(x_agv_token)}

    @app.post('/api/v1/control/source')
    def select_source(request: CommandSourceRequest, x_agv_token: str | None = Header(default=None)):
        if not runtime.auth.valid(x_agv_token):
            raise HTTPException(status_code=403,detail={'code':'AUTH_REQUIRED','message':'Phiên PIN không hợp lệ/hết hạn','hint':'Mở phiên PIN; không cần ARM để chọn nguồn'})
        with runtime.command_lock:
            if request.source=='NAV2':
                from mit_sessions import begin_navigation
                if not runtime.mock and not getattr(runtime.bridge,'rviz_goal_gated',lambda:False)():
                    raise HTTPException(409,detail={'code':'NATIVE_GOAL_ROUTE_NOT_GATED',
                        'message':'Chưa nạp route nhận Goal có phân quyền; không cấp phiên dual-mode.'})
                if not runtime.mock and not getattr(runtime.bridge,'initial_pose_input_safe',lambda:False)():
                    raise HTTPException(409,detail={'code':'RVIZ_INITIALPOSE_TOPIC_UNGUARDED',
                        'message':'RViz: Tools → 2D Pose Estimate → Topic=/navigation/initialpose_request. Không gửi thẳng /initialpose khi ARM.'})
                try:
                    result=begin_navigation(runtime,x_agv_token,request.command_epoch)
                    runtime.web_manual['navigation_client']=request.navigation_client
                except HTTPException as error:
                    detail=error.detail if isinstance(error.detail,dict) else {}
                    record={'status':error.status_code,'code':detail.get('code','SOURCE_REJECTED'),
                            'source':'NAV2','command_epoch':runtime.command_epoch}
                    runtime.events.add('WARN','AUTH','SOURCE_RESPONSE '+json.dumps(record))
                    print('SOURCE_RESPONSE '+json.dumps(record),flush=True)
                    raise
                record={'status':200,'source':'NAV2','command_epoch':runtime.command_epoch,
                        'phase':runtime.web_manual.get('phase') if runtime.web_manual else None}
                runtime.events.add('INFO','AUTH','SOURCE_RESPONSE '+json.dumps(record))
                print('SOURCE_RESPONSE '+json.dumps(record),flush=True)
                return result
            if runtime.web_manual or request.source=='WEB' and runtime.bridge.snapshot().get('mode') in ('MAPPING','NAVIGATION'):
                raise HTTPException(409,detail={'code':'USE_WEB_AUTHORITY_ACQUIRE_RELEASE'})
            if runtime.source_owner is not None and runtime.source_owner!=x_agv_token:
                raise HTTPException(409,detail={'code':'SOURCE_OWNED_BY_ANOTHER_SESSION',
                    'message':'Owner hiện tại phải STOP và nhả quyền trước khi bàn giao'})
            if request.command_epoch!=runtime.command_epoch:
                raise HTTPException(status_code=409,detail={'code':'STALE_COMMAND_EPOCH','message':'STOP/context đã thay đổi','hint':'Chờ telemetry mới rồi chọn nguồn lại; không cần đăng xuất'})
            if request.source=='NAV2' and runtime.bridge.snapshot().get('mode')!='NAVIGATION':
                raise HTTPException(409,detail={'code':'SOURCE_MODE_MISMATCH','message':'Mapping chỉ dùng WEB/KEYBOARD hoặc giám sát','hint':'Không chọn NAV2 trong phiên mapping'})
            selection=runtime.source_selection_gate(x_agv_token)
            if request.source is not None and not selection['ready']:
                raise HTTPException(status_code=409,detail={'code':'SOURCE_NOT_READY','message':'; '.join(selection['reasons']),'reasons':selection['reasons'],'hint':'Kiểm tra MUX và một WebSocket PIN mới; ARM không cần cho chọn nguồn'})
            runtime.disarm('Operator changing command source')
            runtime.bridge.teleop.stop()
            runtime.cancel_sequence()
            method=getattr(runtime.bridge,'select_command_source',None)
            ok,message=method(request.source) if method else (False,'Arbiter unavailable; no legacy fallback')
            if not ok:raise HTTPException(status_code=409,detail={'code':'SOURCE_TRANSPORT_UNAVAILABLE','message':message,'hint':'Kiểm tra MUX/status; không mở Bridge thứ hai'})
            links=[ident for ident,c in runtime.control_connections.items() if c['token']==x_agv_token and 0<=time.monotonic()-c['ping']<=3.]
            runtime.source_owner=x_agv_token if request.source is not None else None
            runtime.source_connection=links[0] if request.source is not None and len(links)==1 else None
            return {'ok':True,'armed':False,'source_selection_only':True,'requested_source':request.source,
                    'command_epoch':runtime.command_epoch,'message':message}

    @app.post('/api/v1/control/arm')
    def arm(request: ArmRequest, x_agv_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_auth(x_agv_token)
        return runtime.arm_control(request,x_agv_token)

    @app.get("/api/v1/control/capabilities")
    def capabilities() -> dict[str, Any]:
        robot=runtime.bridge.snapshot().get('robot_safety') or {}
        approval=(robot.get('status') or {}).get('manual_approval') or {}
        return {
            "manual_drive": runtime.commands_enabled,
            "navigate_to_pose": runtime.commands_enabled,
            "live_commands_locked": not runtime.mock and not runtime.commands_enabled,
            "relative_goal_preview": True,
            "reverse_nav_validated": False,
            "direct_lateral_motion": False,
            "waypoint_execution": runtime.commands_enabled,
            "mapping_remote_start": False,
            "auth_enabled": runtime.auth.enabled,
            "limits": {"linear_mps": .20, "angular_radps": .15},
            "target_profile":"WEB_MAPPING_020_V1", "requires_signed_speed_review":True,
            "authorized_limits":approval.get("limits") if robot.get("fresh") is True and approval.get("authorized") is True else None,
        }

    @app.get("/api/v1/nav/status")
    def nav_status() -> dict[str, Any]:
        value = runtime.status()
        return {key: value[key] for key in (
            "nav_state", "nav_feedback", "active_goal", "localization_state",
            "navigation_ready", "nav2_active", "lifecycle_states", "command_state")}

    @app.get("/api/v1/nav/readiness")
    def nav_readiness(x_agv_token: str | None = Header(default=None), preflight: bool = False) -> dict[str, Any]:
        def require_preflight_owner():
            # Passive stack inspection may precede explicit ARM. It never
            # admits a Goal; the unchanged POST handler rechecks all interlocks.
            value = runtime.bridge.snapshot()
            mux = runtime.bridge.command_mux.snapshot()
            if (runtime.source_owner != x_agv_token
                    or not runtime.navigation_motion_ready(value)):
                raise HTTPException(409, detail={'code':'NAVIGATION_SOURCE_REQUIRED',
                    'message':'Preflight cần receipt/owner NAV2 và MUX SELECTED hợp lệ.'})
            if (mux.get('last_output') != [0.,0.] or value.get('active_goal')
                    or value.get('cancel_pending') or runtime.bridge.teleop.active
                    or runtime.sequence or value.get('nav_state') in ('NAVIGATING','UNKNOWN')):
                raise HTTPException(409, detail={'code':'COMMAND_CONFLICT',
                    'message':'Preflight cần robot đứng yên, không có Goal/motion đang chạy.'})
        try:
            require_auth(x_agv_token)
            if preflight:
                require_preflight_owner()
            else:
                runtime.require_motion(x_agv_token)
            if preflight:
                from mit_sessions import navigation_operator_activity
                navigation_operator_activity(runtime,x_agv_token,'GOAL_READINESS')
            result = runtime.goal_gate()
            # A slow inspection cannot preserve an expired/revoked authority.
            require_auth(x_agv_token)
            if preflight:
                require_preflight_owner()
            return {**result, 'preflight_only':preflight, 'grants_motion':False}
        except HTTPException as error:
            detail = error.detail
            reason = detail if isinstance(detail,str) else detail.get('message') or detail.get('code','Readiness rejected')
            return {'ready':False,'reasons':[reason], 'code':detail.get('code') if isinstance(detail,dict) else None,
                    'gate':'PIN/ARM/STOP' if not preflight else 'NAV2 PASSIVE PREFLIGHT',
                    'preflight_only':preflight,'grants_motion':False}

    @app.get("/api/v1/localization/readiness")
    def localization_readiness() -> dict[str, Any]:
        return runtime.localization_gate()

    @app.post("/api/v1/control/preview")
    def preview(request: PreviewRequest, x_agv_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_auth(x_agv_token)
        from rviz_goal_proposals import web_preview
        return web_preview(runtime,request,x_agv_token,require_auth)

    @app.post("/api/v1/control/sequence/{action}")
    def sequence_action(action: str, x_agv_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_auth(x_agv_token)
        if action == 'resume':
            runtime.require_motion(x_agv_token, allow_paused=True)
        gate = runtime.goal_gate() if action == "resume" else None
        with runtime.command_lock:
            if action == "pause":
                runtime.sequence_paused = True
                runtime.bridge.stop()
                runtime.arbiter.state = "PAUSED"
            elif action == "resume" and runtime.sequence and runtime.sequence_paused:
                runtime.require_motion(x_agv_token, allow_paused=True)
                if not gate or not gate["ready"] or runtime.bridge.snapshot()["nav_state"] == "NAVIGATING":
                    raise HTTPException(409, detail="Wait for cancel completion and readiness")
                point = runtime.sequence[runtime.sequence_index]
                ok, message = runtime.bridge.send_goal(point["x"], point["y"], point["yaw_deg"])
                if not ok:
                    raise HTTPException(503, detail=message)
                runtime.sequence_paused = False
                runtime.sequence_wait_until = None
                runtime.arbiter.state = "NAVIGATING"
            elif action == "cancel":
                runtime.cancel_sequence()
                runtime.bridge.stop()
                runtime.arbiter.stopped("Waypoint sequence canceled")
            else:
                raise HTTPException(409, detail="No paused sequence or invalid action")
            return {"ok": True, "state": runtime.arbiter.state}

    @app.get("/api/v1/pose")
    def pose() -> dict[str, Any]:
        return runtime.status()["pose"]

    @app.get("/api/v1/battery")
    def battery() -> dict[str, Any]:
        return runtime.status()["battery"]

    @app.get("/api/v1/events")
    def events(limit: int = 100) -> dict[str, Any]:
        return {"events": runtime.events.snapshot(limit)}

    @app.post("/api/v1/teleop")
    @serialized_command
    def teleop(
        request: TeleopRequest,
        x_agv_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        from mit_sessions import validate_http_motion
        validate_http_motion(runtime,request,x_agv_token)
        web=runtime.web_manual
        if web and web.get('source')=='NAV2' and (request.linear or request.angular):
            raise HTTPException(409,detail={'code':'NAV2_USE_GOAL_NOT_TELEOP'})
        if web:
            if (web['token']!=x_agv_token or web['ident']!=request.connection_id
                    or web['phase']!='READY' or request.command_epoch!=runtime.command_epoch):
                raise HTTPException(409,detail={'code':'WEB_NOT_OWNER_OR_RELEASING'})
            link=runtime.control_connections.get(web['ident'],{})
            if not runtime.connection_live(link):
                raise HTTPException(409,detail={'code':'WEB_CONNECTION_EXPIRED'})
            if link.get('kind')!='HTTP_APP':
                if request.sequence is None or request.sequence<=link.get('motion_sequence',-1):
                    raise HTTPException(409,detail={'code':'STALE_MOTION_SEQUENCE'})
                link['motion_sequence']=request.sequence
        snapshot = runtime.bridge.snapshot()
        if abs(request.linear) <= 1e-9 and abs(request.angular) <= 1e-9:
            if web and runtime.bridge.teleop.active and web.get('motion_cycle'):
                tx=(snapshot.get('robot_safety') or {}).get('status',{}).get('stop_transaction') or {}
                web['motion_cycle'].update(zero_at=time.monotonic(),stop_baseline=tx.get('last_stop_ack_mono'))
            runtime.bridge.teleop.stop()
            if web:
                from mit_sessions import web_trace
                web_trace(runtime,web,'NORMAL_ZERO')
            runtime.manual_owner = None
            state = runtime.arbiter.sync(snapshot["nav_state"], False)
            return {"ok": True, "linear": 0.0, "angular": 0.0,
                    "ttl_ms": request.ttl_ms, "deadman": True, "command_state": state}
        require_auth(x_agv_token)
        if web and web.get('motion_cycle') and runtime.bridge.command_mux.snapshot().get('lease_id')!=web['motion_cycle'].get('lease_id'):
            from mit_sessions import web_release
            web_release(runtime,'WEB_SOURCE_LEASE_LOST')
            raise HTTPException(409,detail={'code':'WEB_SOURCE_LEASE_LOST'})
        runtime.require_motion(x_agv_token)
        if web and not runtime.bridge.teleop.active:
            failed={c['code'] for c in runtime.arm_gate()['checks'] if c['state']=='FAIL'}
            if failed:
                raise HTTPException(409,detail={'code':'START_PROOF_REQUIRED' if failed=={'UART_STOP_PROOF'} else 'MANUAL_START_BLOCKED',
                    'message':'Lệnh chưa gửi; chuẩn bị STOP/ACK mới, ARM và nhấn lái lại' if failed=={'UART_STOP_PROOF'} else 'Manual start safety gate chưa đạt'})
        if (getattr(runtime, 'map_loading', False) or snapshot.get('cancel_pending') or snapshot['nav_state'] == 'UNKNOWN'
                or snapshot.get('stop_status',{}).get('state') in ('STOPPING','UNCONFIRMED')):
            raise HTTPException(409, detail='Đang đổi map/hủy lệnh hoặc chưa biết trạng thái Nav2')
        if runtime.sequence and (request.linear or request.angular):
            raise HTTPException(409, detail={"code": "COMMAND_CONFLICT", "message": "Cancel waypoint sequence first"})
        if not runtime.mock and (not snapshot["ros_ready"] or not snapshot.get("safety_available")):
            raise HTTPException(503, detail={"code": "NOT_READY", "message": "Live odom/scan and ESP32 safety required"})
        owner = x_agv_token or "MOCK_LEGACY"
        if runtime.bridge.teleop.active and runtime.manual_owner != owner:
            raise HTTPException(409, detail={"code": "COMMAND_CONFLICT",
                "message": "Another session owns manual drive; STOP before takeover"})
        ok, message = runtime.arbiter.request_manual(
            snapshot["nav_state"], request.takeover)
        if not ok:
            raise HTTPException(status_code=409, detail={
                "code": "COMMAND_CONFLICT", "message": message})
        # Takeover is never immediate: operator must STOP/cancel and await acknowledgment.
        was_active = runtime.bridge.teleop.active
        runtime.manual_owner = owner
        linear, angular, ttl = runtime.bridge.teleop.command(
            request.linear, request.angular, request.ttl_ms,
            limits=((snapshot.get('robot_safety') or {}).get('status') or {}).get('manual_approval',{}).get('limits') if web else None)
        if web and (linear or angular):web.update(activity=time.monotonic(),activity_kind='MOTION')
        if not was_active:
            if web:
                mux=runtime.bridge.command_mux.snapshot()
                web['motion_cycle']={'lease_id':mux.get('lease_id'),'command_epoch':runtime.command_epoch}
                from mit_sessions import web_trace
                web_trace(runtime,web,'NEW_MANUAL_INPUT')
            runtime.events.add("INFO", "MANUAL", "Manual drive heartbeat active")
        return {"ok": True, "linear": linear, "angular": angular,
                "ttl_ms": ttl, "deadman": True, "command_state": "MANUAL"}

    @app.post("/api/v1/stop")
    def stop() -> dict[str, Any]:
        if getattr(runtime,'mission',None):runtime.mission.interrupt('OPERATOR_STOP',halt=False)
        if runtime.web_manual:
            from mit_sessions import web_release
            with runtime.command_lock:web_release(runtime,'OPERATOR_STOP')
        # Fail closed before waiting for a motion transition's short lock.
        runtime.stop_requested = True
        runtime.arm_owner = runtime.arm_connection = None
        runtime.arm_reason = 'STOP đã khóa lệnh; chờ xác nhận dừng rồi ARM lại'
        runtime.command_epoch += 1
        with runtime.command_lock:
            runtime.arm_owner = runtime.arm_connection = None
            runtime.stop_requested = True
            runtime.cancel_sequence()
            runtime.previews.clear()
            runtime._goal_gate_pass_time = 0.0
            runtime._goal_gate_selection = None
            runtime.manual_owner = None
            runtime.arbiter.stopped("Emergency STOP requested")
            result = runtime.bridge.stop()
        runtime.events.add("WARN", "SAFETY", "Emergency STOP acknowledged")
        result["command_state"] = "STOPPED"
        return result

    @app.get("/api/v1/map/meta")
    def map_meta() -> dict[str, Any]:
        runtime.ensure_saved_map()
        meta, _ = runtime.map_cache.snapshot()
        if meta is None:
            raise HTTPException(status_code=404, detail="Map is not available")
        return {**meta, "backend_id": runtime.backend_id}

    @app.get("/api/v1/map/image.png")
    def map_image(r: int | None = None, e: str | None = None) -> Response:
        runtime.ensure_saved_map()
        meta, png = runtime.map_cache.snapshot()
        if meta is None or png is None:
            raise HTTPException(status_code=404, detail="Map is not available")
        if (e is not None and e != runtime.backend_id) or (r is not None and r != meta["revision"]):
            raise HTTPException(status_code=409, detail="Map revision changed; reload metadata")
        return Response(
            content=png, media_type="image/png",
            headers={"ETag": f'"map-{meta["revision"]}"',
                     "Cache-Control": "no-cache"},
        )

    @app.post("/api/v1/nav/goal", status_code=202)
    @serialized_command
    def nav_goal(
        request: GoalRequest,
        x_agv_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(x_agv_token)
        if (getattr(runtime,'mission',None) and runtime.mission.view()['state'] in
                ('AUTHORIZED','RUNNING_WAYPOINT','BETWEEN_WAYPOINTS','RETURNING_HOME')):
            from mission_api import internal_goal_allowed
            if not internal_goal_allowed(runtime,request,x_agv_token):
                raise HTTPException(409,detail={'code':'MISSION_ACTIVE','message':'Hủy/STOP nhiệm vụ trước Goal đơn.'})
        if not runtime.mock:runtime.require_navigation_client('WEB',x_agv_token)
        if not runtime.mock and not runtime.navigation_motion_ready(runtime.bridge.snapshot()):
            raise HTTPException(409,detail={'code':'NAVIGATION_SOURCE_REQUIRED',
                'message':'STOP/trả WEB, chọn NAV2 và cấp receipt NAVIGATION_SUPERVISED đúng phiên trước Goal thật'})
        runtime.require_motion(x_agv_token)
        if not runtime.mock and not request.confirmed:
            raise HTTPException(409, detail='Cần xác nhận hành trình trước khi gửi Goal')
        if not runtime.mock:
            gate=runtime.arm_gate()
            failed={c['code'] for c in gate['checks'] if c['state']=='FAIL'}
            if failed=={'UART_STOP_PROOF'} and runtime.navigation_session_continuation(runtime.bridge.snapshot()):failed=set()
            if failed:
                raise HTTPException(409,detail={'code':'START_PROOF_REQUIRED' if failed=={'UART_STOP_PROOF'} else 'NAVIGATION_START_BLOCKED',
                    'message':'Goal chưa gửi; cần fresh STOP/ACK và ARM trước lần xác nhận mới' if failed=={'UART_STOP_PROOF'} else 'Navigation safety gate chưa đạt',
                    'reasons':gate['reasons']})
        readiness = runtime.status()
        # Require a recent PASS from the existing passive agv-goal-ready gate,
        # then recheck current state without blocking emergency STOP for 8 seconds.
        if not runtime.mock and (not readiness["navigation_ready"] or
                time.monotonic() - runtime._goal_gate_pass_time > 5.0
                or runtime._goal_gate_selection != readiness["selected_map"].get("yaml")):
            raise HTTPException(status_code=503, detail={
                "code": "NOT_READY",
                "message": "Selected map, active Nav2, and converged AMCL localization are required",
            })
        if (runtime.bridge.teleop.active or runtime.sequence or readiness["nav_state"] in ('NAVIGATING','UNKNOWN')
                or readiness.get('active_goal') or readiness.get('cancel_pending') or getattr(runtime, 'map_loading', False)):
            raise HTTPException(409, detail={"code": "COMMAND_CONFLICT",
                                           "message": "Stop/cancel current command and wait first"})
        points = [point.model_dump() for point in request.waypoints] or [
            {"x": request.x, "y": request.y, "yaw_deg": request.yaw_deg, "wait_sec": 0.0}]
        if points[0]["x"] != request.x or points[0]["y"] != request.y or points[0]["yaw_deg"] != request.yaw_deg:
            raise HTTPException(422, detail="First waypoint must match goal")
        with runtime.command_lock:
            runtime.consume_preview(request.preview_id, points, "goal", x_agv_token)
        allowed, reason = runtime.arbiter.request_navigation()
        if not allowed:
            raise HTTPException(status_code=409, detail={
                "code": "COMMAND_CONFLICT", "message": reason})
        runtime.acknowledged_failure = False
        ok, message = runtime.bridge.send_goal(
            float(request.x), float(request.y), normalize_yaw_deg(request.yaw_deg))
        if not ok:
            runtime.arbiter.canceled()
            raise HTTPException(status_code=503, detail={
                "code": "NOT_READY", "message": message})
        if len(points) > 1 or points[0].get("wait_sec", 0):
            runtime.sequence = points
            runtime.sequence_index = 0
            runtime.sequence_wait_until = None
        runtime.events.add(
            "INFO", "NAV", f"Goal requested x={request.x:.3f} y={request.y:.3f} yaw={request.yaw_deg:.1f}")
        return {"ok": True, "state": "NAVIGATING", "message": message}

    @app.post("/api/v1/nav/cancel")
    def nav_cancel() -> dict[str, Any]:
        if getattr(runtime,'mission',None):runtime.mission.interrupt('OPERATOR_NAV_CANCEL',halt=False)
        with runtime.command_lock:
            preserve_existing_arm = runtime.motion_enabled
            runtime.cancel_sequence()
            runtime.previews.clear()
            runtime.command_epoch += 1
            if preserve_existing_arm:
                runtime.arm_epoch = runtime.command_epoch  # CANCEL is not STOP or a new ARM.
            runtime._goal_gate_pass_time = 0.0
            runtime._goal_gate_selection = None
            ok, message = runtime.bridge.cancel()
        if not ok:
            raise HTTPException(status_code=503, detail={
                "code": "NOT_READY", "message": message})
        runtime.events.add("INFO", "NAV", "Goal cancel requested")
        return {"ok": True, "state": runtime.bridge.snapshot()["nav_state"],
                "message": message}

    @app.post("/api/v1/localization/initial_pose")
    @serialized_command
    def initial_pose(
        request: GoalRequest,
        http_request: Request,
        x_agv_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        received = getattr(http_request.state, "initialpose_received", time.monotonic())
        require_auth(x_agv_token)
        authenticated = time.monotonic()
        # Relocalization invalidates NAV2 motion protection. Reject before ANY
        # pose publication/state mutation while a source/ARM is still reserved.
        mux=runtime.bridge.command_mux.snapshot()
        if (runtime.source_owner is not None or runtime.arm_owner is not None
                or mux.get('active_source') or mux.get('requested_source')
                or mux.get('armed') is True):
            raise HTTPException(409,detail={'code':'INITIAL_POSE_REQUIRES_RELEASE',
                'message':'Đang giữ quyền nguồn/ARM: không đặt lại vị trí robot. Chọn ĐÍCH để gửi Goal; nếu cần định vị lại, STOP/trả quyền trước.'})
        if not runtime.mock and not request.confirmed:
            raise HTTPException(409, detail='Cần xác nhận vị trí ban đầu')
        readiness = runtime.status()
        if not runtime.mock and not runtime.relocalization_stationary(readiness):
            raise HTTPException(409,detail={'code':'INITIAL_POSE_REQUIRES_STOP_RELEASE_ZERO'})
        gate = runtime.localization_gate(readiness)
        if not gate["ready"]:
            raise HTTPException(409, detail="; ".join(gate["reasons"]))
        if (runtime.bridge.teleop.active or runtime.sequence or readiness["nav_state"] in ('NAVIGATING','UNKNOWN')
                or readiness.get('cancel_pending') or getattr(runtime, 'map_loading', False)):
            raise HTTPException(409, detail="Stop/cancel before initial pose")
        if not runtime.mock:
            telemetry = readiness.get('esp32',{}).get('telemetry',{})
            if (readiness.get('stop_status',{}).get('state') in ('STOPPING','UNCONFIRMED') or
                    not all(telemetry.get(k,{}).get('available') and abs(telemetry[k]['value']) <= .1
                            for k in ('rpm_left','rpm_right'))):
                raise HTTPException(409, detail='Chưa xác nhận bánh xe đã dừng để đặt vị trí ban đầu')
        with runtime.command_lock:
            runtime.consume_preview(request.preview_id, [{"x": request.x, "y": request.y,
                "yaw_deg": request.yaw_deg, "wait_sec": 0.0}], "initial_pose", x_agv_token)
        if (
            not runtime.mock
            and (readiness["mode"] != "NAVIGATION"
                 or not readiness["selected_map"]["valid"]
                 or not readiness["map_loaded"]
                 or readiness.get("lifecycle_states", {}).get("map_server") != "active"
                 or readiness.get("lifecycle_states", {}).get("amcl") != "active")
        ):
            raise HTTPException(status_code=503, detail={
                "code": "NOT_READY",
                "message": "Selected map and active Nav2 map_server are required"})
        if hasattr(runtime.bridge, "localization_timing"):
            with runtime.bridge.lock:
                runtime.bridge.localization_timing = {
                    "request_id": request.client_request_id or secrets.token_urlsafe(12),
                    "stages": {"T2_RECEIVED": received, "T2_AUTHORIZED": authenticated}}
        runtime.invalidate_for_relocalization()
        if not runtime.bridge.set_initial_pose(
            float(request.x), float(request.y), normalize_yaw_deg(request.yaw_deg)):
            raise HTTPException(status_code=503, detail={
                "code": "NOT_READY", "message": "ROS publisher is unavailable"})
        runtime.events.add(
            "INFO", "AMCL", f"Initial pose requested x={request.x:.3f} y={request.y:.3f} yaw={request.yaw_deg:.1f}")
        return {"ok": True, "published": True, "frame": "map",
                "requested_pose":{"frame":"map","x":float(request.x),"y":float(request.y),"yaw_deg":normalize_yaw_deg(request.yaw_deg)},
                "converged": False,
                "localization_timing": (runtime.bridge.localization_trace()
                    if hasattr(runtime.bridge, "localization_trace") else {}),
                "message": "Đã gửi /initialpose; đang chờ cập nhật AMCL và TF map, chưa xác nhận định vị"}

    @app.get("/api/v1/mode")
    def get_mode() -> dict[str, Any]:
        snapshot = runtime.bridge.snapshot()
        return {"ok": True, "mode": snapshot["mode"],
                "switching_enabled": False,
                "reason": "Final map and safe mode switching are not validated"}

    def mode_not_ready(operation: str) -> None:
        raise HTTPException(status_code=503, detail={
            "code": "NOT_READY",
            "message": f"{operation} is disabled until the final map and mode transition are validated",
        })

    @app.post("/api/v1/mode/mapping")
    def mapping_mode() -> None:
        mode_not_ready("Remote mapping mode switch")

    @app.post("/api/v1/mode/navigation")
    def navigation_mode() -> None:
        mode_not_ready("Remote navigation mode switch")

    @app.post("/api/v1/mapping/save")
    def mapping_save() -> None:
        mode_not_ready("Remote map save")

    @app.post("/api/v1/lidar/on")
    def lidar_on() -> None:
        mode_not_ready("Remote LiDAR control")

    @app.post("/api/v1/lidar/off")
    def lidar_off() -> None:
        mode_not_ready("Remote LiDAR control")

    @app.get("/map", include_in_schema=False)
    def web_map() -> FileResponse:
        return FileResponse(WEB_ROOT / "index.html")

    @app.get("/control", include_in_schema=False)
    def control_center(demo: int = 0) -> Response:
        if demo:
            raise HTTPException(410, detail='Control Center vận hành chỉ dùng dữ liệu ROS thật')
        script_sha=hashlib.sha256((CONTROL_ROOT/'app.js').read_bytes()).hexdigest()
        html=(CONTROL_ROOT/'index.html').read_text().replace('/control-assets/app.js',
            '/control-assets/app.js?v='+script_sha)
        return Response(html,media_type='text/html',headers={'Cache-Control':'no-store',
            'X-TOTET-App-SHA256':script_sha})

    @app.websocket("/ws/realtime")
    async def realtime_socket(websocket: WebSocket) -> None:
        token = websocket.query_params.get("token")
        # Telemetry is read-only; authentication is enforced at command endpoints.
        if token and not runtime.auth.valid(token):
            await websocket.close(code=4401, reason="Control authentication required")
            return
        await websocket.accept()
        ident = secrets.token_hex(12)
        if token and not runtime.authenticate_socket(ident,token):
            await websocket.close(code=4409,reason='Session already connected');return
        peer=str(websocket.client.host) if websocket.client else 'unknown'
        client_id=websocket.query_params.get('client_id','unreported')[:64]
        def trace_socket(event, **details):
            record={
                'event':event,'connection_id':ident,'peer':peer,
                'client_id':client_id,'authenticated':bool(token),'owner':runtime.source_connection==ident,
                **details}
            runtime.events.add('INFO','WEBSOCKET','WS_TRACE '+json.dumps(record))
            print('WS_TRACE '+json.dumps(record),flush=True)
        trace_socket('OPEN')
        close_code=None
        runtime.events.add("INFO", "WEBSOCKET", "Realtime client connected")
        rate_hz = max(2.0, min(20.0, float(runtime.config["realtime"].get("rate_hz", 10.0))))
        period = 1.0 / rate_hz
        slow_time = 0.0
        try:
            while True:
                if token and not runtime.auth.valid(token):
                    close_code=4401
                    await websocket.close(code=4401,reason='PIN session expired');break
                started = time.monotonic()
                include_slow = started - slow_time >= 0.5
                if include_slow:
                    slow_time = started
                packet = runtime.realtime(include_slow=include_slow)
                control = packet.get('status', {}).get('control')
                if isinstance(control, dict):
                    from mit_sessions import web_state
                    control.update(
                        web_authority=web_state(runtime,token),
                        session_authenticated=bool(token and runtime.auth.valid(token)),
                        session=runtime.auth.session_status(token),
                        conditions=runtime.control_conditions(packet['status'],token),
                        source_selection_gate=runtime.source_selection_gate(token),
                        connection_id=ident if token and runtime.auth.valid(token) else None,
                        arm_owned=bool(runtime.motion_enabled and runtime.arm_owner==token and runtime.arm_connection==ident))
                await websocket.send_json(packet)
                try:
                    text = await asyncio.wait_for(websocket.receive_text(), timeout=period)
                    try:
                        message = json.loads(text)
                    except json.JSONDecodeError:
                        message = {}
                    if isinstance(message, dict) and message.get("type") == "ping":
                        with runtime.command_lock:
                            link = runtime.control_connections.get(ident)
                            if link is not None:
                                if runtime.arm_connection==ident and time.monotonic()-link['ping']>3:
                                    runtime.disarm('Heartbeat gián đoạn; cần ARM lại', stop_if_active=True)
                                link['ping'] = time.monotonic()
                        await websocket.send_json({
                            "type": "pong",
                            "client_time_ms": message.get("client_time_ms"),
                            "server_time_ms": int(time.time() * 1000),
                        })
                    elif isinstance(message, dict) and message.get('type') == 'authenticate':
                        candidate = message.get('token')
                        if not runtime.auth.valid(candidate):
                            await websocket.close(code=4401, reason='PIN session expired');break
                        if not runtime.authenticate_socket(ident,candidate):
                            trace_socket('AUTH_REJECTED',code=4409)
                            close_code=4409
                            await websocket.close(code=4409,reason='Session already connected or link expired');break
                        token = candidate
                        trace_socket('AUTHENTICATED')
                except asyncio.TimeoutError:
                    pass
                # Incoming ping traffic must not increase telemetry beyond the configured rate.
                await asyncio.sleep(max(0, period - (time.monotonic() - started)))
        except (WebSocketDisconnect, RuntimeError) as error:
            close_code=getattr(error,'code',None)
            runtime.events.add("WARN", "WEBSOCKET", "Realtime client disconnected")
        finally:
            link=runtime.control_connections.get(ident,{})
            trace_socket('CLOSE',close_code=close_code,
                         heartbeat_age_sec=time.monotonic()-link['ping'] if 'ping' in link else None)
            if runtime.connection_lost(ident):runtime.transport_lost()

    if missions_enabled:
        from mission_api import attach as attach_missions
        attach_missions(app,runtime,require_auth,nav_goal,stop,GoalRequest)
    from rviz_goal_proposals import attach as attach_rviz_proposals
    attach_rviz_proposals(app,runtime,require_auth)
    from mit_sessions import attach as attach_mit_sessions, attach_coursework
    attach_mit_sessions(app,runtime)
    from mit_sessions import attach_web_authority
    attach_web_authority(app,runtime)
    attach_coursework(app)
    from web_maps import attach_maps
    attach_maps(app, runtime, require_auth)
    app.mount("/web", StaticFiles(directory=WEB_ROOT), name="web")
    app.mount("/control-assets", StaticFiles(directory=CONTROL_ROOT), name="control-assets")
    return app


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description=API_NAME)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--mock", action="store_true",
                        help="serve clearly labeled fake data; never connect to ROS")
    parser.add_argument('--set-control-pin', action='store_true', help='Configure server PIN interactively; does not start ROS')
    parser.add_argument(
        "--map-yaml", default=None,
        help="explicit test override; production defaults to config/final_map_path.txt")
    args = parser.parse_args()
    if args.set_control_pin:
        pin = getpass.getpass('PIN điều khiển (ít nhất 6 ký tự): ')
        if len(pin) < 6 or pin != getpass.getpass('Nhập lại PIN: '):
            parser.error('PIN quá ngắn hoặc không khớp')
        salt = secrets.token_bytes(16)
        target = MOBILE_ROOT/'config/control_pin.json'
        temporary = target.with_suffix('.tmp')
        descriptor = os.open(temporary, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            json.dump({'salt':salt.hex(), 'digest':hashlib.pbkdf2_hmac('sha256',pin.encode(),salt,200000).hex()},stream)
        os.replace(temporary,target)
        config = load_control_config()
        config['safety']['live_commands_enabled'] = True
        CONTROL_CONFIG_PATH.write_text(yaml.safe_dump(config, sort_keys=False))
        print('Đã lưu PIN server và cho phép lệnh được xác nhận qua phiên PIN. Restart riêng API để áp dụng; chưa gửi lệnh robot.')
        return
    import uvicorn
    uvicorn.run(create_app(mock=args.mock, map_yaml=args.map_yaml),
                host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
