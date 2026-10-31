# TELEOP SESSION V2 — 2026-10-18T15:14:03.267411+00:00

DEPLOYED. Operator authorized host software changes; no firmware/hardware work.

Changes (8 existing source files; hashes/diffs/backups alongside this checkpoint):
- tools/safe_keyboard_teleop.py: selected speed starts .20 (clamped by requested max),
  .02 adjustment 0.. .20, reverse .03, signed angular limit .15. Clearing command on
  an authority/ARM handshake preserves the operator's reduced speed. STOP stays zero.
  AUTH notices appear on state transitions only; FAILED ends the session without
  looping ARM/STOP attempts. Motion-authority-loss output includes real MUX reason,
  phase, authorization and health; no automatic retry/regrant.
- mobile_app/backend/agv_mobile_api.py: new signed local capabilities use V2; accepted
  local authorization is monitored for revoke/context/freshness/expiry. One FAILED
  transition requests STOP once; failed service JSON is reduced to reason_code/reason.
  Expired/heartbeat-ended sessions keep a bounded 32-entry reason history so the
  worker clearing a session before its next ping does not turn EXPIRED into generic
  STALE_OR_REPLAYED. Existing shared ARM gates remain intact. Worker DISARM now records
  exact lost condition instead of the old ambiguous PIN/ROS/safety message.
- mobile_app/backend/command_mux_client.py: HTTP errors are bounded code/message,
  never complete receipt/service JSON.
- tools/commissioning_operator_approval.py: existing local builder issues explicitly
  versioned MAPPING_020_V2; no physical checks/standstill are manufactured.
- src/pi_esp32_bridge/pi_esp32_bridge/commissioning_authorization.py: V2 local limits
  +.20/-.03/±.15. V1 remains +.20/-.03/±.05; old receipts are NOT expanded.
- src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py: V2 validated at output boundary;
  same motor/UART/STOP interlocks. Existing expiry/core-loss revocation now reports
  MANUAL_APPROVAL_EXPIRED, CORE_TELEMETRY_MISSING/STALE/INVALID or
  MCU_STOP_DURING_MOTION. The core-health predicate and STOP behavior were not relaxed.
- src/totet_command_arbiter/totet_command_arbiter/node.py and client.py:
  validate/advertise V2 signed metadata and limits; V1 bounds unchanged.

Root causes/proven scope:
- AUTH JSON spam: authorize-service rejection response.message (JSON) was saved raw
  as grant_error; every repeated movement-key event printed it while FAILED remained
  in the keyboard loop. Both raw storage/printing and repeated failed-session loop
  are fixed. A rejected authorization still blocks motion and requires a new session.
- Speed selection: adjustable selector/reset previously returned .03; every ARM/lease
  transition also reset operator selection, losing a previously reduced speed.
- Historical motion authority lost: API events show ARM1792335515.7738101→DISARM
  1792335536.7111604 and ARM1792335569.422476→DISARM1792335570.0840454, both with the
  old generic disarm reason. They do not distinguish lease/input-deadman, ROS freshness,
  transport/MCU STOP or context failure. Exact historical cause UNKNOWN. Normal300s
  session TTL alone does not explain a .66s post-ARM failure in a newly opened session.
  No speculative safety-bypass patch was made. All legitimate losses still STOP.
- Current independent blocker is PROVEN: /scan publisher0, no fresh scan/scan_filtered,
  ros_readyfalse. ARM must remain BLOCKED; no LiDAR/SLAM/TF driver change in this task.

Evidence:
- tools/tests/test_teleop_session_v2.py: 7new checks PASS1.27s, plus 1new expiry-worker
  race check PASS1.35s (other7 deselected). 8 unique targeted checks total; no full
  historic suites repeated. Tests use TEST_ONLY identity/key/transport, not hardware.
- AST syntax8 sourcefiles PASS. Isolated Bridge+MUX build PASS4.03s, build.log.
- Exact previous Bridge/MUX children stopped normally, no force kill. Old launch
  supervisor outlived children briefly; current owners were subsequently verified
  unique. New Bridge53189/MUX53299/adapter53300 at deployment; API reloaded, then
  API-only reloaded once for bounded expiry-reason retention. Recheck PIDs next boot.
  EKF11449/SLAM12502 retained; existing missing LiDAR not started/reconfigured.
- runtime_zero.json: real authenticated local session automatically loaded V2,
  KEYBOARD SELECTED; after >6s idle, prepare refreshed R1 STOP ACK and reached READY_ARM.
  No ARM call/nonzero sent. Authorization/STOP handshake PASS. Full ARM gate FALSE
  specifically ROS_TELEMETRY; not declared READY for physical motion.
- keyboard_zero.typescript and keyboard_live_status.json: actual launcher displayed
  V=.20/.20/W=.15, phaseSELECTED, authorizedLOCAL_KEYBOARD/MANUAL_OPEN_LOOP/
  MAPPING_020_V2 with exact .20/.03/.15 bounds. No idle JSON spam. Ctrl+C exit0,
  source released, output zero. Actual movement-key/ARM path not exercised by Codex.
- cmd_vel_graph.txt: one /totet_command_arbiter publisher and one /cmd_vel_usb
  subscriber. status_final.json: commands enabled, disarmed, STOPPED/sourceNONE,
  outputzero. Independent scan/ROS readiness failure remains.

Next operator command (after restoring existing scan runtime / satisfying ARM gate):
```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.15
```
No a/JSON/Web/PIN. Actual drive-key events alone may request existing ARM after fresh
STOP/ACK; no startup ARM/motion. Session TTL≤300s and .3s heartbeat unchanged.
Encoder DEFERRED/warnings/odomUNTRUSTED; ultrasonicOPTIONAL; no physical data fabricated.
No firmware flash, nonzero, motor test, GPIO/CPR/PWM or calibration work.
PHYSICAL_SPEED / STOP_UNDER_LOAD / sustained driving with new V2: NOT_TESTED.
Software/profile/session gates verified; overall motion readiness remains BLOCKED.

Rollback: backup/<relative file> + before_sha.json restore only these8 source files;
reload API and exact previous Bridge/MUX staged launch scripts from
logs/manual_policy_20261018/local_policy_115916Z/start_bridge.sh and start_mux.sh
while safely disarmed/zero and with no duplicate owner. Do not mix new API/V2 issuer
with old gate/MUX. No whole-workspace restore, no old receipt reuse, no firmware work.
Active staged install: /home/nhomtote/robot_ws/logs/manual_policy_20261018/teleop_session_150604Z/install/setup.bash; start scripts here load it.
Historical context audit remains separate/incomplete; no full-read receipts fabricated.
