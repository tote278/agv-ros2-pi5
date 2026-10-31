# MANUAL_OPEN_LOOP — HOST DEPLOY PLAN / NOT EXECUTED

Staging: /home/nhomtote/robot_ws/logs/manual_policy_20261017/manual_open_loop_20261017T185350Z
Software evidence: /home/nhomtote/robot_ws/logs/manual_policy_20261018/manual_open_loop_finish_093610Z
47 new policy tests +1 signed source-switch test PASS; two-package build PASS6.97s.
No firmware change/build/flash. New-policy runtime deployment needs totet approval.
Source patch has6files, dry-runPASS; active production6SHA remained unchanged.
Only staged source + build/install changed. Existing issuer is extended, not replaced.

## 1. Operator approval boundary
Obtain approval for the named MANUAL_OPEN_LOOP host/policy candidate and static
startup/reload, keeping ARMfalse/no receipt/no nonzero. Motor power remains managed
by totet according to AGENTS; no repeated hardware commissioning or sensor checks.
Read boot/owners again immediately beforehand: do not use17Oct PIDs.
At18Oct09:35UTC onlyAPI1021 alive, no mapping/MUX/Bridge/tmux, bothUSB ports unowned.
If mapping/Bridge/MUX is now running: STOP HERE, preserve it, identify exact owners
and schedule their approved replacement; do NOT run this cold-start sequence or
kill/restart EKF/SLAM/LiDAR. No automatic process kill or whole-stack restart.

## 2. Exact software commands AFTER approval, cold runtime only
These blocks are documentation, not already executed.

```bash
cd /home/nhomtote/robot_ws
CAND=/home/nhomtote/robot_ws/logs/manual_policy_20261017/manual_open_loop_20261017T185350Z
tmux list-sessions
ps -eo pid,ppid,args | rg 'cmd_vel_usb|command_arbiter|agv_mobile_api'
fuser /dev/ttyUSB0 /dev/ttyUSB1
```

Proceed only after confirming no live Bridge/MUX/mapping/USB owners, API disarmed,
and no other /cmd_vel publisher. Keep configured PIN/global commands key unchanged.
Review candidate_manifest.json and backup/ below CAND. Verify production files still
match before hashes; if any differs, abort rather than overwrite another session:

```bash
CAND="$CAND" python3 - <<'CHECK'
import hashlib,json,os
from pathlib import Path
p=Path(os.environ['CAND'])
for name,expected in json.loads((p/'production_before_sha.json').read_text()).items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==expected,name
CHECK
patch --dry-run -p1 < "$CAND/manual_open_loop.patch"
patch -p1 < "$CAND/manual_open_loop.patch"
CAND="$CAND" python3 - <<'CHECK'
import hashlib,json,os
from pathlib import Path
p=Path(os.environ['CAND'])
for name,entry in json.loads((p/'candidate_manifest.json').read_text()).items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==entry['candidate_sha256'],name
CHECK
sudo systemctl restart agv-mobile-api.service
```

Restart API only after authorized host deployment; do not change PIN or YAML.
Then cold startup using staged MUX and existing migrated mapping launcher with
candidate overlay added last (legacy launcher is not used):

```bash
tmux new-session -d -s agv-command -n mux "bash $CAND/start_mux.sh"
AGV_NO_ATTACH=1 bash "$CAND/start_mapping_static.sh" ekf_promoted
```

Keep one MUX output publisher and one Bridge subscriber. Candidate start_bridge.sh
is also prepared for approved exact-owner replacement; do not run it in addition
to the mapping launcher's Bridge. EKF/SLAM/C1/TF configs and firmware unchanged.
Existing mapping preflight may correctly fail due deferred odometry/discontinuity;
retain its FAIL evidence. Do not erase warnings or turn that into MAPPING_READY.
This does not certify mapping or independent obstacle avoidance. No map save/Goal.
Validate new package prefixes, fingerprint
`d03a0400dac1518cb799f627313170867348a425b5ebcc750ce13d04b2676461`, R1/STOPACK,
core fresh/strict owner, outputzero/ARMfalse. New policy stays inactive without receipt.
If any failure: retain logs and stop this deployment; no automatic serial reset/flash.

## 3. Official approval path AFTER deployment, with real operator confirmation
No receipt has been created/signed. Template at CAND/REVIEW_TEMPLATE_NOT_APPROVED.json
has all physical approvals false. It is NOT an approval or a token for Bridge.
1. Use existing Web PIN/live heartbeat. Do not ARM. Complete the STOP transaction.
2. Read CURRENT Bridge context from /api/v1/status robot_safety.status.context,
   not a boot17 snapshot. Name a new review: scopeMANUAL_SUPERVISED,
   control_modeMANUAL_OPEN_LOOP, profileMAPPING_020_V1, KEYBOARDonly. Reuse official
   flashed firmware SHA01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe
   and existing hardware-identity evidence; do not invent a SHA or re-commission sensors.
3. Operator confirms physical cutoff ready, direct observation of actual standstill,
   controlled supervised trial and acceptance of untrusted odometry. Record truthful
   stationary_observed_at_unix and review timestamp. For INITIAL_TRIAL leave
   command_loss_stop=false. Observation must be within30s when signed/admitted;
   STOP ACK/current transport proof must be fresh<=5s (not PWMalone). If stale,
   refresh only that STOP/standstill observation, not hardware commissioning.
4. Official issuer commands (only after operator has approved actual REVIEW/CONTEXT):

```bash
python3 tools/commissioning_operator_approval.py --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --command-profile MAPPING_020_V1 --control-mode MANUAL_OPEN_LOOP --review REVIEW_APPROVED.json --context CURRENT_CONTEXT.json
python3 tools/commissioning_operator_approval.py --issue --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --command-profile MAPPING_020_V1 --control-mode MANUAL_OPEN_LOOP --review REVIEW_APPROVED.json --context CURRENT_CONTEXT.json --key /home/nhomtote/.config/totet/ultrasonic_commissioning/operator.key --output /home/nhomtote/.config/totet/ultrasonic_commissioning/motion_approval.json --operator-name totet --operator-approval-confirmed
ros2 service call /robot/authorize_motion std_srvs/srv/Trigger '{}'
```

Issuer refuses overwrite; retain any earlier receipt as evidence, do not delete it
or reuse its boot/epoch. Authorization does not ARM. Wait for new STOPACK/zero.
For this mode load signed approval BEFORE requesting KEYBOARD, so selection can
use the independent observation proof instead of the failed encoder predicate.
Then select KEYBOARD through existing Web session, wait SELECTED/disarmed. Source
switch still needs ACK newer than switch time. ARM only by operator, never Codex.
Open keyboard in foreground:

```bash
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05
```

Starts0.03; +/= orw +0.02; - orx -0.02; iholdmoves; k/SpaceSTOP; Ctrl+CSTOPexit.
Signed caps +.20/-.03/±.05; commanded speeds are not physical speed measurements.
After first nonzero, independent start observation is consumed: it cannot be reused
for a new source/ARM transition after STOP. A fresh truthful review is required;
continuous current armed lease remains subject to watchdog/deadman/TTL. No auto-retry.
Initial60s trial remains separate from full acceptance. Only after operator verifies
real command-loss STOP under supervised movement may FULL_ACCEPTANCE set that check
true and use existing300s TTL; it is never auto-upgraded by tests or stationaryACK.

## 4. Exact rollback (approved owner replacement only)
Disarm/STOP, revoke any active approval through the existing service, and release
only candidate Bridge/MUX owners identified at that time. Restore ONLY6files from
CAND/backup to their original relative paths after checking no newer edits; restart
API and restore previous source020/keyboard_adjust overlays using existing runbook.
No firmware rollback/flash, no map deletion or whole-workspace restore. Old source
fingerprint will differ; no approval from candidate may be reused after rollback.
If cold deployment never started, no production rollback is needed.
