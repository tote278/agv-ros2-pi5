# WEB idle / authenticated heartbeat / release binding — 2026-10-20T09:59:39.648173+00:00

## ROOT CAUSE / contract kept
`mobile_app/backend/mit_sessions.py`: WEB_IDLE_SEC=30 is an existing intentional no-operation ownership-release policy. Old advance_web combined four unrelated causes into WEB_SESSION_EXPIRED_OR_IDLE: invalid PIN, missing heartbeat, absolute WEB grant TTL, and now-activity>=30. activity was set on acquire and successful nonzero teleop only; accepted operator ARM did not count. Therefore acquire~15s -> ARM~19s -> idle release~45s matches source logic without needing WebSocket disconnection. No evidence of mixed browser/Pi clock caused this timeout: idle/heartbeat/grant deadline all use server monotonic; signed receipt expiry uses the existing verifier's wall+monotonic checks.

Additional proven regressions:
1. Release barrier always removed control_connections[ident], including still-connected authenticated browser WebSocket. PIN could still appear valid but no authenticated link remained for source acquisition. Release now preserves only a live, same-token browser connection after ACK/revoke, never its driving owner/ARM/lease. Actual disconnect removes link immediately. HTTP_APP keeps its original explicit close/reopen lifecycle.
2. Browser interval executed updateStatus() before sending ping. A render exception prevented that tick's ping; repeated exceptions could expire an otherwise open socket's authenticated heartbeat. Separate heartbeat/render intervals now prevent this dependency.
3. READY registry could persist after MUX source/lease was actually lost. That transition now starts STOP/revoke/release with WEB_SOURCE_LEASE_LOST rather than presenting a false READY. No MUX policy changed.

## Exact time behavior after patch
- PIN/transport heartbeat is liveness, NOT operator activity. Browser budget3s, HTTP_APP500ms unchanged; motion deadman unchanged.
- Existing 30-second ownership idle limit unchanged. Explicit successful ARM and accepted nonzero operator commands update activity. Opening a socket, receiving telemetry, pings, hidden tabs and automatic timers do not update activity. Failed/repeated unauthorized ARM cannot keep an owner alive.
- Thus an idle selected source/ARM remains for AT MOST30s from the last accepted ARM or drive command, and may end earlier for signed TTL/PIN/heartbeat/fault/release. At >=30s, release starts fail-closed, immediately disarms and requests STOP. Owner NONE is published only after NEW STOP/ACK and revoke confirmation. Nav2 active-goal exception is unchanged.
- Existing absolute signed WEB grant <=300s and actual PIN TTL are NOT extended. WEB020 still needs its separately signed physical review. No receipt reissue/renewal occurs on heartbeat or idle timeout; explicit reacquisition creates a different signed session and current context.
- Reasons now distinct: WEB_IDLE_TIMEOUT / WEB_HEARTBEAT_TIMEOUT / WEB_PIN_EXPIRED / WEB_SESSION_EXPIRED / WEB_CONNECTION_NOT_OWNED; actual MUX loss WEB_SOURCE_LEASE_LOST; revoked Bridge grant WEB_AUTH_REVOKED.
- STOP ACK freshness remains <=5s at the existing start/ARM/STOP verification boundaries. ACK aging does not itself expire the authenticated session. UI labels an otherwise armed/idle UART_STOP_PROOF failure START_PROOF_STALE with explanation; the underlying FAIL check remains FAIL. No stale ACK accepted, no automatic ARM/refresh/nonzero inserted. Moving-state protection remains entirely existing Bridge/MUX behavior.

## Minimal deployed files
- mobile_app/backend/mit_sessions.py: separate reasons; monotonic idle/TTL/heartbeat fields; accurate owner release and live browser link preservation; READY invalidation on real source loss; transition-only WEB_READY / WEB_RELEASE / WEB_RELEASED logs. Logs contain server monotonic, connection ID, reason, source, idle/TTL/heartbeat ages, STOP sent/ACK stamps; never PIN/key/receipt/token. No 20Hz log spam.
- mobile_app/backend/agv_mobile_api.py: accepted ARM counted as explicit operator activity; disconnect drops authenticated connection even during release; nonzero activity categorized; WebSocket telemetry carries per-client web_authority timing/phase.
- mobile_app/web_control/app.js: render-independent 1Hz heartbeat; countdown/reason from server; NONE clears local claim/ARM acknowledgement; visibility/blur/pagehide release retained; focus never reacquires/reARMs; stale-start-proof classification.
Exactly3productionfiles +63/-7, backed up in backup/, exact SHA in before_sha.json/after_sha.json and changes.diff. No Bridge/MUX/ROS package change, no build needed. No map/Nav2/EKF/TF/LiDAR/encoder/firmware/ultrasonic/limits/timing changes.

## Regression evidence / 120s policy test
red_verified.log reproduces real code failures (7failed,1passed) after fixing test fixture clock initialization; initial red.log includes fixture setup errors, not product evidence. red_ui_verified.log reproduces render exception preventing ping; node absent from default PATH was handled using existing pi-node toolchain, no package install.

11new targeted server tests PASS in targeted_final.log, fake keys/transports only, plus JS checks PASS in ui_final.log. Python AST and existing Node --check PASS. No historical/Nav2 suite rerun. TestClient exercises actual WebSocket handler with fake ROS transport and authenticated TEST_ONLY token; it is not a real PIN session on Pi.

| Elapsed since explicit ARM | State expected / observed in deterministic TEST_ONLY timeline |
|---|---|
|10s|READY, sourceWEB, ARM retained, heartbeat authenticated, idle20s remaining|
|20s|READY, sourceWEB, ARM retained, idle10s remaining|
|30s|STOP -> revoke -> NONE, ARM cleared, reason WEB_IDLE_TIMEOUT|
|60s|NONE; connected browser PIN link retained, no automatic regrant|
|120s|NONE; old epoch/command rejected409; explicit acquire generates new session/context|

This 120s test PASSES THE EXISTING30s POLICY. It does NOT claim a stationary armed owner survives120s. Full machine-readable timeline: test_only_120s_timeline.json, labeled FAKE_ONLY. Tests also prove missing heartbeat/TTL/PIN/wrong-client failure reasons; actual signed gate expiry despite recent activity; stale ACK stays a start-gate failure; old commands denied; distinct new receipt after revoke; competing browser denied; genuine disconnect removes binding; MUX loss cannot remain READY. JavaScript covers render failure, closed socket, visibility/blur, no focus regrant, countdown, server NONE and intact underlying stale STOP FAIL.

## Deployment / real runtime boundary
Pre-reload real priority STOP at 2026-10-20T09:56:34.329656+00:00, ACK19.442ms and observedage0.056s, MCUstop/PWM00/noowner/nolease/disarmed. Existing operator-controlled motor power was not inferred or asserted from telemetry; no motor/ARM/motion test performed. Current approval covers API-only software reload, with verified idle/STOP gates.

Restarted ONLY agv-mobile-api.service once after fresh proof; owners_final.json: {"/dev/ttyUSB0": ["57125"], "/dev/ttyUSB1": ["8856"], "api": "MainPID=66067"}. Bridge/UART and MUX/core/Nav2 were not restarted. API ROSready=true/mock=false; NAVIGATION/AMCL LOCALIZED remains unchanged. cmd_vel_topology.txt shows soleMUX publisher / Bridge subscriber; control_topology.txt soleAPI publisher. runtime_final.json disarmed/ZERO/noowner. Anonymous real production WebSocket ping/pong + real telemetry PASS (real_websocket_readonly.json); no control request sent.

REAL_PIN_NOT_VERIFIED: Codex has not accessed/extracted a user's authenticated PIN token or sent ARM/nonzero on production. Thus real-browser PIN acquire->ARM->idle/release with this patch, touch behavior and actual movement are NOT VERIFIED. Recent pre-task events show actual operator ARM and OPERATOR_RELEASE but do not reconstruct every video timestamp or prove this patch under that real session. No fabricated physical/session PASS. api_journal.log and events_before.json preserve available evidence. Transition logs now allow the operator's next real session to be traced precisely without exposing credentials.

## Next operator action / remaining boundary
Refresh Web and authenticate PIN again after this API restart. Explicitly acquire WEB; observe countdown and the separate reason. If operator elects to ARM after real safety checks, ARM itself starts a fresh30s activity window. Not sending drive commands for30s intentionally returns authority; live PIN connection stays available for an explicit fresh acquire without restarting Pi. Heartbeat never silently preserves ownership or reARMs. Physical motion/STOP acceptance remains operator-only.

Rollback NOT_EXECUTED; ROLLBACK.md restores exactly3files, retaining all previous keyboard/UART/manual-source fixes. Broad historical Markdown audit remains INCOMPLETE and is not relabeled PASS.
