# Deployment / flash plan — NOT EXECUTED

Permission currently SOURCE-ONLY. Stop here until separate operator approval for
flash AND host owner reload. No source receipt, ARM or motor movement authorized.
Totet manages motor power; actual deployment requires confirmed safe disarmed
conditions, controlled area and accessible physical STOP/cutoff. Software preparation
does not repeatedly ask power questions and cannot infer the switch from ROS.

## Build receipts / reproducible commands (already built, do not rerun unchanged)
```bash
cd /home/nhomtote/robot_ws
arduino-cli compile --fqbn esp32:esp32:esp32 --jobs 1 --build-path "$PWD/logs/manual_policy_20261017/source020_20261017T173737Z/arduino_build" "$PWD/firmware_candidates/totet_mapping020/esp32_robot"
source ./agv_env.sh
colcon --log-base logs/manual_policy_20261017/source020_20261017T173737Z/colcon_log_final build --symlink-install --packages-select pi_esp32_bridge totet_command_arbiter --build-base logs/manual_policy_20261017/source020_20261017T173737Z/build --install-base logs/manual_policy_20261017/source020_20261017T173737Z/install
```
Application bin 296912bytes SHA01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe.
Historical application3acf70a0...06f0d7d and its source/flash receipts retained.
Partition binary matches baseline; no partition/bootloader/NVS change needed.

## After separate FLASH approval ONLY (not executed)
1. Capture current boot/context, exact owner PID/startticks, ARMfalse/outputzero,
   sourcelease withdrawn, current STOPACK/fresh stationary. Keep API/PIN/EKF/SLAM/
   C1/TF/maps owners. Save current sourceSHA/receipt/history; no old grant replay.
2. Stop only exact Bridge owner cleanly, verify USB0 unowned. ESP32 reset/bootloader
   access is covered only by separate flash approval; never open alongside Bridge.
3. Verify candidate SHA above and UID/USB identity before the future command:
```bash
/home/nhomtote/.arduino15/packages/esp32/tools/esptool_py/5.3.1/esptool --chip esp32 --port /dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0 --baud 115200 write-flash 0x10000 /home/nhomtote/robot_ws/logs/manual_policy_20261017/source020_20261017T173737Z/arduino_build/esp32_robot.ino.bin
```
This is the application at0x10000, NOT boot_app0.bin/merged/bootloader/partitions.
No erase-all, no NVS writes. Save uploader log/exitstatus/hashverify. No flash was
performed by this source-only task. Existing historical image is a known rollback
artifact; it is not a fresh current-device flash backup/attestation.

## After separate HOST DEPLOY approval ONLY (not executed)
Stop exact old MUX+passive adapter before replacement, never two /cmd_vel publishers.
Source staged overlay below in replacement owners, preserve one Bridge/one MUX:
```bash
source ./agv_env.sh
source logs/manual_policy_20261017/source020_20261017T173737Z/install/setup.bash
ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
# In existing Bridge pane, ONLY after USB0 owner release:
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY
```
Do not run this block as duplicate owners or use whole-stack legacy launcher.
Verify prefix/newhostfingerprint, new boot/connection context, R1/coretelemetry,
newSTOPACK/stationary/disarmed/zero, soleMux + Bridge subscriber, mappingTF live.
Do not sign/load a new-profile receipt against old RAM2ce9cd...619b.

## Proposed profile acceptance and actual trial (separate operator authority)
MAPPING_020_V1 is an explicit signed proposal: forward0.20, reverse0.03 (preserves
current active initial reverse), angular0.05. Global outer reverse0.08/angular0.30
unchanged; proposal is stricter. No profile means legacy initial0.05/full0.10 rules,
not an implicit upgrade. Active runtime0.03 currently unchanged.
Official draft review_MAPPING_020_V1_NOT_APPROVED.json has approvedfalse/allchecks
false/UNVERIFIED context. FirmwareSHA points to BUILT candidate, not flashed proof.
After real successful flash/host verification, operator cutoff/supervision review,
PIN/liveWS KEYBOARD SELECTED/disarmed: immediately sample fresh context and use
existing issuer. Actual physical provenance and approvals must be real.

```bash
python3 tools/commissioning_operator_approval.py --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --command-profile MAPPING_020_V1 --review ACTUAL_APPROVED_REVIEW.json --context FRESH_CURRENT_CONTEXT.json
# Next command only after separate named operator signing authorization:
python3 tools/commissioning_operator_approval.py --issue --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --command-profile MAPPING_020_V1 --review ACTUAL_APPROVED_REVIEW.json --context FRESH_CURRENT_CONTEXT.json --key /home/nhomtote/.config/totet/ultrasonic_commissioning/operator.key --output /home/nhomtote/.config/totet/ultrasonic_commissioning/motion_approval.json --operator-name totet --operator-approval-confirmed
ros2 service call /robot/authorize_motion std_srvs/srv/Trigger '{}'
```
Receipt output O_EXCL: preserve old receipts, no overwrites/false evidence/MUX-key.
INITIAL_TRIAL TTL<=60s, command_loss_stopfalse honestly; cutoff/supervisiontrue only
when actually confirmed. Verify ACCEPTED/profile/exactbounds/newSTOPACK before
operator independently ARMs. No auto-renew/replay/reconnect/source migration.

Operator only, AFTER all authorization/physical checks:
```bash
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05
```
This requests command maxima; reverse defaults0.03 with this forward argument.
For initial physical acceptance begin with smaller command (0.03 then0.05/0.10/
0.15/0.20 only when prior step accepted), not immediate max. Measured body speed
can differ substantially because output is open-loop with minimum startingPWM110.
Do not use command labels as physical speed or assume a 10cm clear area is enough.
Holdi, release deadman; k/Space prioritySTOP; Ctrl+C STOP+exit. PhysicalSTOP/cutoff
on abnormal movement. Official revoke /robot/revoke_motion remains available.
STOP clears lease/ARM; no retry blindly.100ms reversal-zero is electrical deadtime,
not proof wheels have mechanically stopped; operator must observe stop first.

Record floor-marked measured distance/time or timestamped video independent of
encoder: discard start/stop transients when estimating steady speed; report both
mean and range, distance measurement and timing uncertainty, load/floor and duty.
Mark commanded speed separately. Trial stops: release/deadman, prioritySTOP,
controlled linkloss under supervision; physical cutoff test per operator procedure.
Measure distance from stop trigger to full physical rest plus latency. IdleACK does
not replace these measurements. Need area exceeding measured stopping envelope
and operator reaction. If not established, MOTION_NO_GO at higher command.

After accepted real commandlossstop, explicit FULL_ACCEPTANCE review may name same
proposal profile, all physicalchecks true, TTL<=300s. Issuer requires new signed
receipt/current binding; no automatic stage upgrade. Legacy FULL without profile
still cannot authorize0.20. Only then operator maps, STOP and timestamp-save a new
map after operator acceptance; no Nav2/Goal/default-map change in this task.

## Rollback after separately authorized deployment if it fails
Keep MOTOROFF/disarmed/outputzero; stop only exact new control owners. Preserve
all new/old source, images, logs, receipts/maps; restore individual files only.
Before-task backup is pending0.05 source, while currently loaded RAM was0.03:
- Restore7hostfiles from this backup for original overall interfaces.
- For exact previous RUNNING0.03 policy, use AuthorizationGate and MUX.node backups
  in initial_trial_speed005_20261017T161238Z/backup (pre0.05), not merely old prefix.
  Symlink overlays share source; switching prefix alone is not rollback.
- If new firmware was flashed, separate approved application-only rollback uses
  retained old image logs/ultrasonic_firmware_prep_20261012_0725/artifacts/esp32_robot.ino.bin,
  SHA3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d at0x10000.
  Until both firmware+host match the reviewed rollback version, keepMOTION_NO_GO.
- Source prior verified overlay, reload exact control owners, recheck current
  context/zero/STOP/coremapping, never replay old approval. No whole-stack restore.
