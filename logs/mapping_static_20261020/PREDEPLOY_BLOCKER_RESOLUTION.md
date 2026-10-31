# STOP handshake / MUX health — read-only conclusion 2026-10-20

Status: NOT_READY_FOR_DEPLOY. No new STOP, source edit, latch reset, authorization, reload or test rerun performed. Snapshot: blocker_readonly.json. MOTOR OFF per operator; API ROSready/MAPPING, MUX STOPPED/disarmed/source=null/lease=null/output00, graph_errors=[], corefresh, R1, stop_confirmation_pending=false. Approval unauthorized, motion_permitted=false, reason UART_ERR: TOO_LONG.

## 1. Exact health predicate
Active MUX source: logs/manual_policy_20261018/teleop_session_150604Z/src/totet_command_arbiter/totet_command_arbiter/node.py:102-145 (resolved from running overlay).
OPTIONAL_TELEMETRY branch: health is motion eligibility, NOT transport-only health. Required but false here:
- source must WEB/KEYBOARD; actual source and pending null.
- authority_context must match boot/source/epoch/connection. It is cleared by revoke and only established by select; no selection exists now.
- approval.authorized must true; actual false.
- allowed_sources length≥1 and include source; actual [].
- motion_permitted must true; actual false.
Other observations pass: guard age about.088s≤.5, key_available=true, corefresh=true, strict boundary=true/owner_fault=false, R1, pendingACK=false, graph_errors=[]. No need to grant authority to make an idle predeploy check green. Existing unauthorized idle healthy=false is expected.
core.py:36-42 preserves the last STOP reason; node.tick does not replace it when graph recovers in STOPPED phase. Thus `Command graph ownership invalid` is retained historical reason, not current graph_errors. Do not change predicate or clear diagnostic solely for PASS. UART_ERR: TOO_LONG is separate retained Bridge revocation reason, not evidence of currently stale UART; do not erase it.

## 2. ACK freshness — correction of prior report
Bridge cmd_vel_usb.py:401-415 manual_stop_transport_ready ALSO requires now-ack≤5sec, fresh TEL≤.5sec, MCU STOP, PWM00, no latest nonzero, valid soleMUX boundary, pendingACKfalse and sent≤ack≤now. Therefore prior wording that five seconds is only a predeploy-script rule was incomplete. It is a host runtime manual-start rule as well, NOT an R1 wire-protocol TTL. MUX core.py:104-106 separately requires a STOP ACK newer than source switch_at. No timeout changes proposed.
Last snapshot ACK1981.159088878 follows sent1981.120070466 (39.018ms), but age far exceeds5sec. Successful past ACK plus fresh stopped telemetry is not a new handshake.

## 3. Existing safe STOP path — no code patch required
Existing std_msgs/Bool /command/stop subscriber node.py:68,154-155 → revoke('Priority STOP') → core.stop + authority_context=None + generation rotate + zero(). ONLY existing MUX publishes /cmd_vel. Bridge cmd_vel_usb.py:360 validates sole owner then cmd_vel_uart.py:273-283 accepts zero and sends R1 CMD(sequence,0,0,mappingPWM). send_command:622-626 records latest sequence/sent timestamp. decode_frame validates R1 checksum; ACK handler:708-720 accepts only matching _stop_ack_sequence with OK/OUTPUT_DISABLED, updates ack timestamp; does NOT release commissioning/latch. Existing API CommandMuxClient.stop→stop_emit uses the same topic. No direct serial or second /cmd_vel publisher is needed.

Concrete next operation, NOT EXECUTED, subject to operator approval:
source ./agv_env.sh
ros2 topic pub --once /command/stop std_msgs/msg/Bool '{data: true}'
This creates a temporary STOP-topic publisher only, not a motion source/controller or /cmd_vel publisher. No receipt/PIN/ARM needed for priority STOP. Alternatively authenticated existing /control/source with source=null invokes API's same MUX stop path, but requires a real PIN session/current command_epoch; do not fabricate either. Do not use /api/v1/stop or agv_stop.sh because the latter directly publishes /cmd_vel. Do not use /robot/revoke_motion merely to refresh ACK because it overwrites revocation reason with OPERATOR_REVOKE.

Before approved STOP: recheck noowner/disarmed/PWM00, snapshot boot, Bridge PID, source SHA, epoch/connection nonce, last_sent and last_ack, MUX generation. After one STOP: verify MUX generation changed (expected), no source/lease, same Bridge PID/context and sole cmdvel owner; sent newer than baseline/request monotonic time and ACK≥new sent, ACK age≤5sec, fresh later MCU telemetry STOPtrue/PWM00; UART reason unchanged, no pending ACK, no new error/context change. Watchdog may emit another zero; use newest matched sent/ACK pair. ZERO acceptance is not immediate MCU watchdog STOP or physical standstill; await actual telemetry, never infer it from ACK alone. If any condition fails, remain blocked, no retry storm.

R1 sequence is16bit, not cryptographic session binding. Status service exposes timestamps/context but not ACK seq. Sequence correlation is verified inside the live Bridge; do not claim API status alone is raw UART proof. Retain current PID+boot+connection and fresh-send baseline; reconnect invalidates this proof, reject and start a new separately authorized check.

## 4. Reload race / deployment boundary
A five-second observation is not a durable certificate. This review and later approval do not carry a fresh ACK across time or Bridge restart. Recheck immediately before approved replacement. During rollout require motor OFF, no client acquisition, capture STOP proof before retiring old owner; fail closed on context/owner change. New Bridge/MUX instance must establish its own STOP/ACK/zero/noowner proof before any authorization. Never reuse pre-reload ACK for new instance. No source change needed for these review conclusions; source diff 0 lines. No impact to Web/Keyboard/MIT timing, deadman/watchdog or interlocks.

## 5. Candidate integrity and reload/rollback scope
All7 production/baseline, staging/candidate and backup/baseline SHA matched manifest again; previous build_src checks matched candidate. No45pytest/5JS rerun. WEB signed scope WEB_MANUAL_SESSION / WEB_MAPPING_010_V1 remains .10 forward/.03 reverse/.15 angular, existing KEYBOARD policy unchanged; binding/expiry/API owner and STOP/revoke barrier unchanged in candidate. Physical/interface behavior remains unverified until deployment and operator acceptance, not inferred from source review.
Active MUX9410+adapter9411 overlay teleop_session_150604Z; Bridge11895 overlay mcu_stop_152537Z; API15400. Re-resolve at execution. Candidate7files +356/-18 unchanged; exact paths/hashes manifest.json and candidate.diff. Rollback exact7backup files, previous overlays and API service only; mapping owners kept. Coldboot launcher still old overlays; no persistence claim.

## Smallest next approval
Authorize ONE priority STOP through existing /command/stop and read-only confirmation of fresh ACK, no reload/deploy. healthy=false without approval is not a blocker to stationary maintenance; no health-code fix or authority grant needed. UART_ERR: TOO_LONG remains a motion blocker/revocation reason, not cleared by this plan. If STOP proof succeeds, separately seek deploy approval; immediately repeat freshness assessment at actual deployment boundary.
