from pathlib import Path
import json,datetime,hashlib
p=Path(__file__).parent;now=datetime.datetime.now(datetime.timezone.utc).isoformat()
after=json.loads((p/'after_sha.json').read_text());counts=json.loads((p/'diff_summary.json').read_text());live=json.loads((p/'runtime_after.json').read_text());stop=json.loads((p/'predeploy_stop.json').read_text())
for name,sha in after.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==sha
body=f'''# WEB010 selection / STOP refresh — {now}

DEPLOYED: exactly three production files; API-only reload once, PID79814 ->88565. Bridge57125, MUX35057, LiDAR8856 retained. No firmware/encoder/ultrasonic/Nav2/map/MIT/keyboard timing/limits changes. No physical receipt, production PIN/token extraction, ARM/nonzero/Goal by Codex.

## Proven causes and evidence limits

1. `app.js` previous acquireWeb (backup:285-294) selected profile solely from `number('linearSpeed')>.10`. It did not distinguish an operator's fresh WEB020 request from a restored form value and did not pin script version. The server's existing exact request routing is correct: explicit010 uses WEB_MANUAL_SESSION/WEB_MAPPING_010_V1; explicit020 invokes reviewed scope and rejects missing review at mit_sessions.py:468. There is NO captured request body proving a genuine <=.10 request was changed to020 server-side. Browser restore/cache is a reproducible possible cause, not a proven browser-forensics result. Current initialization/pageshow and explicit trusted input now separate high-speed intent; normal/acquire/reacquire010 stays010 independent of KEYBOARD .20. Missing020review offers consent-only fallback010 .10; rejecting the dialog sends no fallback. Both requested and granted profiles are shown.

2. `Runtime.refresh_web_stop_for_arm` previous2834 used a separate2s caller timeout although it assigned a3s state-machine deadline. Actual event at mono23603.736234753 timed out fromWAIT_SELECT with ACK23603.477444994, ACKage0.259s, STOPsent23603.459448195 (~18ms UART latency), PINvalid, heartbeatage0.309s, TTL284s. Thus this was NOT a5s-old ACK, deadPIN or sessionexpiry. Source also selected a replacement lease immediately after disarm without waiting for the old lease's withdrawal/new MUX generation, which `MuxAuthority.observe` correctly invalidates. No prior generation trace exists to prove that race was the sole cause of that particular live failure. Another actual WAIT_AUTH rejection at mono24055.038353859 discarded the Trigger reason code; the historical precise reason cannot be recovered from that generic event. Both errors are preserved in events_before.json, never reclassified as encoder/hardware faults.

## Patch

- agv_mobile_api.py:2822-2846: explicit prioritySTOP; WAIT_STOP_REFRESH barrier before reselect. One existing3s deadline owns the complete transaction; remove independent2s cutoff. No ACKTTL/MUXtimeout/sessionTTL enlargement. On failure include precise stage/reason. No ARM or saved velocity replay.
- mit_sessions.py:278-345: require current disarmedZERO/newACK and actual MUX STOPPED/noactive/requested source before refresh; signed WEB010 readmission remains through official issuer with SAME web_session and ORIGINAL expiry. After authorize_motion, wait for its own newer ACK (not the pre-authorization ACK), pendingfalse, context match; then select. STOP_PROOF_NOT_READY may take ONE bounded STOP-precondition retry within original deadline/expiry; invalid signature/source/expiry never retry. Propagate service reason. Phase-change monotonic traces record connection, command_epoch, context equality, MUX generation/phase, STOP sent/ACK/age and service reason, not tokens/secrets/receipt. Existing release/revoke barrier retained. Shared source verification remains; no Nav2 feature/suite work.
- app.js:286-314/840: explicit WEB profile intent; consent-only020->010fallback; requested/granted profile text. No source impersonation or limit upgrade.
- /control serves no-storeHTML with app.js?v=<SHA256>; same actual SHA was fetched successfully from production after reload. This proves the server-served asset, NOT that the operator's already-open browser has reloaded. REAL_BROWSER_SCRIPT_NOT_VERIFIED until browser refresh/network evidence.

## Verification

13 targeted Python cases PASS (`targeted_final.log`); new tests only, no historical suite. Includes running the original2s method on one isolated fake runtime to reproduce timeout with freshACK, then patched3s transaction completes after2.2s; old-lease barrier, missingACK failclosed, postauthorizeACK barrier, onepreconditionretry and hard refusal of expiry/signature rejection, contextchange, exact010vsreview020 routing, actual PIN hash verification + WS handler using TEST_ONLY transport, no-store/versionedasset. Complete fake WEB010 chain acquire/officialHMAC/testBridge/SELECTED/operator-explicitARM/newintent/ZERO/release; oldcommand denied. Nonzero/ARM only in fake in-process transport, noROS nodes.

JS syntax and `tests/test_profile.cjs` PASS: low010, restored.20/KEYBOARD.20 isolation, reacquire010, explicit020 rejection, fallback decline/consent, no ARM/motion request from acquire. Python syntax PASS. No ROS package build needed (none modified).

Runtime predeploy prioritySTOP once at {stop['issued_utc']}; STOP_ACK {stop['latency_ms']:.3f}ms, freshness {stop['ack_age_sec']:.3f}s when observed; same UART context, soleMUX and noowner/disarmed/ZERO verified. Freshness rechecked <=5s immediately before API reload. Raw numeric ACK sequence is not exposed: Bridge's existing matching-sequence validation was used, no fabricated sequence.

After reload: API ROSready=true/mock=false; actual anonymousWebSocket telemetry+pong PASS; exactly1 /cmd_vel publisher totet_command_arbiter,1 subscriber cmd_vel_usb; /command/control exactly1 publisher agv_mobile_api; USB0Bridge57125/USB1LiDAR8856 retained. API88565. MUX STOPPED/armedfalse/noowner/nolease/output[0,0], PWM0/0. Evidence runtime_after.json/topology_after.json. Current admission remains ungranted; old ACK becoming stale while idle is expected, never presented as fresh motion proof.

WEB010 REAL LIVE GRANT AFTER PATCH = REAL_PIN_NOT_VERIFIED. Prepatch real events prove010READY/ARM had been reached, but are not claimed as postpatch proof. No operator PIN/token was accessed. WEB PHYSICAL MOTION = NOT_VERIFIED. Browser tab was still making read-only requests after reload; no proof it fetched the new versionedJS. Do not mark P0 physical PASS or invent a real session.

## Scope / rollback / next boundary

Diff totals +{sum(v['added'] for v in counts.values())}/-{sum(v['removed'] for v in counts.values())}; exact manifest after_sha.json, before_sha.json, changes.diff. Backups match before SHA. Rollback NOT_EXECUTED; exact guarded procedure in ROLLBACK.md. Broad historical Markdown audit remains INCOMPLETE, not a new hardware or commissioning gate.

Next operator action: Ctrl+F5 /control, use own PIN, select/request WEB010 at<=.10 and observe profile/SELECTED. No need to send PIN to Codex. If a start proof is required, first input prepares STOP/ACK only, then explicit operatorARM and a NEW input are required. No replay. If rejected, capture WEB_HANDSHAKE phase/service_reason from /events; no blind retry or new scope.30s idle/300s signedsession expiry/deadman/watchdog/STOP verification unchanged. Physical driving/STOP acceptance still operator-only.
'''
(p/'CHECKPOINT.md').write_text(body)
master=Path('AGV_MASTER_PROGRESS_LATEST.md')
master.write_text(f'''# WEB010 profile / STOP refresh P0 — {now}

DEPLOYED exactly3files (API/mit_sessions/WebJS), API-only reload once to88565 after fresh real prioritySTOP ACK{stop['latency_ms']:.3f}ms; Bridge57125/MUX35057/LiDAR8856 retained.13new targetedPython +JS profile/fallback/syntax PASS, including original2s timeout reproduction. Fixed independent2s caller vs3s state deadline; STOP/oldlease-clear/newACK before reselect and postauthorizeACK barrier; one STOP precondition retry within SAME deadline/expiry, exact service reason/phase trace. ACK5s/idle30s/signedTTL300s/limits unchanged; no ARM/nonzero/replay byCodex.

Normal/default/restored highDOM speed cannot silently requestWEB020; explicit020 requires existingreview and offers consent-only010fallback. Server010route already correct; no captured <=.10request proving server020misrouting. Requested/grantedprofile shown. /control no-store with SHA-versionedJS; production fetchedJS SHA verified. Actualbrowser refresh and realPIN session NOT VERIFIED. RuntimeROSreadytrue/mockfalse, anonymousWS+pong, soleMUX/Bridge/APIcontrol publishers and noowner/disarmed/ZERO/PWM0 verified. No hardware/firmware/Nav2/map/MIT/keyboard changes.

Evidence/checkpoint/rollback: logs/mit_web_authority_20261020/web010_stop_refresh_fix/. REAL_PIN_NOT_VERIFIED; WEB physicalmotion NOT_VERIFIED. Operator next: Ctrl+F5, ownPIN, WEB010<=.10 receiveauthority. Do not claim physicalPASS. Preserve all priorPASS; no historicalsuite rerun.

---

'''+master.read_text())
print('Checkpoint/master updated',now)
