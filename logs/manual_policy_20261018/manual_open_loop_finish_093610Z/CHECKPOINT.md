# MANUAL_OPEN_LOOP P0 checkpoint — 2026-10-18T09:44:59.829235+00:00

SOFTWARE_PASS / STAGING_BUILD_PASS / NOT_DEPLOYED / MOTION_NOT_APPROVED.
Continues candidatelogs/manual_policy_20261017/manual_open_loop_20261017T185350Z; no new robotics framework/service/controller/issuer.
Latest user scope supersedes old encoder electrical-diagnosis TODO/questions.
ENCODER_DEFERRED_NOT_VERIFIED; no electrical/GPIO/sensor/motor inspection or test.

## Regression/policy mismatch
Historical26Sep report confirms Nav2 physical operation;09Oct final progress records
operator-forward motion with existing keyboard.09Oct helper already stopped on
new discontinuity warnings; that guard alone was not introduced by ultrasonic.
Additional signed approval/MUX/API stationary gates then made RPM dependency block
open-loop admission. Exact10Oct report AGV_PROGRESS_2026-10-10.md is MISSING from
workspace search;10Oct operation remains operator-reported, not fabricated fileproof.
Baseline blocking line references: blocking_baseline_references.json.
Current warning latches keyboard; Bridge admission uses absRPM<=.1; MUX source
transition and API ARM use stationary_verified, API also ZERO_TELEMETRY RPM/PWM.
Those policies are retained for non-opt-in operation; raw warning/RPM/counter unchanged.

## Six staged files changed
1. commissioning_authorization.py: signed control_modeMANUAL_OPEN_LOOP, existing
   MANUAL_SUPERVISED scope and stages. Requires KEYBOARD/MAPPING_020_V1, signed
   observed standstill+odometry-untrusted acceptance, cutoff/supervision, valid
   firmware/hardware SHA, HMAC/context, observation<=30s at signing/admission.
   Independent transport readiness is separate from encoder stationary (never settrue).
2. cmd_vel_usb.py: fresh TEL/real safetyStop/PWMzero/ACK<=5s/strictowner/cachedzero
   AND signed actual operator standstill permit new admission. RPM still preserved,
   original commissioning_stationary_verified AST unchanged. Observation consumed
   after first motion so cannot re-arm a new lease with old start proof. Existing
   disconnect/MCU_STOP/watchdog/expiry/ERR/overspeed lock paths unchanged.
3. MUXnode: new mode metadata only after Bridge acceptance; source transition still
   STOP-before/newACK/lease; reports control_mode/odometry_trustedfalse. No extra pub.
4. API: separate mode-bound start proof, unchanged safety/power/STOP/session gates;
   RPM cannot serve as a speed-control feedback requirement for this explicit mode.
5. Keyboard: encoder warning retained as diagnostics ONLY for fresh selected,
   Bridge-authorized MANUAL_OPEN_LOOP via sole MUX status. UART faults remain latched
   independently and cannot be overwritten/masked by later encoder warnings.
   Stale raw counter callbacks do not block that explicit mode; coreTEL/MUX status
   freshness still required. Keys/KeyLease/dynamics AST unchanged; odomUNTRUSTED shown.
6. Officialissuer: same private operator key and CLI; --control-mode option and
   separate truthful stationarity/odometry checks. Template false/unapproved.

INITIAL_TRIAL TTL<=60, command_loss_stopfalse; FULL_ACCEPTANCE TTL<=300 requires
actual completed command_loss_stoptrue. Full path prepared, never auto-promoted.
No physical claim derives from PWMzero or HMAC: independent observation is operator
attestation, not autonomous hazard detection. Manualopen-loop does not fix localization.

## Evidence
Staging tests47PASS1.65s in final_policy_tests.log, plus actual signed source-switch
1PASS1.36s/47deselected (48unique new checks). Existing35/20/11 suites not rerun.
Earlier RED31FAIL/1PASS and intermediate32PASS/14newchecks retained. Test setup
collection errors (missingfastapi/systemPython and missing read-only assets) retained;
resolved with existing APIvenv/read-only links, no dependencies installed.
Changed Bridge/MUX only colcon symlinkbuildPASS6.97s; stagedimport/syntax/invariantsPASS.
Originalstationary, odometry implementation, KeyLease classes byte/AST unchanged.
6production sourceSHA unchanged; patchdryrunPASS. Candidate build sources frozen
under logs, independent of running-root symlinks. SHAmanifest/patch/backups atlogs/manual_policy_20261017/manual_open_loop_20261017T185350Z.
Build/current-source fingerprint d03a0400dac1518cb799f627313170867348a425b5ebcc750ce13d04b2676461.
FirmwareMAPPING020 flash receipt reused; no firmware build/readback/flash this task.
No service/process restart, serial open, receipt signing, source selection, ARM,
nonzero, map change, TF/EKF/SLAM/Nav2/ultrasonic/calibration change occurred.

## Reboot/current state
Newboot ID in boot_id.txt; API1021alone, no agv-map-ekf/agv-command session or
Bridge/MUX/USBowner. API commands_enabledtrue/ARMfalse/modeIDLE/ros_readyfalse.
OldPID/ACK/lease/approval evidence is historical. No startup performed pending
approval of this host policy/deploy. Runtime/physical operation NOT_TESTED.
Next: totet reviews/approves named host deployment; exact cold-start, source,
receipt/ARM boundaries and rollback in DEPLOYMENT_HOST_NOT_EXECUTED.md.

## Context documentation honesty
Daily inventory saved context_check.json:205Markdown,138required/readyfalse on18Oct.
No unread file/hash was acked or calledfullyread; full daily audit remainsINCOMPLETE,
not a software/physicalPASS. Relevant old/source checkpoints reviewed for thisP0;
no duplicate backup content audit or hardware investigation was reopened.
