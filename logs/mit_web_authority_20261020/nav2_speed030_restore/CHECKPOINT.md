# NAV2 speed restore — 2026-10-20, read-only runtime verification 19:31 UTC

## Result: NOT COMPLETE / physical authorization BLOCKED
No production edits, reloads, firmware builds/flashes, ARM, nonzero, Goal, approval issuance or latch resets. Only inactive candidates, CPU-only probes and reports added here. Source SHA matches deployed backend. Sole UART owner PID57125 observed; resolve PID anew before future operations.

Baseline11/10 comparison already recorded in ../nav2_restore_working_baseline/OLD_NEW.md and ../nav2_final_recovery/: two raw controller/BT Goal successes 13:40:53 and13:55:42 UTC. This proves historical action success, not independent odometry accuracy or stopping distance. No legacy launcher restored.

## New hard speed blocker
firmware_candidates/totet_mapping020/esp32_robot/robot_config.h:38 caps forward command at .20. mapping_drive.h:6-9 rejects .25/.30. esp32_robot.ino:219 and283 enforce rejection/STOP. Existing flashed application SHA01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe verified against binary and successful17Oct deployment_result.json; source headers match build source manifest. This is provenance, not new flash readback.
ROBOT_PARAMETERS.md legacy MAX_LINEAR=.60 is outer UART envelope, NOT the active MAPPING020 motor command cap. Existing geometry/CPR reused, not recalculated. RPM and mass do not prove physical velocity or safe stopping.
MUX protocol.py:76 and core also cap .20; Bridge cmd_vel_usb.py:582 caps .20; existing signed NAV profiles only .10/.20. No host-only upgrade can satisfy .25/.30 with frozen firmware. No unsupported signed profile registered, no receipt silently upgraded.

## Prepared, NOT DEPLOYABLE
candidates/nav2_025_INACTIVE.yaml and nav2_030_INACTIVE.yaml change exactly three forward parameter leaves (DWB max_vel_x/max_speed_xy, smoother max_velocity[0]). All acceleration, angular/reverse, costmap, footprint, obstacle, gains and timing parameters preserved semantically. Candidate filenames are NOT signed profiles. Never load them while current MCU/MUX/Bridge limits apply. .30 also requires actual .25 acceptance; neither accepted.

## Current runtime
API ros_ready=true/mock=false; NAVIGATION, AMCL LOCALIZED, eight lifecycle active, accepted map10/10; TF available, scan~10Hz, odom~20Hz (not accuracy evidence). Live controller/smoother max forward .10; angular .30; angular acceleration .50 rad/s², deceleration -.60. One MUX /cmd_vel publisher, Bridge subscriber; one API /command/control publisher. MUX STOPPED, no source/lease, ARMfalse, outputZERO. Idle STOP status is not fresh admission ACK; no claim of fresh STOP proof in this turn. Receipt NOT ISSUED, source NONE, physical Goal NOT VERIFIED.

## Authorization
Already-deployed backend consolidation preserved: default NAV010, exact SHA reuse of map/cutoff facts, duplicate display gate removed while actual guards remain. No new backend bug proved here. commissioning_operator_approval.py:139 correctly requires missing odometry_validated, stop_under_load_verified, costmap_obstacle_verified, supervised_navigation_trial. Independent distance/yaw, loaded stopping/clearance, obstacle/costmap correlation and current supervised trial confirmation remain missing. Two historical action results and idle UART ACK do not supply those measurements. Existing nav2_acceptance/CHECKLIST.md, MEASUREMENTS.csv and capture.sh remain the single acceptance workflow; no new checklist or scope.

## Verification
artifact_verification.json: original firmware sources/binary SHA match historical flash artifact, candidate diff limited to three leaves.
speed_probe.log: CPU-only native helper accepts0/.10/.20, rejects.25/.30; duty STOP zero. This is NOT ESP32 rebuild or motor test.
protocol_test.log: actual Python decoder rejects unsupported speed and stale frames; registered NAV caps unchanged.
live_parameters_topology.json/runtime_readonly.json: fresh read-only ROS/API evidence. Earlier14 backend fake tests not repeated because SHA unchanged. No real PIN session used; REAL_PIN_NOT_VERIFIED.

Next operator action for baseline .10: supply the outstanding physical observations using the existing nav2_acceptance workflow. Do not ARM NAV2 without valid receipt/current STOP proof. .25/.30 cannot be activated within the current prohibition on firmware change, even after acceptance; candidates stay inactive.
