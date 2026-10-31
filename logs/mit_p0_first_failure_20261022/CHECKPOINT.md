# MIT V3.4.5 P0 — first failure / transport boundary

Evidence collected 2026-10-22 UTC; handoff 2026-10-23 UTC+7.
P0 Android stability remains IN_PROGRESS. No V3.4.6 AIA was generated: the
remaining origin of the command/heartbeat gaps is not proven on Android.

## Root cause: proven policy failures, missing origin of the gap

Production intake at 14:37:07 UTC: ros_ready=true, mock=false, API PID984,
MUX PID40978, Bridge PID42451. Events retain 138 entries from the real trials.
The following are different connections; they must not be merged into one
assumed OPERATOR_RELEASE/timeout narrative. Times below are UTC on Oct22.

| Connection / epoch | Evidence order | What is established |
|---|---|---|
| d42980526557fc214dd91abc009ba555 / 12 | READY 14:26:55.954580; ARM 57.044580; NEW_MANUAL_INPUT 58.891471; WEB_RELEASE 59.795644, mux_reason=Command deadman expired; DISARM 59.795652 | MUX input deadman failed before API released the WEB session. Heartbeat age48.818ms, idle49.361ms, signed TTL277.315s, PIN valid. The session heartbeat/TTL were not the trigger. |
| 333b5e5780ca0fbbe211472953b78e6c / 9 | ARM14:26:28.304478; input29.184610; WEB_SOURCE_LEASE_LOST30.213220; mux_reason=Priority STOP, heartbeat69.059ms | Source loss is real; the earliest MUX reason is not retained. API MuxAuthority.observe can issue STOP after observing generation/lease loss and overwrite the preceding reason. Do not call Priority STOP the original cause here. |
| 3d8f5278c231fe5bbfbd6396d2054599 / 17 | ARM14:27:37.992258; input39.279815; ZERO40.423001; input41.985495; ZERO42.082696 and43.042282; WEB_CONNECTION_LOST46.390636 | ZERO events retained the same lease110d51b90be14c00b47d6339cfcf6509 and armed=true. A later heartbeat lapse517.931ms caused connection revocation, idle4.405s, TTL287.744s. |

Several other sessions lost connection with heartbeat age508.98–543.96ms.
Two OPERATOR_RELEASE events also exist (14:25:58.408129 and14:27:12.750662).
Without matching Android intent traces, they cannot be classified as a real
operator gesture or an app fault. They do not explain the deadman session above.

HTTP journal for the deadman session: teleop v34=2-692 returned200 at
14:26:59.491742; 2-693 returned200 at59.741842; 2-696 returned409 at59.801179.
The 250.100ms interval is between response log timestamps, **not** measured
MUX input acceptance. No stop/web_authority request appears between ARM and
this first409. Heartbeat2-110 returned200 at59.743777. HTTP200 proves route
completion, not MUX acceptance: TeleopSafety publishes through LeaseInput;
the asynchronous node can reject/expire before/while receiving that input.

STALE_COMMAND_EPOCH is consistent with disarm changing the epoch after revoke.
The journal does not retain response bodies/request command_epoch, so the exact
409 code for each historical request cannot be reconstructed from access logs.
Do not relabel every409 as STALE_COMMAND_EPOCH.

## START_PROOF_BLOCKED and UART

Source identifies START_PROOF_BLOCKED at
mobile_app/backend/agv_mobile_api.py:Runtime.refresh_web_stop_for_arm,
prepare_only=True, called by POST /api/v1/control/web_authority action=prepare.
It means failed ARM checks differ from the single UART_STOP_PROOF case; even
an empty failed set reaches this guard. It is not a code emitted directly by
the teleop route. Historical logs lack the response reasons and app intent,
so the exact failed gate and whether prepare was operator-triggered are unknown.
No proof is refreshed or ARM issued by this investigation.

Bridge log14:26:58.910513: Motion start ZERO seq92; waiting for ACK and executed
zero TEL. Command timeout14:27:00.342079 follows the recorded MUX loss. Intake
stop_transaction.last_motion_stop=null; its bounded UART trace was not retained
for this trial. No ACK age/UART epoch/accepted command sequence at the actual
MUX first failure is available. NORMAL_ZERO logs contain a cached MUX snapshot
before DDS execution: a nonzero output there does not prove motion after ZERO.
Production actual output-after-ZERO timing remains unverified for these trials.

Evidence files: intake.json, timeline.json, api_journal.json, bridge_pane.txt,
bridge_timeline.json, mux_pane.txt. They contain no PIN/token/key material.

## Keyboard fix comparison and runtime after reboot

Read keyboard Oct19 checkpoint
logs/manual_policy_20261019/input_smooth_024631Z/CHECKPOINT.md and current
tools/manual_teleop.sh, tools/safe_keyboard_teleop.py, command_mux_client.py.
The keyboard fix made input expiry send a nonpriority ZERO while retaining a
valid source, and moved synchronous HTTP ping off the20Hz input loop.
MIT already separates native heartbeat from rendering, but motion is bridged
through JS/native async HTTP with one request in flight. It cannot claim the
keyboard's direct DDS20Hz delivery merely from a100ms Clock setting. Shared
LeaseMux/LeaseInput/epoch validation stays unchanged. Do not copy keyboard
identity, source priority or auto preparation/ARM behavior into the app.

Actual /proc cmdline and PYTHONPATH resolution were checked, not only root
source. Launcher explicitly selects the frozen speed020_completion overlay
and local_expiry_fix Bridge overlay. Their source mtimes precede process start.

| Runtime artifact | SHA256, same as current root source |
|---|---|
| MUX core.py, PID40978 started14:21:12 | 52a08cc40dd6cf52093840b8c66d4002bcf069c34eec7aab255ddf7f61b5658d |
| MUX node.py | 3743c4593a8f25af6912499ab9c12345fcc25d069d1a9322d9b91ea1983f3ae8 |
| Bridge cmd_vel_usb.py, PID42451 started14:21:54 | 856d6af873433303d0c3651c11f4f4e9e2e8b8a5bfc7951e4bb7f3ae5f61e8e7 |

core.py contains the WEB ZERO frame=None lease-preserving patch. No evidence
that this reboot loaded the obsolete ZERO-revokes-owner implementation.
runtime_fingerprint.json and runtime_mtimes.json record path/hash/mtime/proc
evidence; this is launch/import resolution evidence, not a Python heap dump.

## Power/USB evidence is separate

power_crossboot.json records kernel boot IDs. Two previous boots show38
Undervoltage detected messages between12:31:05 and12:51:38 UTC, with CP210x
request0x12 status-110 at12:51:13 and12:51:36 in the second boot. Current boot
1ff48e0ded904ab1bd34c032c3972657 shows CP210x-110 at14:21:51.925646, before
the replacement Bridge started14:21:54. No matching kernel power/USB failure
is retained around14:26–14:27. get_throttled=0x0 during passive capture.
This does not disprove prior power faults or establish electrical health under
motor load. No software change can validate the supply or repair that evidence.

## Changes and tests in this investigation

Only two executable source files were added:

- tools/mit_control_trace.py: bounded read-only GET and DDS observer, wall/mono
  timestamps and boot ID; WEB input sequence/issued_at/lease/velocity, observer
  interarrival gap and publisher GID; MUX phase/output/STOP publisher; sanitized
  API events/epoch/grant/STOP ACK/UART context and Pi throttled state. No command
  publisher, POST, ARM, serial connection or secret/body dump. Observer receipt
  is explicitly mux_accepted=UNKNOWN. Observer GET RTT is not Android HTTP RTT.
- mobile_app/mit_tote_agv_v2/tests/test_transport_boundary.py: actual V345
  JS/shipped BKY interpreter/production motion route+sequence/MUX core and node
  methods, synthetic admission/health/IO and simulated time. No ROS init/motors.

Tests: initial13PASS/1FAIL; failure was an over-specific test expectation
WEB_CONNECTION_LOST. The fixture runs advance_web before registry expiry and
correctly reports WEB_HEARTBEAT_TIMEOUT. Changed only that assertion/comment;
targeted rerun1PASS,13deselected. All14 new scenarios now pass across those runs.
No production/app code was changed to satisfy the test. Logs boundary_initial.txt
and heartbeat_final.txt; detailed boundary_results.json.

- Hold60 simulated seconds at callback delays50/100/150/200/240ms: owner/ARM
  retained, ZERO on release, no prepare/release/close. Accepted maximum gaps
  100/100/150/200/240ms respectively; one ARM each.
- Delays250/300/350ms: deadman revokes as designed, outputZERO, no replay/autoARM.
  Thus continuous motion across the full50–350ms jitter range is **not supported**
  by this serialized transport under the unchanged250ms deadman. Safe lockout
  is a PASS of the safety assertion, not a PASS of continuous control.
- Variable50–350ms jitter for60 simulated seconds: same safe stop at the first
  excessive gap, one ARM, no automatic recovery/replay.
- Heartbeat delivery loss while motion remains responsive: heartbeat timeout
  releases; all-channel network loss: deadman first; synthetic transport health
  loss: commissioning/graph safety stop. Restoring delivery/health does not ARM
  or replay. The health test is not a physical power interruption test.
- Trace tests reject malformed input, remove PIN/token/key fields, issue only
  GET, and label observer receipt/RTT honestly. py_compile PASS on both files.
- Reused unchanged V345 evidence:30taps, held60s telemetry, Clock stall, stale
  epoch/reordered callbacks, STOP ACK and actual MUX ZERO contract. Prior V345
  checkpoint has exact scope/results; no whole-project rebuild or repeated
  UI/regression suite was needed.
- Live passive4s smoke:80 MUX status samples,28 GETs, no WEB motion inputs;
  /cmd_vel has exactly the arbiter publisher, command input/control/STOP each
  only agv_mobile_api. Observer GET RTT5.70–87.11ms, not a phone measurement.
  passive_smoke.jsonl and passive_smoke_summary.json. No motor/ARM commands.

Android AI Companion/APK/physical continuous control: **NOT VERIFIED**.
Physical power/USB interruption behavior: **NOT VERIFIED**. No new APK built.
No backend/MUX/Bridge patch or deployment; no ROS restart, timeout/safety/UI,
encoder, ESP32, mapping or Nav2 changes.16previous protected hashes unchanged.
Final GET17:12:02UTC: same API/MUX/Bridge PIDs, ros_ready=true, mock=false,
armed=false, epoch19, no owner, outputZERO, same138events as intake. An idle
unapproved MUX healthy=false is not evidence of a new sensor/power fault.

## Next operator trial: startup and read-only capture

Existing Mapping is running. Inspect it; do not launch another stack:

```bash
cd /home/nhomtote/robot_ws
tmux list-sessions
curl -fsS http://127.0.0.1:8765/api/v1/health
vcgencmd get_throttled
```

Only after an operator-controlled cold boot with no Mapping/MUX session:

```bash
cd /home/nhomtote/robot_ws
AGV_NO_ATTACH=1 bash ./start_mapping_tmux.sh ekf_promoted
bash tools/mapping_preflight.sh
```

These startup commands were not executed during this investigation. Before the
operator manually performs the trial, start the passive capture in another shell:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
python3 tools/mit_control_trace.py --ros --seconds 120 \
  --output "logs/mit_trial_$(date -u +%Y%m%dT%H%M%SZ).jsonl"
```

The observer adds about5GET status/s and2GET events/s; DDS callbacks do not send
control. Capture API journal simultaneously for request IDs/status timestamps:

```bash
journalctl -u agv-mobile-api.service --since '2 minutes ago' -f -o short-iso-precise
journalctl _TRANSPORT=kernel --since '2 minutes ago' -f -o short-iso-precise
```

Required synchronized Android records already emitted by V345: TOTET_MIT console
POINTER_DOWN/END, NATIVE_MOTION_DISPATCH, HTTP_REQUEST/RESULT/FAILURE,
HTTP_APP_HEARTBEAT, INPUT_PAUSE/DRIVE_GATE_CLOSED, PREPARE_INTENT and release
intent, with wall_ms/request_id/sequence/connection/epoch/nativeTrip/generation.
TotetApp.controller.diagnostics is a160-entry ring; stream console or collect
immediately after failure. Do not dump the controller, token or request headers.
Android console/logcat accessibility remains unverified; no adb device here.

Still missing: Android send/receive times and Clock/render gaps; full first409
code/reasons; exact MUX receive+accepted/rejected sequence/frame-age before
stop, alongside renew/generation, STOP publisher, Bridge ACK/TEL and UART epoch.
The external DDS observer cannot prove the MUX callback ran or accepted input.
If it observes timely inputs but MUX still deadmans, the next minimal diagnostic
proposal is a bounded in-process input/revoke ring in CommandArbiter, flushed
after ZERO with no signed payload/key. It is not installed/deployed here.
No backend fix should be proposed as a cure without that discrimination.

## AIA / SHA / rollback

No TOTET_AGV_MIT_V3_4_6.aia: no proven app fix in this investigation.
V345 source, builder and AIA remain unchanged. Existing importable artifact:
mobile_app/mit_tote_agv_v2/releases/v3_4_5/TOTET_AGV_MIT_V3_4_5.aia
SHA2568a3329132236cadd484ec3ba9f025714c36988b061ee6f22f0521c30c4bb5f38.
MIT Projects -> Import project(.aia) -> select this existing file. Keep V344
and all earlier artifacts for rollback; no production deployment to roll back.
Trace tooling rollback: stop its process; no service/ROS state is installed.
protected_final.json records protected hashes; SHA256SUMS.txt covers new code
and collected evidence (excluding itself and mutable daily audit snapshots).

Documentation read scope: reused the Oct22 full project audit and reread relevant
source/checkpoint deltas. Handoff crossed midnight UTC+7; per the latest task's
instruction against a whole-project audit, no new claim of full Oct23 read/audit
PASS is made. All current findings override older unavailable-runtime snapshots.
