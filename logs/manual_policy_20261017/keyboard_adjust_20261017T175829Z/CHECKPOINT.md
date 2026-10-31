# Keyboard adjustable speed — 2026-10-17T18:03:16.755885+00:00

OFFLINE_KEYBOARD_PASS / NOT_FLASHED / NOT_DEPLOYED / ARMfalse / MOTION_NO_GO.
Only3production files changed: tools/safe_keyboard_teleop.py, existing MUXclient.py
and node.py. New focused testfile tools/tests/test_keyboard_adjustable_speed.py.
No Bridge/firmware/sourcepolicy/PWM/encoder/sensors/API/PIN/map modifications.

## Behavior and reused historical controls
Stock9Oct terminal history has w/x linear speed ±10%; safe custom history had no
speed key. Restored w/x intent and added +/= and - with requested fixed0.02m/s
steps. Same movement keys i/,/j/l/u/o/m/., k/Space prioritySTOP, Ctrl+C STOP/exit,
250ms deadman/20Hz input/lease remain. No stockdirectTwist publisher restored.
Starts selectedmin(0.03,CLImax) even --linear0.20; maxarg is a limit, not initial
command. Can adjust down to0.00; changing speed clears motion key and never emits
motion itself. Holdingi does not increase speed. STOP/disarm/newauthority/restart/
active deadman timeout reset selectedspeed to0.03 and clear oldcommand. After
motion-ready authority is lost, keyboardSTOP/exits; no automatic retry/resume.
Rotation selected0.05 with givenCLI; backward default0.03 fornew highforward mode.
Newfooter shows chosen/max, grantcap, chosenrotation, ARM, lease, profile and
STOP=ZERO/NONZERO/UNKNOWN from MUX OUTPUT (not a physical stop attestation).

## Real gap fixed beyond keyboard
Prior35tests covered codec→MUX→fakeBridge but not production LeaseInput.send;
it still hard-denied >0.10. New regression reproduces that missing client hop.
Client now allows0.20 ONLY fresh SELECTED KEYBOARD, armed+healthy, exact authorized
MAPPING_020_V1 limitsmetadata; missing/malformed/stale profile cannot expand bounds.
MUX adds its actual Bridge-reviewed profile/effectivecaps/authorization to existing
/command/status, no new publisher/topic/node. Unauthorized status advertiseszero
caps; keyboard clamps chosencommand to signedcaps. Legacy status without newfields
keeps client0.10 cap, and keyboard conservatively limits unknownbounds to0.03.
Legacy-interlock status format remains unchanged. Same signedreceipt/ARM policy;
telemetry is not new authority and cannot bypass Bridge/MUX guards.

## Tests and artifacts
20new targetedPASS0.64s in green_verified.log; RED13FAIL/6PASS and separate1legacy
status regression retained. No35+5historicalsuite rerun/native rebuild/firmwarebuild.
Only changed MUX buildPASS3.60s mux_build_final.log; Bridge artifact reused. Syntax
and stagedimports/artifactSHA checksPASS. Appbin remains296912bytes/SHA
01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe.
Full sourceSHA/diff/backup/combined_source_manifest.json in this directory.
Runtime before/after: oldBridge/MUX context+generation unchanged, ARMfalse/zero,
no manualapproval/source; no service restart, no serial access or realcommand.

## Deployment delta — NOT EXECUTED, requires separate operator agreement
Continue source020_20261017T173737Z/DEPLOYMENT_PLAN_NOT_EXECUTED.md for verified
application-onlyflash0x10000, exactowners, STOP/protectedstack and rollback. Latest
prompt requires separate flash AND hostdeploy approval plus current motorOFF/
disarmed/STOP/cutoffready. Do not infer physical power from ROS; no repeatpower
questions during software work. This is the remaining deployment boundary.
Reuse existing firmware, no rebuild. Future host environment after approved owner
release must include latest MUX overlay on top of previous Bridge staging:

```bash
source ./agv_env.sh
source logs/manual_policy_20261017/source020_20261017T173737Z/install/setup.bash
source logs/manual_policy_20261017/keyboard_adjust_20261017T175829Z/install/setup.bash
```

Then start exactly one MUX and one Bridge using existing launchargs/key/USB0/
strictboundary/TFfalse/OPTIONAL; preserveAPI/EKF/SLAM/C1/TF/PIN/maps. Verifynewprefix,
actualcontext/STOPACK/zero, solecmdvel, profile readiness. No receipt/source/ARM/
nonzero automatically. Newprofile remains PENDING until actual approvedreview and
freshsignedreceipt; MAPPING_020_V1 source support is not an activeprofile grant.
Rollback overlays share source: preserve/restore these3files as well as the previous
plan's exactold0.03 host sources and known oldapp3acf...06f0d7d if firmwarechanged.
No automatic rollbackflash, no wholeworkspace restore, preserve allhistory.

## Operator command AFTER deployment + valid approval + operatorARM
```bash
cd ~/robot_ws
source /opt/ros/jazzy/setup.bash
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05
```
Starts0.03; +/= orw raise0.02; - orx lower0.02; ihold moveschosen, k/SpaceSTOP,
Ctrl+C STOPexit. Not an instruction to run before deployment/physical acceptance.
No claim of actual0.20physicalspeed or loadedSTOP; those remain UNVERIFIED.

Next singleaction: totet confirms motorOFF/disarmed/physicalSTOP+cutoffready and
separately approves application-only flash+correctowner hostdeploy. No automatic
signature, ARM, nonzero or Nav2goal is included.
