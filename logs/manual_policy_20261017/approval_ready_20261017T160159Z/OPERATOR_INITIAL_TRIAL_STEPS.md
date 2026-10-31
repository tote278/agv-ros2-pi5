# INITIAL_TRIAL — operator steps (prepared, NOT EXECUTED)

Software READY. Runtime unchanged; no signing/load/source/ARM/nonzero performed.
Motor power is managed by totet. Do not repeatedly ask about it during software
work; operator enables it only at the actual trial/mapping stage. All STOP/motion
interlocks remain unchanged. No sonar commissioning, encoder audit or firmware work.

## 1. Complete only outstanding real acceptance
- Current functional physical STOP and independent cutoff within reach.
- Operator present, clear controlled flat 10–20cm area, operator alone controls keys;
  no uncommanded movement, immediate STOP/cutoff on abnormal behaviour.
- Review existing hardware identity (USB0 CP2102 serial0001, USB1 serialc25e...,
  current robot.yaml) and continuity since recorded acceptance; no calibration tests.
- Firmware uploader found/verified: app0 0x10000, 296400 bytes, SHA
  3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d,
  12Oct flash_write.log/esptool hash verified + actual HELLO/TEL after flash.
  This closes missing-uploader evidence. It is historical proof, not a fresh running
  binary readback; confirm no later unrecorded firmware replacement if continuity is
  uncertain. No arbitrary SHA, new flash/readback or extra sonar requirements.
- Review file: logs/manual_policy_20261017/approval_ready_20261017T160159Z/review_INITIAL_TRIAL_EVIDENCE_FILLED_NOT_APPROVED.json.
  It remains provenance=UNVERIFIED/approved=false/checks=false. Only after actual
  operator confirmation set physical_cutoff=true, supervised_trial=true;
  KEEP command_loss_stop=false for INITIAL_TRIAL. Change provenance to
  LIVE_RECORDED_PHYSICAL, operator.approved=true with named totet and real current
  reviewed_at_unix. Never label an unperformed physical test PASS.
  Firmware/hardware SHA already refer to real evidence; do not invent replacements.

## 2. Operator selects KEYBOARD while disarmed
- Use current Dashboard URL, existing PIN; keep authenticated WebSocket page open.
- Choose KEYBOARD — STOP FIRST. Wait SELECTED and valid lease; ARM=false/outputzero.
- Do not change source after signing; no second /cmd_vel publisher or serial owner.
- Prepare foreground Pi terminal for the keyboard command below; do not send keys.

## 3. Sample current context immediately before signing
Run in workspace after step2, not from an old draft:

```bash
cd /home/nhomtote/robot_ws
python3 - <<'FRESH_CONTEXT'
from pathlib import Path
import json,time,urllib.request
work=Path('logs/manual_policy_20261017/approval_ready_20261017T160159Z')
s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=5))
c=s['control'];m=c['command_mux'];r=s['robot_safety']['status']
assert c['commands_enabled'] and not c['armed'] and not m['armed']
assert m['phase']=='SELECTED' and m['active_source']=='KEYBOARD'
assert m['lease_id'] and m['lease_age_remaining_sec']>0 and m['last_output']==[0.0,0.0]
assert r['core_telemetry_fresh'] and not r['command_boundary']['owner_fault']
assert not r['uart']['stop_confirmation_pending'] and r['stop_transaction']['stationary_verified']
assert r['context']['host_boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip()
review_path=work/'review_INITIAL_TRIAL_EVIDENCE_FILLED_NOT_APPROVED.json'
review=json.loads(review_path.read_text())
assert review['provenance']=='LIVE_RECORDED_PHYSICAL' and review['operator']['approved'] is True
assert review['checks']['physical_cutoff'] is True and review['checks']['supervised_trial'] is True
assert review['checks']['command_loss_stop'] is False
context={k:r['context'][k] for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')}
review['context']=context
# Timestamp only after named real approval above; does not set physical checks.
review['operator']['reviewed_at_unix']=time.time()
review_path.write_text(json.dumps(review,indent=2)+'\n')
(work/'context_IMMEDIATELY_BEFORE_SIGNING.json').write_text(json.dumps(context,indent=2)+'\n')
print('Current disarmed KEYBOARD context captured; no receipt/ARM/motion generated.')
FRESH_CONTEXT
```

## 4. Official validation, named signing and load — only after step1 approval
The following creates actual authorization and is NOT executed by preparation.
Keep terminals/page prepared: INITIAL_TRIAL TTL is at most60s, no auto-renewal.

```bash
python3 tools/commissioning_operator_approval.py --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --review logs/manual_policy_20261017/approval_ready_20261017T160159Z/review_INITIAL_TRIAL_EVIDENCE_FILLED_NOT_APPROVED.json --context logs/manual_policy_20261017/approval_ready_20261017T160159Z/context_IMMEDIATELY_BEFORE_SIGNING.json
python3 tools/commissioning_operator_approval.py --issue --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --review logs/manual_policy_20261017/approval_ready_20261017T160159Z/review_INITIAL_TRIAL_EVIDENCE_FILLED_NOT_APPROVED.json --context logs/manual_policy_20261017/approval_ready_20261017T160159Z/context_IMMEDIATELY_BEFORE_SIGNING.json --key /home/nhomtote/.config/totet/ultrasonic_commissioning/operator.key --output /home/nhomtote/.config/totet/ultrasonic_commissioning/motion_approval.json --operator-name totet --operator-approval-confirmed
source ./agv_env.sh
ros2 service call /robot/authorize_motion std_srvs/srv/Trigger '{}'
```
Receipt output must not already exist: official O_EXCL fails safely. Archive any
old receipt before a separately authorized new issue; never overwrite/delete history.
Expect success=true, manual_approval.authorized=true, stage INITIAL_TRIAL,
KEYBOARD-only, limits .03/.05, fresh STOP ACK/stationary and matching context.
Otherwise stop at exact reason code; do not ARM, reset faults or retry blindly.
No PIN/key is printed, no MUX key substituted. Source changes/reconnect/fault/expiry
require a fresh review/receipt, never replay or silently extend the first grant.

## 5. Operator starts the real short trial
Only after valid accepted approval and safety checks: operator manages motor power,
observes no unintended movement while disarmed, explicitly ARMs in authenticated
Dashboard. Codex never ARMs/drives. In foreground Pi terminal:

```bash
./tools/manual_teleop.sh --linear 0.03 --angular 0.05
```
Operator holds i for a short straight 10–20cm physical trial; release to test
command-loss/deadman stop. k or Space=priority STOP; Ctrl+C=STOP and exit.
Measure/record actual travel/stop behaviour, not just elapsed key time or idle ACK.
Priority STOP can withdraw lease/approval; do not try to resume blindly.
If REFUSED/fault/unexpected motion: physical STOP/cutoff as needed, stop trial,
withdraw ARM/source through official UI. Additional explicit software revoke:

```bash
ros2 service call /robot/revoke_motion std_srvs/srv/Trigger '{}'
```
Codex may observe only. No repeated automatic tests/nonzero or fault bypass.

## 6. Full acceptance and mapping (after operator accepts actual trial)
Record actual command-loss/STOP/short-travel results and operator acceptance.
Only then use the existing FULL_ACCEPTANCE MANUAL_SUPERVISED review with all three
physical checks true, new current context, scope/source and TTL<=300s; issue through
same official tool/service, never auto-upgrade or auto-renew. KEYBOARD permitted
without ultrasonic commissioning. Fault/expiry remains fail-closed.
Operator then slowly maps with existing agv-map-ekf, no Nav2/AMCL required. After
STOP, SLAM still active, operator approves saving a NEW timestamp map. Use existing
map_saver_cli, distinct basename; verify YAML/PGM and do not select Nav2 default.
No Nav2 switch before map acceptance. Trial/loaded stopping/MAPPING motion remain
NOT_TESTED until operator actually performs and accepts them.
