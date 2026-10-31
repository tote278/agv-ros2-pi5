# P0 last Goal confirmation — patch persisted, post-reboot verification24Oct

## Latest runtime after externalreboot

Pi boot2026-10-24T13:47:11UTC, bootIDab10b8aa-aa9f-4e7a-a9c0-e434ed46fc26.
API1233 active since13:49:56, healthok/mockfalse, ros_readyfalse. No tmuxsessions,
MUXunavailable, Nav2offline. No currentMUXtelemetry toassertphysicalDISARMED/ZERO;
no activeGoal/authority known toAPI. EarlierREADY/SELECTED/ARM appliesbeforeboot,
notcurrentruntime. CurrentIPwlan0192.168.137.208; Tailscale100.109.41.107 remains.
Map10Oct stillselected, combinedSHA023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec.
Registry6/6VALID and actualartifactSHAs verified afterreboot, no evidence re-entry.

## Proven code faults and production timeline

Frontendinvalidate previously changed preview/generation without clearing
confirmPending. Late readinesscallback only clearedpending whenoriginalpreview
stillcurrent: preview invalidation thereforecould leaveglobalpendingtrue forever.
Old/newoverlappingrequestsforsamepreviewalsolackedrequestsequence. Deterministic
actualJSregressionredbeforepatch andgreenafter; no Androidtrace ties aparticular
userclicktothisrace, so donotclaimtheonlycauseofeveryproductionfailure.

Normalgoal readiness used require_motion before8sread-only goal_ready.sh, which
prevented doingthatpreflightbeforeexplicitARM. Slowinspection afterARM could
outlast5sSTOPproof, and repeatedselection/arming accumulatedwait. Existing
5spreflightcache/STOPproof policy unchanged. New explicit preflight=true readonly
path requiresvalidPIN, reviewedNAV2owner+SELECTED, stationarynoGoal/cancel/teleop/
sequence; it can inspectbeforeARM, rechecks auth/authorityafterinspection, grants
noARM/Goal. DefaultreadinessandPOSTGoal stillrequiremotion, signedNAVauthority,
ARM, freshSTOPproof, selectedmap/preflightfreshness, preview andexplicitconfirm.

Journal11:12–11:15UTC(18:12–18:15VN): reviewPOST200→sourcePOST200→WEB_READY
sourceNAV2/profileNAV2_EXISTING_V1→MUXSELECTED→ARM200. No nav/goalPOST in inspected
window; readinessGETreturnedHTTP200 (bodycouldreadyfalse; logsnotrecordingbody).
Examples: signed11:12:59.653→NAV2READY11:13:02.137→ARM11:13:03.594;
prepare11:13:29 DISARMSTART_PROOF_REQUIRED→freshREADY11:13:31→ARM11:13:32.
Otherpaths: WEB_IDLE_TIMEOUT11:12:39 after30.026sidle, heartbeat.222s; actual
OPERATOR_RELEASE11:13:36 and11:13:59 (callerintentnotloggedevents); initial_pose
POST11:14:35 precededrealprotectionloss/leasewithdrawal. Do not labelallthese
asoneleasebug. WEB_* eventprefix issharedHTTPauthoritymanager; sourcefieldwasNAV2,
notWEBmanual. LifecycleREADYalone doesnotgrantauthority. CurrentbootnoneSELECTED.

WEB_AUTHORITY_ACTIVE/SOURCE_OWNER_ACTIVE/MUX_SOURCE_PENDING whenre-signing while
admission/owneractive are legitimateidleguards. Do notkeepclickingsignwhile avalid
leaseexists. Ifreallyexpired/released, newexplicitreview/contextrequired. All
source/ACK/MUX/generation/TTL/idle/heartbeat/deadman andsignedprotectionsunchanged.

## Implemented and alreadyloaded

mobile_app/web_control/app.js: invalidate clears pending/gate andincrementsrequest
fence; refreshConfirmation usesrequest+previewgeneration todiscardoldcallbacks,
no-previewguard; modal usesreadiness?preflight=true, timeoutrecognizesquerystring.
mobile_app/backend/agv_mobile_api.py: passivepreflightoption guardedasabove,
meaningfulcode/messagewhenreadinessfails (no KeyErrormissingmessage).
Patchgoal_confirmation_fix.patch + prechangebackups included.
Initialdeployment ranonlyAPIrestart underprovenIDLE/disarmedZERO/noowner/noGoal
(deploy_before.json). Externalrebootinterruptedverificationbeforecheckpointwas
written. NowcurrentAPIstartsafterchangedfiles'mtime; livepreflightreplysupports
newparameter andgrants_motionfalse; servedJS matchesdisk exactly. NoAPI/ROSrestart
byagentduringresumedturn. Protectedregistry/map/issuer/MUX/auth/toolhashes match.

## Verification completed afterreboot

19 targetedactualHTTPtestcasesPASS in1.55s usingtemporaryMOCKPIN/authority/action
adapters only: preflightbeforeARM,11auth/owner/receipt/source/pending/nonzero/Goal/
cancel/teleop/sequence/unknownfaults, authorityrevokedduringinspection, explicit
fakeGoalboundary, invalidACK/ARM/receipt/cacheexpiry/unconfirmedGoal denial.
No keysigning/livePOST/nodes/motion in tests. Testfixtures initially corrected
propertysetter/authconfigured setup beforeprevious19PASS, notproductionerrors.

ActualsourceJSVM PASS: invalidationclearsoldpending, stalecompletioncannotclear
newpending, timeoutclearswitherror, no-previewguard, passivepathonly, no replay.
Chromiumlive6autofill/F5/newtab/drawer/operator-edits/mapchangesim/zeroPOST/noJSerror
PASS. Sameactualmodalfunctions isolatedinbrowserwithMOCKstate showpendingclears,
stalecallbackignored, finalbuttonblockedbeforeMOCKARMand enabledafterfreshpass+
MOCKARM; noGoaldispatched. Browserharness firstretrypageslist wasfixed towaitfor
firsttarget (notproductionbug). browser_modal_result.json recordsresult.
Pythoncompile/NodeparsePASS. Liveunauthpreflight readyfalse/AUTH_REQUIRED, not500.
ActualoperatorPIN/receipt/ARM/robotGoal onnewboot NOTVERIFIED and notsentbyagent.

## Next operator coldstart (existinglauncher, no newMapping trial)

Currentlaunchersneedexistingcorebefore--reuse-core. Theirnormalcoldstartbootstraps
core through ekf_promoted, thenexistingtransitionstopsSLAMbeforeAMCL; no newmap
capture, no mapfilechanges, no motorscommands/ARM. Agentdidnotstartstackjustto
bypassmissingruntime, perAGENTS. Totetmanualcommands:

    cd /home/nhomtote/robot_ws
    AGV_NO_ATTACH=1 bash ./start_mapping_tmux.sh ekf_promoted
    AGV_NO_ATTACH=1 bash ./start_nav2_tmux.sh --reuse-core /home/nhomtote/robot_ws/maps/totet_20261010_102243.yaml

RunsecondonlyiffirstreturnsPASS. Do notrepeatifcore/navsessionsalreadyexist.
ThenWeb http://192.168.137.208:8765/control (orTailscale), operatoractualinitialpose,
AMCLLOCALIZED/8ACTIVE. F5/loginPIN→freshcontext→6operatorattestations→sign/select→
waitrealNAV2SELECTED→chooseGoal/preview→XÁCNHẬNHÀNHTRÌNH→waitpassivepreflight→
operatorphysicalcheck/MỞKHÓAĐIỀUKHIỂN inside modal→XÁCNHẬNTHỰCHIỆN. Initialpose
isneededafterboot, not re-runningmap/acceptance. PreferpreflightbeforeARMtoavoid
8sinspectionstalingSTOPACK; noautorefresh/reARM/Goalcachedreplay. Receipt/idleexpiry
stillrequireexplicitrecovery; do notexpandtimeouts. STOP/cutoff accessible.

## Rollback and scope

Under noGoal/noowner/disarmedZERO, restoreapi.before.py andapp.before.js tosource,
restartAPIonly (notneedednow). Keepregistry/rawbags/map/6evidence. No receipt/
lease/ARM/Goal orSTOPrequest sentduringresumedturn. No fullprojectaudit/rebuild/
physicaltests repeated. Dailycontextaudit remains scopedpartial (toolcheckexit2),
notfalsefullEOFclaim. Currentmasterupdatedtoofflinebootstatus.
