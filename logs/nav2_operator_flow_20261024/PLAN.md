# NAV2 operator flow implementation plan

Goal: stop false inactivity during real UI use and remove the visible ARM/re-sign dead ends.
Spec: operator P0 request24Oct; no physical actions or acceptance repeat.
Architecture: existing PIN/connection/web_manual/MUX state machine. Add bounded,
owner/epoch/sequence-validated activity POST from trusted human UI events; preserve
absolute receipt and30s actualidle. No periodic activity timer or heartbeat renewal.
Files: mit_sessions.py(activityroute), app.js(UI events/review/ARM routing), targetedtests.

- [x] RED: activity HTTP route under ongoing real interactions>30s, expired/foreign/stale denies.
- [x] RED: main ARM reaches preview/modal, validowner review skips signer, actual UI event qualifies.
- [x] Minimal fix; preserve MUX/PENDING and STOPproof/ARM/Goal authoritative gates.
- [x] GREEN: realhandlers and actualJS; PENDING→SELECTED, staleproof/ARMdeny/Goalonce,
  reconnect/noresume, ignored synthetic events, inactiveidle expiry; mocks only robot boundary.
- [x] Deploy afterIDLE/noowner/disarmed/outputZERO/noGoal; APIonlyreload; verify servedcode,
  healthyNav2/evidence and single readonlybrowser. SaveSHA/rollback/checkpoint.

Review focus: latecallbacks afterrevoke; otherclient; heldpointer not fabricatedactivity;
reviewwhilepending; slowpreflight beforeARM; duplicateGoal; realreceipt expiry.
No git repository integration required. Existing tests reused; no broadPASSaudit.
