# NAV2 authority after reboot — 24 October 2026

## Evidence / first failure
Boot ab10b8aa-aa9f-4e7a-a9c0-e434ed46fc26. API PID1233 remained running.
Current map combined SHA 023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec.
Current Nav2 READY / LOCALIZED / IDLE, no active Goal; MUX STOPPED, no lease/source,
DISARMED, output [0,0]. Registry 6/6 VALID. Unauthenticated GET session_valid=false
is observer-relative and is NOT proof the operator PIN expired.

Current-boot journal proves PIN14:41:12UTC, review POST20014:43:21, source200,
ARM20014:43:25. Four WEB_IDLE_TIMEOUT events14:43:55,14:44:51,14:45:52,14:47:07:
idle30.00–30.04s, receipt TTL still85–86s, heartbeat.23–.93s. This is actual
policy idle revocation, not missing review after reboot or receipt TTL expiry.
Later PIN14:47:47, review/source20014:48:23, NAV2 READY14:48:25, ARM14:48:26.
Session11e930916f6f428308416e6d5530258f, connection4b355f42d42eb59853e07a87;
receipt correct current boot/map, issued1792853303.085, expires1792853423.085.
Binding accepted by Bridge and MUX; no evidence of wrong receipt binding.
14:49:12 OPERATOR_RELEASE request while READY/ARM, idle11.47s, TTL70.55s;
epoch11→13, actual lease5daa579551cd4520b32be443dd2f7c2c withdrawn. Caller intent
not recorded; Web blur/hidden/pagehide and explicit release can send this action,
so do NOT label this definitively a human button press or a timeout.
No nav/goal POST in captured current-boot journal.

## Confirmed UI defect and fix
Actual app armControl(inDialog) ran slow passive readiness AFTER ARM. Existing
script observes ~8s; current-boot ARM→readiness responses10–15s and explicit
START_PROOF_REQUIRED transitions (ACK ages12–17s) show repeated stale preparation.
No saved historical readiness response bodies; do not invent their contents.
Move passive readiness BEFORE explicit ARM POST, fail closed on failed readiness,
preview generation or socket change; remove post-ARM slow inspection. Goal still
requires existing5s preflight cache, freshSTOPACK, signedreceipt, NAV2 SELECTED,
operatorARM and explicit finalconfirmation. No timeout/cache extension or replay.

Reconcile backend/session/connection/owner revocation with preview/readiness and
ARM acknowledgment: clear stale intent, fence pending callbacks, clear unsigned
review context/confirmation; preserve evidence paths/hashes. Show current authority
and release reason, not stale signed-success text. Same-owner STOP preparation
preserves preview; server continues to validate epoch/lease/ACK.
No auto signing, ARM, source acquire, STOP refresh, lease renewal or Goal added.

## Deployment and tests
Only mobile_app/web_control/app.js changed. Candidate tests before deploy; initial
safety script refused deploy because public status lacks token-scoped web_authority;
corrected observer reads existing /control/state. Real safety checks all passed,
atomic static-file replacement; no API or ROS restart. Wrong /control/app.js probe
404 corrected to /control-assets/app.js, actual served bytes match source.
8 actual-function JS regression scenarios PASS, existing pending/stalecallback JS
regression PASS, Node syntax PASS. Chromium live6autofill/F5/newtab/edit preservation/
map-switch/zeroPOST PASS; modal fixture remains MOCK, not physical Goal acceptance.
API policy/backend untouched; reuse19 prior APItests, not claim rerun.
New operator Goal / Android physical result NOT VERIFIED.

## Operator sequence
Keep one foreground Web tab. Ctrl+F5 → PIN if required → LẤY CONTEXT NAV2 →
review existing six VALID entries and explicit attestations → KÝ REVIEW & NHẬN
QUYỀN NAV2 → wait NAV2 SELECTED → choose short Goal/preview → XÁC NHẬN HÀNH TRÌNH.
Wait passive readiness, confirm physical STOP readiness, ARM IN THE MODAL, then
XÁC NHẬN THỰC HIỆN. Do not ARM before slow readiness; do not switch tab/window
while holding authority. Receipt/idle limits unchanged; expired authority requires
fresh signing, expired preview requires a new preview. No physical acceptance repeat.
If another blocker appears, preserve exact readiness reason; do not repeatedly ARM.

## Rollback
Only while noowner/disarmed/ZERO/noGoal: restore app.js.before to
mobile_app/web_control/app.js; Ctrl+F5. No ROS/API restart needed. Evidence, policy,
map, backend and runtime safety untouched. patch.diff and SHA256SUMS.txt retained.
