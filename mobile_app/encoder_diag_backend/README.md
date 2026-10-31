# TOTE motor + encoder diagnostics

Independent dashboard: **http://tote-pi.local:8770/**. ROS node `/agv_encoder_diag`.
No Control Center files, bridge/firmware, ROS packages, parameters, geometry,
encoder signs, CPR, PWM mapping, TF, navigation, DDS or network config are changed.
The existing `mobile_app/.venv` already contains FastAPI, uvicorn, websockets,
rclpy, pytest and httpx; no system packages are needed.

## Service (opt-in, never enable auto-start)

Unit: `install/agv-encoder-diag.service`. Install once if not already installed:

```bash
cd /home/nhomtote/robot_ws
sudo install -m 0644 mobile_app/encoder_diag_backend/install/agv-encoder-diag.service /etc/systemd/system/agv-encoder-diag.service
sudo systemctl daemon-reload
# Do not run systemctl enable. Restart=no is deliberate.
sudo systemctl start agv-encoder-diag.service
sudo systemctl stop agv-encoder-diag.service
```

Manual alternative: `./mobile_app/encoder_diag_backend/run_encoder_diag.sh`.
Both source the existing `agv_env.sh` and workspace setup. This is not a ROS
package; no colcon build is required. Port 8765 and `agv-mobile-api.service`
are not touched. Stop diagnostic service after bench work, especially before
returning to the Control Center / autonomous operation.

## Safety / workflow

- Startup is read-only: no publisher, no ZERO and no nonzero command.
- No serial access, bridge duplication, firmware commands, PWM publication,
  parameters, shell execution, service execution or external process killing.
- Raise robot off ground; verify a physical power disconnect is accessible.
- Ensure other `/cmd_vel` publishers have been stopped **by the operator**.
  A publisher's existence blocks Bench Mode even if it currently sends ZERO.
- Check BOTH Bench Mode and the wheels-off-ground confirmation. One browser
  owns the bench; other browsers can observe or STOP, but cannot drive it.
- Select a preset/slider (selection alone does not drive). Hold DEADMAN with
  pointer/touch or focused Space/Enter. Release to send immediate ZERO.
- Default angular.z = 0; linear limit ±0.10 m/s. Rotation presets are ±0.25
  rad/s, backend hard limit ±0.30. Combined linear/angular requests are rejected.
  These are command limits, not a claim of actual wheel speed: the current
  firmware uses normalized differential open-loop PWM mapping. Twist cannot
  guarantee independent one-wheel testing or equal motor speeds.
- Max uninterrupted hold: 5 s. Fresh release/new press required; heartbeat
  alone cannot restart. Browser blur, hidden page, page close, pointer cancel,
  lost capture, WS close, telemetry timeout all release control.
- Heartbeat every 100 ms; backend lease timeout 350 ms; watchdog every 50 ms;
  graph refreshed every 100 ms. Each WS has rotating, 350 ms server-issued
  leases, required for arming/press/heartbeat. Queued expired commands and
  reconnects cannot replay motion. Reconnect resets both checkboxes.
- Graph checks include foreign endpoints, duplicate diagnostic nodes, bridge
  presence AND `/cmd_vel` subscription, plus raw telemetry freshness (1 s).
  Loss of ROS, bridge or safety telemetry locks control. An unexpected watchdog
  STOP after motion begins also locks control immediately.
- Publisher is lazily created only after explicit arming. QoS: reliable,
  volatile, depth 1, 150 ms lifespan. It remains visible until service shutdown,
  but never publishes in idle/read-only operation except an explicit STOP while
  armed. Emergency ZERO after our motion is attempted even if another publisher
  appears; no competing commands are sent while initially blocked.
- Independent ROS graph participants cannot be atomically arbitrated by this
  dashboard. An unexpected competing publisher can override ZERO. Report only;
  never kill it automatically. This is a bench aid, not a certified safety PLC.
- Existing firmware `updateMotorControl()` and `docs/EKF_MAPPING_RUNBOOK.md`
  confirm `/esp32_safety` is the no-command watchdog: **STOP at idle is expected**.
  If STOP is present, the confirmed operator must HOLD deadman; only ZERO is
  sent until fresh telemetry clears STOP. No nonzero without that acknowledgement.
  Failure to clear within 0.30 s locks the bench. Releasing during acknowledgement
  cancels the desired command; no replay. Arming alone sends nothing. Subsequent
  unexpected STOP during motion immediately sends ZERO and locks. There is no
  separate obstacle/E-stop health topic; the Bool is not proof of those systems.
  If ROS transport/process/power fails, immediate hardware delivery of ZERO
  cannot be guaranteed; the existing
  bridge command timeout (0.5 s in the source) is the fallback. No core timeout
  is changed. Keep a physical emergency disconnect available.
- Use only on a trusted operator LAN; same-origin WS checks are not user
  authentication and do not protect against a trusted native LAN client.

## Measurements

- Each ROS raw callback updates sample delta, signed ticks/s, raw direction,
  min/max/span, nonzero changes, positive/negative maximum steps, reversals and
  discontinuity count. Right raw sign is preserved, not encoder-inverted.
- Diagnostic `|delta| > 100` marks DISCONTINUITY without changing the core.
  Raw reversals during motion are warnings/observations, not automatic faults.
- Read-only stationary 30/60 s requires Bench OFF and fresh zero RPM/PWM.
  Raw change, external command, moving wheel, or lost telemetry causes FAIL.
  A reversal back to the same end count still fails (changes/span tracked).
- STOP/release/timeout starts 10 s post-stop capture. Reports both net delta and
  total absolute ticks, so reversals cannot hide noise. Fresh zero RPM/PWM and
  0.5 s settling are required to flag FALSE TICKS AFTER STOP; coast-down is not
  automatically called an encoder fault. Repeated STOP does not erase baseline.
  A new run interrupts the previous monitor explicitly.
- Stream: 15 Hz; browser charts: 10 Hz / trailing 30 s; no external chart library.
  Offline/stale raw values, RPM and PWM show unavailable rather than fake zeros.
- Summary includes average **absolute** published RPM since reset (including
  idle samples) and its left/right ratio. Historically slower left motor alone
  is not an encoder failure diagnosis. No calculated CPR/geometry calibration.

## Logging

Start recording BEFORE running a bench test. Stop recording after post-stop
capture completes. Start automatically resets in-memory session statistics;
active motion/monitors prevent a reset. A new recording requires CLEAR.

Files: `/home/nhomtote/robot_ws/logs/encoder_gui/YYYYMMDD_HHMMSS/`:

- `samples.csv`: requested fields, sampled at 15 Hz. Deltas are differences
  between logged raw snapshots, not repeated copies of the same raw delta.
- `events.csv`: every detected event at ROS callback granularity, with previous,
  current, delta, cached published RPM/PWM and observed `/cmd_vel`. Events can
  contain multiple entries for a discontinuity also classified as false ticks.
- `summary.json`: summary at stop-recording time.

CSV export supports a recording in progress via a consistent temporary snapshot.
CLEAR resets memory/selection of current session only: archived files are NEVER
removed. Download both sample and event CSVs. Event display is bounded (150),
engine event memory bounded (2000); recorded events are not bounded/truncated.

## Tests (all motion tests use mock data, no ROS/serial)

```bash
cd /home/nhomtote/robot_ws
mobile_app/.venv/bin/python -m pytest mobile_app/encoder_diag_backend/tests -q
mobile_app/.venv/bin/python -m py_compile mobile_app/encoder_diag_backend/*.py mobile_app/encoder_diag_backend/tests/*.py
node --check mobile_app/encoder_diag/app.js
```

Browser fixture: `python -m mobile_app.encoder_diag_backend.tests.mock_server`
(using the venv). Listens only on `127.0.0.1:18770`; fake motors never access DDS.
Run `NODE_PATH=/path/to/playwright/node_modules node mobile_app/encoder_diag_backend/tests/browser.cjs`.
Use `--live` only for production read-only smoke: it never arms/presses/records,
checks zero publish counts and no publisher created. Desktop and mobile/touch
mock tests cover release, max hold, default locks and reconnect locks. Screenshots
and JSON results default to `/tmp/tote-encoder-diag-browser/`.

No physical motor test is authorized by software validation. Wait for operator.
