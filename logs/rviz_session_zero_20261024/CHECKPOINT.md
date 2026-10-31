# RViz NAV2 session + ZERO lifecycle — DEPLOYED

Issue date24Oct2026 UTC; local working day25Oct UTC+7. Supersedes the Terminal
activation requirement and unresolved NAV2 ZERO limitation in
logs/rviz_direct_restore_20261024/CHECKPOINT.md.

## Root cause / history

11Oct original BT log has Goal succeeded at13:40:53.376191UTC and13:55:42.337314UTC:
logs/mit_web_authority_20261020/nav2_final_recovery/historical/bt_navigator_33786_1791725627092.log.
The old launch retained /goal_pose→BT and smoother→/cmd_vel→Bridge. It predates
current MUX; no invented claim of a historical NAVIGATION_SUPERVISED signedlease
or exact client identity for each successful Goal. Keep current MUX motor path.
The24Oct remap/proposal/per-goal Terminal workflow was already rolled back in
the preceding checkpoint; /goal_pose now reaches native BT again.

Three code-proven bugs prevented a usable multi-Goal session:
1. MUX ingest stored NAV2 ZERO as frame(sent,0,0). tick expired this stored frame
   at250ms exactly like missing NONZERO, deleting lease/ARM despite fresh signed
   renewals. This is COMMAND input expiry, not heartbeat or receipt expiry.
2. Web main ARM button forcibly opened Goal preview/modal. blur/visibilitychange
   unconditionally released owner, so switching to RViz could revoke the session.
3. Idle manager exempted NAVIGATING from30s idle but immediately counted the whole
   completed Goal duration as idle. A >30s Goal could lose source on completion.

## Minimal changes

- src/totet_command_arbiter/totet_command_arbiter/core.py:
  WEB/NAV2 accepted ZERO sets frame=None, preserving current valid session only.
  Sequence/lease/timestamp validation precedes this. No ZERO publishing loop.
  Fresh later NONZERO starts normal250ms deadman again. KEYBOARD unchanged.
- The SAME core.py is atomically installed into the existing frozen overlay:
  logs/mit_web_authority_20261020/speed020_completion_073550Z/stage/src/
  totet_command_arbiter/totet_command_arbiter/core.py.
  New source/artifact SHA256:
  40d16e4929f543742b48e891d55d2d5e46035c6640aef8827ccc9b58cf773f6c.
- mobile_app/web_control/app.js: main ARM uses existing physical-readiness checkbox,
  passive readiness first, then existing ARM endpoint; no target/preview/modal or
  Goal dispatched. HTTP response must explicitly confirm armed; real telemetry
  still determines command readiness. Epoch/socket changes reject stale ARM.
  Native NAV2 owner persists on focus/visibility loss; this does NOT renew idle,
  receipt or PIN. Manual focus-loss ZERO/release retained; pagehide/socket loss,
  operator STOP/release/logout still revoke. No auto ARM/sign/reacquire/resume.
- mobile_app/web_control/index.html: existing page describes initial session ARM
  plus RViz GoalTool. Existing receipt default selected300s within unchanged
  maximum300s (previous default120s), visible/editable. No increased policy limit.
- mobile_app/backend/mit_sessions.py: NAV2 uses same30s idle window starting when
  a running Goal completes successfully/cancels/becomes idle. Tracks lifecycle
  separately from real operator activity; does not rewrite activity or expires.
  True abandoned session still releases after30s; heartbeat is never activity.
- Two existing test fixtures repaired after proving three failures also occurred
  against the BEFORE production source: hard global cap test used obsolete .101
  (current global cap already.20, now tests .201); fake Node lacked guard={}. No
  production velocity limit changed. These are test_core.py and
  test_stationary_cadence.py, exact backups retained.

No new API, CLI, supervisor, controller, node architecture, signer, publisher or
per-Goal confirmation. Existing optional Terminal file retained for rollback;
it is NOT required. Existing Web provides the authenticated owner heartbeat.
No encoder/firmware/Bridge/map/AMCL/EKF/TF/LiDAR/Nav2 planner/controller changes.

## Distinct lifetimes / controlled behavior

- Command deadman250ms: missing last NONZERO stops and REVOKES. Explicit ZERO
  ends the command, so absence of a NEW command while stationary is not stale
  velocity. Zero output remains zero; no replay or re-ARM.
- Signed operator renewals at MUX: unchanged300ms bound; missing renewal still
  revokes even after ZERO. No endless lease from this patch.
- Owner WebSocket heartbeat: unchanged3s for browser; HTTP_APP500ms and local
  keyboard300ms unchanged. Switching focus is not connection loss. Browser
  suspended beyond heartbeat limit safely loses authority; no timeout expansion.
- NAV2 receipt: original absolute bounded TTL, max300s. Actual expiry/revocation,
  signed identity/map/boot changes and health failures still stop, even when idle.
- Operator idle: unchanged30s; NAVIGATING is not idle, completion starts idle.
  New RViz click is actual operator intent through existing callback, not a timer.
- Fresh STOP ACK/start-zero handshake, MUX sole owner, physical cutoff, software
  STOP/watchdog and deliberate initial ARM retained. No forged proof/receipt.

## Tests / evidence boundary

RED before fix: Goal1 velocity→ZERO→real/fake5s gap→Goal2 failed because MUX
became STOPPED; long-Goal completion idle tests also RED; UI lacked direct ARM
and safe focus transition. GREEN results:
-69 MUX-package + real ROS pipeline tests PASS (domain181, LOCALHOST discovery).
-68 P0/API/receipt/ACK/authority/reconnect/idle tests PASS.
-7 new JavaScript scenarios PASS +3 existing JS regression scripts PASS.
-Actual Chromium page:6VALID auto-filled, unchecked attestations; explicit ARM
  simulated inside browser without Goal/modal; focus does not RELEASE. All
  production nonGET requests0; no production authentication or authority action.
-Python syntax/JS syntax PASS. Isolated symlink-install MUX package build PASS;
  install/setup sourced and package prefix checked.

ROS pipeline used ACTUAL executor, actual Nav2Input and CommandArbiter in a
separate domain181, with TEST key, simulated safety and Bridge. It received
NONZERO→ZERO→5 wall-clock seconds with NO velocity publishing→new NONZERO using
same lease/ARM; STOP then denied replay. This is not an actual NavigateToPose
completion or physical motor test. Physical Goal1/arrival/pause/Goal2 after this
patch remains NOT VERIFIED until operator tries. No Codex ARM/Goal/sign/lease.

Initial broad test invocation had source import/domain setup errors; safety
assertions blocked ROS construction in domain7. Corrected to explicit source
PYTHONPATH/domain181. Three obsolete fixture failures reproduced against backup
source (baseline_existing_test_failures.txt), repaired as above; final suites
have no failures. Existing Starlette anyio deprecation warning remains.

## Deployment / live verification

Fresh guards verified IDLE/noGoal/noowner/DISARMED/outputZERO/freshPWM0/0.
Stopped only API to prevent a control race, terminated only old MUX7611, updated
existing frozen core atomically and started one replacement MUX83923 with same
entrypoint/params/overlays. API73799→84016, started18:40:11UTC. No ROS/Nav2 restart.

Protected processes unchanged: adapter7612, Bridge9069, EKF9244, LiDAR9362,
map_server10977, AMCL10978, BT73634. New MUX import path/hash verified from its
actual interpreter environment, journal stage VERIFIED. Launcher already points
to this frozen overlay, so reboot will use the corrected core too.

Final read-only state: NAVIGATION, Nav2 READY/LOCALIZED,8ACTIVE, nav/command IDLE,
no Goal/cancel, noowner, DISARMED, outputZERO/PWM0/0. Map10Oct unchanged; combined
SHA023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec.
Registry6VALID; map/issuer/registry/Nav2params/robot geometry SHA unchanged.
Final graph: sole MUX publisher /cmd_vel→Bridge; smoother /command/nav2_raw→
existing adapter; BT subscribes /goal_pose. RViz publisher absent at final sample
(operator client not connected at that instant); not falsely reported connected.
API direct_route_available=true. LAN192.168.137.208; Tailscale100.109.41.107.

## Operator — no Terminal activation

1. Open http://192.168.137.208:8765/control once; Ctrl+F5 to load current JS.
2. Login PIN; existing NAV2 review shows6evidence paths/SHA automatically.
   Explicitly confirm existing evidence and KÝ REVIEW & NHẬN QUYỀN NAV2 once.
   This is permission for this session, not repeating any physical acceptance.
3. Wait SELECTED; check existing STOP/cutoff readiness checkbox and press
   ARM PHIÊN NAV2 / RVIZ once. Wait actual armed owner telemetry.
4. Keep this page/connection open (may switch focus to RViz). RViz2DGoalPose:
   click target and drag heading. No Terminal, preview, modal or GO per target.
   A new RViz Goal uses existing native BT preemption; no second API Goal sender.
5. STOP/emergency/cutoff as required. Closing/refreshing/reconnecting session,
   abandoning it30s or absolute receipt expiry requires fresh deliberate authority
   and ARM; evidence remains saved. No automatic resume of old Goals.

An authenticated session start cannot be removed under current signed-authority
policy without a separate policy change. Native ROS Goal receipt alone never
means permission for motor output. This patch preserves that boundary.

## Rollback

Exact before-files under backup/; patch.diff + SHA256SUMS retained. Only at
noGoal/noowner/DISARMED/ZERO/freshPWM0: stop API, stop exactly current MUX PID,
restore root core AND frozen overlay core plus app.js/index.html/mit_sessions.py
from backup, restart single existing MUX with saved original argv/overlays in
deploy_before.json, start API, verify graph/telemetry. No restore of whole project,
map, evidence registry or STOP policy. Do not run deploy.py again blindly (its
artifact-before SHA guard intentionally rejects an untracked/repeated update).
Tests may restore their two backups if needed; production bounds stay unchanged.

Broad daily Markdown audit remains PARTIAL; targeted scope follows operator.
