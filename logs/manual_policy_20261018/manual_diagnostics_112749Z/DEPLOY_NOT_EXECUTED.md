# Keyboard diagnostic fix — HOST DEPLOY NOT EXECUTED

Candidate changes only tools/safe_keyboard_teleop.py; no Bridge/MUX/API or safety
policy deployment required. Operator approval needed before replacing root tool.
Exit any old keyboard process by operator STOP/Ctrl+C first; do not kill ROS owners.
Keep ARM=false/outputzero. No need to reload mapping, Bridge, MUX, firmware or API.

After operator approves this exact file replacement:
```bash
set -e
cd /home/nhomtote/robot_ws
python3 - <<'VERIFY'
from pathlib import Path
import hashlib,json,urllib.request,subprocess
root=Path('/home/nhomtote/robot_ws')
d=root/'logs/manual_policy_20261018/manual_diagnostics_112749Z'
sha=json.loads((d/'after_sha.json').read_text())
assert hashlib.sha256((root/'tools/safe_keyboard_teleop.py').read_bytes()).hexdigest()==sha['production_unchanged'], 'Root tool changed; do not overwrite'
assert hashlib.sha256((d/'candidate/tools/safe_keyboard_teleop.py').read_bytes()).hexdigest()==sha['candidate'], 'Candidate changed; STOP'
s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3))
m=s['control']['command_mux']
assert s['control']['armed'] is False and m['armed'] is False and m['last_output']==[0.,0.] and not m['graph_errors'], 'Not safe to replace'
p=subprocess.run(['pgrep','-f','^python3 /home/nhomtote/robot_ws/tools/safe_keyboard_teleop.py'],capture_output=True,text=True)
assert p.returncode==1, 'Operator must exit old keyboard first; no automatic kill'
print('SHA and static replacement checks PASS')
VERIFY
# Run ONLY if the VERIFY block exited0; no semicolon/automatic continuation on FAIL.
install -m 755 '/home/nhomtote/robot_ws/logs/manual_policy_20261018/manual_diagnostics_112749Z/candidate/tools/safe_keyboard_teleop.py' tools/safe_keyboard_teleop.py
```

Rollback with keyboard stopped/disarmed, operator-approved:
`install -m 755 '/home/nhomtote/robot_ws/logs/manual_policy_20261018/manual_diagnostics_112749Z/backup/tools/safe_keyboard_teleop.py' tools/safe_keyboard_teleop.py`
No wholeworkspace restore or controller restart.

New targeted regressions (already PASS against candidate, no need rerun unchanged):
`source ./agv_env.sh`
`TOTET_KEYBOARD_CANDIDATE='/home/nhomtote/robot_ws/logs/manual_policy_20261018/manual_diagnostics_112749Z/candidate/tools/safe_keyboard_teleop.py' python3 -m pytest -q tools/tests/test_manual_profile_diagnostics.py`
New root test intentionally documents the current production regression until
approved candidate is applied; its candidate-env PASS does not mean root is fixed.

Operator activation uses existing official issuer only (not performed by Codex).
Current receipt absent/revoked, sourceNONE/ARMfalse; a signed currentboot KEYBOARD/
MANUAL_SUPERVISED/MANUAL_OPEN_LOOP/MAPPING_020_V1 INITIAL_TRIAL receipt is needed.
Current STOPACK is historical within this boot, not fresh<=5s admission proof.
Existing root issuer --interactive-manual sends priorityzero STOP and requires a
new ACK before sign/load, based only on operator's truthful current confirmations.
Physical cutoff/clear supervisedarea/directobservedstandstill/odomUNTRUSTED acceptance
must be real. Select KEYBOARD via existingWeb/PIN then operator ARM; no source/ARM
or signing byCodex. Existing prior one-command proposal remains UNAPPROVED and is
not implemented, no implication that drive key grants consent or bypasses gates.

Final control command after approved deploy/admission:
```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05
```
Starts0.03; +/=w .02 up / -x down; k/Space STOP, Ctrl+C STOP/exit.
