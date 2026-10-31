# P0 NAV2 operator workflow —24Oct2026

## Evidence / exact first failure
LatestLANpeer192.168.137.1, pageclient6y00n84xmgk, authenticatedsocket
675fe3ea32fe92e73034940e.16:23:03.602UTC review signed, source20016:23:03.694
requestedWAIT_STOP/epoch8. ActualWAIT_SELECT16:23:05.397 andREADY16:23:06.567
(completednormalhandshake, not a stuckMUXpending).
16:23:33.743214 FIRST revoke WEB_IDLE_TIMEOUT: idle30.04837s, TTL89.80075s,
heartbeat.043277s, PINvalid, armedfalse, MUXSELECTED, NAV2 lease
d051fcf532884694b30986069c85425a, generationfe366d65fb2745fd9523541ab9ae47c6.
Commandepoch8→9 onrevoke. Latestwindow has noPOSTpreview/readiness/ARM/Goal;
telemetry and evidence/contextGET continue. Backend really withdrew authority;
not a staleUI-onlyerror. Journalcannotshowwhich localmouseclick occurred.
Separateprevious16:22:53 OPERATOR_RELEASE request is not relabeled as idle;
no callertrace available to infer its exacttrigger. Earlierheartbeat3.046s
incident remains separate. Rawevents/journal andTIMELINE.md retained.

## Proven code causes / RED
1. UI map pan/zoom/select,Goal field edits, review/confirmation clicks were not
recorded byidlemanager; only preview/readiness/ARM counted. Realoperator activity
beforepreview was indistinguishable from abandonment. NewHTTP test RED404→GREEN.
2. Visible mainARM handler explicitly threw for everyNAV2 nonmodalclick. Latest
journal has noARMPOST, consistent with thatclientdeadend (exactclick not logged).
ActualJS test RED on thisthrow→GREEN opensmodal, doesnotARM.
3. UI wouldtrynewreview whileexistingownerSELECTED/pending; realbackend correctly
blockedWEB_AUTHORITY_ACTIVE/SOURCE_OWNER_ACTIVE/MUX_SOURCE_PENDING. UI nowskips
signerforalreadyownedNAV2, directsGoal orwaitsexistinghandshake.
4. Addedactivity asyncboundary exposesexistinggeneral401race: a lateoldPIN401
clearednewPIN/preview. SeparateREDnull-vsNEW_PIN_SESSION→GREENtoken/socketfence;
notclaimedhistoriccause of thisidleevent.
5. NAV2internaltabstatus/diagnostics/settings code sentrelease; now internalUI
preservesNAV2owner. Realbackground/blur/pagehide stillrelease. Historical
OPERATOR_RELEASE caller remainsunproven; regression pinsnormalinternaltabs.

## Changes
mobile_app/backend/mit_sessions.py: boundedtypedactivityroute using existing
navigation_operator_activity; exactPIN/connection/epoch/sequence/owner/READY/TTL
checks. Noheartbeatactivity, noreceipt/lease/ACK forging. POLICY.md defines scope.
mobile_app/web_control/app.js: trustedeventbridge/nointerval; selected/pendingreview
handling; mainbutton becomesCHỌN GOAL / MỞ XÁC NHẬN (preview/readinessonly); modal
ARM stays explicit. Oldauthresponse cannot wipe newPIN; showreceiptremaining;
internalNAV2tabs preserveowner. Existing preflightbeforeARM andfinalPOSTallgates
remain. No Nav2/MUX/Bridge/firmware/evidence/map/geometry changes.

## Tests / scope
54PythonPASS:14activity/state-machine/denial cases,2officialissuer+realAPIchain,
19readiness/Goaladmission,3WebSocketconnection,16previousboundedactivity+renewtests.
Officialissuer/verifier testusesonlytmpHOME+testkeys+clearlysyntheticevidence and
simulatedUART/MUX/Action. No productionauthority or physicalacceptance fabricated.
FreshACKtest starts expiredproof, explicitARM waits actualadvance_web state machine
with new simulatedUARTACK; hardwarefaultARMdenied. SourcependingwaitsandSELECTED,
continuous60sactivity, trueidle30srelease, expiry/foreignowner/epoch/replay denial,
noGoalbeforeARM, exactlyoneGoal andTTLrevoke are checked.
ActualJS:mainflow3scenarios,trustedeventfilters/throttle,latesession401,tabs,
prior8authority and4Goal/doubleclick/noReplay, pending/stalecallbackregression PASS.
Chromiumfullactualapp withbrowser-onlyfixturestate: isTrustedsyntheticfilter,
7mouseinteractions over60s REALwalltime, noinput→noactivity; allnonGET intercepted insidebrowser. Initial
harnesssyntheticpointerdown raisedsetPointerCapture fornonexistentpointer; corrected
to syntheticclick. Testharness issue, no productionpointercodechange. Node --check
via stdin (candidateextension unsupported) andPythoncompilePASS.
OneStarlette anyiodeprecationwarning; no failedtargettests in finalrun.
User requested focusedregressions/reusePASS, no unrelatedfullrepo/physicalaudit.

## Deployment
Before: IDLE, DISARMED, noowner/noGoal, MUXoutputZERO. Staticapp atomicallyreplaced,
onlyAPIrestart24714→36600 at16:37:24UTC. NoROS/Nav2restart. After:8ACTIVE,
NAV2READY/LOCALIZED/IDLE/noGoal, ARMfalse,PWM0/0,6VALID,samemap10Oct;
HTTPcontrol+health200localhost/LAN.208/Tailscale;servedJSbyteexact.
ProtectedSHA APIcore/issuer/registry/maps unchanged. Newmoduleloaded (OpenAPIroute
present). No productionPIN/review/source/activity/ARM/Goal/InitialPosePOST byagent.
Goal on operatorAndroid/laptop/realrobot afterpatch remains NOTVERIFIED.

## Operator exact steps
One foregroundtab, Ctrl+F5, PIN. Ifownerstillvalid, proceedGoal directly (no review).
AfterthisAPIrestart: LẤY CONTEXT NAV2, check6persistedVALID entries andattestations,
operator KÝ REVIEW & NHẬN QUYỀN NAV2. Wait actualSELECTED, not merelyHTTP200.
SelectGoal/mapheading, preview; CHỌN GOAL / MỞ XÁC NHẬN or XÁC NHẬN HÀNH TRÌNH
opensmodalreadiness. TickphysicalSTOPreadiness, MỞ KHÓA ĐIỀU KHIỂN INSIDEmodal;
backendrefreshesexpiredACKthroughsameownerstate machine, thenoperatorclicks
XÁC NHẬN THỰC HIỆN once. No slowrecheckafterARM/noautomaticretry.
ActualUIeventsnowkeep30sidleactive, neverextendabsoluteTTL. IfPIN/receipt/lease
reallyexpires, waitreleasecompletion, explicitlylogin/reviewagain; evidenceautofill
retained. No repeatSTOP/LiDAR/odometry/map/encoder/angle trials.

## Rollback
Onlynoowner/disarmedZERO/noGoal: restore app.js.before andmit_sessions.py.before
fromthisfolder to originalpaths; restartAPIonly, Ctrl+F5. NoROSrestart, no registry/
policySTOP/map rollback. patch.diff/protected_sha.json/SHA256SUMS.txt retained.
