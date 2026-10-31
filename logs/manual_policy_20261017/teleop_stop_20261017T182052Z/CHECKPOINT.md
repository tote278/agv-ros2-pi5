# Safe keyboard STOP diagnostics — 2026-10-17

STATUS: HOST_DIAGNOSTIC_PATCH_PASS / MOTION_NO_GO. No firmware, ROS package,
Bridge/MUX/API configuration, encoder, ultrasonic or control policy changes.
No restart/build/flash, serial access, receipt, source selection, ARM or nonzero.

## Confirmed cause and limits of evidence
Current /cmd_vel: sole /totet_command_arbiter publisher, sole /cmd_vel_usb
subscriber; /command/status and both raw telemetry input publishers have compatible
RELIABLE/VOLATILE QoS. Core telemetry fresh, transport owner_fault=false.
A read-only ROS receive probe created NO command/input/STOP publishers and received three exact
Bridge warnings matching the EXISTING keyboard fault latch:
`Encoder counter discontinuity detected ... resetting baseline without changing pose`.
This independently reproduces a sufficient condition for keyboard STOP; the original
operator terminal trace did not retain a per-condition reason. Counter origin and
physical wheel state are NOT investigated or inferred: ENCODER_DEFERRED_NOT_VERIFIED.
No claim that the warning proves actual movement or a particular encoder defect.
Probe header overstates "NO publishers/services": standard rclpy Node creates
/parameter_events and parameter services; rosout was disabled. No command publishers
or service calls, serial access or control requests were created by the probe.

Old one-callback cadence: 160 samples, zero input-age >=0.4s, zero status stale/
rejected samples. Bounded-drain comparison also fresh. Thus no proven callback
starvation regression here; executor, QoS and freshness thresholds left unchanged.
DDS discovery/duplicate-owner/telemetry-timeout were not observed in this capture;
new diagnostics report those conditions separately if they occur later.

The generic old STOP sentence concealed which gate failed. Existing latch and
all existing boolean gates retained; new health_issue() reports exact reason and
original message. Footer displays NOT_GRANTED/MANUAL_APPROVAL_PENDING instead
of treating no signed profile as an unknown sensor fault. Source selection/disarm/
lease/deadman/speed keys/priority STOP/final zero packets unchanged.

## Changes / test evidence
Production: tools/safe_keyboard_teleop.py ONLY.
New tests: tools/tests/test_keyboard_stop_diagnostics.py (diagnostics and generic
transport/freshness/owner/authorization cases; no encoder counter/calibration tests).
RED 11 failed -> GREEN 11 passed in0.60s. AST syntax PASS. No old suite rerun.
Backup keyboard.before.py, before_sha.json, after_sha.json, keyboard.patch,
red.log, green.log, receive_probe.py/json, graph/QoS and API snapshots alongside.
Script is read directly by existing manual_teleop.sh, so no package build/reload.

## Latest runtime / approval
commands_enabled=true; ARM=false; MUX STOPPED/sourceNONE/output[0,0]/graph_errors[].
STOP ACK exists, last transaction22.40ms; pendingSTOP=false. This historical ACK
is NOT physical loaded stopping evidence or a new approval-ready proof.
stationary_verified=false; API UART_STOP_PROOF and ZERO_TELEMETRY fail currently.
Fresh /odom and scan_filtered and all TF edges remain available; map age1.10s.
Context unchanged between this task's snapshots; live processes not replaced.
operator.key exists32bytes/0600; motion_approval.json ABSENT; manual authorizedfalse.
Loaded MAPPING_020_V1 support is not a grant. Installed firmware verified by existing
mapping020_deploy_20261017T180602Z flash receipt, reused without readback/reflash.

## Exact completion path / operator boundary
Reopen the same foreground command to see precise refusal/STOP reason:
`bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05`.
This is not motion authorization; current fault latch / stationary gate still block
safe trial. Do not repeatedly restart teleop to clear or mask a recurring fault.
Totet must decide treatment of the existing deferred fault; Codex does not audit it
or remove its interlock. No receipt can cure a failing physical/telemetry STOP proof.

When actual STOP/stationary proof and operator physical checks are valid: authenticate
with unchanged Web PIN/live heartbeat, select KEYBOARD using STOP-before mechanism,
obtain fresh boot/source/epoch/connection, approve an actual review based on existing
firmware flash+hardware evidence. Use the EXISTING issuer, scope MANUAL_SUPERVISED,
acceptance INITIAL_TRIAL, command-profile MAPPING_020_V1, KEYBOARD only, TTL<=60s,
physical_cutoff/supervised_trial confirmed; command_loss_stop=false truthfully.
Official CLI/template: source020_20261017T173737Z/DEPLOYMENT_PLAN_NOT_EXECUTED.md,
review_MAPPING_020_V1_NOT_APPROVED.json remains DRAFT, not valid approval.
Only then operator-authorized signing and /robot/authorize_motion may be performed;
operator alone ARM/nonzero. No commands for those actions executed this task.

Rollback this patch only: restore tools/safe_keyboard_teleop.py from keyboard.before.py
when no keyboard process is active; keep tests and evidence/history. No firmware,
overlay, service or whole-workspace rollback needed.
