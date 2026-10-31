# Official operator-requested010 STOP policy revision —24Oct

Operator expressly authorized policy change: replace repeated quantitative
braking acceptance atNAV2_EXISTING_V1 .10 with real functionalSTOP attestation
based on operator+video+telemetry. This is NEWpolicy, not oldpolicyPASS.
PolicyID NAV2_010_FUNCTIONAL_STOP_20261024; .20quantitativepolicy unchanged.

## Implemented patch (staged, NOT deployed)

policy_revision.patch applies cleanly (patch --dry-run -p1 PASS):
- stage/tools/commissioning_operator_approval.py: .10 explicitpolicyID and bounded
  STOPJSON validation, same operator/profile/functionalobservation/limitations,
  operatorconfirmation/video/telemetry actual files and streamingSHA verification.
  CLItemplate carriespolicyID; all6checks/ownfileSHA/session/map/context/TTL,
  receipt schema and signing flow retained. .20 numericrequirements unchanged.
- stage/mobile_app/web_control/app.js: two lines only; STOPcheckbox wording
  replaces quantitative requirement for.10; review sendsnewpolicyID. Sixchecks/
  pathSHA/explitoperatorconfirmation unchanged. Odometry wording unchanged.
- stage/docs/NAV2_010_FUNCTIONAL_STOP_POLICY_20261024.md: explicitoperatorauthority,
  supersedesSTOPmeasurement paragraph of20Octbaseline only for.10; evidence
  limits/oldpolicy status/runtimeprotections/releaseplan.

No production app.js/issuer/Bridge/MUX/API source changed. Production fingerprints
in production_sha.json. No signedreceipt/authority/lease/ARM/Goal created.

## Evidence

functional_stop_evidence.json binds originaloperatorconfirmation, videoMP4,
actual08:20MCAP bySHA, plus analysis. OperatorSpace immediateSTOP/no visible
drift; PWM0~73ms/odom0~313ms telemetry;46/52cm totaltravel. Physicalbrakingmetrics
remainnull and audioalignment conditional. No fake0ms/0cm oroldpolicyPASS.
New costmap_review_evidence.json references unchanged accepted obstacletrial
and newSTOPpolicy evidence. No oldbag/report/cutoff/map/CPR evidence overwritten.
Parent evidence_for_web.json STOP/costmap marked sufficient foroperatorreview
UNDER REVISEDPOLICY, with STAGED_NOT_LIVE flag; not auto-ticked or signed.
WEB_REVIEW_TABLE.md includes exact6paths/SHA andremainingblocker.

## Tests

24targetedpurevalidation checks PASS in.15s, temporaryMOCKfiles only:
functional.10 withoutnumericmetrics; each6falseattestation rejected; outerSHA
and3nestedartifact tamper rejected; missingpolicy/profile/operator/observation/
limitations/artifacts rejected; oldpolicyID rejected; .20numbers remainrequired,
zeroSTOPtime/distance andinsufficientclearance reject; .20validnumbers accept.
Frontend exactly2semanticlinechanges andexistingconfirmation/SHAchecks retained.
PythoncompilePASS; patchdryrunPASS. Real STOPbundle artifacts integrityvalidated
with stagedpurevalidator only (no payloadsign/receipt/productionAPI). Node/browser
unavailable: JSengine syntax/browser execution NOTRUN; no fakebrowserPASS.
Frontend modifications are two string/property literal edits; targeted test checks
limiteddiff andpreservedguards. No physicaltest requested orperformed.

## Deployment held by explicit runtime condition

Read-only GETstatus: modeMAPPING/nav_stateNOT_READY/navigation_readyfalse;
activeGoalnull/cancel_pendingfalse; MUXSTOPPED/armedfalse/ownerNone/last_outputZERO.
Thus motor safety idle, but application does NOTreportIDLE/NAVREADY. Userrequired
IDLEbeforedeployment; do not changemode/restartstack toforce that condition.
Patch kept isolated, NOTdeployed. Existing backend caches issuer module; swapping
app.js alone would not load newvalidator. Deployment must be atomicfrontend+issuer
in a safe APImaintenancewindow; APIreload must be considered separately, never
restartROS/Nav2 stack or duplicatepublisher/Bridge. Do notclaimlivepolicyupdated.

## Remaining blockers and next Web actions

STOP+LiDAR facts sufficient undernewpolicy; no repeatedphysicaltests.
Odometry independentyawreference anddistanceintervalalignment remainPENDING;
existingGoal/gyro/CPR cannotbe silentlyrelabelled independentgroundtruth.
Runtime MAPPING/NOT_READY and stageddeployment also prevent claimNAV2SELECTED.
Do not signcurrentform as ifnewpolicy alreadylive. After operator's normal mode
workflow yieldsNAVIGATIONREADY/IDLE anddeployment iscomplete, openoneWebtab/
freshPIN/context, enter6evidencepairs, attestonlytruechecks, operatorclicks
KÝREVIEW&NHẬNQUYỀNNAV2 afterodometryresolved. STOPACK/lease/ARM/Goal remainprotected;
agentdoesnotexecute. No requests forrerunSTOP/LiDAR/straight/encoder.

Rollback: no productionrollbackneeded now. Restore manifest from
 evidence_for_web.before.json ifwithdrawingpreparedreview; originalevidencekept.
Futuredeploymentbackupmustpreserve originalfiles/hash andvalidatenoowner/disarmed/
ZERO before rollback/reload. Historicalreceipt policy notrewritten.

## DEPLOYED — operator explicitly authorized relaxed deployment condition
Latest instruction requires noowner/disarmed/ZERO/no active trial, not modeIDLE.
Verified those conditions and no teleop/recorder process; applied EXISTINGpatch.
Added only STOP/costmap knownpath/hash autofill, accepted=false, preserve nonblank
fields. No automatic checkbox/receipt/lease. Backups in deployment_backup/.
26targetedtestsPASS; initial stage diff test failed because it compared against
now-patchedproduction; corrected baseline to preservedpredeploybackup, thenPASS.
Only API restarted via systemctl:1191→20531. Healthros_readytrue/mockfalse; served
JSbytesmatchdisk; 5ROSprocess PID/args unchanged; MUXgeneration unchanged, ownerNone
ARMfalse/ZEROafterdeploy. NoGoal/sign/lease/ARM requested. Mapping retained.
JSengine/browser execution unavailable, notclaimedPASS. PythoncompilePASS.
Nextoperator trial: capture.sh turn --seconds180; manual_teleop.sh --linear0.03
--angular0.05 --reverse0.03, operatorholdj(left) orl(right), Space at independent
90degmark; record actualmeasuredangle/method/uncertainty anddirection in existing
MEASUREMENTS.csv. Do not substitute nominal90or elapsedtime forphysicalreference.
3s stationary before/after; STOP before endinglogger. No repeatSTOP/LiDARtest.
Rollback ifneeded atsame safecondition: restore twofiles fromdeployment_backup,
restartAPIonly, reloadWeb. Policy/evidencehistoricalrecords remaintraceable.
