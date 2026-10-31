# MCU_STOP_DURING_MOTION — Bridge-only patch, 2026-10-18T15:32:33.869323+00:00

## Root cause / evidence boundary
- Old Bridge set _manual_in_motion/_manual_started_at immediately after a full
  nonzero serial write. manual_core_healthy treated ANY safety_stop=True TEL whose
  HOST RECEIPT timestamp was later than that write as a new STOP during motion.
- RX polling is20ms, firmware motor control20ms/TEL50ms. A pre-command idle STOP
  already queued in UART can arrive after host TX. Receipt time does not establish
  MCU execution order. This is a reproducible software ordering defect.
- Actual historical fault code proves Bridge had completed a nonzero serial write
  (that flag is set only after written==len(packet)); it does NOT prove MCU ACK or
  physical execution of that nonzero. Old DEBUG TX/ACK/raw TEL were not retained.
  Therefore old physical incident cannot conclusively be labelled stale STOP versus
  genuine firmware watchdog STOP. No missing raw UART evidence was invented.
- Saved API events timeline:
- 2026-10-18T15:20:44.738758+00:00 AUTH_REJECTED: MANUAL_APPROVAL_EXPIRED
- 2026-10-18T15:22:48.347399+00:00 ARM accepted; no goal or velocity sent
- 2026-10-18T15:22:51.828059+00:00 DISARM: AUTH_REVOKED
- 2026-10-18T15:22:51.828328+00:00 AUTH_REVOKED: MCU_STOP_DURING_MOTION
- 2026-10-18T15:23:51.205537+00:00 ARM accepted; no goal or velocity sent
- 2026-10-18T15:23:51.251095+00:00 ARM accepted; no goal or velocity sent
- 2026-10-18T15:23:51.273549+00:00 ARM accepted; no goal or velocity sent
- 2026-10-18T15:23:51.412387+00:00 DISARM: AUTH_REVOKED
- 2026-10-18T15:23:51.412717+00:00 AUTH_REVOKED: MCU_STOP_DURING_MOTION
- 2026-10-18T15:24:14.838240+00:00 AUTH_REJECTED: MCU_STOP_DURING_MOTION
- 2026-10-18T15:24:40.253469+00:00 ARM accepted; no goal or velocity sent
- 2026-10-18T15:24:42.505197+00:00 DISARM: AUTH_REVOKED
- 2026-10-18T15:24:42.505463+00:00 AUTH_REVOKED: MCU_STOP_DURING_MOTION
- Current pre-deploy ROS telemetry was healthy, no active source, disarmed/outputzero.
  No reopening of source/profile/encoder/ultrasonic/hardware investigation.

## Minimal correction
Only src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py changed in production.
LOCAL_KEYBOARD / MANUAL_OPEN_LOOP first nonzero intent now emits ONLY CMD(0,0).
Before accepting a subsequent fresh nonzero input, require the matching R1 OK ACK
and a TEL received AFTER that ACK showing safety_stop=false, PWM0/0, fresh command age.
This proves zero-command processing, NOT physical stationary or speed acceptance.
Do not cache/replay nonzero on ACK/TEL. No ARM, receipt, velocity or firmware changes.
Pending start is bounded .25s; missing/wrong ACK, retained STOP, or timeout cannot
release nonzero. Timeout revokes and keeps STOP. Explicit zero/reconnect/fault cancels
pending start. All existing MCU_STOP-after-nonzero, UART fault, watchdog, deadman,
lease/TTL/owner and motor interlocks remain unchanged; no STOP samples are suppressed.
Other manual/legacy scope startup behavior untouched.

Bounded16-event CMD/ACK/TEL ring + one fault snapshot now retain future wire order,
MCU uptime, command_age_ms and host monotonic timestamps. Fault-only warning and
existing /robot/safety_status.stop_transaction.last_motion_stop expose evidence.
No new node/topic/service/controller. No encoder/calibration/sonar/firmware work.

## Verification and deployment
- red.log:4FAIL/1PASS before patch. green.log:5 new targetedPASS0.83s.
- wire_replay.log:1 additional real-parser/fake-R1 replayPASS0.85s (other5 deselected).
  Old STOP before primer ACK→permission retained with only zero sent; matching ACK +
  clear fresh TEL→new input allowed; actual new STOP command_age501→immediate revoke.
  UART strings in that file are explicitly SYNTHETIC_TEST_ONLY, never live evidence.
- Source AST PASS; staged pi_esp32_bridge-only buildPASS3.29s, build.log.
- Root SHA=staged source SHA, before_sha/after_sha/backup/changes.diff preserved.
- Replaced only old Bridge53189/launch53076 in agv-map-ekf:1.0 after static zero,
  disarmed/sourceNONE checks. Old owner exited normally before new launch.
- API54898/MUX53299/adapter53300/EKF11449/SLAM12502/LiDAR56024 retained; exact current
  processes captured in processes_final.txt. No second UART owner; graph1MUXpub/1BridgeSub.
- after_deploy.json + keyboard_live.json: R1 connected, new STOP ACK, core data fresh,
  odom~20Hz, scan/scan_filtered~10Hz, AUTH valid/KEYBOARDSELECTED/profileMAPPING_020_V2,
  healthytrue, ARMfalse/outputzero; new status fields consumed correctly by MUX/API.
- keyboard_zero.typescript: actual launcher opened .20/.20/.15, auto local capability
  load/SELECTED; no motion key/ARM/nonzero invoked. Ctrl+C exit0 and released source.
- Final status disarmed/STOPPED/outputzero. Startup handshake with real nonzero is
  NOT_TESTED_PENDING_OPERATOR; no claim of physical stop/speed/drive acceptance.

## Operator next
Use unchanged command, operator personally controls cutoff and drive key:
```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.15
```
New first movement input is held at zero while handshake completes; only fresh held
input after proof may pass. If STOP/error occurs, keep STOP, do not auto-retry ARM.
The bounded fault snapshot now distinguishes the wire order for that actual attempt.

## Rollback
Restore ONLY backup/src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py and run previous
Bridge staging launcher logs/manual_policy_20261018/teleop_session_150604Z/start_bridge.sh
at the same safely disarmed/zero owner boundary. Do not restore whole workspace or
reuse old authorization context. API/MUX/firmware remain unchanged.
Active Bridge overlay: /home/nhomtote/robot_ws/logs/manual_policy_20261018/mcu_stop_152537Z/install/setup.bash; start_bridge.sh in this directory.
Historical full-document audit not repeated/markedPASS in this scoped continuation.
