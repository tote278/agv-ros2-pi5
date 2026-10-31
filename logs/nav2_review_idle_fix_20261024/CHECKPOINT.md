# P0 NAVIGATION_REVIEW_REQUIRES_IDLE — fixed and deployed24Oct

## Root cause proven

issue_navigation_review in mobile_app/backend/mit_sessions.py used
m=command_mux.snapshot();s=runtime.bridge.snapshot() then nots.get(navigation_ready).
RosBridge.snapshot returnsrawROSdata, nevernavigation_ready. Runtime.status derives
navigation_ready aftervalidatingselection/loadedmapidentity/lifecycle/localization/
actionserver/ROS/stoptransaction. Therefore production signing path always denied
onmissingfield evenwhen /status READYtrue. Original tests had includedderivedfield
in fakebridge snapshot, hidingboundarybug.

Productionjournal24Oct11:04–11:05 hasrepeatedreviewPOST409. PreviewPOSTs observed
11:06afterthose409s, so previewcannotexplainfirstfailure. RawRosBridge source and
readyderivedstatus shownin intake. No livePOSTto reproducebecausewouldsignifpassed.
Offlineactualhandler fixture omitsnavigation_ready inrawbridge andreturnsderived
statusready: beforepatch 1FAIL/16PASS, exactlyhandler409; afterfixpassesuntilcontext
sentinel BEFOREissuer/signing. Thus deterministiccause establishedwithoutrobotcommand.

## Minimal fix and diagnostics

Newnavigation_review_idle_reasons reads Runtime.status (derivedsnapshot) andliveMUX.
Exactlyall15oldconditions retained: epoch, webauthority, sourceowner, armowner,
keyboard, muxarmed, outputZERO, active/requestedsource, available, graph,
navigationready, activegoal, cancelpending, teleop. No fakeIDLE assignment,
no newreceipt/lease needed. Samehelper usedbyactualhandler andGETreviewcontext;
409 retainscode andaddsreasons. GETcontext addsreview_idle readiness withoutsigning.
Frontendshowsactualreason andstopsbeforePOSTifGET reportsnotready. Goalpreview
isnotactivegoal anddoesnotblockreview. Activegoal/cancel/motion/ownerkeepdenying.

Noauthoritycircularity: derivednavigation_ready needs map/localization/lifecycles/
action/ROS butnotNAV2lease/ARM/receipt. SOURCE_NOT_SELECTED andSTART_PROOF_REQUIRED
are normal pre-admission conditions. ReviewdoesnotrequirefreshSTOPACK; later
select/Bridgeauthorization/STOPACK flow remainsmandatoryandunchanged. Snapshot
sourcefix doesnotbypasssensor/safetyreadiness ormotioninterlocks.

## Validation/deployment

21targetedtestsPASS in.56s. Includesactualhandlerbeforedsigning, each15oldconditions
rejects, PIN/explicitconfirmation required, preview/authoritySTOPproofdistinction,
reasoncodes, frontendbeforePOSTgate andactualGETcontext usingtemporaryMOCKhome
(no operatorfile/key/receipt). No signingfunction called. Pythoncompile/NodecheckPASS.
Chromiumlive sixautofill/F5/newtab/drawer/PARTIAL-toVALIDhistory/current6VALID/
manualeditpreservation/simulatedmapchanges/noautocheck, zeroPOST/JSerror. Existing
browsercheck reused because registry/evidence unchanged; actualPINcontext live GET
notcalledbyagentwithoutoperatorPIN. Operatoralone testsproductionreviewPOST.

Deploybefore verifiedNAVREADY/LOCALIZED/IDLE/noGoal/noowner/ARMfalse/outputZERO.
Restartonlyagv-mobile-api; PID19224→25954. ROS/Nav2processPID/argsunchanged;
afterREADY/LOCALIZED/8ACTIVE/IDLE/noowner/disarmedZERO. ServedappJSbyte-match.
Map/registry/STOPissuer/Bridgeauthorization/MUXsourceSHA unchanged. SixevidenceVALID.
NoARM/source/lease/Goal/STOPpost orsignedreceipt fromagent. No physicaltests.

## Changedfiles/rollback

mobile_app/backend/mit_sessions.py, mobile_app/web_control/app.js onlyproduction.
review_idle_fix.patch recordsdiff. Backupsmit_sessions.before.py/app.before.js.
AtnoGoal/noowner/disarmedZERO restoretwofiles andAPIrestartonlyifrollbackneeded;
noROSrestart/mapchange/evidencereentry. Tests/reportsourcehashes/checkpointpreserved.

## Operator next

F5, PINlogin(oneforegroundtab), LẤYCONTEXTNAV2, verify6autofilledchecks andexplicit
operatorapproval, then KÝREVIEW&NHẬNQUYỀNNAV2. NewGET gate shouldreportready; ifnot,
UIshowsconcretereasons. WaitnewSTOPACK/NAV2SELECTED, thenoperatorphysicalcheck/
MỞKHÓAĐIỀUKHIỂN, selectshortgoal/preview/XÁCNHẬNHÀNHTRÌNH/XÁCNHẬNTHỰCHIỆN.
Signedreviewproductionnotyetconfirmedbyagent; operatorclickrequired. Noevidence
reacceptance orrobotrepeat requested.
