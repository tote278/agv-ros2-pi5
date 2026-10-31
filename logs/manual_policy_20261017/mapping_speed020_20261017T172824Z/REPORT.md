# TOTET mapping +0.20m/s — BLOCKED AT FIRMWARE MAPPING SATURATION

Software-only analysis. No source/config/policy/firmware modification, restart,
serial access, receipt/source selection/ARM/nonzero, new tests or build. All prior
source edits retained, pending0.05 staging unchanged. Not claiming daily fullaudit.

## Current truth (17Oct UTC; do not reuse approval/context as future evidence)
Runtime INITIAL_TRIAL implementation cap |v|0.03/|w|0.05; current receipt NOT
ACCEPTED, ARM=false, no source, zero output. Motion denied with
MANUAL_APPROVAL_OR_TRANSPORT_PENDING. It is not evidence of insufficient torque.
Disk/staging0.05 update remains pending deployment with19targetedPASS/buildPASS.
No0.20 software/runtime/physical PASS claimed.

## Effective limits and hypothetical requested change (NOT APPLIED)
| Layer | Current implementation | 0.20 request / disposition |
|---|---|---|
| safe_keyboard_teleop CLI | --linear<=0.10; reverse min(linear,0.08); angular<=0.30 | would need forward0.20; preserve reverse; NOT MODIFIED |
| LeaseMux.ingest | [-0.08,+0.10], abs angular<=0.30 | would need +0.20 only; NOT MODIFIED |
| MUX protocol.decode_input | [-0.08,+0.10], abs angular<=0.30 | would need +0.20 only; NOT MODIFIED |
| MUX INITIAL_TRIAL metadata | RAM |v|0.03, |w|0.05; disk staged |v|0.05, |w|0.05 | would need signed asymmetric bounds to preserve reverse; NOT MODIFIED |
| Bridge USB final output | clamps [-0.08,+0.10], angular±0.30 | would need +0.20 only; NOT MODIFIED |
| INITIAL_TRIAL verifier/Bridge | signed exact limits and absolute bound, RAM0.03/disk0.05 | source currently uses symmetric trial bound; reverse must NOT become-0.20; NOT MODIFIED |
| Official issuer | imports verifier limits; HMAC/KEYBOARD/TTL<=60 | fresh receipt/context would be mandatory; NOT ISSUED |
| Legacy CmdVelUART | [-0.08,+0.10], angular±0.30; USB overrides send_command | not active R1 output; do not broaden unused legacy path |
| UART R1 | SI decimal CMD with checksum/sequence/PWM | encoding0.20 not the bottleneck; no frame sent |
| Firmware CMD parser | abs linear<=0.60, angular<=5.0 |0.20 accepted numerically, NOT a0.20m/s physical speed guarantee |
| Firmware mapping motor path | constrain(targetLinear/0.10,-1,+1); open-loop PWM110..mappingPwm(default120,hard140),1kHz | HARD normalized saturation at0.10 input;0.20 straight produces same output as0.10; BLOCKED |

## Exact firmware evidence / call path
Uploaded app image SHA3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d,
296400bytes. Existing12Oct flash_write.log confirms app0x10000/hash verified;
candidate source and binary hashes match CANDIDATE_SHA256.txt, no flash/readback.
This proves historical uploaded artifact/source link; current physical continuity
is still an operator review, not a fresh running-binary attestation.

candidate/esp32_robot/robot_config.h:37 MAPPING_MAX_LINEAR_MPS=0.10.
esp32_robot.ino:286 parser accepts up to MAX_LINEAR_MPS=0.60, then assigns
 targetLinear at296. updateMotorControl at215–234 normalizes/clamps and directly
uses mappingPwmForWheel; it explicitly says mapping is open-loop. pidOutput exists
but is not called in this path. For angular=0 both wheels have normalized1.0 for
commandlinear0.10 and0.20, so both produce same signed mappingPwm. No motor motion
was used to establish this algebraic result.0.10 is NOT an attested physical speed
ceiling, and reporting actual velocity0.20 from the command would be false.

## Feasibility and STOP risk
Nominal170RPM with radius0.034 gives geometric no-load speed~0.605m/s;0.20 needs
~56.17wheelRPM. This is kinematics, not proof of torque/load/control capability.
Current mapping PWM is open-loop with no acceleration slew limiter demonstrated
in keyboard→MUX→Bridge→mapping motor path; don't infer acceleration/deceleration
from nominal RPM or issue a large step before physical acceptance.
At actual0.20m/s,0.25s inputdeadman corresponds to0.05m travel;0.30s lease0.06m;
0.50s firmware/Bridge timeout0.10m, plus scheduling/transport and mechanical braking.
These are separate hypothetical trigger intervals, NOT additive measured stopping
bounds. Firmware checks every20ms, ROS/Linux jitter not bounded in these receipts.
The63.45ms ACK was measured while stationary; it is not loaded stopping distance.
Braking/deceleration/floor/load/actual speed/physical cutoff acceptance UNKNOWN.
For actual0.20 the area must exceed total validated stopping envelope and operator
reaction, not merely a nominal10–20cm travel target. No collision protection is
claimed from ultrasonicOPTIONAL or Nav2 costmap during manualSLAM.

## Acceptance / test / build status
- Historical upload/source/binary hashes: MATCH (artifact integrity verification).
- Prior0.05 source matches19-targeted-test/buildreceipt: REUSED_PASS; no rerun.
- New0.20 host/firmware capability: BLOCKED by known mapping saturation.
- Software0.20 tests/build: NOT_RUN (no code change; do not generate fake PASS).
- DEPLOYED0.20=false; MOTION_APPROVED=false; PHYSICAL_TEST_PASS=UNKNOWN/NOT_TESTED.
- STOP/watchdog/deadman/lease/HMAC/TTL/current binding/ARM retained unchanged.

## Files / next decision / command / rollback
Only new report/evidence and checkpoint append; no production code/config edits.
Per operator's explicit instruction, STOP at firmware blocker; no host-only change
that pretends0.20 is calibrated SI. Removing the host0.10 clamp cannot overcome
mapping normalization, and changing PWM/firmware is outside this task's permission.
Any future firmware/speed-control change needs separate approval and physical
speed/stop acceptance; no encoder work or alternative controller started here.
There is no valid0.20 teleop command for the present stack. The desired future
CLI would be ./tools/manual_teleop.sh --linear 0.20 --angular 0.05, but it currently fails CLI and has NOT been authorized.
Do not use direct Twist/UART to bypass these limits. Current runtime remains
MOTION_NO_GO; existing conditional0.03/0.05 instructions do not approve0.20.
No runtime rollback necessary: nothing deployed or changed. Existing pending0.05
backup/staging remains intact; do not restore entire workspace or erase evidence.
