# TOTE AGV progress — 2026-10-08

## Session scope and safety

This session completed pre-Nav2 software/startup/RViz/mobile preparation. No
new map was captured, no AMCL initial pose was published, no navigation goal
was sent, and no non-zero `/cmd_vel` was published by Codex. The robot remained
stationary; passive checks observed PWM 0/0 and wheel RPM 0.

No motor, encoder, odometry math, EKF fusion, SLAM tuning, BNO055 firmware,
LiDAR tuning, OLED/INA219, DDS, or keepout geometry was changed.

## Explicit final-map selection

- Production selection file: `config/final_map_path.txt`.
- Current state: **not present / no final map selected**.
- `agv-nav` now refuses startup if the selection is missing or invalid. It no
  longer falls back to `maps/totet_nav_map.yaml` or any other old map.
- `agv-set-map MAP.yaml` verifies the YAML, referenced PGM/PNG, resolution,
  origin, image dimensions, and then atomically stores the canonical absolute
  YAML path. It never copies or overwrites the source map.
- `agv-map-selected` prints YAML, image, resolution, dimensions, origin, mtime,
  and a combined YAML/image SHA-256.
- Atomic selection was dry-run using a temporary selection file: PASS.

The candidate
`maps/final_navigation/totet_ekf_test_20261007_095042.yaml` was used only with
`start_nav2_tmux.sh --test-map ...` for passive software validation. It remains
a candidate and was **not** selected or promoted.

## Nav startup and sensor consistency

- Nav scan topic is consistently `/scan` in AMCL, both obstacle layers, RViz,
  and runtime. Nav mode does not require `/scan_filtered`.
- Startup uses physical USB identity checks already proven by the project:
  ESP32 `usb-0:1:1.0`, LiDAR `usb-0:2:1.0`; current by-id identities remain
  distinct (`CP2102 ...0001` and `CP2102N ...c25e...`). No ttyUSB ordering is
  assumed after identity resolution.
- Startup now gates on real samples from `/odom`, `/imu/data_raw`, and `/scan`
  before starting localization/Nav2. Failure aborts cleanly and saves the odom
  pane log under `logs/nav_startup/`.
- A short stale USB backlog was observed during the first passive attempt. The
  firmware stream was read-only checked and contained valid `$R1,TEL` and
  `$R1,IMU` frames. No parser or firmware change was made. The bounded startup
  gate prevents Nav2 from starting on missing telemetry.
- A shell `nounset` bug in `nav2_activate.sh` was fixed; ROS setup scripts can
  now source correctly.

Passive sensor result with the candidate map:

- `/odom`: 20.01 Hz; timestamps increasing, latest age 0.008 s.
- `/scan`: 10.03 Hz; timestamps increasing, latest age 0.121 s.
- `/imu/data_raw`: 19.37 Hz; timestamps increasing, latest age 0.028 s.
- `/map`: OccupancyGrid received from map_server.
- `/cmd_vel`: no non-zero sample observed.
- motor PWM: 0/0.
- maximum absolute wheel RPM: 0.00.

## Localization and lifecycle architecture

Navigation TF ownership is explicit and conflict-free:

- AMCL owns `map -> odom` after a real initial pose.
- Original ESP32 bridge owns `odom -> base_link`.
- Static publisher owns `base_link -> laser`, z=0.150 m.
- SLAM is OFF in navigation mode.
- EKF TF publisher is OFF in navigation mode.

Nav lifecycle is intentionally two-phase:

1. `map_server` and `amcl` autostart and become active.
2. Planner/controller/behavior/BT/smoother/velocity-smoother remain
   unconfigured while `map -> base_link` is absent.
3. The monitor-window activation gate waits for the user to set the true AMCL
   pose in RViz. It activates the navigation servers only after that TF exists.

This avoids the previous deadlock where global costmap activation waited for a
map transform before AMCL had an initial pose.

Passive result before initial pose:

- map_server: active.
- AMCL: active.
- SLAM: absent.
- `/tf` publishers: AMCL plus original bridge only.
- `/tf_static`: one static transform publisher only.
- `odom -> base_link`: available.
- `base_link -> laser`: available, z=0.150 m.
- `map -> base_link`: deliberately absent.
- Final pre-pose classification: `NAV PREFLIGHT: READY_FOR_INITIAL_POSE`.

No initial pose was published, so post-localization activation and autonomous
navigation remain deliberately untested.

## Nav preflight, goal safety, and RViz

- `agv-nav-preflight` is passive and distinguishes the valid pre-pose state
  from a failure. With `--require-localized`, missing `map -> base_link` fails.
- `agv-goal-ready` requires selected map, loaded map, active lifecycle nodes,
  AMCL localization, live scan/odom, correct TF, and stationary safety data.
  Its negative test correctly printed `READY FOR FIRST GOAL: NO` because no
  final map is selected and no initial pose was supplied.
- `tools/nav_goal.py` provides explicit `--status`, `--cancel`, and
  `--send --x --y --yaw-deg`. There are no default coordinates. Only import,
  help, and read-only action availability were tested; no goal was sent.
- Dedicated `config/agv_nav.rviz` uses Fixed Frame `map` and displays `/map`,
  `/scan`, TF, `/chassis_outline`, `/amcl_pose`, `/particle_cloud`, global/local
  costmaps, and paths. It includes Nav2's GoalTool and RViz initial-pose tool.
- Workflow is documented in `docs/NAV2_STARTUP_RUNBOOK.md`.

## Costmaps

Configuration audit: PASS / unchanged tuning.

- Footprint remains X +/-0.07 m, Y +/-0.13 m; not rotated.
- Global: StaticLayer, ObstacleLayer (`/scan`), InflationLayer.
- Local: ObstacleLayer (`/scan`), InflationLayer.
- Inflation radius remains 0.35 m.
- Keepout remains OFF; no polygon was fabricated.

## Mobile API

- The service no longer has a hardcoded nonexistent/old map environment path.
- It follows the same `config/final_map_path.txt` used by `agv-nav`.
- Status now reports selected map metadata, map-loaded state, localization
  state, all Nav2 lifecycle states, `nav2_active`, and `navigation_ready`.
- Goal submission is rejected unless the selected map is valid, map_server data
  is loaded, AMCL is localized, and all required Nav2 lifecycle nodes are active.
- Initial-pose submission is rejected unless selected-map/navigation/map-server
  prerequisites exist. Convergence is never fabricated.
- Current live result after passive test shutdown: mode IDLE, selected map
  invalid/missing, map_loaded false, navigation_ready false.
- Mobile unit tests: 11 passed.
- `agv-mobile-api.service`: active. OLED service: active.

## Wi-Fi AP and USB audit

- Existing AP preparation is present but inactive. It is named `TOTE_ROBOT`,
  uses planned address 192.168.50.1, and was not activated or modified because
  wlan0 is currently the live admin/client link at 192.168.137.52 and Tailscale
  access must not be disturbed.
- hostapd, dnsmasq, and `tote-robot-ap.service` remain inactive.
- Navigation USB discovery remains robust through verified physical ID_PATH
  matching and fails closed if either device is absent.

## Files created

- `tools/map_selection.py`
- `tools/set_final_map.sh`
- `tools/show_selected_map.sh`
- `tools/nav_preflight.py`
- `tools/nav_preflight.sh`
- `tools/goal_ready.sh`
- `tools/nav_goal.py`
- `config/agv_nav.rviz`
- `docs/NAV2_STARTUP_RUNBOOK.md`
- `AGV_PROGRESS_2026-10-08.md`

## Existing files changed

- `start_nav2_tmux.sh`
- `nav2_activate.sh`
- `src/pi_esp32_bridge/launch/nav2_conservative.launch.py`
- `src/pi_esp32_bridge/config/nav2_conservative.yaml`
- `tools/start_nav_goal_web.sh`
- `tools/nav_goal_web.py`
- `mobile_app/backend/agv_mobile_api.py`
- `mobile_app/tests/test_mobile_api.py`
- `mobile_app/docs/API.md`
- `mobile_app/install/agv-mobile-api.service`
- `/etc/systemd/system/agv-mobile-api.service`
- `~/.bashrc`
- `AGV_STARTUP_STATUS.txt`

Backups use suffix `.bak_pre_nav2_2026_10_08`; no old map/progress file was
overwritten.

## Validation

- Python compilation: PASS.
- Shell syntax: PASS.
- YAML/RViz parsing: PASS.
- `colcon build --symlink-install --packages-select pi_esp32_bridge`: PASS.
- Mobile tests: 11/11 PASS.
- Nav candidate passive startup: PASS to `READY_FOR_INITIAL_POSE`.
- Production `agv-nav` without selected map: correctly REFUSED and created no
  tmux session.
- Hardcoded old production map references: removed from Nav startup, launch,
  map-server config, mobile service, and goal-UI startup.

## Next session / new map workflow

The final map remains **PENDING NEW MANUAL MAP**. Later, the user should run:

```bash
agv-map-ekf
agv-preflight
# user manually teleops and maps
~/robot_ws/save_ekf_map.sh
python3 ~/robot_ws/tools/map_quality_report.py NEW_MAP.yaml
agv-set-map NEW_MAP.yaml
agv-map-selected
agv-nav
agv-nav-preflight
```

Then use RViz 2D Pose Estimate, run `agv-nav-preflight` again, and finally
`agv-goal-ready`. The first autonomous goal remains unsent and must be explicitly
approved by the user (0.3-0.5 m, clear open area).

## Control Center continuation — software/mock acceptance, 2026-10-08

### Previous Codex work found; continued, not rewritten

- Workspace has no Git. Read AGENTS.md, this progress, startup status, mobile
  README/docs, backend/web_map/tests and all relevant control-center backups.
- Diff against `agv_mobile_api.py.bak_control_center_2026_10_08` found Codex's
  unfinished WebSocket, visual scan/path/costmap collectors, PIN sessions,
  bounded events, arbiter and `/control` route. `web_control/` and config were
  missing; StaticFiles mount could not import/restart the source as-is.
- Completed that backend, created the missing frontend/config and incremental
  safety/tests/docs. Did not create duplicate API/ROS bridge/coordinate math.
- Extracted unchanged map/image transform into `web_map/coordinates.js`, used
  by both existing `/map` App Inventor bridge and new Control Center.
- Existing motor/encoder/PWM/firmware/IMU/EKF/SLAM/TF/Nav tuning/OLED/INA219/DDS/
  Tailscale source and configurations remain untouched. MIT AIA unchanged.

### Completed safe software

- Text-only industrial HMI, Vietnamese controls, sticky status/DỪNG KHẨN,
  responsive desktop map + side panels and portrait phone layout.
- Cached occupancy Canvas, outline/heading, scan, goal/preview, global/local
  paths and costmaps, bounded trajectory; zoom/pan/fit/center/cursor/layers.
- Timestamped TF conversion per layer, no assumed odom=map or laser=base;
  hide layers without TF/stale data. Best-effort visual/sensor subscriptions.
  PNG revision must match metadata; server-clock/monotonic aging avoids phone
  clock skew. Relative preview is revalidated again at final confirmation.
- WebSocket 10 Hz pose/scan, slow layers 2 Hz, HUD 2 Hz, cache system/battery,
  ping/pong latency, telemetry age and safe reconnect with no command replay.
- Manual defaults .10/.30; existing clamp/TTL preserved. Pointer up/leave/
  cancel, hidden/blur/pagehide and disconnect stop; background worker deadman.
- Coordinate/click/meters/AGV steps/relative XY/rotate/saved locations/waypoints
  preview flows; robot-frame math verified at 0/+90/180/-90. Waypoint waiting,
  pause/resume/cancel/failure abort verified in mock only.
- Separate initial-pose position/yaw/preview/confirmation, no implicit send.
- Server rejects command overwrite/immediate takeover, including a second
  authenticated manual session; stop/cancel and await acknowledgment first. Live navigation additionally requires the existing
  passive `agv-goal-ready` gate, not a second preflight implementation.
- PIN sessions are server-env only, bounded/expiring/revocable; previews are
  bounded, single-use, expiring, bound to session/kind/targets/map revision.
- **Live commands locked by default** in control_center.yaml; even a PIN cannot
  unlock them. Read-only telemetry remains available. Physical operational
  approval still pending; long live waypoint sequences are not certified.
- Battery is the original INA219 provider; unavailable never becomes fake SOC.
  Diagnostics/rates/Pi metrics/lifecycle/network and bounded event history added.
- Browser-only DEMO DATA has no robot HTTP API or WebSocket connection; backend
  `--mock` has no ROS startup/hardware sampling. All command tests used mock.

### Verified deployment and network

- Added small `websockets==15.0.1` dependency to requirements and mobile .venv.
  Browser testing identified that the prior venv lacked a Uvicorn WS transport.
  No system package installed; dev browser tooling resides in /tmp, not runtime.
- Restarted only `agv-mobile-api.service` via a narrowly scoped systemctl action;
  no robot stack, LiDAR, Nav2, OLED or network restart/reconfiguration.
- `/control` HTTP 200 verified via localhost, LAN 192.168.137.52 and
  `http://tote-pi.local:8765/control`. API service active, mock=false,
  control.live_locked=true, commands_enabled=false, auth enabled/unconfigured.
- Live WebSocket/browser read-only smoke PASS; command POSTs blocked by test
  interception. Actual INA219 data available, readiness correctly NOT READY,
  final map still absent, map/pose/Nav2 unavailable rather than fabricated.
- ROS read-only discovery: nodes /agv_mobile_api and /agv_oled_status only;
  /scan publishers 0, /cmd_vel publisher API only with subscribers 0,
  NavigateToPose action servers 0. No sensor or robot driver was started.
- OLED service remains active. WLAN/Tailscale addresses unchanged:
  192.168.137.52 and 100.109.41.107.
- Current audit did NOT find /etc/hostapd, /etc/dnsmasq.d or the historical
  tote-robot-ap.service. Added inactive .example templates for SSID TOTE_AGV /
  192.168.50.1 only. AP is PREPARED, not activated/configured on the interface.

### Validation

- Python syntax/compile: PASS; no ROS package changed, colcon not required.
- Python existing + new unit/API/WebSocket tests: **39/39 PASS** (one existing
  Starlette/AnyIO deprecation warning, no failure).
- Shared JS map round trips (five rotated origins), relative/meters/steps/
  lateral/rotation calculations and all static JS checks: PASS.
- Headless Chromium browser acceptance: PASS at 320/375/390/768/1280/1440 px;
  no horizontal overflow, no icons, no page errors. Preview/confirmation,
  mock manual, pointer up/leave/cancel/hidden deadman and reconnect PASS.
- Demo saved locations, all relative controls, rotations, waypoint preview/
  pause/resume/stop and separate initial-pose flow: PASS; no API requests/WS
  to the real robot from browser demo.
- Production UI read-only smoke: PASS, live lock/WS/INA219/negative readiness.
- Existing AIA archive structure validator: PASS (997 blocks, 131 components,
  0 referenced assets); archive was only read, not rebuilt/modified.
- Progress/startup append-only history verified byte-for-byte against backups;
  nine new backups found; API journal has no recent error-priority entries.
- Screenshots/results in /tmp/tote-control-browser; reproducible scripts in
  mobile_app/tests. Test server loopback 18765 was temporary and mock only.

Safety result: robot movement NONE; nonzero real /cmd_vel NONE; real Nav goal
NONE; real initial pose NONE; LiDAR started NO; new map capture NONE. Only the
API's normal zero-Twist shutdown/STOP behavior may occur during service reload;
no motor driver subscriber was present. Physical motion acceptance is NOT done.

### Files and backups

Created:
- mobile_app/web_control/{index.html,style.css,app.js}
- mobile_app/web_map/coordinates.js
- mobile_app/config/control_center.yaml
- mobile_app/config/network/{hostapd.conf.example,dnsmasq.conf.example}
- mobile_app/tests/{test_control_center.py,test_coordinates.cjs,
  browser_control.cjs,browser_readonly.cjs}
- mobile_app/docs/CONTROL_CENTER.md

Modified:
- mobile_app/backend/{agv_mobile_api.py,requirements.txt}
- mobile_app/web_map/{app.js,index.html,style.css} (shared math/text buttons only)
- mobile_app/{README.md,docs/API.md}
- AGV_PROGRESS_2026-10-08.md (append only), AGV_STARTUP_STATUS.txt (append only)

Nine pre-edit backups use `.bak_continue_control_2026_10_08`; all earlier Codex
backups preserved, including `.bak_control_center_2026_10_08` and `_pre_*`.

Next: review `/control?demo=1` with the operator; keep live commands locked
until a separate final-map/localization/physical-safety approval session.

## Control Center UI V2 — demo pause and production HMI

Upgraded the existing `mobile_app/web_control` in place; no second UI/API
project was created. The map now occupies the primary desktop workspace with a
compact status rail, segmented tabs, adaptive operating side panel, persistent
emergency STOP and bounded event dock. Added text-only map layer toolbar,
view/goal/initial-pose/measure modes, grid/follow/fullscreen, operator versus
engineering density, dark/light theme, health dashboard, battery estimate bar,
navigation metrics and compact diagnostics. Existing shared coordinate math,
preview/confirmation, WebSocket, deadman, command arbiter and backend routes
were retained.

Fixed the reported demo bug at its source. Browser demo now initializes with
`running=false`; pose/scan/path remain deterministic and stationary until the
operator presses CHẠY MÔ PHỎNG. TẠM DỪNG freezes simulation time immediately;
ĐẶT LẠI DEMO restores the exact initial pose and clears transient demo state.
The banner permanently states DỮ LIỆU MÔ PHỎNG / KHÔNG ĐIỀU KHIỂN ROBOT THẬT.
Demo still creates no robot API request or WebSocket.

Live mode was verified separately against the production service with all POST
requests intercepted. With the current robot stack absent it reports
KHÔNG CÓ DỮ LIỆU ROBOT, pose unavailable, localization not active, navigation
not ready and LỆNH ROBOT THẬT: KHÓA. It does not import a demo pose or fake
LOCALIZED/READY state.

Validation: 43/43 Python tests PASS; shared coordinate tests and JavaScript
syntax PASS; Chromium PASS at 1920x1080, 1440x900, 1366x768, 390x844, 412x915
and 320x900. Demo default-pause/play/pause/reset/isolation, mobile no-overflow,
mock preview/confirmation/manual deadman/reconnect and production read-only
no-fake-state checks PASS. Screenshots/results are under
`/tmp/tote-control-browser/`. No icon, emoji, SVG, icon font or framework was
added.

Safety: live commands remain disabled in `control_center.yaml`; LiDAR remained
OFF; ROS stack was not restarted; robot movement NONE; nonzero real cmd_vel
NONE; real Nav2 goal NONE; real initial pose NONE. The temporary loopback mock
server was stopped after browser tests.

UI V2 backups use `.bak_ui_v2_2026_10_08`; prior backups remain intact.

## EKF mapping runtime gate — FAIL, 2026-10-08 16:01 UTC

Passive validation of `agv-map-ekf` stopped under CASE B before manual mapping.
The tmux pane wraps `Encoder counter discontinuity detected` across two lines,
so exact full-string grep incorrectly returned zero. Robust matching on
`continuity detected` found 612 historical entries at first inspection. A
controlled five-second observation from 16:01:14 to 16:01:19 UTC increased
from 614 to 621: seven new events while the robot was required stationary.
New left deltas included -151, -208, -292, -361, -103, -182 and -127; every
shown right delta was zero. This is recurring runtime evidence, not stale log
history.

No tmux history was cleared, `agv-preflight` was not rerun, and no firmware,
encoder, odometry, EKF, SLAM, TF or other core configuration was changed.
`/cmd_vel` publisher count remained zero and `agv-mobile-api.service` remained
inactive for mapping. Robot movement and nonzero cmd_vel by Codex: NONE.
Status: `ENCODER_RUNTIME_GATE: FAIL`; `READY_FOR_MANUAL_MAPPING: NO`. Operator
must not map until the physical/core encoder fault is diagnosed in a separate
approved session.

## Control Center V2 — real live adapters, visual freeze

Continued the existing FastAPI/WebSocket/Canvas implementation. HTML and CSS
are unchanged byte-for-byte; no UI redesign or extra ROS bridge/API. Logic-only
changes in `mobile_app/web_control/app.js` use actual TF health, reject odom
coordinates for map robot drawing, clear missing maps, require explicit live
initial-pose mode, expose age/last update, and prevent hidden demo controls from
loading simulation on the live page. The demo engine/play/pause/reset blocks
are unchanged, default PAUSED, with no robot API/WS traffic.

`mobile_app/backend/agv_mobile_api.py` now collects AMCL/raw odom/filtered odom/
IMU and existing ESP32 telemetry with freshness; independently measures the
three TF links; expires lifecycle/action state; and prevents stale sensor rates,
pose/layers and unselected saved maps being presented as current. INA219 uses
the same provider/calibration with 1 Hz sampling and stale detection. Per-client
slow-layer WS delivery is preserved. Added adapter-level command lock defense,
locked/unauthenticated zero teleop, serialized deadman publish, pending-goal STOP
handling, readiness lease invalidation, next-waypoint passive gate renewal and
footprint revalidation. Old action status cannot complete a newer own goal.

Validation: baseline 43 tests unchanged; **72 Python tests PASS** including
29 new live integration tests. Python/JavaScript syntax, shared coordinates,
Chromium mock desktop/mobile/preview/deadman/reconnect/demo PAUSED/play/pause/
reset/isolation, production read-only browser HTTP/WS/INA219/network/no-fake-data
all PASS. AIA structure remains PASS (997 blocks, 131 components). Frozen hashes
for 54 UI/core/config files PASS. Screenshots/results under
`/tmp/tote-control-browser/`; production browser aborts all API POSTs.

Only `agv-mobile-api.service` was reloaded. Production HTTP at localhost and
`tote-pi.local:8765/control` is 200; API and OLED services remain active. Actual
battery available at approximately 12.47 V / 96%, signed current/power retained.
WLAN 192.168.137.52 and Tailscale 100.109.41.107 unchanged, AP OFF. Passive ROS
checks: /map,/scan,/odom,/imu/data_raw,/odometry/filtered,/amcl_pose publishers 0;
/tf and /tf_static publishers 0; /cmd_vel publishers 1, subscribers 0;
/navigate_to_pose clients 1 (existing API), servers 0. Selected map NONE, pose
unavailable, localization WAITING, navigation NOT READY, motion sensor rates 0,
TF/lifecycle/ESP32 unavailable: all truthful, not demo or synthetic READY.

Safety: **LOCKED**, auth enabled/PIN unconfigured, STOP software READY. Real
movement NONE; nonzero real cmd_vel NONE; real navigation goal NONE; real
initial pose NONE; LiDAR started NO; robot core/geometry/ROS configuration,
firmware/INA219 calibration/network modified NO. Positive message-serialization
tests use only in-memory fake transport, never ROS startup or robot commands.
Physical operational/waypoint certification remains unperformed.

Modified logic/backend: `mobile_app/web_control/app.js`,
`mobile_app/backend/agv_mobile_api.py`. Tests: new
`mobile_app/tests/test_live_integration.py`, extended
`mobile_app/tests/browser_readonly.cjs`. Docs: `mobile_app/docs/CONTROL_CENTER.md`
and this append-only checkpoint. Three pre-edit logic backups use
`.bak_live_v2_2026_10_08`; earlier backups preserved. Temporary loopback mock
server is stopped after acceptance. Next: operator-approved stationary sensor/TF
verification with global command lock kept enabled.

## Physical live read-only core validation — 2026-10-08

Completed the user-approved stationary core check without restarting/rebuilding
software from scratch. Audited existing startup modes first: full agv/mapping/
robot launch/Nav2 scripts would start forbidden LiDAR/SLAM/Nav2, so none were
executed. Reused only existing components: usb_serial_bridge.launch.py with
verified ESP32 by-id, tools/start_ekf_shadow.sh (existing gyro relay/config), the
existing static laser command (z=0.15), and chassis_outline_pub.py. No new startup
script/service, serial bridge, TF owner or ROS configuration was introduced.
API command lock stayed true/commands_enabled false throughout; API and OLED
services were not restarted. Core components are left running stationary.

Passive collectors reused PreflightNode in a temporary /tmp observer, with no
command publisher. The observer needed adaptation to Jazzy MessageInfo (no GID
field exposed); this was a diagnostic-tool issue only, not a production bug.
No UI/backend/core edit was needed. Two 150-second steady observations plus
30 one-second API samples and a production Chromium read-only session passed.

Measured final 150-second ROS window:
- /odom 20.0005 Hz, 3000 samples, one original bridge publisher.
- /imu/data_raw 19.3945 Hz, 2909 samples, real BNO055 via the bridge.
- /odometry/filtered 19.7483 Hz, 2963 samples, shadow EKF only.
- Stamps increasing; latest ages approx 0.060/0.041/0.041 seconds.
- RPM max 0/0; PWM only 0/0; encoder span 0/0 in this window, no discontinuity
  warnings. Across the whole session one right tick changed wheel odom by only
  ~0.14 mm / 0.075 degree; subsequent pose was stable, not demo motion.
- /cmd_vel had only the existing locked API publisher, no messages observed
  in the steady windows; no nonzero command was sent or seen. UART watchdog
  emitted only its normal zero command. Safety STOP at idle is expected.
- Existing ultrasonic telemetry remains L/C/R=-1; not certified for movement.

TF: bridge publish_odom_tf=true; EKF publish_tf=false (runtime query confirmed).
Only odom->base_link dynamic and base_link->laser static transforms observed;
no map->odom. All 2999 dynamic samples matched original bridge /odom stamps and
pose exactly; TF rate 19.9995 Hz, no duplicate transforms observed. Note that
robot_localization advertises an unused /tf endpoint despite publish_tf=false:
2 advertised /tf endpoints do NOT mean 2 TF owners. Static publisher count 1,
translation [0,0,0.15]. Chassis outline verified X +/-0.07, Y +/-0.13. Wheel
radius 0.034, separation 0.218 and encoder guard 100 remain unchanged.

Production http://tote-pi.local:8765/control: HTTP 200 / WS PASS; ESP32/odom/
IMU/EKF/battery/network OK, both core TF health fields OK, map->odom unavailable.
Map NOT SELECTED; LiDAR OFF; AMCL waiting/Nav2 NOT READY. No synthetic map, pose,
scan, localization or readiness. Raw odom UI pose remained stable over 30 API
samples and 87 WS frames; no robot drawn in nonexistent map coordinates.
Browser intercepted all command POSTs (none attempted), no page errors.
WS delivery age mean 6.1 ms (2..94 ms), interval mean 102 ms, displayed RTT 2 ms,
pose age ~0.05 s. Battery ~12.46 V / 96%, real signed current/power retained.

30-second stationary performance, including passive observer but before
Chromium: CPU mean 24.3% (17..32.5%), RAM mean 18.2%, Pi temperature mean 55.5 C
(54..57.3 C); throttled=0x0. No stress test or retuning. UI/JS/backend/core/config
frozen hashes PASS for 60 files. No build required because no ROS package edit.

Safety: COMMAND LOCK LOCKED; robot movement NONE; nonzero cmd_vel NONE;
NavigateToPose NONE; initial pose NONE; teleop OFF; LiDAR/SLAM/Nav2 OFF;
UI visual changed NO; backend/core/firmware/geometry/calibration/network changed
NO. READY_TO_ENABLE_LIDAR: YES for a separately approved stationary read-only
scan check only, NOT navigation/motion certification. No LiDAR startup performed.

Files updated: this append-only progress, AGV_STARTUP_STATUS.txt and
mobile_app/docs/CONTROL_CENTER.md. Evidence created under
logs/physical_readonly/20261008_core_stationary/ (JSON, logs, screenshots).
Current PIDs: bridge launch/node 98681/98685; EKF helper/node 100038/100211;
gyro relay 100173; static laser 100056; chassis 100040. Temporary observers
have completed/exited. Next: await explicit approval for LiDAR read-only check
while preserving command lock and stationary robot.

### Late physical gate override — encoder creep, HOLD LiDAR

Final cross-session comparison found right encoder 61 -> 71 ticks while left
stayed 6985, despite measured RPM/PWM 0/0. Wheel odom changed by ~1.43 mm and
-0.749 degree. A further 30-second passive window was stable (encoder spans 0/0,
RPM/PWM 0/0; odom 20.006, IMU 19.359, EKF 20.000 Hz; no discontinuity warning),
but short stable windows do not explain the accumulated right counts.

Do NOT classify this unexplained slow creep as legitimate noise or reset/tune
it away. Previous PASS statements refer to startup/data pipelines and bounded
measurement windows, not certified physical stationarity. Final strict physical
gate is NOT PASSED: robot stationarity cannot be conclusively certified, odom/
UI estimate has a slow drift issue, READY_TO_ENABLE_LIDAR is overridden to NO.
ESP32 transport, IMU/EKF streams, TF and production HMI data mapping still PASS;
the HMI reports real drift rather than fabricating stable pose.

No commanded/observed motor actuation or nonzero cmd_vel, goal or initial pose.
Core remains sensor-only for inspection, watchdog STOP, command lock LOCKED;
LiDAR/SLAM/Nav2/teleop remain OFF. No backend/UI/core/firmware/config edits or
odom reset performed. Evidence: late_check.json and final_summary.json in the
same evidence directory. NEXT: operator inspect the right wheel/encoder signal
while maintaining global lock before approving any LiDAR startup.

## Web-only hardening checkpoint — 2026-10-08

WEB LIVE HARDENING PASS (source/isolated fixtures + production GET/WS).
UI VISUAL CHANGED NO; CORE FILES CHANGED NONE. HTML/CSS, shared coordinate
math, ROS/firmware/hardware/config/network/startup unchanged. Command lock
LOCKED; no actual command POST, Twist, navigation, initial pose, relative/
meters/steps/rotation or waypoint execution. STOP allowed/tested in memory only.

Logic fixes: stale HUD/pose/sensor/rate/TF readiness, correct WS state and
retry/recovery, safe malformed points, map unload without 404 polling, latched
map/discovery race handling, backend epoch across revision reuse, live mock
rejection and scan/odom header freshness. Demo remains deterministic, PAUSED,
API/WS-isolated. No fake live map/pose/scan/path/costmap or false Nav2 readiness.

93 Python PASS (72 retained + 21 new); Python/JS syntax, coordinates, AIA,
existing desktop/mobile/deadman/demo browser tests PASS. New isolated fixture
OFF/ON/recovery, stale data, WS/backend restart and map/Nav2 adapters PASS.
Production read-only browser: HTTP 200, WS 9.81 Hz, payload mean 5,391 bytes;
no API POST/map poll, no JS/console error, true core data, map/scan/AMCL/Nav2 OFF.
Backend passive 15 s: 35.46% of one CPU core, RSS 105.97–106.33 MiB; browser
heap 3.08 -> 2.80 MiB, main-thread CPU 16.47% of one core (10 s observation).

Modified backend/app.js logic + append-only CONTROL_CENTER docs/this progress;
added 4 fixture/regression/browser tests and WEB_HARDENING report/evidence.
Source backups retained. Frontend served updated; production API PID 92626 NOT
reloaded (shutdown can publish zero Twist). New backend logic requires separate
approved rollout; restart tests were loopback-only with no ROS initialization.

NEXT NOT_READY for mapping approval: physical encoder/odom drift remains
unresolved and unmodified; earlier LiDAR HOLD still authoritative. No odom
reset, retuning, noise classification, sensor start, map selection or unlock.
Details/evidence: mobile_app/docs/WEB_HARDENING_2026_10_08.md and
mobile_app/docs/web_hardening_2026_10_08/.
