# LOCAL_KEYBOARD terminal policy — deployed; final 2026-10-18T14:48:26.388507+00:00

## Implemented and loaded
- Existing API/operator key authenticates current Linux UID/PID start ticks/foreground TTY,
  host boot, API instance, signed nonce/sequence. No browser PIN/WebSocket required for local.
- Existing issuer/gate: LOCAL_KEYBOARD capability, KEYBOARD-only MANUAL_OPEN_LOOP,
  MAPPING_020_V1 +0.20/-0.03/±0.05. Bound boot/source/epoch/connection/local session,
  expires ≤300s; no expiry renewal/replay after fault/disconnect.
- This is local authentication, NOT a physical commissioning receipt. It asserts NO
  stationary observation/physical checks; physical_verification=NOT_ASSERTED_BY_LOCAL_AUTH.
  Native stationary/RPM/counters unchanged; encoder warning + odometry UNTRUSTED remain.
- Existing authority/MUX selects KEYBOARD and heartbeats automatically. No startup ARM.
  Actual movement-key event calls STOP-only prepare; waits a new R1 ACK + firmware STOP
  + fresh core + PWM zero + SELECTED. A subsequent real key event requests existing ARM
  gates; no saved movement input is replayed. Limits/STOP/deadman/watchdog/fault handling
  remain active. STOP/deadman/disconnect/Ctrl+C release the local source.
- New STOP refresh fixes the observed 5-second ACK expiry while operator waits at the UI;
  ACK deadline was NOT relaxed. Async prepare avoids blocking the 0.3s local heartbeat.

## Files
- src/pi_esp32_bridge/pi_esp32_bridge/commissioning_authorization.py
- src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py
- src/totet_command_arbiter/totet_command_arbiter/node.py
- tools/commissioning_operator_approval.py
- mobile_app/backend/agv_mobile_api.py
- mobile_app/backend/command_mux_client.py (previous local identity/client + prepare verb)
- tools/safe_keyboard_teleop.py
- New tests: tools/tests/test_local_keyboard_policy.py;
  mobile_app/tests/test_local_policy_stop_admission.py;
  mobile_app/tests/test_local_keyboard_stop_refresh.py.

## Evidence and status
- 9 new pure policy gate checks PASS: green.log; initial red.log retained.
- STOP flag/ACK ordering regression PASS: stop_admission_green.log.
- Latest 5 new refresh checks + 1 affected STOP admission check: 6 PASS/0.91s,
  stop_refresh/green.log. AST syntax 3 modified API/client/keyboard files PASS.
  No full historical suite repeated. Older 13 local auth checks are historical component
  evidence, not claimed rerun against the newer async grant-open ordering.
- Isolated Bridge+MUX staging build PASS 6.12s: build.log. Root ROS module SHAs match
  staged built source: after_sha.json. No ROS module changed during STOP-refresh fix,
  so no second build/restart of Bridge/MUX for that fix.
- Runtime deployment: exact existing Bridge/MUX panes replaced with start_bridge.sh /
  start_mux.sh from this directory. API reloaded for local policy and later STOP refresh.
  Bridge37923/MUX37921/adapter37922 at final collection; verify PID fresh next session.
  EKF11449/SLAM12502 retained. No firmware/serial/hardware/sensor modifications.
- Real zero-only authentication/auto capability load/SELECTED PASS:
  local_policy_zero_runtime_final.json (historical earlier full ARM gate READY).
- Actual keyboard loop STOP-only prepare after >6s idle reached WAIT_ARM_STOP→READY_ARM:
  stop_refresh/launcher_phase.json. No ARM or nonzero call/key was made.
- STOP-refresh live evidence: stop_refresh/runtime_zero.json. Its overall assertion
  FAILED because an independent ROS_TELEMETRY gate was correctly false; fresh ACK,
  READY_ARM, authorized local profile and output zero themselves passed. Do NOT call
  that entire probe PASS. Earlier first-launch STOPPED observation is retained in
  stop_refresh/actual_launcher_zero.json, not reused as SELECTED evidence; subsequent
  instrumented actual launcher records the completed handshake.
- cmd_vel_graph.txt: exactly one publisher /totet_command_arbiter and subscriber
  /cmd_vel_usb. Final phase STOPPED/source NONE/output[0,0]/ARM=false; probes closed.
- FINAL INDEPENDENT BLOCKER: /scan publisher count 0, scan/scan_filtered ages null,
  ros_ready=false, map→odom stale. Odom/EKF/IMU still fresh and SLAM process remains.
  LiDAR process absent. Cause UNKNOWN, not diagnosed/restarted in this scoped task.
  Do not describe current mapping/ARM readiness as PASS or bypass ROS_TELEMETRY.
- PHYSICAL_MOTION / PHYSICAL_SPEED / STOP_UNDER_LOAD: NOT_TESTED.
  No Codex ARM/nonzero/Goal/firmware/encoder/sonar physical work.
- Daily audit ready=false remains a separate historical-document task; this scoped
  continuation is not a full Markdown read and no false acknowledgements were made.

## Operator command and next action
First restore the existing LiDAR runtime (/scan and /scan_filtered fresh); no driver
redesign or safety gate removal. Then operator can use the unchanged command:

```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05
```

UI starts 0.03; +/= /w and -/x adjust .02, i/,/j/l drive, k/Space STOP, Ctrl+C exit.
Startup is zero-only. Drive-key intent performs STOP/ACK then shared ARM if all gates
pass; Codex has not invoked that production ARM path. Operator directly handles cutoff
and actual motion. No physical speed/stopping distance or SLAM accuracy claim.
Session maximum 300s, heartbeat .3s; re-open command after STOP/session expiration.

## Deployment/rollback
- Active staged overlay: /home/nhomtote/robot_ws/logs/manual_policy_20261018/local_policy_115916Z/install/setup.bash.
  Current owner launch scripts in this directory load it explicitly. The legacy cold
  launcher has NOT been rewritten to select this overlay automatically after reboot;
  use these recorded scripts/runbook with owner checks, never create duplicates.
- before_sha.json / after_sha.json, backup/ and diff/ preserve exact changes.
- For only the latest API/client/keyboard STOP-refresh rollback, use
  stop_refresh/backup/<relative file>, then reload ONLY API while disarmed/zero/no owner.
- Full local-policy rollback requires exact earlier Bridge/MUX staging owner launch
  captured in owners_before.json/post_reload.json and previous deployment checkpoint;
  perform only while safely disarmed and motor power managed by operator. Do not
  restore the entire workspace or use an old receipt. API/client/ROS gate versions
  must be rolled back consistently; no isolated mixing of old gate/new API.
