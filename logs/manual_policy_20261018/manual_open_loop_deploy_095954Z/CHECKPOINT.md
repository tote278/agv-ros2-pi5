# MANUAL_OPEN_LOOP — DEPLOY STATIC PASS / WAIT OPERATOR — 2026-10-18T10:11:54.581544+00:00

HOST_DEPLOY PASS; BRIDGE/MUX STATIC PASS; MAPPING_STACK STATIC PASS.
MANUAL_OPEN_LOOP PENDING: no signed/loaded receipt, KEYBOARD not SELECTED, ARMfalse.
No motion readiness/physical speed/stopping-distance or mapping accuracy acceptance.

## Authorization and exact deployment
Totet explicitly approved this namedhost policy/deploy/cold startup; then replied
MOTOR OFF — tiếp tục deploy tĩnh. operator_deployment_approval.json records that
currentboot confirmation. This is not physical motion approval or a signed review.
Applied precisely6reviewed files using existing patch after matching all beforeSHA;
backed up each productionfile. Staging6SHA and all6deployedSHA match manifest.
No source/policy delta beyond approvedcandidate, rebuild or old48/35/20/11 rerun.
Restarted only API8915 to loadnewfile/PIN unchanged. Created agv-command MUX+adapter
and cold-started agv-map-ekf ekf_promoted with migrated stagedoverlay launcher.
Single existing bounded Bridge retry used after initial /odom absence/checksum
warning burst; did not flash/reset/readback or open a second serial owner.
No restart of healthy EKF/SLAM/C1; no productionservice changes/autostart.
Cold-first-attempt fault root cause NOT INVESTIGATED/NOT FIXED; preserve raw logs,
not claim UART has never errored. Current owner R1 errorcount0/fresh telemetry.

## Runtime evidence
Boot bc4f1874-8912-4322-9f2c-c373baa1491a; source bindingd03a0400dac1518cb799f627313170867348a425b5ebcc750ce13d04b2676461.
API8915; MUX9158+adapter9159; Bridge11161(parent11158); C111675; EKF11449;
SLAM12502. runtime_owners.json includes exactargv/startticks/serialFD and rollback
must use then-currentowners, not thesePID afteranotherboot. Domain7/CycloneDDSall7.
/cmd_vel soleMUXpublisher/oneBridge subscriber; USB0only11161, USB1only11675.
BridgeTFfalse/stricttrue/OPTIONAL_TELEMETRY, all3TFedgesOK, Nav2controllers/AMCLoff.
Live12samples: TELcount+60, corefreshtrue, R1pendingfalse, output[0,0], bothPWM0,
ARMfalse. Invoked existing /robot/revoke_motion exactlyonce for zero-only STOP;
newACK 16.59ms. Freshcontext captured AFTERrevocation.
Odom/EKF~20Hz, scan_filtered~10Hz, IMU~20Hz; actual /map OccupancyGrid metadata
108x78/resolution0.05 delivered using transient-localQoS. API maprate can show0
between idle updates; no claim of continuousmaprate or geometricaccuracy.
19protected maps/config SHA and APIYAML/PIN SHA unchanged; no map saved/overwritten.
No encoder/ultrasonic/motor/PWM test, calibration, electrical measurement or audit.
Encoder remainsDEFERRED_NOT_VERIFIED; odometryUNTRUSTED. Native stationary flag was
True in sample, retained unmodified as software-only telemetry, NOT physicalPASS.
Generic revoke response reports legacy SENSOR/KEY/COMMISSIONING blockerlabels;
these do not apply to optional manual. Operator key32bytes0600/dir0700 exists,
Bridgepath parameters match; optional key lazy-loads on explicit authorize service.

## Manual activation boundary and truthful review
No approval signed/loaded and no source chosen byCodex. No ARM/nonzero/Goal sent.
Current sourceNONE, phaseSTOPPED, commands_enabledtrue.
Profile source is loaded/supported; activecontrol_mode remainsNone until receiptaccepted.
REVIEW_MANUAL_OPEN_LOOP_NOT_APPROVED.json has realcurrentcontext/officialflashSHA/
historicalhardwareidentitySHA; every physicalcheck and operator.approved remainsfalse.
No fake physicalevidence or operator signature. CURRENT_CONTEXT_SNAPSHOT is metadata,
not approval; refresh binding just before signing. Existingkey preserved, no newkey.

Operator's next steps/official exactCLI: OPERATOR_NEXT_STEPS_NOT_EXECUTED.md.
Confirm directstandstill/cutoff/supervisedcleararea and accept odometryuntrusted,
then operator alone edits truthfulreview and uses existingissuer MANUAL_SUPERVISED/
MANUAL_OPEN_LOOP/MAPPING_020_V1/INITIAL_TRIAL/KEYBOARD/TTL60s; no sonarcommissioning.
For freshSTOPwithout changingreviewepoch use MUX/command/stop, not revoke_motion
after signing. Signedapproval must loadBEFORE KEYBOARD selection for encoder-independent
admission. Then sourceSELECTED → openkeyboardpublisher → operatorARM, not ARM before
inputowner exists. Current reviewedpolicy requires ACK<=5s for start/ARM; source
switch createsnewACK, prepareterminalahead. If itexpires showcondition, no sensoraudit
or bypass. Observationtimestamp<=30s is actualoperatorconfirmation, not autofilled byAI.
Limits command +.20/-.03/±.05, start.03, +/=w and -x .02steps, i/STOPkeys unchanged.
FULL_ACCEPTANCE300s only after realcommandlossstop accepted; no tests/staticACK substitute.
No new map until operator reports actualteleop/STOP success and separately agrees save.

## Rollback / evidence
Currenttransaction backup/ + verified_manifest.json + production_after_sha.json;
originalstagingmanifest/backup/patch atlogs/manual_policy_20261017/manual_open_loop_20261017T185350Z. If rollback requested, STOP/disarm and
release only exactcandidateBridge/MUX; restore just6files then approvedAPI/owners
with previousoverlay, preserve mapping/firmware/PIN/maps. No wholeworkspace reset.
Evidence: mapping_startup.log, bridge_start_attempt.txt, zero_stop_revoke_service.txt,
nodes/cmd_vel/serialgraphs, static_samples.json, API snapshots, runtime_environment,
config/protectedSHA, result.json. No rollback required: currentstaticchecksPASS.
