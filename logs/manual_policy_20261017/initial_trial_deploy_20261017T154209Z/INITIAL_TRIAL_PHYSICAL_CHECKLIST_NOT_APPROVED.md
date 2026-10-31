# INITIAL_TRIAL — runtime deployed, physical review NOT APPROVED

Static deployment PASS. This file is a checklist, not a receipt or motion approval.
MOTOR OFF confirmed by totet in this boot; ARM=false, no source selected, no receipt.
Existing operator key/PIN retained. No new signing key, commissioning or sensor work.

## Already verified / reused; do not repeat
- Staged Bridge/MUX source matches 42 targeted-test/build receipt; new context active.
- Sole /cmd_vel MUX, strict Bridge, OPTIONAL_TELEMETRY, fresh R1 STOP ACK ~63.45ms,
  stationary telemetry, owner_fault=false, core/map/TF live. All actual observed zeros.
- API/EKF/SLAM/C1/staticTF owners unchanged; existing software watchdog/deadman/lease
  tests reused. An idle ACK is not loaded stopping-distance proof.
- Software INITIAL_TRIAL READY, but stage defaults FULL_ACCEPTANCE without a receipt;
  no initial permission is currently accepted. This is expected, not a new blocker.

## Only outstanding operator/identity review
1. Physical STOP and independent motor-power cutoff are functional and reachable.
   State precisely what was actually checked now; if a powered check is needed,
   plan separately with ARM=false/operator control. Do not claim it from ROS ACK.
2. Operator beside robot, controlled clear flat 10–20cm trial area, no uncommanded
   movement; operator alone will hold/release keys, reach STOP/cutoff immediately,
   use max 0.03m/s and 0.05rad/s and stop on abnormal behaviour.
3. Firmware/hardware continuity: reuse current udev/config draft in
   ../reboot_final_20261017T150153Z/hardware_identity_DRAFT_UNREVIEWED.json.
   Operator confirms actual hardware identity/continuity; no encoder/sonar testing.
   Historical actual active readback fa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4
   differs from later candidate 3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d.
   Candidate path: logs/ultrasonic_firmware_prep_20261012_0725/candidate/esp32_robot/build/esp32.esp32.esp32/esp32_robot.ino.bin.
   Candidate bytes/hash are verified disk evidence, NOT proof of current flash.
   Need actual applicable uploader/continuity evidence or named operator confirmation
   linking the running firmware to the artifact; if unknown, leave firmware_sha256 null.
   No flash/reset/second serial reader or arbitrary SHA.

command_loss_stop remains FALSE honestly for the first supervised trial; physical
loaded stopping result is recorded during a separately authorized trial, not here.
No current evidence is silently converted to physical PASS.

## Next official steps after operator physical review (NOT EXECUTED)
- Operator PIN/live-WebSocket selects KEYBOARD while disarmed; Codex does not select
  a source in this deployment. Sample fresh context/source immediately before issue.
- Complete existing review schema using actual approvals and verified FW/HW SHA;
  draft in this directory has approved=false, all physical checks=false, SHA=null.
- Existing issuer validation, separately operator-authorized issue/load, TTL<=60s,
  KEYBOARD only, fixed 0.03/0.05 caps. No auto-renewal or fabricated receipt.
- Verify accepted receipt/new STOP proof; operator alone explicitly ARMs and runs
  ./tools/manual_teleop.sh --linear 0.03 --angular 0.05, never AI keys/nonzero.
- Actual short-motion/deadman/STOP acceptance precedes mapping; save new timestamp map
  only after operator approval, no Nav2. Expiry/reconnect/fault revokes; no auto-resume.
