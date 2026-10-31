# DEADMAN / WAIT_INPUT / single ARM transition — 2026-10-19T01:46:43.828399+00:00

## Confirmed causes
- tools/safe_keyboard_teleop.py formerly called local.close() then break at KeyLease
  expiry. Therefore ordinary lack of key-repeat250ms released/destroyed authority
  AND exited the terminal. That branch, not encoder/motor/sonar, emitted the reported
  DEADMAN line. API events show repeated ARM accepts then connection-lost DISARM,
  matching deliberate client close; no evidence that these latest runs were MCU faults.
- ARM was requested for every drive byte while the cached DDS/MUX armed flag remained
  false, even after the synchronous API request had already returned armed=true.
- select(fd) + sys.stdin.read(1) could prefetch repeated bytes into TextIOWrapper,
  leaving select seeing an empty kernel fd although Python still held input. New pipe
  regression proves this software pitfall; it does not prove physical operator release
  or VS Code/tmux repeat timing in the historical run.
- Old per-key timestamps were not saved. Exact historical last-input gap and whether
  totet released the key vs SSH/OS repeat stopped are UNKNOWN. Reported branch implies
  gap>=250ms. New DEADMAN line logs the actual host-receipt input_gap_ms, retaining250ms.
  Terminal bytes do not provide trustworthy key-up; no held-key assumption/latch added.

## Three existing host files changed
1. tools/safe_keyboard_teleop.py: unbuffered os.read1; expiry checked before API/blocking
   IO and immediately after select; flush expired queued input; ZERO + prioritySTOP
   then pause, retain UI as STOPPED/WAIT_INPUT. k/Space also pause; Ctrl+C/EOF exit.
   One ARM pending state awaits actual MUX confirmation (bounded1s), no repeat requests
   and no old key replay. Delayed old armed MUX snapshots cannot re-enable output after
   local pause: local API armed agreement + not waiting_input are required too.
   Keyboard selected speeds/steps/profile unchanged.
2. mobile_app/backend/command_mux_client.py: authenticate pause action in existing
   local protocol; no new transport, source or publisher.
3. mobile_app/backend/agv_mobile_api.py: normal authenticated pause disarms and STOPs
   mux, retains only the same bounded local terminal identity/original expiry. It does
   not hold a motor lease or automatically ARM/regrant. PAUSED monitors actual current
   approval/context/freshness; true revocation/transport/lease fault and expiry remain
   fail-closed. NEW drive input can request existing zero/ACK/issuer/start-proof flow
   inside remaining original300s session deadline, needed because the prior start proof
   is consumed. No fabricated physical checks, expired receipt reuse or TTL extension.
   WAIT_ACCEPT now waits for the new service reply, not an old same-session cached grant.

## Targeted evidence only
- mobile_app/tests/test_local_input_pause.py:5 original new checks PASS in targeted.log;
  extra pending-reply race RED→GREEN1PASS in reply_red/reply_green.log. They cover pause
  disarm/retained deadline, explicit-new-input resume, no background regrant, true
  revoked/MUX-lease faults, expiry and pending service reply. TEST_ONLY key/mux, noROS.
- tools/tests/test_teleop_deadman_wait.py: actual keyboard main runs with fake TTY,
  clock/API/ROS. Normal path stays open through input gap and k until controlled Ctrl+C;
  ARM only once per input-driven transition despite delayed MUX confirmation; stale
  pre-STOP MUX armed snapshot cannot revive old output; true fault no retry. 2PASS in
  final_ui_green.log; only affected branch rerun during fix. Pipe buffering check1PASS
  buffer_targeted.log. Total9 unique new cases, no historical full suites repeated.
- Syntax3 source files PASS; source SHA/diff/backup saved. No ROS package source changed,
  so no build or Bridge/MUX restart required. Firmware/calibration/PWM untouched.
- Root launcher still execs root keyboard. Reloaded ONLY agv-mobile-api.service after
  checking disarmed/no source. Current API responds with new backend id, armed=false.

## Runtime limits / safety
- During continuation the host boot/runtime changed: current boot a9540bfd-b7a9-4ee3-9324-1b088edcd5bd.
  Final API mode=IDLE, MUX=UNAVAILABLE, ROSready=False.
  API-only runtime; no active Bridge/MUX/mapping stack was started to run this task.
  Thus actual pause→new input→ARM→motion after this patch is NOT_TESTED_PENDING_OPERATOR
  with existing runtime restored. Do not claim physical steady driving or key-repeat PASS.
- No Codex ARM, movement key/nonzero, serial, firmware, hardware tests or sensor work.
  Bridge MCU-start patch/MAPPING_020_V2/STOP/watchdog/deadman250ms/lease300ms/current
  signed auth limits and single /cmd_vel publisher architecture unchanged.
- Fault/revoke/expired session is NOT a normal pause: retains STOP, no automatic retry.
  The UI may exit on real fault/TTL/connection loss; ordinary input deadman does not exit.

## Command / rollback
After the existing runtime is available, operator uses unchanged command:
```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.15
```
No a/Web/PIN/JSON. Each fresh input after ordinary pause must re-establish valid
STOP/source/start proof, then input-driven ARM; no input means indefinitely zero
within the remaining session lifetime. Selected speeds +.20/-.03/±.15, step.02 unchanged.
Rollback only backup/<three relative files>, reload API when disarmed; no workspace
restore, no old receipts or boot/PIDs reused. Final status/process manifests saved.
Daily broad-document audit not repeated/markedPASS; user requested scoped continuation.
