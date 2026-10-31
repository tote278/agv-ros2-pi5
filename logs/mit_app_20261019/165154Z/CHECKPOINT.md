# MIT V3 P0 — PARTIAL SOFTWARE VERIFIED / MOTION BLOCKED
Updated 2026-10-19T17:02:48.027758+00:00

Baseline `TOTE_AGV_V2.aia`, builder and control_center.yaml unchanged (SHA evidence).
`TOTE_AGV_V2_1_DEMO_FIX.aia`: MISSING in targeted workspace mobile_app/logs inventory.
Reused V2 archive structure and existing mit_app/rebuild_aia.py Designer/Blocks helpers.
New app is native Designer/Blocks, no WebViewer/JS/demo/icons/extensions.
Two real ZIP AIA artifacts, unpacked .scm/.bky/project.properties and reproducible
builder. Server coursework hash outside repository mode0600; PIN unchanged.

| Criterion | Result / scope |
|---|---|
| UI_DONE | PARTIAL: native login, dashboard, manual, settings; Android layout not rendered |
| AIA_STRUCTURE | PASS: archive/XML/references; block definitions checked against MIT upstream |
| AIA_IMPORT_PASS | NOT_TESTED: no authenticated MIT import/build session |
| APK_BUILD_PASS | NOT_EXECUTED: Java/Ant/Android build toolchain unavailable; no APK created |
| API_CONNECT_PASS | HTTP health reachable; production ROS ready=false |
| REAL_TELEMETRY_PASS | BLOCKED: current boot has no mapping/Bridge/MUX data |
| MANUAL_AUTHORITY_PASS | OFFLINE HTTP connection tests PASS; live NOT_TESTED |
| MANUAL_COMMAND_PATH_PASS | OFFLINE Blocks intent tests only; real WEB grant BLOCKED |
| PHYSICAL_MANUAL_CONTROL | PENDING_OPERATOR, NOT READY to drive |
| MAP_DISPLAY_PASS | NOT_IMPLEMENTED in native V3 P0 |
| NAV2_INTEGRATION_PASS | NOT_IMPLEMENTED; existing API unchanged |
| PUBLIC_RELEASE_READY | PENDING: source artifact only, no Android validation |

New targeted tests: HTTP-session8 PASS, coursework-login2 PASS, native Blocks13 PASS.
No historical suites, no ROS build, no motion/ARM/Goal/serial actions. Runtime API PID988
was NOT reloaded. Source edits await controlled deployment; no runtime PASS claim.
Evidence: `logs/mit_app_20261019/165154Z`.

## Exact hard blockers
1. API `manual_open_loop_status` and arm_gate accept open-loop only for KEYBOARD.
   Bridge commissioning_authorization.py:337 and MUX node.py:27 require
   allowed_sources=['KEYBOARD'] for LOCAL_KEYBOARD/MAPPING_020_V2. An Android WEB
   client cannot impersonate that scope or use its operator key/receipt. Current
   user constraints preserve these policies; no changes made to them.
2. Existing WEB API clamp MAX_LINEAR=.10, not .20. Native app reads capabilities,
   shows this bound, sends min(selected speed, API bound); no silent speed escalation.
3. Current API ros_ready=false, MUX UNAVAILABLE, mode IDLE, no current STOP ACK.
   Previous mapping PASS is historical. No reload because current zero/STOP proof absent.
4. Actual import/build/lifecycle/multitouch/network performance requires Android.

P0 is NOT complete. Do not use mock success to certify robot control. Next decision:
review explicitly whether the existing signed open-loop policy may admit source WEB
with client binding; this requires a separate approved policy change across existing
verifiers, not merely an app PIN. No new controller or framework is proposed.

Changed source:
- mobile_app/backend/agv_mobile_api.py
- mobile_app/backend/mit_sessions.py
- mobile_app/tests/test_mit_http_session.py
- mobile_app/tests/test_coursework_login.py
- mobile_app/mit_tote_agv_v2/build_native_v3.py
- mobile_app/mit_tote_agv_v2/tests/test_native_v3.py
