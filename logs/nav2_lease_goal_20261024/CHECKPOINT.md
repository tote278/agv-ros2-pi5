# P0 WEB_SOURCE_LEASE_LOST / Goal —24Oct2026

## Root cause this occurrence (UTC+7)
22:17:24.991 review signed;22:17:27.655 NAV2 READY/SELECTED;22:17:29 ARM.
22:17:41–42 seven nav/cancel requests; source still existed afterwards.
22:17:47.520 Initial pose requested (POST /localization/initial_pose200).
22:17:47.523 DISARM MANUAL_PROTECTION_LOST as localization became WAITING.
22:17:47.626 WEB_SOURCE_LEASE_LOST, MUX STOPPED reason ARM withdrawn.
At loss: idle18.6207s, receipt97.2978s remaining, heartbeat.662s, PINvalidtrue.
Connection6b4af6aebe8ef3b768f1a504; old leaseecd3e667324e4f17bdb6414fa570cb0b;
old generation4a3dce2a4c1e4913981c7641e0239dbd→1839e5d2bd694556b8196428f16955b9;
commandepoch18 atselection,26 atloss,27 release. No preceding idle/TTL/heartbeat
expiry for this lease. Backend protection was correct; localization endpoint/UI
allowed the conflicting operation rather than rejecting it before mutation.
No Goal POST, no NavigateToPose admission in captured window. SOURCE_NOT_SELECTED
and missing signed authority are downstream effects. All raw events and full API
journal window retained; see TIMELINE.md. Client click intent cannot be inferred
from request logs; do not accuse operator of intentionally relocalizing.

Separate events:22:16:36 actual idle30.031s revoke (receipt84.519s/hb.176s).
22:18:17 signed again,22:18:19 READY,22:18:21 ARM,22:18:34 staleSTOPprepare,
22:18:46 OPERATOR_RELEASE request. Caller unknown (explicit/blur/hidden/pagehide);
not reclassified as timeout. Laterlease not merged into earlierfailure.

## Patch
mobile_app/backend/agv_mobile_api.py: initialpose rejects reserved source/ARM
before publication with INITIAL_POSE_REQUIRES_RELEASE. Valid Goalpreview and
explicit passive preflight invoke bounded operator activity helper.
mobile_app/backend/mit_sessions.py: navigation_operator_activity guarded by owner,
auth/liveconnection/READY/receipt/idle/currentnavigationauthority; updates only
activity, never TTL/receipt/lease/ARM. Policy documented in POLICY.md.
mobile_app/web_control/app.js: prevents entering initialpose with authority;
after explicit review/source request selects Goal UI mode only (no motion).
Top-level ARM explains required Goal-modal flow; ARM remains explicit inside
modal after passive readiness. Final confirmation no longer runs another slow
preflight/automaticprepare after ARM; server POST checks all gates, no replay.
Evidence and signed acceptance policy unchanged, no TTL/deadman/ACK extensions.

## Verification / deployment
39 Pythontests PASS (15 activity/initialpose scenarios +1 actualMuxAuthority60s
renew test +19 existingGoalhandler regressions +4 transport tests).
12 actualJS scenarios PASS (8 priorauthflow +4 goal/initialpose/doubleclick/noReplay).
Python syntax and Node parse checked. Chromium live6VALID/F5/newtab/map binding/
noautocheck/noPOST PASS. Test adapters fake authority/action; no production PIN,
review, lease, ARM, InitialPose or Goal POST by agent. No robot motion test claimed.

Before deploy: actual IDLE/noowner/DISARMED/outputZERO/noGoal. Only API restarted
1233→19048 at15:27:11UTC; ROS/Nav2 not restarted. Afterdeploy READY/LOCALIZED,
8ACTIVE/IDLE/noGoal, MUXSTOPPEDZERO, sixVALID, servedJS byte-match. New API context
requires operator PIN/sign again; physical evidence remains autofilled. Real Goal
and remote operator session stability remain NOT VERIFIED after this patch.

## Operator
Ctrl+F5; PIN; LẤY CONTEXT NAV2; inspect6autofilledVALID evidence and explicitly
confirm/sign KÝ REVIEW & NHẬN QUYỀN NAV2. Wait SELECTED. Choose ĐÍCH (not VỊ TRÍ
ROBOT), preview, open confirmation, wait readiness, physicalSTOP acknowledgment,
ARM inside modal, then XÁC NHẬN THỰC HIỆN once. Keep foreground. No need to enter
InitialPose again while already LOCALIZED. On genuine loss read reason and sign
fresh explicitly, never replay oldGoal.30sidle/receiptTTL remain enforced.

## Rollback
Only when noowner/disarmedZERO/noGoal: restore corresponding *.before backups
from this folder to backend agv_mobile_api.py,mit_sessions.py and web_control/app.js;
restart only agv-mobile-api.service, Ctrl+F5. ROS/evidence/map unchanged.
