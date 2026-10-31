# P0 keyboard approval terminal — 2026-10-18T10:53:22.813374+00:00

## Root cause / exact deployed path
manual_teleop.sh execs root tools/safe_keyboard_teleop.py (not frozen overlay).
Root keyboard matched the deployed MANUAL_OPEN_LOOP candidate before this edit.
Keyboard.open_loop_selected required accepted motion authorization + SELECTED
KEYBOARD. Before receipt/selection it returned false; health_issue treated the
retained encoder quality warning as ENCODER_FAULT_LATCHED and main refused the UI.
This was admission ordering/diagnostics, not proof of a UART/motor failure.
Runtime source bridge binding unchanged; current core R1 fresh / no owner graph errors.

## Actual edits / availability
Only tools/safe_keyboard_teleop.py and tools/commissioning_operator_approval.py.
Keyboard disarmed waiting state shows MANUAL_APPROVAL_PENDING / KEYBOARD_LEASE_PENDING
for encoder warnings, without allowing motion. Duplicate publishers/status owners,
stale core/status and separate UART control_fault still stop. Authorized selected
open-loop branch retains the prior diagnostic behavior. Encoder data/fault unchanged.
Keyboard 'a' invokes existing official issuer --interactive-manual in a foreground
operator TTY. Exact CO confirmations required for motorOFF/disarmed, physical
cutoff, supervised controlled trial, untrusted odometry, named signing and directly
observed standstill. No default confirmation, no JSON editor or new signer required.
Reuses verified flash/identity artifacts; checks live zero/disarmed/owner/core,
sends only priority STOP through existing MUX, requires NEW ACK, binds currentboot/
epoch/source/connection, uses unchanged review_payload/official --issue, then calls
existing authorize_motion. Archives an expired/revoked receipt privately before
replacement. INITIAL_TRIAL60s; truthful command_loss_stop=false. No automatic renewal.
Does not select source, ARM, publish velocity or fabricate stationary_verified.
Drive keys/KeyLease/speed .03..20/reverse.03/angular.05 remain unchanged. Any loss
of authority during motion still STOPs/exits. No buffered drive command after prompt.
Changes are in root tools, effective next invocation; no control-owner reload needed.
No Bridge/MUX/API/firmware/config/hardware/ROS architecture changes or new service.

## Evidence / truthful limits
AST syntax both PASS: syntax_and_static.json; before/after SHA, backup/tools and
per-file diffs in this directory. No suite/new tests/build per explicit user request.
Interactive signing/service workflow NOT EXECUTED or runtime-accepted by Codex:
requires real operator confirmations. Historical48checks/build preserved; they do
not certify these two newly edited tool paths. No motion/encoder/ultrasonic tests.
Current read-only API: commands_enabled=true, ARM=false, manualauthorized=false,
sourceNONE, corefresh=true, graph_errors=[], output[0,0]. No receipt signed/loaded
or physical confirmation supplied by Codex. No new ROS node/publisher or serial open.
Odometry UNTRUSTED / encoder DEFERRED_NOT_VERIFIED retained, no map accuracy claim.
Daily audit check saved daily_context_check.json, ready=false; broader historical
reread explicitly out of P0 scope per operator, no fake complete receipts.

## Next operator action
Run existing manual_teleop.sh --linear0.20 --angular0.05 in foreground, press a,
answer only true current physical confirmations. After ACCEPTED, keep Web/PIN
heartbeat, choose KEYBOARD — STOP TRƯỚC, then operator alone ARM if gates PASS.
Keyboard publisher is already present; no need to relaunch between sign and ARM.
Initial leaseTTL60s and start STOPACK<=5s remain; do not bypass expired proof.
No operator physical motion approval or physical stopping acceptance performed here.
Rollback only these2tools from backup/tools (when keyboard exited); no ROS restarts.
