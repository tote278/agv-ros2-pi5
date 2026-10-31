# Protected RViz Goal implementation plan

Approved design: DESIGN.md. Totet chose terminal + controlled BT reload.
Architecture: one existing API ROSnode; proposals/planner-only visualization;
existing signedNAV2 authority and nav/goal gate remain sole admission.
Execution: inline sequential; existingworkspace notgit, backups before edits.

- [x] Proposal buffer/routes: RED expiry/reorder/binding/one-shot/auth tests, then
  add rviz_goal_proposals.py and RosBridge proposal/planner hooks. No motion incallback.
- [x] Terminal supervisor: RED command-gating/reconnect/no-repeat tests, then
  tools/rviz_nav2_supervisor.py using PIN+oneWS and existingAPIissuer/ARM/Goal.
- [x] Isolation: remapBT /goal_pose input; RViz previewPath display; offlinegraph/
  launchtests; isolatedpi_esp32_bridge symlinkbuild. Prepare controlled navigation
  lifecycle reset + singleBTreplacement/rollback; preserve core/AMCL/mapserver.
- [x] Seven admission regressions and relevant existingtests; reviewer selfcheck
  then fresh finalreview if available/required; no physicalrobotcommands in tests.
- [x] Safe deploy onlywhenactualIDLE/noowner/disarmedZERO/noGoal; APIonlyreload and
  approvedcontrolledBTisolation; confirmgraph and8ACTIVE withsameAMCL/map. IfIDLE
  requiresoperatorSTOP, requestthat real action; do not fabricate IDLE.
- [x] SHA/checkpoint/rollback andexactWSL/terminalworkflow. PhysicalGoalNOTVERIFIED
  untiloperatoractuallyrunsit; never sign/ARM/Go byagent.

Reviewfocus: directtopicstillconnected, map/epoch/connectionchanges duringplanning,
newproposalafterARM, lostHTTPresponse/duplicateGO, monitorvsowner, TTLexpiry.
