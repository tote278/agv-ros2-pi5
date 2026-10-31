# MANUAL_SUPERVISED — official operator procedure, NOT EXECUTED

Provisioning DONE with official --init-key (totet authorized), operator.key0600,
parent0700, distinct from MUX key. No secret in logs. No runtime restart required:
Bridge loads operator key on explicit /robot/authorize_motion only.

Review input: review_DRAFT_NOT_APPROVED.json in this directory. Keep missing
checks false, provenance UNVERIFIED and approvedfalse until actual review.
- physical_cutoff: operator already reported checked in this session.
- command_loss_stop: actual motor command-loss stop evidence, not just fake serial
  or static ACK. Existing valid historical proof may be reused if firmware,
  transport/watchdog and command path continuity is established. Do not invent
  acceptance or demand all old tests every reboot.
- supervised_trial: operator accepts the current controlled trial conditions and
  direct supervision/cutoff access; it does not mean a completed mapping trial.
- firmware_sha256: actual applicable firmware identity with continuity evidence;
  12Oct flashed readback fa720... and later candidate3acf... are different artifacts.
  A matching disk candidate alone does not prove the current flashed binary.
- hardware_sha256: actual reviewed hardware identity/evidence manifest hash, not
  ultrasonic GPIO/geometry commissioning. Reuse an unchanged real manifest if valid.

No manual scope requires UST/sonar age/all3channels, sonar commission token,
--artifacts-root or current-boot ROM readback. No new such gate is introduced.
Verifier checks signed declarations/SHA format; it cannot attest physical truth.

Only AFTER real evidence review and named approval, set the official schema:
provenance LIVE_RECORDED_PHYSICAL; operator approvedtrue, current motorOFF/ARMfalse
confirmations, scopeMANUAL_SUPERVISED and fresh reviewed_at_unix; exact real hashes;
all3physicalchecks truthfully true; allowed_sources=[KEYBOARD] for this operation.
Source is currently STOPPED/no lease. Operator must choose KEYBOARD with actual
PIN/live authenticated WS, disarmed, BEFORE the final context/signing check.

Immediately before signing (not the historical context_snapshot file):
GET http://127.0.0.1:8765/api/v1/status
Require modeMAPPING, control.armedfalse, command_mux.phaseSELECTED and
active_sourceKEYBOARD, sole graph clean/outputzero; robot_safety.freshtrue,
strict boundary/no active fault, STOP ACK and actual stationary proof.
Export ONLY robot_safety.status.context as current_context.json; match all4
binding IDs to approved review. If source/epoch changes, stop and refresh review;
do not silently broaden allowed_sources to WEB or NAV2.

Run existing official validation, without signing:
python3 tools/commissioning_operator_approval.py --scope MANUAL_SUPERVISED --review APPROVED_REVIEW.json --context CURRENT_CONTEXT.json

After validation and operator signing authorization:
python3 tools/commissioning_operator_approval.py --issue --scope MANUAL_SUPERVISED --review APPROVED_REVIEW.json --context CURRENT_CONTEXT.json --key /home/nhomtote/.config/totet/ultrasonic_commissioning/operator.key --output /home/nhomtote/.config/totet/ultrasonic_commissioning/motion_approval.json --operator-name totet --operator-approval-confirmed

Issuer uses O_EXCL: never overwrite historical receipts. TTL300s max; signing
consumes no ROS permission itself. Recheck source/current context, then explicit
operator-authorized official activation:
ros2 service call /robot/authorize_motion std_srvs/srv/Trigger '{}'
Confirm success, approval scope/source/expiry/current binding, new STOP ACK and
stationary. Acceptance never ARMs or moves the robot. If rejected, keep NO_GO.

Operator alone decides ARM via existing UI, then Keyboard at agv-map-ekf:10
(linear0.03/angular0.05) and physical trial, under separate real motion approval.
No automatic ARM/nonzero/Goal in this runbook. Unknown acceptance is not solved
by signing true flags; if motor tests themselves are missing, obtain an explicit
operator decision for their safe acceptance, not an unrestricted receipt.
