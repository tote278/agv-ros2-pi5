# TOTET mapping020 — source-only patch, 2026-10-17T17:46:49.289351+00:00

**SOURCE_PATCH_PASS / OFFLINE_TEST_PASS. FIRMWARE_FLASHED=false;
RUNTIME_DEPLOYED=false; MOTION_APPROVED=false; PHYSICAL_SPEED_UNVERIFIED;
STOP_UNDER_LOAD_PASS=NOT_TESTED. MOTOROFF under operator rule, ARMfalse.**

## Root cause, what changed, what is still unknown
Old mapping normalized independently v/0.10 and w/0.30 then added/subtracted;
command0.10 and0.20 straight saturated tosame PWM. Raw UARTmax0.60 was only parser
acceptance. Historical12Oct app3acf...06f0d7d uploader/sourceSHA linked and retained.

Candidate uses vL=v-w*b/2, vR=v+w*b/2, b=0.218m, ratio-preserving wheel command
saturation atabs0.20. Normalize wheel COMMANDS by0.20 into existing affine bounded
open-loop PWM110..mappingPwm(default120/max140). For straight0.10→115 and0.20→120
atdefault (settled). This is a duty command distinction, not velocity calibration.
Duty rise above110 limited20units/s; reduction/STOP not ramped, change of direction
requires100ms zero. Starting0→110 jump remains and does NOT certify acceleration.
Valid out-of-envelope CMD stops immediately; watchdog500ms/control20ms retained.
Kinematic geometry, pinout, PWM1kHz, hardwarebounds, UART R1 frame, CPR and all
encoder routines/sonar/BNO055 unchanged. No PID/closed-loop enabled or encoder audit.

A170RPM wheel with radius0.034 gives theoretical0.605m/s unloaded;0.20 requires
about56.17RPM. No applicable measured ground distance/time at these PWM settings
exists in the evidence reviewed. Maximum duty is unchanged, so no claim of greater
physical top speed or adequate torque under load. Replacing only denominator would
rescale duty and not fix geometry/reversal/rise/bounds; hence this candidate is more
than a constant change, but actual mapping remains open-loop and uncalibrated.

## Interfaces/limits: old, source proposal, active runtime
| Layer | Source preparation | Active runtime |
|---|---|---|
| Keyboard | CLI up to+0.20, original global reversecap0.08; forward>0.10 defaults reverse0.03; normal defaults unchanged | not automatically started |
| MUX core/protocol | outer [-0.08,+0.20], ±0.30; node still enforces signedprofile/defaultlegacy bounds | old process/fingerprint preserved |
| Bridge USB | +0.20 only with valid MAPPING_020_V1 receipt, default forward0.10 unchanged | initial branch cap0.03, no grant |
| Existing INITIAL_TRIAL | default pending-source0.05/±0.05 preserved, TTL60 |0.03 implementation, no accepted receipt |
| New signed proposal | KEYBOARD only, +0.20/-0.03/±0.05; INITIAL60s or explicit FULL300s with actual completedstop | not selected/signed/loaded |
| Existing FULL no profile | outer+0.10/-0.08/±0.30 retained | no grant |
| Firmware candidate | command +0.20/-0.08/±0.30 outer bounds, signedhost stricter; PWMmax140/default120 | old12Oct binary not reflashed |

Proposal uses existing MANUAL_SUPERVISED scope and signed command_profile field,
no controller/authority framework/node. HMAC, physicalchecks, boot/source/connection
binding, expiry/revoke, deadman/lease/STOP stay. FULL_ACCEPTANCE+proposal still needs
actual command_loss_stoptrue, no auto-upgrade. Missing/wrong approval cannot open
new bounds; old receipts cannot be relabeled. Newreview is explicitly NOT_APPROVED.
Global codec accepting0.20 does not let legacy FULL or initial receipts publish0.20;
MUX checks before output, Bridge independently applies profile gate before UART.
No API/PIN/UI/SLAM/EKF/TF/Nav2 modifications; exactly one /cmd_vel MUX retained.

## Actual changed files
Host production7:
- tools/safe_keyboard_teleop.py (CLI/forward-specific reverse default, original lease)
- tools/commissioning_operator_approval.py (explicit proposed profile, same issuer)
- src/totet_command_arbiter/totet_command_arbiter/core.py + protocol.py (outerbounds)
- src/totet_command_arbiter/totet_command_arbiter/node.py (profile/effectivebounds)
- src/pi_esp32_bridge/pi_esp32_bridge/commissioning_authorization.py (signedprofile)
- src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py (independent profileboundary)
Firmware separately versioned at firmware_candidates/totet_mapping020/esp32_robot/:
modified esp32_robot.ino + robot_config.h; added mapping_drive.h. Copied sonar/BNO055
headers byte-identical to baseline. Historical source/bins untouched.
New tools/tests/test_mapping020_proposal.py + firmware_mapping020.cpp and README.
No robot.yaml/legacy UART/defaultsourceflag or hardware calibration changes.

## Verification and evidence
Evidence logs/manual_policy_20261017/source020_20261017T173737Z/:
- red.log:17FAIL/12PASS before patch (new behavior absent).
- green_verified_final.log:35 new pytest casesPASS; includes native firmware's
  12motor/PWM/geometry/STOP/watchdog/reversal groups inside one pytestcase, not
  12extra pytestcount. Fake serial/GPIO only, no real ROS command publishers.
- legacy_compat_final.log:5selected compatible old-policy casesPASS/45deselected;
  justified because verifier/issuer/Bridge changed, no full oldsuite rerun.
- firmware_build.log: ESP32 core3.3.12/esp32:esp32:esp32 compilePASS,296771program
  bytes/23360globalRAMbytes; actual appimage296912bytes, SHA
  01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe. Partitionbinary matches baseline.
- host_build_final.log: only Bridge+MUX stagedbuild; syntax/import receipt separate.
- runtime_before/after.json + runtime_cmd_vel_unchanged.txt: current boot/context/
  generation unchanged, ARMfalse, no approval/source, outputzero/soleMUX, same
  API984/MUX14058/adapter14059/Bridge14228/EKF6641/C16837/SLAM7646 owners present.
- before_sha.json/backup/after_sha.json/changes.diff/artifact_manifest.json.
No live zero-command injection, serial access, ARM, signature issuance or flash.
No loadedstop/motor torque/speed/runtime0.20 result claimed from these tests.

## STOP/physical acceptance and limits
At actual0.20m/s, deadman0.25s→0.05m, lease0.30s→0.06m, firmwaretimeout0.50s→0.10m
before extra transport/scheduling/braking; these are separate example delays, not
measured/additive guaranteed bounds. Current idleACK63.45ms proves no stopping
distance. Actual deceleration, stopping envelope, mechanical reversal and highest
safephysicalspeed remain UNKNOWN. A100ms electricalzero is not stationary proof.
MinimumPWM110 may cause actual speed above/below label; require controlled clear
area, functional cutoff/STOP, supervision, progressive lower commands before0.20,
video/floor distance/time speed measurement and actual loadedstop acceptance.
UltrasonicOPTIONAL is not collision certification; no Nav2costmap protectionclaim.

## Deployment / rollback / exact future command
Full unexecuted compile/app-onlyflash/hostreload/issuer/receipt/rollback sequence:
logs/manual_policy_20261017/source020_20261017T173737Z/DEPLOYMENT_PLAN_NOT_EXECUTED.md. User must separately approve flash/hostdeploy;
no candidate becomes active by this report. Preserve new/currentcontext, no oldgrant.
After successful physical checks/new signedprofile receipt/operatorARM only:
`bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05`.
No runtime rollback needed now: none deployed. Plan contains exact0.03 rollback
sources (taskbackup is pending0.05, not previous loaded0.03), preserved3acfapplication,
owner-only reload and no data/map deletion. No Nav2/Goal or autonomous movement.

## Context audit limitation
52path inventory includes large historical/backup Markdown, exact paragraph
inventory saved. Latest operational checkpoints and relevant source reviewed;
full historical/daily Markdown read receipt NOT_COMPLETED, no hash-only ACK/PASS.
This report does not claim the full project context audit completed or physical
checks verified. Old historical documents never override current source/runtime.

Stop boundary: SOURCE-ONLY COMPLETE, waiting operator review/flash/deploy approval.
