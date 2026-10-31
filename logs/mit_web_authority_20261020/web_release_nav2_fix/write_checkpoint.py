from pathlib import Path
import json,hashlib,datetime
P=Path(__file__).parent;now=datetime.datetime.now(datetime.timezone.utc).isoformat();counts=json.loads((P/'diff_summary.json').read_text());runtime=json.loads((P/'runtime_final.json').read_text());after=json.loads((P/'after_sha.json').read_text());art=json.loads((P/'runtime_artifact_sha.json').read_text())
for f,h in after.items():assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h
for f,h in art.items():assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h['after']
events=json.loads((P/'events_before.json').read_text())['events'];timeline=[]
for e in events:
 text=e.get('message','')
 if text.startswith(('WEB_RELEASE ','WEB_READY ','WEB_HANDSHAKE ')):
  try:
   d=json.loads(text.split(' ',1)[1]);timeline.append({'wall_timestamp':e['timestamp'],'event':text.split(' ',1)[0],**d})
  except ValueError:pass
(P/'before_timeline.json').write_text(json.dumps(timeline,indent=2))
body=f'''# WEB ZERO/lease + Web NAV2 workflow — {now}

## Status / scope
SOFTWARE_DEPLOY_PASS.6sourcefiles changed (+{sum(v['added'] for v in counts.values())}/-{sum(v['removed'] for v in counts.values())}),2runtime artifact copies updated, hashes in after_sha.json/runtime_artifact_sha.json; exact diff changes.diff. No firmware/Bridge/encoder/ultrasonic/motor/PWM/geometry/TF/EKF/LiDAR/map/KEYBOARD timing/profile/Nav2planner-controller changes. Existing scopes/limits unchanged (WEB010+.10/-.03/±.15; KEYBOARD.20 profile intact; reviewed NAV2_EXISTING_V1+.10/-.08/±.30). No Codex productionARM/nonzero/Goal/initialpose or physicalreceipt. Operator explicitly confirmed MOTOR OFF in THIS turn after reporting real Web motion; deployment used that confirmation plus current telemetry gates, never inferred the switch from ROS.

## Root cause and actual evidence
User confirms Web forward physically moved robot, release stopped it, then source was lost. This is new historical PHYSICAL_WEB_MOVEMENT evidence (operator statement), superseding older NOT_VERIFIED statements only for that observed motion; it is NOT a measured stopping-distance/odometry/Nav2 acceptance or postpatch multi-command proof.

Actual events_before.json/before_timeline.json: WEB010 READY +ARM, manualheartbeat active, WEB_SOURCE_LEASE_LOST at mono25415.540688088, lastSTOPsent25415.243663733/ACK25415.257250878 (release event ~283ms afterACK), idleage.3735s, signedTTL291sremaining, heartbeatage.9169s, PINvalid. This is distinct from legitimate30s WEB_IDLE_TIMEOUT events in the same history. No evidence of PIN/TTL expiry during that release.

Direct proven code regression: core.py oldingest stored ZERO as frame(sent,0,0); tick expires EVERY stored frame at250ms and stop() destroys source/lease. app.js ordinary pointerup already used /teleopZERO, not prioritySTOP. Thus a normal accepted ZERO was subsequently misclassified as lost motioninput. Oldcore reproduced in test, then patchedcore staysSELECTED under the same signed renewals. MUXstatus generation/lease then cleared -> API READY branch correctly released as WEB_SOURCE_LEASE_LOST; no reason to weaken that branch.

A second source-proven obstacle: API tested the one-time Bridge manual_start_ready admission bit after each TeleopSafety.stop. Bridge consumes it at first motion, so keeping lease alone would still make each subsequent press redo admission/disarm/ARM. A fresh normalZERO has its own transportSTOP evidence and the current signed/armedlease must be distinguished from new admission. No Bridge telemetry bits are edited.

## Changes
- core.py:89: accepted WEB ZERO sets frame=None, ending only its motion input. Input sequence validation is retained. NONZERO missinginput250ms stillSTOP/revokes; operatorlease300ms, heartbeat, health, prioritySTOP unchanged. Conditional sourceWEB only; KEYBOARD/NAV2 behavior preserved.
- node.py:230: accepted explicit WEB ZERO reaches the sole existing /cmd_vel output even when already zero. This permits a requested fresh matchedR1ACK through the existing Bridge. No continualZERO loop/newpublisher/UART owner; periodic ticks still suppress redundantzero normally.
- API:2687 onward: continuation requires same current WEB grant, boot/source/UARTcontext, source/ARM owner+connection+command_epoch, actual armedhealthySELECTEDleaseID, current PIN/heartbeat, originalidle/expiry. New manual bouts require freshSTOP ACK AFTER the preceding explicitZERO (<=5s), current core/PWM0/MCUSTOP/pendingfalse. This is TRANSPORT proof, never encoder stationary or physical stop-under-load. A stale proof can be prepared by explicitZERO over existing ownerinput, samelease/ARM/signature/expiry; response requires a NEW input, no replay. MissingACK timesout3s ->STOP/release. Initialadmission and unrelatedfaults remain strict. Real lease replacement cannot reuse a prior motioncycle.
- app.js:708-728/851: pointer release staysZERO, old button leave cannot stop a newer button, stale request completion cannot clear/stop a newer direction. prepare preservesARM ONLY if server confirms samearmedowner/noARMrequired, never a UIguess. PrioritySTOP/logout/background/disconnect remain distinct.
- mit_sessions: web_release and web_trace include actual MUXreason/phase/leaseID/generation, commandepoch and heartbeatage; phase/cycle events only, no20Hz JSONdump. Existing30sidle and300sboundedTTL unchanged. NAV2release now prioritySTOP first, existing ActionCancel, then retain owner until freshACK/revoke/contextchange AND actual Goal/cancel completion. No autoGoal/ARM/retry.
- Native Web has LÁI THỦ CÔNG, NAV2 TỰ HÀNH, DỪNG & TRẢ QUYỀN. Source switch uses authoritative ownership (not stale local webClaimed), STOP/revoke->NONE->currentepoch->newsource, no page reload or takeover. Already-selected sameowner retains server-confirmed ARM.
- Existing /api/v1/navigation/review now also accepts explicit operator POST: exact current boot/UART/map/client/session context, PIN, idle/noowner/zero/disarmed, all6checks+existingfile/SHA evidence, exactNAV2_EXISTING_V1, explicit namedoperator confirmation. It reuses commissioning_operator_approval.navigation_review_payload/write_private_new, distinct protected operator.key, and the existing signer. Keeps private audit review/receipt and preserves old motion_approval before atomicinstall. It does NOT authorizeBridge, selectsource, ARM or dispatchGoal. No real productionPOST/signature was performed by Codex. Next explicit NAV2select uses the existing STOP->authorize_motion->SELECTED chain. No WEB/KEYBOARD receipt escalation. Current productionPIN/key/receipt not read out, copied or changed by tests.
- Checklist starts unchecked; UI requires actualevidencepaths/SHA and explicitoperatorconfirmation. Already accepted map10/10 evidence is REUSABLE from nav2_completion/operator_map_acceptance.txt (SHA76778620f0cf98c452c92af5ee85e4fb9c19ff1ee67244f4ea59aa8ec5a9bced); no need re-audit map/hardware. Other physicalchecks remainPENDING.

## Verification
21 UNIQUE NEW Pythoncases PASS:20cases in targeted_final.log plus1newcancelbarrier case in nav_cancel_final.log (that log also repeats8affectedNavcases). release_trace_check.log7cases are repeats, not additionalcases. Fake transport only forARM/nonzero/Goal. Includes real API handlers +signedissuer/verifier +LeaseMux +actualNode input_callback, forward->ZERO->left->ZERO->forward with samelease/ARM/expiry, zero-stale refresh/noARM/newinput, missingACKfailclosed, nonzero250msdeadman, heartbeat/TTL/UART/owner/lease failures, staleinput reject; Nav missingreview neverreservesowner, explicitreview/filehash/context/PIN/confirmation/profile refusal, correctNAVscope/SELECTED/fakeoperatorARM/fakeGoal, activeGoal ignores onlymanualidle but notsignedTTL; release retains owner until ActionCancelconfirmed. Old core's exactZERO-deadman defect reproduced in isolation.
JS test_ui.cjs/syntax PASS: ZERO-only normalrelease, no sourceacquire/ARM per direction, authoritative switchbarrier/currentepoch, competingownerdeny, oldpointer/request isolation, existingARM preserved, noautoGoal/checkedphysicalPASS. Python syntax PASS. One-package isolated MUX buildPASS3.32s (build.log); no firmware/Bridge/fullworkspace build or historicalhardware suites.

Deploy: API stop/start once while replacing ONLY existing agv-command MUX/adapter; update ONLY core.py/node.py copies in its already-selected speed020 frozenstage, validated against candidatebuild and sourceSHA. Thus existing overlay prefix/entrypoints retained; no launcher/Bridge change. New MUX102591/adapter102592; Bridge57125 andLiDAR8856 unchanged. Runtimeartifact backups under backup/logs/...; previous build receipts remain historical, current SHA supersedes them. After a final source-proven NAVcancelbarrier refinement, reload onlyAPI once more (noMUXrebuild/reload). Final API104724. This was a testedcode change, no blindrestart.

Maintenance prioritySTOP evidence (one request per recorded gate): predeployACK21.634ms at12:58:07UTC; afterMUX/APIreloadACK31.630ms at12:59:04UTC; before finalAPI-onlyreloadACK13.439ms at13:01:43UTC. Each helperasserted matching currentUART context/sequence handler, MCUstop/PWM0, MUXdisarmed/noowner/no lease, ACKage<=5s immediately before reload. NumericR1sequence notexposed; never fabricated. These are STATIONARY transport observations, not stoppingdistance underload. No safety latch reset.

runtime_final.json/live_trace.json/websocket_final.json: actual APIROSreadytrue/mockfalse, NAVIGATION/AMCLLOCALIZED/Navready; soleMUXpublisher/cmd_vel and Bridge subscriber; /command/control soleAPI; /command/nav2_raw existing smoother->adapter. Nativehardwarepipeline retained. 20s passiveROSstatus trace recorded actual phase/reason/lease/generation/output plusAPIepoch/heartbeat fields, no commandpublisher. During that window sourceNONE/STOPPED/disarmed/ZERO throughout, no newPINsession. Exact loaded source/servedJS version verified; API/anonymousWSpong realPASS. None of that is claimed as an armed-release test.

## Honest completion boundary
- WEB physically moved before THIS patch: OPERATOR_CONFIRMED.
- WEB retainsSELECTED through release / multiplearmedbouts: targetedAPI+Mux/Node testsPASS; production PIN/ARM/release AFTER patch NOT_VERIFIED (no operator session in live_trace). Do not claim a robotdrive PASS from mocks or idlegraph.
- WEB->NAV2 handover: testedsoftwarePASS; realauthenticatedswitch NOT_VERIFIED. Native stack currentlyready/disarmed.
- NAVauthorization/Goal: officialscope/issuer/verifier/fakeAction PASS; no productionNAVreceipt issued byCodex; realNAVGoal/obstacleavoidance/ETAunderactualGoal NOT_VERIFIED. Existingpaths/costmap/feedback/Cancel UI retained, no planner/controller changes.
- Remaining physicalNav evidence: independent odometrydistance/yaw accuracy, STOP time/distance underload, independentcutoff verification, realobstacle/costmap acceptance, supervisedGoaltrial readiness. Map10/10 acceptance reused. No encoderhardware/calibration/CPR investigation required or allowed. Actual receipt stillblocked until truthfulreview/nativeSTOPgates pass.

Next operator action: Ctrl+F5, authenticateownPIN, receive WEB010; operator-controlled short forward/release/left/release/forward when physically ready, observe samelease/ARM and realSTOP. Codex never togglesmotor/ARM/steers. If FAIL stop there and inspect NORMAL_ZERO/NEW_MANUAL_INPUT/WEB_RELEASE+Muxreason. Then perform realNav acceptance and use the Web checklist/officialissuer; no fakePASS. Exact workflow OPERATOR_FLOW.md; rollback ROLLBACK.md. Daily broadMarkdownaudit remainsINCOMPLETE; focused user scope followed, no falseauditPASS.
'''
(P/'CHECKPOINT.md').write_text(body)
master=Path('AGV_MASTER_PROGRESS_LATEST.md');master.write_text(f'''# WEB release/lease + Nav2 operator workflow — {now}

DEPLOYED6sourcefiles+2matchingruntimeMUXcopies;20newPythoncasesPASS +1newNavcancelbarrier =21unique, JSchecks/syntaxPASS, MUX-onlybuild3.32sPASS. Rootcause acceptedWEBZERO storedas250msdeadmanframe ->sourceleaseSTOPPED; nowZEROendsmotionframe only, samevalidsourcelease stays. MissingNONZEROinput still250msSTOP, nolease/TTLextension. APIcontinuation boundtosamearmedlease/session/epoch requiresnewZERO/ACK<=5s; staleproofpreparesZEROonly, noresign/reselect/reARM/replay. Initialadmission, faults/owner/expiry strict. Pointer/request races isolated.

Webmanual/Nav2 buttons use STOP/revoke/NONE/currentepoch barrier; officialNavreview integrated with PIN+explicitoperatorchecks+realfileSHA+currentcontext, protecteddistinctkey/existingissuer. No productionreview signed or Goal/ARM/nonzero byCodex. Navrelease cancels existing Action afterprioritySTOP andretainsowner untilACK/revoke/Actioncompletion. WEB010/NAVexisting.10, KEYBOARD.20 unchanged.

Operator confirmed Webphysicallymoved+stopped BEFOREthispatch and MOTOROFFforcurrentdeploy. New MUX102591/adapter102592, API104724; Bridge57125/LiDAR8856 unchanged. RealROS/API/anonymousWS/Navready/AMCLLOCALIZED/topology/ZEROdisarmedPASS. MaintenanceACK31.630ms afterreload;13.439ms beforefinalAPIreload. Actual20spassivetrace hadNOnewPINsession; postpatchmulti-commandretention andrealNAVGoal NOT_VERIFIED, notfakephysicalPASS. Navmissing5physicalacceptances; map10/10 evidence reusable. Noencoder/firmware/ultrasonic/map/KEYBOARDtiming/coreNavconfigurationchanges.

Checkpoint/SHA/diff/rollback: logs/mit_web_authority_20261020/web_release_nav2_fix/. Nextoperator Ctrl+F5 +ownPIN, testnormalWEBrelease/multipleinputs underphysicalconditions; NAVreview onlyafterrealmeasurements. PreservepriorPASS. RollbackNOT_EXECUTED.

---

'''+master.read_text())
print('Checkpoint/master finalized',now)
