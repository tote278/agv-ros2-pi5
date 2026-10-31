# Web-only hardening checkpoint — 2026-10-08

## Outcome and scope

- WEB LIVE HARDENING: PASS for source, isolated recovery/regression fixtures,
  existing mock browser tests and production GET/WebSocket compatibility.
- UI VISUAL CHANGED: NO. Approved V2 HTML/CSS hashes unchanged.
- CORE FILES CHANGED: NONE. No ROS/hardware/firmware/geometry/TF ownership,
  sensor configuration, network, startup or control configuration edits.
- REAL COMMAND LOCK: LOCKED. No production API POST, nonzero Twist, navigation
  goal, initial pose, relative/meters/steps/rotation move or waypoint execution.
- STOP: allowed; tested only through TestClient/in-memory zero-publication spy.
- Physical encoder/odom drift remains outside scope and unmodified. No reset,
  filtering, retuning, noise classification or synthetic stable pose.
- NEXT: NOT_READY for user mapping approval. The earlier physical encoder gate
  remains unresolved, and LiDAR still needs explicit approval. Software PASS
  does not supersede that gate or authorize motion.

## Actual logic fixes

1. WS connection state now requires a current socket plus a valid telemetry
   frame. Initial GET and a socket opening without data cannot claim CONNECTED.
   Superseded socket callbacks are ignored; retry backoff resets on valid data,
   not merely on open. No replay of commands on recovery.
2. After disconnect/stall the HUD, not only the canvas, stops presenting cached
   pose, healthy sensors, battery, navigation readiness and TF as current.
   Pose numbers become unavailable; rate/health rows age out. A stale pose also
   removes localization/navigation readiness. Odom-frame pose stays text-only
   and is never drawn on a map. Existing core data can be shown honestly even
   with scan OFF; this is not a relaxation of the backend motion gate.
3. Visual points are checked for finite coordinates. Layer age includes elapsed
   browser time since its last delivery, including retained slow layers.
4. Missing map revisions clear the live view without repeated metadata/image
   404 polling. Known publisher loss invalidates the live map cache; a latched
   OccupancyGrid remains valid while its publisher is present. Discovery time
   is checked so an older graph observation cannot erase a newly received grid.
5. A per-runtime `backend_id` disambiguates map revision reuse after restart.
   Status/WS/map metadata include it; the existing PNG URL accepts optional
   `e=` and rejects a mismatched epoch with the existing 409 revision error.
   Old API clients using only `r=` remain compatible. Epoch changes invalidate
   previews and in-memory sessions. Reconnect also revalidates PNG even against
   older servers without epoch fields; cache is labelled and cannot be used for
   map picking/live overlays until revalidated.
6. Live mode rejects a backend mock frame and invalid/demo map metadata. The
   existing explicit 127.0.0.1 development mock server remains available only
   on a non-production port; it is not the production live path. Browser demo
   keeps its deterministic, PAUSED, API/WS-isolated engine and existing math.
7. Backend IMU/odom/EKF health agrees with actual available/fresh measurements.
   Motion readiness additionally requires fresh scan and odom header stamps,
   not just callbacks from an old-stamped publisher; invalid odom poses fail
   readiness too. No sensor driver changed.

## Tests and evidence

- Python: **93 PASS** (all 72 existing tests retained, 21 new regressions).
  One existing Starlette/AnyIO deprecation warning, no test failure.
- Python compile + JavaScript syntax: PASS.
- Existing shared coordinates: PASS (5 origins, round trips, relative/meters/
  steps/rotation); shared coordinate files untouched.
- Existing desktop/mobile mock browser suite: PASS for V2 layout, deadman,
  previews/confirmation, reconnect and demo paused/play/pause/reset/isolation.
- New browser fixture: PASS for topic OFF/ON/recovery, stale odom/scan/pose,
  stalled WS, WS reconnection without refresh, full backend process restart
  with and without epoch protocol fields, map revision reuse/new geometry,
  map unload/reappearance, OccupancyGrid/PNG
  adapters, lifecycle/action readiness loss/return, mock rejection and malformed
  frame/point handling. No uncaught JS exception or API command POST.
- Live/demo production acceptance rules tested with localhost fixture origin.
  Fixture feeds ROS-shaped messages in memory through the existing adapters;
  it NEVER initializes ROS, publishes topics or starts actual subsystems.
- Locked nonzero teleop, goal, initial pose, relative/meters/steps/rotation and
  waypoint requests rejected with 503 NOT_READY before command adapters run.
  All command rejection/STOP tests used TestClient only.
- Demo mobile test: PAUSED initially; play/pause/STOP generated zero API
  requests and zero WS connections. Existing reset test also PASS.
- AIA validation: PASS, 997 blocks / 131 components, unchanged.
- Existing scan/path/costmap limits retained; worst-layer serialization under
  256 KiB regression PASS. Slow layers stay per-client 2 Hz, telemetry 10 Hz.

Production `http://tote-pi.local:8765/control`: HTTP 200, real WS, lock enabled,
real ESP32/odom/IMU/EKF/INA219/system/network data; scan/map/AMCL/Nav2 OFF,
selected map NONE, localization WAITING, Nav2 NOT READY. No fake visual layer.
No API POST attempt, no map polling request, no JS or console error.
All-OFF/return and backend restart were simulated in the isolated fixture,
not by stopping/restarting actual robot subsystems.

Short, non-stress production observation with one browser client:

- WS 9.81 Hz, mean payload 5,391 bytes, max 5,652 bytes.
- Backend PID 92626: 35.46% of ONE CPU core (about 8.9% of four cores),
  RSS 105.97–106.33 MiB over 15 s; not a long-duration leak/stress certificate.
- Browser main thread 16.47% of one core; heap 3.08 -> 2.80 MiB over 10 s.
- Fixture with active synthetic map/scan: browser main thread ~35–43% of one
  core across short runs, heap about 3–4 MiB; test browser ran on the Pi, not an external phone.
- Telemetry displayed age 0.01 s; pose age 0.15 s at final capture.

JSON evidence: `mobile_app/docs/web_hardening_2026_10_08/`.
Temporary logs/screenshots/backups/diff: `/tmp/tote-web-hardening/`.

## Deployment boundary

Frontend static JS is served from the updated file and production read-only
compatibility passed against the existing running backend. Backend source
changes passed fixtures but **production API was NOT reloaded**. Its normal
shutdown path can publish zero Twist, so this session did not trigger shutdown
under the instruction to send no real ROS command. A separately approved API
rollout is required before claiming new backend epoch/cache/header-health logic
is active in production. No duplicate bridge, startup or API was introduced.

## Files

Modified source/documents:

- `mobile_app/backend/agv_mobile_api.py`
- `mobile_app/web_control/app.js` (logic only)
- `mobile_app/docs/CONTROL_CENTER.md` (append only)
- `AGV_PROGRESS_2026-10-08.md` (append only)

Added:

- `mobile_app/tests/live_web_fixture.py`
- `mobile_app/tests/test_web_hardening.py`
- `mobile_app/tests/browser_hardening.cjs`
- `mobile_app/tests/browser_production_web.cjs`
- This report and JSON evidence directory.

Backups retained: backend/app.js `.bak_web_hardening_2026_10_08`.
No forbidden source/config file changed. Existing application-generated API
logs and test caches are operational artifacts, not a core/config edit.
No ROS package edited, therefore no colcon build or startup action required.
