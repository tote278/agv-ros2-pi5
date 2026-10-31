# Restore deployed mapping runtime — 2026-10-19T02:05:26.342541+00:00

STATIC_RESTORE PASS; boot a9540bfd-b7a9-4ee3-9324-1b088edcd5bd. Not physical acceptance.

Only `start_mapping_tmux.sh` changed: source frozen teleop_session_150604Z V2 overlay,
then mcu_stop_152537Z Bridge overlay LAST (V2 overlay also has an obsolete Bridge).
Same environment in tmux children. Start one MUX+idle adapter in agv-command before
Bridge; reject existing command/USB owner or cmd_vel publisher; missing overlay
fails instead of legacy fallback. Bridge strictboundary=true/OPTIONAL_TELEMETRY
explicit. No autostart. Backup/startup.patch/startup_sha.json saved; bash -n PASS.
12 source/staged SHA checks match receipts; reused passed builds/tests, no rebuild.

Ran `AGV_NO_ATTACH=1 bash ./start_mapping_tmux.sh ekf_promoted` once.
One existing bounded Bridge retry recovered initially garbled unterminated UART.
First process9507 exited cleanly; replacement9855 fresh R1/ACK. First-open transient
rootcause UNKNOWN/not investigated; keep pane logs, do not claim UART never errored.
No parallel serial owner, serial opened only by Bridge.

Runtime: agv-map-ekf + agv-command. Owners in runtime_owners.json (currentboot only).
USB0 soleBridge9855; USB1 soleC110193; MUX8102/adapter8103; EKF10033; SLAM10792.
cmd_vel exactly soleMUXpublisher + oneBridge subscriber. Corefresh, owner_faultfalse,
STOP ACK 30.14ms, pendingfalse, ARMfalse, output00/PWM00. No selectedsource.
SLAMactive/map176x190/resolution.05; scan/filter~10Hz, odom/EKF~20Hz, IMU~19Hz.
All3TFedgesOK; BridgeTFfalse/EKFTFtrue; Nav2/AMCL not started. No map saved/overwritten.
API/PIN unchanged; modeMAPPING/ros_readytrue/commands_enabledtrue. Existing LOCAL_KEYBOARD
endpoint present, operator/MUX keys0600 intact. Latest DEADMAN/API/client rootSHA match.
No teleop, approval, source selection, ARM/nonzero or Goal issued by Codex.

Supported profile remains LOCAL_KEYBOARD/MANUAL_OPEN_LOOP/MAPPING_020_V2 +.20/-.03/±.15.
Idle activegrant/profile null is expected until operator launches authenticated terminal
with fresh boot/context. No stale approval used. Encoder deferred/odometryUNTRUSTED
and sonarOPTIONAL retained. No sensor/firmware/calibration/PWM/UI/TF/config change.
Existing launcher's passive12s preflight returnedPASS; no old unit suite or hardware
test. Native stationary observations are software telemetry, not physical acceptance.
Physical drive/pause/rearm after new DEADMAN patch remains NOT_TESTED_PENDING_OPERATOR.
Motor switch managed by totet under standing rule; no state inferred from ROS.

Evidence: result.json, readonly_probe.json, api_final.json, artifact_verification.json,
runtime_owners.json, USB snapshots, startup.log, Bridge/MUX/SLAM pane logs.
Daily Markdown audit checkreadyfalse/165required; not markedPASS; broad history reread
deferred under scoped user startup instruction.

Next action operator in window10:
```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.15
```
Do not claim physicalspeed/stoppingdistance/mapaccuracy accepted. Rollback launcher
only from start_mapping_tmux.sh.before, after disarm/owner review if stopping runtime;
no wholeworkspace restore or replacement of healthy owners.
