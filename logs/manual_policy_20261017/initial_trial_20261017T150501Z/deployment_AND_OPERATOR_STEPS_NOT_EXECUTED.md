# Initial trial — staged implementation, NOT DEPLOYED

Offline approval: totet selected 'Duyệt sửa offline và targeted tests'.
42 new testsPASS, Bridge/MUXbuildPASS6.49s, finalBridgePASS3.66s, stagedimportsPASS.
Production code: existing issuer, AuthorizationGate, CmdVelUSB and MUX.node only;
API/Web/firmware/ROS architecture/thresholds otherwise preserved.

Proposed owner-safe deployment requires separate approval:
1. Current MOTOR OFF, armedfalse/outputzero/stationary/ACK, capture exact USB/process
   owners again. Keep existing EKF/SLAM/C1/TF/API; no whole-stack restart.
2. Stop only existing Bridge launch and MUX launch in their panes with exact owner
   validation. Preserve one /cmd_vel publisher through transition (zero publishers
   briefly allowed while locked, never two). No old-source lease/permission retained.
3. Source agv_env.sh then logs/manual_policy_20261017/initial_trial_20261017T150501Z/install/setup.bash for MUX and Bridge; run one
   command_arbiter launch with existing private MUXkey; Bridge USB0, TFfalse,
   require_command_arbitertrue, OPTIONAL_TELEMETRY and existing operator paths.
   No automatic keyboard, source selection, receipt, ARM or nonzero.
4. Verify new initial-stage metadata, current build fingerprint/context/connection,
   core rates/mapTF, solecmdvel, fresh STOP ACK/stationary/zero, error recurrence.
   No startup UART error can be erased to fake clean; preserve and classify it.
5. Operator reviews current physical_cutoff and supervised_trial checklist:
   physically present; controlled clear flat area; functional physicalSTOP and
   independent motor cutoff within reach; no uncommanded movement; low-speed
   short10–20cm trial, operator alone controls keys. These still must be confirmed.
   command_loss_stop remainsFALSE honestly for initial trial.
6. Reuse actual applicable firmware/hardware identity evidence after continuity
   confirmation. The real USB/config draft is in logs/manual_policy_20261017/reboot_final_20261017T150153Z/hardware_identity_DRAFT_UNREVIEWED.json.
   Do not fill arbitrary SHA or require sonar geometry/ROM readback solely for manual.
7. Operator PIN/liveWS selects KEYBOARD, disarmed. Immediately before signing sample
   fresh /robot/safety_status.context; match all4IDs and actualsourceKEYBOARD.
   Complete real review using review_INITIAL_TRIAL_NOT_APPROVED.json, never claim
   old snapshot/sourcelease/current physical checks are still valid automatically.
8. Official validation then named operator-authorized signing:
   python3 tools/commissioning_operator_approval.py --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --review ACTUAL_REVIEW.json --context CURRENT_CONTEXT.json
   python3 tools/commissioning_operator_approval.py --issue --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --review ACTUAL_REVIEW.json --context CURRENT_CONTEXT.json --key /home/nhomtote/.config/totet/ultrasonic_commissioning/operator.key --output /home/nhomtote/.config/totet/ultrasonic_commissioning/motion_approval.json --operator-name totet --operator-approval-confirmed
   TTL<=60s/KEYBOARDonly/caps.03/.05 signed and enforced in existing Bridge+MUX.
   O_EXCL output protects history; never overwrite/delete old receipts silently.
9. Only after real approval, call official /robot/authorize_motion Trigger, verify
   success/currentstage/source/expiry and NEW STOP ACK/stationary. Never autoARM.
10. Operator explicitly ARMs, foreground ./tools/manual_teleop.sh --linear 0.03 --angular 0.05, and manually tries straight10–20cm/release/
    k/Space. Codex never injects keys or nonzero. Observe actual distance/stopping.
    Any fault/timeout/reconnect: STOP/revoke, no auto-resume. Loaded stopping distance
    is measured here, not inferred from ACK; record real command-loss acceptance.
11. Full acceptance still requires command_loss_stoptrue from actual accepted result.
    No auto-upgrade of receipt/stage or automaticrenewal. Mapping/map save follows
    operator acceptance, save timestampname only; no Nav2/goal.

Rollback: motorOFF/ARMfalse, controlled owner reload to previous manual_policy
staging/sourcebackup, preserve existing initial key/data/maps; no legacy CMD codec,
no second publisher/Bridge, no silently granted old receipt. Restoring source with
symlink installs requires restart approval; disk edits do not change current RAM.
