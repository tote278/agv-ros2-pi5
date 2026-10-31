# Rollback exact patch — NOT EXECUTED

Physical motorOFF must be operator-controlled/confirmed for rollback; resolve CURRENTowners. Require disarmed/noGoal/noowner/no lease/outputZERO/PWM0 and currentSTOP/ACK<=5s via existing /command/stop->MUX helper. Do not use legacy directTwist publisher. Do not reset faultlatch.

Stop only agv-mobile-api.service and existing MUX/adapter via agv-command:0.0 Ctrl+C. Wait for those actualPIDs to exit. Keep Bridge/UART57125, LiDAR/EKF/AMCL/Nav2/core untouched (PID numbers are historical; resolve fresh).

Restore ONLY6sourcefiles listed in before_sha.json from backup/<relativepath>, plus2active frozen runtime files listed runtime_artifact_sha.json from corresponding backup/logs/... paths. Verify currentSHA equals aftermanifest before overwrite; if laterchanges exist, stop. Check backups against beforeSHA. Do not restore full oldspeedoverlay/workspace or roll back earlier keyboard/UART/startproof patches. No key/receipt/map/PIN file restore.

Exact guarded copy, only after safeSTOP and owners stopped:

```bash
cd /home/nhomtote/robot_ws
python3 - <<'PY'
from pathlib import Path
import json,hashlib,shutil
p=Path('logs/mit_web_authority_20261020/web_release_nav2_fix')
before=json.loads((p/'before_sha.json').read_text());after=json.loads((p/'after_sha.json').read_text());art=json.loads((p/'runtime_artifact_sha.json').read_text())
items={f:(before[f],after[f]) for f in before}
items.update({f:(v['before'],v['after']) for f,v in art.items()})
for f,(old,new) in items.items():
    assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==new,f+' later changes'
    assert hashlib.sha256((p/'backup'/f).read_bytes()).hexdigest()==old,f+' backup mismatch'
for f in items:shutil.copy2(p/'backup'/f,f)
PY
```

Restart ONE MUX+adapter in same pane using existing command:
`source ./agv_env.sh`, then `source ./logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash`, then `ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key`.

Start only agv-mobile-api.service once. Verify ros_readytrue/mockfalse, soleMUXcmd_vel/Bridge subscriber/APIcommandcontrol, sameUARTowner, ZERO/disarmed/noowner, freshSTOP. Hard refresh browser. No ARM/nonzero/Goal test by Codex. Rollback restores the originalWEBZERO-deadman bug and removes newNavreviewUI, so use only for demonstrated regression.
