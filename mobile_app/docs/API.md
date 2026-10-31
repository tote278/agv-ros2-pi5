# TOTE AGV Mobile API v1

Base URL: `http://<PI-HOST>:8765`. JSON is UTF-8. The API stays up when the
ROS graph is absent; in that case `ros_ready=false` and motion/navigation
operations that need ROS report `NOT_READY`.

Control Center extends this same API, not a second server. **Real commands are
currently locked** (`safety.live_commands_enabled: false`). Nonzero teleop,
goal and initial pose requests return `503 NOT_READY`, even with a valid PIN.
Live use later requires `X-AGV-Token`, valid one-use preview and readiness.
STOP/cancel can always stop without authentication. Mock remains ROS-isolated.
See [CONTROL_CENTER.md](CONTROL_CENTER.md) for the full safety contract.

## Read endpoints

| Method | Path | Response | Notes |
|---|---|---|---|
| GET | `/api/v1/health` | API name/version, `ok`, `ros_ready`, `mock` | Process liveness; does not claim the robot stack is ready. |
| GET | `/api/v1/status` | Complete robot, navigation, rate, sensor, system and battery snapshot | Battery comes from the existing INA219 provider; extra `*_text` fields are UI-ready summaries. |
| GET | `/api/v1/map/meta` | Width, height, resolution, origin pose, timestamp, revision, source | `404` until live `/map` or the configured saved map exists. |
| GET | `/api/v1/map/image.png` | Cached PNG occupancy image | Unknown=gray, free=near-white, occupied=dark. ETag changes with map revision. |
| GET | `/api/v1/mode` | Current inferred mode and switch capability | Remote switching currently disabled. |
| GET | `/map` | HTML5 Canvas map UI | No WebGL dependency. |
| GET | `/control` | Vietnamese Control Center HMI | Text-only, Canvas 2D, responsive. |
| WS | `/ws/realtime` | Telemetry, visual layers, ping/pong | Read-only; pose/scan 10 Hz, paths/costmaps 2 Hz. |
| GET | `/api/v1/control/capabilities` | Live lock, auth and supported operations | No implied physical readiness. |
| GET | `/api/v1/nav/readiness` | ready, reasons, gate | Uses existing agv-goal-ready passively when basic prerequisites and live enable exist. |
| GET | `/api/v1/nav/status` | Navigation/arbiter snapshot | No goal submission. |
| GET | `/api/v1/pose` | Pose | Frame/timestamp matter. |
| GET | `/api/v1/battery` | Existing INA219 sample | Never fake live SOC. |
| GET | `/api/v1/events` | Bounded structured history | Up to 200; limit query. |

`/api/v1/status` uses these enums:

- `mode`: `IDLE`, `MAPPING`, `NAVIGATION`.
- `nav_state`: `IDLE`, `NAVIGATING`, `SUCCEEDED`, `FAILED`, `CANCELED`,
  `NOT_READY`.
- `selected_map`: exact YAML/image metadata from `config/final_map_path.txt`;
  it is invalid until the user explicitly runs `agv-set-map`.
- `localization_state`: `NAVIGATION_NOT_ACTIVE`, `WAITING_FOR_INITIAL_POSE`,
  or `LOCALIZED`.
- `map_loaded`, `nav2_active`, and `navigation_ready` are independent gates.
  A loaded map alone never implies that AMCL or navigation is ready.
- `control.live_locked`: real commands cannot be issued from this release's
  default deployment; `control.commands_enabled` is not navigation readiness.
- `command_state`: `IDLE`, `MANUAL`, `NAVIGATING`, `PAUSED`, `STOPPED`, `FAULT`.
- `health`: text `OK`, `WARN`, `FAIL`, `OFF`; system includes disk, uptime and IP.
- Heading convention: robot `+X` forward is 0°, robot `+Y` left is +90°.
- `pose.frame` must be `map` before the web map draws the robot. Odom-only
  fallback remains visible for diagnostics but is not falsely overlaid on map.

## Motion and safety

### `POST /api/v1/teleop`

Request:

```json
{"linear": 0.10, "angular": 0.0, "ttl_ms": 350}
```

Only after live enable/auth and fresh ROS prerequisites (or in mock).
Returns `409 COMMAND_CONFLICT` during navigation/waypoints; `takeover=true`
cannot bypass cancellation acknowledgment. Publishes `geometry_msgs/msg/Twist`
to `/cmd_vel`. The server clamps linear
velocity to ±0.30 m/s and angular velocity to ±0.80 rad/s. TTL is clamped to
100–1000 ms. The phone must refresh while a drive button is held. When refresh
expires, the backend publishes zero even if the phone or Wi-Fi disappears.

Errors: malformed/non-finite fields return `422`.

### `POST /api/v1/stop`

No body. Clears manual teleop, publishes zero immediately and repeatedly for a
brief interval, and requests cancellation of the active Nav2 goal when one is
known. STOP remains callable whenever the HTTP backend is alive.

## Navigation

### `POST /api/v1/nav/goal`

```json
{"x": 1.0, "y": 0.5, "yaw_deg": 90}
```

The legacy X/Y/Yaw fields remain. Live requests additionally need `preview_id`
from `POST /api/v1/control/preview`; preview must match kind, session, targets
and map revision, be <=60 seconds old, and is consumed once. Optional
`waypoints` contains up to 50 X/Y/Yaw/wait_sec entries; first must match goal.
Manual/active navigation conflicts return 409; the user must stop/cancel first.
A current PASS from `agv-goal-ready` (<=5 seconds) plus fresh state is required.
Creates a `NavigateToPose` goal in frame `map`. Returns `202` after submission.
The result and feedback appear in `/api/v1/status`. Returns `503` with
`detail.code=NOT_READY` unless a selected map is loaded, all Nav2 lifecycle
nodes are active, and AMCL has produced a valid `map -> base_link` pose. A map
tap never calls this endpoint by itself; the app requires the explicit
“ĐI ĐẾN ĐÍCH” button.

### `POST /api/v1/nav/cancel`

No body. Cancels the backend's active goal. With no active goal it returns a
clean success/no-active-goal message. If ROS cancellation is required but not
available, it returns `503 NOT_READY`.

## Localization

### `POST /api/v1/localization/initial_pose`

```json
{"x": 0.0, "y": 0.0, "yaw_deg": 0}
```

Requires its own `kind=initial_pose` preview_id, PIN session and live enable;
never infer initial-pose mode from a regular map click. Rejects active manual/
navigation/waypoint commands. Requires map_server and AMCL lifecycle active.
Publishes `PoseWithCovarianceStamped` to `/initialpose`, frame `map`, only when
navigation mode and its selected map are observed. A successful publish returns `converged=false`;
the API never fabricates AMCL convergence. Returns `503 NOT_READY` outside
navigation mode.

## Session and preview (no command from preview)

- `POST /api/v1/control/session`: `{"pin":"<operator input>"}` -> server token;
  environment PIN only, <=10 login attempts/minute, <=16 sessions, TTL 1800 s.
- `POST /api/v1/control/session/logout`: header X-AGV-Token -> revoke token.
- `POST /api/v1/control/preview`:
  `{"kind":"goal","points":[{"x":0,"y":0,"yaw_deg":0,"wait_sec":0}]}` ->
  valid/errors/points/preview_id. Raster bounds/full-footprint validation only,
  not route certification. Use `kind=initial_pose` for localization preview.
- `POST /api/v1/control/sequence/{pause|resume|cancel}`: authorized sequencer
  operations. Resume waits for cancellation acknowledgment and readiness.
  Live execution stays locked; mock advances goals without any ROS publisher.

## Deliberately disabled whitelist operations

These endpoints exist but return `503 NOT_READY` until the final map and a safe
operational transition procedure are validated:

- `POST /api/v1/mode/mapping`
- `POST /api/v1/mode/navigation`
- `POST /api/v1/mapping/save`
- `POST /api/v1/lidar/on`
- `POST /api/v1/lidar/off`

There is no shell, command-text, `eval`, or arbitrary subprocess endpoint.
LiDAR OFF can therefore never be requested remotely while navigating in this
release.

## Mock mode

Run `python agv_mobile_api.py --mock`. Status and map data are clearly marked
with `mock=true`; no ROS node is created and no robot command is sent.
