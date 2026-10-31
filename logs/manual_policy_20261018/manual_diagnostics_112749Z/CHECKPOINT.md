# MANUAL_OPEN_LOOP — scoped software regression — 2026-10-18T11:29:17.858075+00:00

## Actual root cause and existing policy (do not reimplement)
Bridge cmd_vel_uart.py:492..502 emits a data-quality warning on tick jump; unchanged.
Keyboard log():104..112 latches that warning; originally fatal by health_issue.
The already-deployed signed MANUAL_OPEN_LOOP branch uses operator stationary
observation AND fresh strict-owner STOP transport proof rather than faking the
native commissioning_stationary_verified predicate (cmd_vel_usb.py:355..386).
That native predicate remains truthful RPM/PWM-based; no counter/RPM/calibration,
stationary flag, odom/EKF/SLAM data or generic fault has been modified here.
Encoder DEFERRED_NOT_VERIFIED / odometry UNTRUSTED; no map accuracy acceptance.

Remaining classifier defect proved offline: keyboard.open_loop_selected():122
required healthy=true to IDENTIFY the signed policy. Selected authorized profile
with MUX healthy=false (STOP/transport pending) therefore fell back to the encoder
fault branch and blamed the warning. This is classifier coupling, not permission
to ignore the independent safety failure. It is NOT claimed physically reproduced.

## Minimal candidate / test evidence
Candidate only: logs/manual_policy_20261018/manual_diagnostics_112749Z/candidate/tools/safe_keyboard_teleop.py
Remove healthy from policy-identification, then separately reject openloop when
MUX safety unhealthy using MANUAL_SAFETY_NOT_READY and existing status reason.
Profile/signature-derived status/sole-status-owner/freshness/KEYBOARDselection/
bounds requirements remain. UART control_fault latch wins over encoder warning;
legacy encoder gate unchanged. No change to command execution/lease/send/KeyLease,
STOP/deadman/watchdog/reconnect/physical cutoff/motor fault paths or speed keys.
New tools/tests/test_manual_profile_diagnostics.py (also copied in candidate) is
OFFLINE classifier + real LeaseInput client tests, no ROS node/serial/sensor test.
RED2/4deselected: red.log, exact expected classifier failure, not import errors.
GREEN6: green.log, 0.60s. Syntax2PASS and SHA checks. No 48/35/20/11 rerun, no
fullsuite/build/firmware/ROS package change. Historical policy/build PASS reused.
Production keyboard source SHA unchanged; candidate NOT DEPLOYED. Test by default
loads root source and will expose the production defect until candidate approved;
run candidate with explicit TOTET_KEYBOARD_CANDIDATE as captured in evidence.

## Current read-only state / actual blocker
runtime_readonly.json: commands_enabledtrue, MAPPING, ARMfalse, sourceNONE,
output00, graph_errors[], corefreshtrue. Manualauthorizedfalse/reasonOPERATOR_REVOKE,
activeprofile/controlmodeNone, manual_start_readyfalse. Native stationary flagTrue
at this snapshot is software telemetry only, NOT physical acceptance or encoderPASS.
Current STOPACK recorded earlier; no freshzeroSTOP commanded here. Refresh via
existing issuer on actualoperator confirmation before admission. No receipt/key
created/signed/loaded, source selection/ARM/nonzero sent, serial opened, service
restarted or firmware action. Existing owners preserved (owners_readonly.txt).
AGV_PROGRESS_2026-10-10.md MISSING at requestedpath and scoped nonlogs filename
lookup; historical V2 success accepted as user history, no fabricated source diff.
Broad daily audit not completed per P0 scope; check saved, no fakeEOF acknowledgments.

## Next exact action / approval
Approve replacement of ONLY the root keyboard tool with this reviewed candidate;
commands and rollback in DEPLOY_NOT_EXECUTED.md. No Bridge/MUX restart required.
Then real operator separately confirms current physical checks through existing
issuer, signedcurrentboot receipt → sourceKEYBOARD → operatorARM → keyboardkeys.
One-command/localARM proposal from previousturn remains NOT_APPROVED/NOT_IMPLEMENTED;
latest instruction requires separate realoperator approval, not drive-key consent.
No additional hardware audit/commissioning/encoder test or policyframework needed.


## HOST PATCH DEPLOY EXECUTED — 2026-10-18T11:31:26.741092+00:00

Latest operator explicitly approved DEPLOY_NOT_EXECUTED.md, exactcandidate only.
Verified beforeSHA/backupSHA, candidateSHA, no activeforegroundkeyboard, liveAPI
ARMfalse/outputzero/no grapherrors. Installed ONLY tools/safe_keyboard_teleop.py
mode0755; afterSHA 482fbcb25b82a035d3bcd650fcd2f8c55d8e61f5699ca3829f8c3097d8114465 matches6PASS testedcandidate exactly.
Launcher execs this root script; newinvocations getnewclassifier, no overlayreload.
ASTsyntaxPASS. TestsourceSHA unchanged; reused6PASS, no suites/build rerun.
Read-only /cmd_vel info: 1publisher/1subscriber. Corefresh/MAPPING/commandstrue,
ARMfalse/sourceNONE/output00/manualauthorizedfalse, reasonOPERATOR_REVOKE.
No restart/reload/flash/serial/newBridge/newMUX/receipt/sign/load/select/ARM/nonzero.
Existing STOP/watchdog/deadman/realUARTfaults/keys/limits/odometryUNTRUSTED retained.
Classifier now identifies signedopenloop independently, but STILL rejects unhealthy
MUX as MANUAL_SAFETY_NOT_READY; no permission gained by correcting diagnosticlabel.
Terminal issuerworkflow exists (a), but existing API terminalauthority DOES NOT: it
still authenticates sourcelease+ARM via PIN/WebSocket. Do not claim Webfreeactivation
or implement previouslyunapproved one-command/localARM proposal.
Nextoperator: open usualkeyboardcommand → a/true currentphysicalconfirmations via
existingissuer → ACCEPTEDreceipt → existingWebPIN/KEYBOARDselect → operatorARM.
No manualJSON editing. Existing INITIAL_TRIAL60s and newSTOPACK proof remain.
Rollback only thisfile from backup/tools under samezero/disarmedboundary.
Evidence DEPLOY_EXECUTED.json; priorred/green/buildreceipts/historicalcheckpoint retained.
