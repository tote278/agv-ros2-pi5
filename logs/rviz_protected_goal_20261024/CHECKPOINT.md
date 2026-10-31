# Protected RViz Goal — DEPLOYED24Oct2026 UTC /25OctUTC+7

## Authorization / actualSTOP
Totet approved DESIGN.md terminal + controlledBTreload, initiallykeptoffline,
thenranofficialPOST/stop themselves andauthorizedcontinuation afterverification.
Savedoperator_stop_verified.json: STOPPEDconfirmedtrue, commandSTOPPED,
stationarytrue, sent13888.270980635→ACK13888.303138594, noowner/lease/Goal,
ARMfalse, outputZERO, freshPWM0/0. Historicalnav_stateFAILED was retained until
realBT/APIreload; noagent manufacturedIDLE or clearedFAULT viaassignment/endpoint.

## Implementation
- mobile_app/backend/rviz_goal_proposals.py: passiveproposal60s withsourceage,
  dedup/reorderstamp, mapSHA/revision/backend/epoch/connectionbinding; singleuse
  preview through existing nav/goal; no signer/authority/motorpublisher.
- mobile_app/backend/agv_mobile_api.py: existingROSnode listens /goal_pose,
  planner-onlyComputePathToPose + previewPath/Pose publishing; existingreceipt/
  lease/ACK/ARM/confirmedGoal guards retained. Previewcallback neverNavigateToPose.
- tools/rviz_nav2_supervisor.py: interactiveTTY PIN/oneWS, existingissuer6registry
  records, explicitreview/select/preview/ARM/GO; heartbeatindependentfromplanning,
  humancommands onlyidleactivity, noreplay/reconnect/autosign/autoARM. Quit closes
  ownWS immediately, existingserverconnectionloss doesSTOP/cancel/revoke.
- tools/nav2_rviz_isolate.py: officialnavigationmanagerRESET/STARTUP, replaceoneBT,
  preservecorePIDs, safecheck/journal, rollbackmissingBT/partiallifecyclestates.
- launch/nav2_conservative.launch.py: BTgoal_pose→disabled_direct_goal; safeNavoutput
  defaultcommand/nav2_raw. start_nav2_tmux.sh usescanonicalrootlaunch afterreboot.
- config/agv_nav.rviz: previewPath/Pose display; originalmap/TF/geometry unchanged.

## Tests / review
67targetedPythonPASS final_tests.txt, oneexistingStarletteanyiodeprecationwarning.
RED/GREEN coveredpassiveinput,missingauthority/unarmed/unconfirmedreject, exactlyone
Goal, expiry/map/epoch/conn/staleplanning, duplicate/reorderedstamp/age, terminal
noautorun/retry andimmediateownsocketclose; sourceisolation/defaultMuxrouting,
reloadguards/rollbackmissingBT/partialstates. Reusedcurrentofficialissuer+realAPI
chain tests withTEMPtestkeys/syntheticevidence/mockUART/Action; notphysicalPASS.
IndependentreviewImportantfindingsfixed inonepasswithRED/GREEN (proposalcontext,
sourceordering/TTL, rollbackaftertermination). NoCriticalfound. Review/ledgerretained.
Isolatedpi_esp32_bridgebuild --symlink-installPASS; sourceinstall/setup checked.
Firstcolconattemptfoundduplicates inhistoricalbackupsource, corrected--base-paths
src/pi_esp32_bridge; no productioninstallreplaced. InitialCLIbrace/testfixture
errorscorrectedbeforefinaltests. SyntaxPython/bashPASS.

Rulings: in-placeworkspace/backups(noGit); useoneexistingAPIROSnode/no newcmd_vel
publisher. ExistingdefaultTTL120/max300 preserved; operatorcanchoose300 explicitly.
Newproposal mustbe selectedafterNAV2owner isready; priorcontextintentneverrevives.

## Runtime deployment
Guardedreloadexecuted onlyafteroperatorSTOPverified. LifecycleRESET/STARTUP affected
sixnavigationnodes only. BT10987→64273; API36600→64433(17:40:28UTC).
ProtectedPIDs unchanged: MUX7611,Navinput7612,Bridge9069,EKF9244,LiDAR9362,
map_server10977,AMCL10978. Noencoder/firmware/map/TF/vel/progress/STOPpolicy edits.

Afterdeploy: nav_stateIDLE/commandIDLE, READY/LOCALIZED/8ACTIVE, noowner/noGoal,
DISARMED/PWM0/0. Map10Oct/registry/issuer/robot/Nav2params/MUXcoreSHA unchanged.
Graph: /goal_pose pubRViz→subagv_mobile_api ONLY; noBTsubscriber. BTsubscribes
/navigation/disabled_direct_goal (0publishers). /cmd_vel soleMUX→Bridge.
PreviewPath/Pose pubAPI; RViz mustAddBytopic orloadupdatedconfig. SafeGETproposal
returnsnull/direct_route_isolatedtrue/grants_motionfalse. No testproposal was
publishedonproductionROS; no agentPIN/sign/lease/ARM/Goal/InitialPose action.
LifecyclemanagerandAPIreloadwereauthorized, notwholeROSrestart.

## Operator / limits
See OPERATOR.md forSSHcommand and review→select→RVizclick→target/preview→ARM→GO.
No Webneeded. NewPINrequired afterAPIrestart;6evidenceautofill, noacceptancerepeat.
ActualprotectedGoal/physicalmotortrial NOTVERIFIED untiloperatorrunsit.
ProposalROSandplannerpreview are not authority. DirectrawAction maliciousROSclient
is outside trustedROSdomainthreatmodel; no claim remap authenticatesallDDStraffic.
FreshACK/cache5s, idle30s, PIN/receiptTTL, MUXdeadman/watchdog/cutoff unchanged.

## Rollback
Onlynoowner/disarmedZERO/noGoal andoperationalSTOPPED/IDLE:
source ./agv_env.sh
python3 tools/nav2_rviz_isolate.py --apply --rollback
Journalandoriginalargs inruntime_before_isolation.json; scriptnormalizesactual
navigationstates andrestoresoneBT, noAMCL/map/core restart. Rollbackre-enablesold
rawgoalroute, so protectedterminalwillrefusepreview (isolationguard).
Forfullsoftware rollback restore corresponding*.before files forAPI/launch/RViz/
starthelper; keepnewfilesinactive orremoveonlythesecreatedfiles ifneeded. Reload
APIonly underidlecheck. Do not rollbackevidence/STOPpolicy/map oracceptedrecords.
SHA256SUMS/patch.diff/protected_sha.json andlivegraph retained.
