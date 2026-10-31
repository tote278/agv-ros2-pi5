# Input continuity / healthy authority retained at ZERO — 2026-10-19T02:50:03.545524+00:00

SOFTWARE_PASS / ROOT_HOST_DEPLOYED. PHYSICAL_SMOOTH_DRIVING_NOT_VERIFIED.
Scope authorized keyboard/input/local session only. No ARM/nonzero/drive simulation
on the real graph. Runtime remains MAPPING/ROSready, disarmed, sourceNONE/output00.
No API/Bridge/MUX/SLAM/EKF/C1 restart or ROS build needed.

## Confirmed cause and historical comparison
- Current pause_expired_input250ms previously called pause_input which always sent
  priority STOP then authenticated API pause. API pause deliberately disarms/drops
  source; next actual drive input invokes WAIT_STOP/WAIT_ACCEPT/SELECT/ARM. Thus a
  normal repeat gap was incorrectly handled as authority loss. Not a motor/sensorfault.
- LocalKeyboardClient.tick previously synchronously called request('ping') (urllib
  timeout220ms) on the SAME loop as TTY/select/20Hz publishing. This is demonstrably
  capable of delaying input/deadman; actual historical HTTP durations not logged.
- Old backup logs/ultrasonic_uart_mapping_20261015/backup/tools__safe_keyboard_teleop.py.before
  retains250ms KeyLease/20Hz, turns timeout toZERO, UI stays; no API/source/ARM churn.
  It is a preMUX predecessor, NOT proven exact10/10 source. Exact10/10 progress/source
  not found in targeted paths; no full historical reread. Actual09/10 pane log
  logs/diagnostics/heading_lidar_teleop_20261009/teleop_before.txt shows standard
  teleop_twist_keyboard; its historical default latching/key-release semantics must
  not be assumed equivalent to today's bounded deadman. No restore of legacypublisher.
- User input_gap252.4..296.4ms is DEADMAN-observation elapsed time, not a raw timestamp
  of the next TTY byte, so cannot prove physical key-up vs initial-repeat delay vs
  a software stall. New INPUT read_gap line records host receipt gap after a pause.

## Minimal production changes (2 files, no server state-machine changes)
1. tools/safe_keyboard_teleop.py:
   normal input expiry resets KeyLease + sends ZERO WITHOUT prioritySTOP/APIpause;
   retain only already-valid selected source/ARM, TTL/heartbeat unchanged, UIWAIT_INPUT.
   Continue fresh ZERO input frames20Hz; MUX still solecmd_vel and applies own deadman.
   Actual new keys use existing lease; i→j/l/, is ordinary newcommand, no ARM request.
   k/Space keep prioritySTOP/APIpause/disarm; CtrlC/EOF stop/release/exit.
   Actual MUX command-stream deadman/transport/context/fault loss remains failure,
   no automatic authority-retry special case. Lost input is not a velocity latch.
   select is bounded by the current KeyLease deadline, not just next50ms publication.
   Fresh byte readable after ZERO is not flushed merely because leaseexpired;
   direction/repeat is processed instead of unnecessarily dropped.
   Reader stall>=250ms discards timestamp-unknown queued TTY bytes; pendingARM
   confirmation also clears queued input. No stale bytes replayed as new movement.
2. mobile_app/backend/command_mux_client.py:
   only terminal-client ping uses one bounded async worker/future. Loop polls, never
   waits for ping; one in-flight, no background heartbeat loop. If mainstalls it does
   not renew forever. In-flight>=250ms fails; urllib220ms unchanged. Explicit requests
   serialize with pending ping to preserve signed sequence and reply order. No TTL,
   key, auth scheme, physical claims, server endpoint or shared MuxAuthority changes.

API already running uses unchanged shared classes/protocol; it does not instantiate
terminal LocalKeyboardClient. Thus no API reload required. Existing launcher execs
root keyboard, which imports root backend client, so next operator invocation uses
new source immediately; no operator terminal was running during deployment.
Signed MAPPING_020_V2 +.20/-.03/±.15, speed steps.02, encoderdeferred/odomUNTRUSTED,
ultrasonicOPTIONAL and STOP/UART/watchdog/lease/TTL remain unchanged.

## Focused TDD/evidence
- New tools/tests/test_input_continuity.py: initialRED8failed/1passed (red.log).
  Final11PASS (final_green.log): seven original252.4/268.4/275/277/280.8/281.2/296.4ms
  schedules through actual main with fakeROS/API/clock:ZERO at250ms (<=2ms scheduling
  tolerance), fresh directions accepted, exactlyoneARM across normalgaps, explicit
  kSTOP and CtrlC exit, no ordinarydeadlineexit. Extra actualrevoke failsclosed/noARMretry.
  Real LinuxPTY syntheticbyte tests verify unbuffered direction/STOP and discard old
  queued bytes after296.4ms readerstall; no hardware/real movement inputs.
  Synthetic slowHTTP worker proves tick returns<50ms, onependingping/noindependent
  renew loop. No real authenticated local session/receipt/ARM created by tests.
- Updated ONLY two assertions in old test_teleop_deadman_wait.py for changed intended
  normaldeadline semantics; ran only affected [False] case:1PASS(affected_ui.log).
  No historical suite rerun; old receipts are historical, not receipts for new source.
- Syntax4 changed Python files PASS. No ROSpackage changed -> no colcon/build/flash.
- Backup/before_sha.json/after_sha.json + diff/ preserve production2file rollback.
  New tests and changedexisting assertions are in addition to production2files.

## Honest limitation / next operator run
For actual key-repeat intervals>250ms, output MUST brieflyZERO at250ms. Newsource
removes full authorization/ARM restart but cannot promise perfectlycontinuous drive
from sparseTTY events. Initial OSautorepeat delay can exceed250ms; SSH provides no
reliable key-up. No timeout extension/held-key assumption/infinite nonzero latch.
If read_gap stays>250ms, set repeat on the COMPUTER SENDING THE SSH terminal so initial
repeat and following repeats fit under250ms, or use a bounded input adapter carrying
explicit press/release+heartbeat. Not a Pi motor/encoder/sensor test, no newadapter built.
New unbuffered+async fixes may remove software-induced gaps; physical outcome UNKNOWN
until operator tests. Real revoke, expiredcapability or disconnect stillSTOP/noautoARM.

Operator command unchanged (Codex did NOT execute it):
```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.15
```
Rollback only productiontwofiles from backup when no terminal is running; no other
owner/runtime replacement. Restore test expectations only if reverting semantics.
General daily contextcheck readyfalse; no broad audit/false receipts, scoped continuation.
