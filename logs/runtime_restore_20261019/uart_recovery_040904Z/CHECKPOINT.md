# UART after reboot → mapping restored — 2026-10-19T04:17:51.440551+00:00

STATIC_UART_RECOVERY PASS / MAPPING PASS. Current boot 61547881-2459-4d5e-a766-ad888d3716d9.
Earlier boot40dab587 recovery interrupted by operator reboot; its PID/context are
historical only. On newboot no tmux/control owner, API disarmed. No stale approval
reused. Operator standing motor-power rule respected; not inferred from telemetry.

## Diagnosis / bounded recovery
Correct ESP32CP2102 USB0 by-id0001 and physicalusb0:1, 1152008N1/no flowcontrol match
knownworking Bridge/app. Current HELLO is esp32_robot,R1,2,111,1000,8,110,120,140.
Source/stagedBridgeMCU-start/MUXV2 SHA6checks match; latestinput2fileSHA preserved.
OldrunningBridge4085/launch4078 owned USB0 and emitted>4k garbled bytes withoutR1;
we verified parent/argv before SIGINT exactlaunch, waited childgone/portfree. Application
reset on oldboot yieldedHELLO1/TEL354/IMU355 atzero. User then rebooted: new61547881boot
hadNOcontrolowners, so oldrecovery/context was abandoned. No duplicateBridge was opened.

On CURRENTboot reused exact historical logs/firmware_readback_20261012_0646/
restore_and_capture.py: exclusive serial, DTRfalse/RTS ENpulse100ms/HUPCLclear,
passivereadonly18s, no serialwrites/flash/ROMcommands. Firstcapture stillgarbled,
no validframes. One boundedsecond sameapplicationreset +6spassiveRAWcapture retained
raw bytes: transitionfromgarbage toHELLO1/IMU118/TEL118/UST118 checksumvalid. ValidTEL
PWM00/STOPtrue. No motor/sensor/encoder diagnostics performed; parsingTEL only checked
coreR1/PWM/STOP. serial_settings.json confirms1152008N1; no alternativebaud scanning.
Recovery proves existingapplication communicates after reset, not source/firmwarebug
rootcause. Initialboot-line/USB/UART desynchronization exactcause UNKNOWN; no claim
it is permanently fixed across futureboots. Neither baud/pathconfig change norflash
was needed. Rawbadprefix and validframes preserved; corruptframes never admitted.

## Restore exact existing stack
Ran existing `AGV_NO_ATTACH=1 bash ./start_mapping_tmux.sh ekf_promoted` ONCE oncurrentboot.
It chose V2MUX overlay then latestMCU-startBridge overlay, strictboundarytrue,
OPTIONAL_TELEMETRY. No startupcode change needed thissession. No whole-stack restart
cycle. Bridgefirstopen had transient checksum-mismatch burst but wenthealthy and
passedodomgate WITHOUT anotherBridge retry. No startupwarnings hidden or countersreset.
FreshR1/core telemetry, STOPACK 20.79ms, pendingfalse/owner_faultfalse.
OneBridge5757USB0; MUX4299/adapter4300; C16275USB1; EKF6098; SLAM6956.
Owners are CURRENTboot-only; inspect before any laterreplacement.
ExactlyoneMUXpublishercmd_vel + oneBridge subscriber. ARMfalse, output00/PWM00,
sourceNONE/no manualsession/approvalissued. API MAPPING/ROSreadytrue, existingPIN kept.
Odom/EKF~20Hz; scan/filter~10Hz; IMU~19Hz; map185x155/resolution.05actualOccupancyGrid.
ThreeTFedgesOK; BridgeTFfalse, EKFodomTF and SLAMmapTF owners. NoNav2/AMCL/Goal.
Launcher finalpassivepreflightPASS; no historicpytest/build/calibration/physicaltest.
Nativepreflightstationarytelemetry is NOTphysicalmotion/STOPund erload acceptance.
No map saved/overwritten, no changefirmware/PWM/CPR/GPIO/encoder/sonar/UI/geometry.
RootlatestDEADMANinputpatch retained, no teleop launched byCodex.

Evidence: result.json, artifact_checks.json, serial_settings.json,
application_reset_capture.jsonl/summary.json (FIRST unsuccessful), reset_second_raw.bin/
reset_second_decoded.json (SECOND successful), cold_start.log, readonly_probe.json,
api_before/core_recovered/final.json, USB/process/Bridge pane evidence. Generaldaily
doccheck notfullPASS, scopedP0 recovery per user. No fake receipt or physicalPASS.

Operator can now open (Codex did not execute):
```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.15
```
Hardware/softwareunchanged rollback notneeded. Motion/actualSTOPperformance/mapaccuracy
still operatorverification; no existinginterlock bypassed. Newreceipts usecurrentcontext.
