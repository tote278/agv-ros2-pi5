# LOCAL_KEYBOARD AUTH_REJECTED / stale expiry — 2026-10-20T09:04:20.273373+00:00

## ROOT CAUSE
`CmdVelUSB.manual_authorize_motion` (src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py:286, old return :322) returned the cached commissioning_gate.manual_snapshot() even when its current-request STOP precondition failed and it never opened/verified the newly issued receipt. A previous grant's `MANUAL_APPROVAL_EXPIRED` was therefore falsely presented as rejection of a new receipt. API advance_local_keyboard WAIT_ACCEPT (mobile_app/backend/agv_mobile_api.py:2570) treated every false service response as terminal AUTH_REJECTED, including this pre-admission STOP race.

Evidence: before.json has idle/current STOP and cached EXPIRED; receipt_before_metadata.json shows the API's receipt issued1792486302.303, expires1792486601.694, still future at observation1792486536.007. Thus that receipt was not actually expired at observation. Tests reproduce the precise stale-reason path with pending STOP and an old expired gate. The historical service instant did not log pending STOP/ACK sample, so no exact old UART race timestamp is invented. The source bug is proven; both legitimate expiry and transport precondition failure now remain fail-closed but distinguishable.

Native expiry text is originally generated in refresh_commissioning at cmd_vel_usb.py:377 before this patch (now shifted) after AuthorizationGate._time detects a real old grant expiry. Expiry itself is not removed. Current-request rejection now has reason_code STOP_PROOF_NOT_READY when no token examination occurred. Its response snapshot explains STOP failure while the stored gate history stays unchanged.

## PATCH DEPLOYED
- cmd_vel_usb.py:289–334: request-specific failure code; pending STOP cannot masquerade as old receipt expiry. Rejected signature/context/TTL/source still fail. STOP write failure remains separate. No ARM/nonzero, no UART codec/STOP execution/timer/calibration edits.
- agv_mobile_api.py:2576: exactly one retry of the STOP handshake only for explicit STOP_PROOF_NOT_READY, same grant_context and idle/disarmed/no-source/no-requested-source, before ORIGINAL three-second grant_deadline. New ACK must exceed baseline. Existing issuer creates a fresh admission capability only after that ACK; original local session expiry remains unchanged. No auto-retry for expired/invalid receipt, reconnect/context mismatch, fault or ARM. A second pending-STOP refusal fails. No expiry extension or stale receipt replay.
- start_mapping_tmux.sh: Bridge overlay now local_expiry_fix/install/local_setup.bash loaded AFTER unchanged speed020 MUX overlay. This preserves this deployment on next existing mapping cold-start without legacy Bridge shadowing. Launcher not executed and Nav2 not restarted. MUX artifact unchanged.
- Exactly3 production files, +28/-4, before/after SHA, backup and changes.diff. Isolated pi_esp32_bridge build only, build.log PASS3.36s; import_source_match.json verifies artifact/source identity. Current Bridge57125 and API57130 replaced existing owners only; these PIDs are snapshots, not future fixed identifiers. MUX35057/adapter35058, EKF8634, LiDAR8856 and Nav2 kept. No duplicate UART owner, no new cmd_vel publisher.

## VERIFICATION
- red.log: 2 exact failures before patch, 2 negative cases already passed. targeted.log: 10 focused cases PASS, no historical/Nav2 suite. Covers request-specific STOP refusal, bounded one-shot retry, context-change rejection, actual current signed LOCAL capability admission, expired receipt/late delivery/wrong source/context rejection. Fake keys/transports only; not physical acceptance.
- Syntax AST + bash-n PASS. Build only changed Bridge; no MUX/firmware build.
- Real runtime: official `manual_teleop.sh --linear0.03 --angular0.05` opened in foreground PTY. No driving keys, no ARM API call. Authenticated fresh LOCAL_KEYBOARD session obtained through existing terminal API/issuer. API signs an identity capability, NOT physical safety evidence. No operator review fabricated.
- source=KEYBOARD, phase=SELECTED, profile=MAPPING_020_V2, manual_authorized=true, scopeLOCAL_KEYBOARD, control_modeMANUAL_OPEN_LOOP, ARM=false, outputZERO. Live selection first observed 2026-10-20T09:01:32.964767+00:00; issuance-to-observed-acceptance 1.397s (below5s admission window); TTL299.936s (unchanged maximum300s).
- Receipt UID/PID/start_ticks/TTY matches actual foreground /proc identity; session and boot/source/epoch/connection context match actual Bridge. Exact metadata in live_receipt_metadata.json, receipt signature/key not logged. New source fingerprint 2bbeadd6d24c8caf2ffe894aabe736de96f6527746d29fed7235c2f3ab1aa1af; boot 81e8e443-3d1b-430e-a6b8-2e484a6f4449.
- live_trace.json: 83 observations spanning startup + 15.055s stable SELECTED/VALID. No MANUAL_APPROVAL_EXPIRED/AUTH_REJECTED in that fresh session. This is bounded observation, not proof of indefinite authorization; the session will legitimately expire at its signed TTL.
- Before modification, a fresh terminal also reached SELECTED once (reproduction.json), confirming intermittency; this does not erase operator's failure or establish the old race was absent.
- Ctrl+C closed actual terminal and released owner/lease. Fresh final STOP proof 2026-10-20T09:02:39.641562+00:00: matched current R1 ACK 22.410ms, age0.563s at observation; MCUstop/PWM00/disarmed/noowner/output00. Numeric sequence not exposed; existing Bridge matches its outstanding sequence. No historical ACK reused and no second cmd_vel publisher.
- API startup first read briefly connection-refused before HTTP ready; bounded startup poll then ros_ready=true/mock=false, NAVIGATION/LOCALIZED/navigation_ready=true. No repeated restart. No Nav2 test suite or mode/map change. Topology files show soleMUX cmd_vel / Bridge subscriber, API solecommand/control. USB0 soleBridge57125 / USB1 existingLiDAR8856.

## STATUS / NEXT OPERATOR ACTION
LIVE_GRANT_KEYBOARD=PASS (real ROS); ARM=NOT_VERIFIED; PHYSICAL_MOTION=NOT_VERIFIED. Codex did not ARM, inject drive keys, nonzero, Nav2Goal, fake physical approval, encoder/ultrasonic/hardware/firmware inspection or reset latch. Current state after test intentionally no owner/disarmed/ZERO. No software authorization blocker was observed in the valid new session. The remaining condition is actual operator-controlled safety/ARM/motion acceptance.

Operator uses the unchanged official command after their own area/cutoff/power checks:
```bash
cd ~/robot_ws
source ./agv_env.sh
bash tools/manual_teleop.sh --linear 0.03 --angular 0.05
```
Fresh operator drive input uses existing prepare->current STOP/ACK->READY_ARM->ARM request; old input is not replayed. Only the operator sends motion keys. Observe PWM/odom/source and real stop; no inferred speed/STOP-under-load PASS. Target.20/.15 remains unchanged for later measured acceptance. True fault/expiry remains STOP/no blind retry. Do not reuse expired terminal sessions.

No broad historical audit performed; existing daily audit remains INCOMPLETE, never asserted PASS. Rollback NOT_EXECUTED; ROLLBACK.md is exactfile/owner procedure and preserves previous manual-source gate patch.
