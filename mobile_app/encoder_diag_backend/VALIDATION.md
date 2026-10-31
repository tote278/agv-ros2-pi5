# Encoder diagnostic validation — 2026-10-08

ENCODER DIAG GUI: **PASS**

URL: http://tote-pi.local:8770/

| Check | Result |
|---|---|
| HTTP | 200 |
| WEBSOCKET | PASS, measured 14.63 Hz read-only probe |
| ROS BRIDGE DETECTION | PASS, existing `/cmd_vel_usb` |
| LEFT ENCODER LIVE | PASS |
| RIGHT ENCODER LIVE | PASS |
| RPM LIVE | PASS, fresh published values |
| PWM LIVE | PASS, fresh Int32 values |
| STATIONARY TEST | READY, 30/60 s mock tests passed |
| POST STOP MONITOR | READY, 10 s capture and +301/+375/+425/+547 tests passed |
| DYNAMIC MONITOR | READY, manual deadman only |
| DEADMAN | PASS, mock release/disconnect/heartbeat/error ZERO tests |
| BENCH LOCK | PASS, mock guards + real default locked state |
| CMD_VEL CONFLICT | PASS, mock conflict/duplicate-node guards |
| MAX SPEED | 0.10 m/s commanded, absolute limit |
| MAX RUN | 5 s |
| CSV LOGGING | PASS, mock sample/event files + HTTP live-recording export |
| REAL MOTOR COMMAND SENT | **NONE**; real backend publish_count = 0 |
| CORE ROS MODIFIED | NONE |
| CONTROL CENTER MODIFIED | NO |
| NEXT | READY FOR OPERATOR BENCH TEST |

## Actual read-only runtime

`agv-encoder-diag.service` is installed and running **MOTOR LOCKED**. Auto-start
is **disabled**, Restart=no. `/agv_encoder_diag` only subscribes to the requested
existing telemetry and `/cmd_vel` observation. No `/cmd_vel` publisher was created;
ROS CLI confirmed publisher count **0**, subscription count **2** (bridge + diag).
`agv-mobile-api.service` remains inactive, as it was before this work.

Both encoder counts, both RPMs, both PWMs, mapping PWM, odom and safety state were
read from live ROS. Idle `/esp32_safety=STOP` is expected in existing firmware;
the tool requires an operator-held ZERO handshake before any nonzero command
when starting from that state. The handshake was tested **only with mocks**.
No actual stationary/dynamic motor procedure or physical motor validation was
performed. Dashboard/health PASS is not a claim the left encoder is repaired.

Evidence: `validation/runtime.json`, `validation/live-browser.json`,
`validation/mock-browser.json`, and desktop/mobile screenshots in `validation/`.
Live browser smoke used HTTP/WS telemetry only; its sent frames were heartbeats,
never arm, press, STOP, recording or stationary-test actions.

## Software tests

- **41 pytest tests passed**, last run 2.09 s. Includes all requested named
  scenarios, expired server leases, stale queued heartbeats, ZERO acknowledgement
  before nonzero, watchdog ACK timeout, cancelling pending motion, multiple
  browsers, non-finite input and differential-command limits.
- Desktop 1440×1000 and mobile 390×844 mock browser tests passed, including actual
  touch hold/release, max duration and reconnect locks. No page/console errors.
- Live desktop/mobile browser tests passed; no page/console errors, no command.
- Python py_compile, JavaScript node --check, bash -n, systemd unit verify passed.
- One pytest dependency deprecation warning (`anyio.abc.BlockingPortal`), unrelated
  to diagnostic behavior; zero failed tests.
- Motion tests import no firmware, open no serial link and create no DDS motor
  publisher. They run against the independent mock adapter/port 18770 only.
- No ROS package was changed, so no colcon rebuild was necessary. Runtime launcher
  sources the existing ROS environment and `install/setup.bash`.
- SHA-256 checks confirmed all Control Center visual/JS files, bridge Python source,
  `robot.yaml` and original mobile API service file remained unchanged.

## Files created

- `mobile_app/encoder_diag/index.html`, `style.css`, `app.js`
- `mobile_app/encoder_diag_backend/__init__.py`, `engine.py`, `ros_adapter.py`,
  `server.py`, `run_encoder_diag.sh`, `README.md`, `VALIDATION.md`
- `mobile_app/encoder_diag_backend/install/agv-encoder-diag.service`
- `/etc/systemd/system/agv-encoder-diag.service` (new unit only; not enabled)
- `mobile_app/encoder_diag_backend/tests/`: mock_adapter.py, mock_server.py,
  test_engine.py, test_web.py, test_safety_edges.py, test_watchdog_ack.py, browser.cjs
- `mobile_app/encoder_diag_backend/validation/`: runtime.json, mock-browser.json,
  live-browser.json, mock-desktop.png, mock-mobile.png, live-desktop.png, live-mobile.png

No real session CSV was created: recording requires an operator action. Real
session destination is `logs/encoder_gui/YYYYMMDD_HHMMSS/`. Archived logs are never
deleted by CLEAR.

## Operator commands

```bash
sudo systemctl start agv-encoder-diag.service
sudo systemctl stop agv-encoder-diag.service
```

Wait for operator before any physical motor command. Raise the robot, verify
physical emergency disconnect, stop foreign `/cmd_vel` publishers manually, start
recording, then explicitly confirm Bench Mode and hold deadman. Finish the 10 s
post-stop capture before stopping/exporting the recording. Do not auto-start the
service or treat a slower left motor as proof of encoder failure.
