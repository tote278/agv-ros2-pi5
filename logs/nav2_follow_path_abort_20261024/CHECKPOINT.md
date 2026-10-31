# FollowPath ABORT / command FAULT —24Oct2026 UTC

## Exact controller / action facts
Original /home/nhomtote/.ros/log/controller_server_10979_1792852861468.log:
[ERROR] [1792860594.052672044] [controller_server]: Failed to make progress
[ERROR] [1792860765.806396149] [controller_server]: Failed to make progress
Windows ±30s from controller/bt_navigator/AMCL and APIjournal saved separately.
Live read-only parameters: SimpleProgressChecker required_movement_radius.05m,
movement_time_allowance15.0s. First FollowPath received1792860578.983234,
abort1792860594.052672 (15.0694s). Second1792860750.805979→1792860765.806396
(15.0004s), with Goal preemption1792860758.6656; passingnewpaths did not prove
motor motion or reset elapsed physicalprogress. No NO_VALID_CONTROL/106 evidence.

Read-onlyget_result queries recovered NavigateToPose result6/105 on goalstamps
1792860578.961743 and1792860758.664789 (the latter preempted previousGoal).105 is
installednav2_msgs/action/FollowPath.FAILED_TO_MAKE_PROGRESS. FollowPath oldresult
cache returns status0/empty(defaultcode0): not evidence of success. Secondoriginal
NavigateToPosepreemptedgoal hascode0; finalreplacement has105. FullUUIDs stored.
No Goal sent/canceled by queryscript. Initialscript serialization of ROSuint8 and
SLOT_TYPES failed twice, corrected plainint filtering; no productionchanges.

## First cause before motor output
API36600journal16:44–16:54 hasZEROPOST/control/arm andZEROPOST/nav/goal.
Latest acceptedNAV2source16:45:47.343, actualREADY16:45:49.733, connection
8c167af6e6de6dc174fc43ad, leasecc1b3f6ac19943c0aa9d83b99ff09698,
generation46c6de422c9b43bba9841d48c1023745, epoch2. NotARM'ed.
Lastactualoperatoractivity16:46:19.366;16:46:49.419712WEB_IDLE_TIMEOUT,
idle30.0535s,TTL57.8433s,hb.7602s,pinvalid,armedfalse. Releasing completes,
MUX remainsSTOPPED/ownerNONE before ALL targetGoal attempts.

Goal1 begins16:49:38.962→abort16:49:54.082;Goal2 begins16:52:30.785,
preempt16:52:38.665→abort16:52:45.835. No newreview/source/ARM in between.
Thelatest MUXstatus output_age_sec480.804 atissued_at1792860890.224506 pins
lastoutput1792860409.420421 =16:46:49.420421UTC, last_output[0,0]. Source node
publishes anynonzeroeverytick andupdatesoutput_time, so noaccepted/nonzero output
occurred afterwards in this unchangedprocess. lastarmed_at15:18:21.126UTC,
wellbefore theseGoalwindows. Nodepublishergraph has soleMUX/cmd_vel→cmd_vel_usb.

Livegraph: RViz /goal_pose solepublisher→bt_navigator subscriber; NavigateToPose
clients API and bt_navigator (RViztopic converts intointernalActionGoal).
AMCLinitialpose requests likewiseoccur without APIinitialposePOST. ProvenGoal
entry was OUTSIDE API; RViztopic path is present, but nohistoricalpublisherGID
sample identifies the exactsender for eachGoal. Do not invent historicalclicks.
Direct ROSGoalacceptance grants no signedauthority/lease/ARM; Nav2 path generation
can run while MUX/Bridge correctly refuse motor motion.

## What historical samples establish / do not establish
No matchingmotionbag found for16:49/16:52. Do not reuse earlieracceptancebags.
Controllercomputing control effort doesNOTprove /cmd_vel_nav nonzero samples.
No recordedper-sampleNavvelocity/PWM during thosewindows; cannot claim a physical
wheeltrace from currenttelemetry. MUXpersistentlastoutput confirms noacceptednonzero
/cmd_vel since16:46:49. CurrentPWM0/0, RPM0/0, wheelodomX/Y/yaw0, encL0/R-2.
Actualphysicalpower/cutoffposition is operator-managed, not inferred from software.
AMCLwarning at1792860746.600285: initialpose futureextrapolation49.913ms;
immediatelySettingpose andnextGoal hasvalidTF/localization. Actionerror105,
notTF_ERROR102. No evidence to alterTF/costmap/footprint/encoder/DWB/progress.
Prior16:48:53 near-currentposeGoal succeeded in~.05s; not motor-motionproof.
Historical11Oct trueGoalcompletion remainsaccepted, unrelatedcurrentlease.

## FAULT provenance / valid recovery
RosBridge._nav_status_callback seesglobalNavigateToPose status6 evenforGoalnot
sentbyAPI→nav_stateFAILED/action_phaseABORTED. Runtime.status→
CommandArbiter.sync(FAILED,manual_activeFalse) setscommand_stateFAULT unless
alreadyexplicitlySTOPPED. This is applicationnavigationfailure latch, not proof
of newESP32hardwarefault. ExistingoperatorSTOP setsarbiterSTOPPED while preserving
realFAILEDfeedback; freshvalidsource/STOPACK/explicitARM canacknowledge oldresult.
Noagent clearedFAULT, signedreview, acquiredlease, ARM'ed or sentGoal/STOP.

## Tests / changes
7 regressioncasesPASS usingactualNav2Input.velocity +LeaseInput.send under
STOPPED/PENDING/disarmed/wrongsource/unhealthy/validarmedstates, plusactualAPI
foreignstatusFAILED→FAULT→operatorSTOP acknowledgment. Isolateddataclasses/test
emitters, noROSnode/publisher/motor action. Initialtest usedwrongEventLog name,
fixedtestfixture toactualStructuredEventLog; noproductionbug/patch claimed.
Onlyofflineevidence/tests/read-onlyresultquery and optionalcapture script created.
NO productioncode/configdeploy/APIrestart/ROSrestart. No timeout or safetychange.
Pythoncompile andbashsyntax checked. SHA256SUMS retained; rollback notneeded for
production because no productionfileschanged. TestGoalphysical NOTVERIFIED.

## Exact operator next steps
Do not send moreRViz2DGoal or directActionGoal while noauthority/ARM exists.
1. WebDỪNG ROBOT(STOP) explicitly; wait STOP completion/outputZERO/noGoal. This is
failureacknowledgment usingexistingworkflow, not acceptanceSTOP retest.
2. PIN ifneeded→freshNAV2context→existing6VALIDevidence/explicitreview→receiveNAV2.
Wait actualSELECTED, notsourceHTTP200. Preserve currentmap/localization.
3. Chooseone shortclearGoal ON WEB→preview→openconfirmation/readiness→physicalSTOP
readinesscheckbox→operatorARM inmodal; requirebackendARMaccepted/arm_ownedtrue.
4. OperatorXÁC NHẬN THỰC HIỆN once under directsupervision. Keeponeforegroundtab.
UseexistingSTOP/cutoff immediately if needed. Neverautoresume failedGoal.
OptionalbeforethisnextGoal: inotherterminal run
bash logs/nav2_follow_path_abort_20261024/CAPTURE_NEXT_GOAL.sh
StoponlytherecorderwithCtrl+C aftertrial; it merelysubscribes, no motioncommands.
CaptureincludesGoal/velocities/input/status/odometry/PWM/actionfeedback/rosout so
anynextfailure canbe tiedtoactualsamples. No needrepeatphysicalacceptance.
