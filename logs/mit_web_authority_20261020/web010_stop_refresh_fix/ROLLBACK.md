# Rollback — NOT EXECUTED

Only restore these three files from this directory's backup/: mobile_app/backend/agv_mobile_api.py, mobile_app/backend/mit_sessions.py, mobile_app/web_control/app.js. before_sha.json authenticates backups; after_sha.json authenticates the version to replace. Do not overwrite later work or restore unrelated overlays/Bridge/MUX/keyboard/firmware/map.

Before rollback: operator-controlled motor OFF remains a physical condition; current API/MUX disarmed/no-owner/no-lease/ZERO/PWM0, same serial owners, ROSready. Use the existing prioritySTOP helper once, verify STOP_HANDSHAKE_PASS/current context/ACK<=5s. Never use agv_stop.sh or /api/v1/stop to create a competing command publisher. If unsafe or any manifest mismatch, stop.

After the above safety conditions, exact file restore (not executed):

```bash
cd /home/nhomtote/robot_ws
python3 - <<'PY'
from pathlib import Path
import json,hashlib,shutil
p=Path('logs/mit_web_authority_20261020/web010_stop_refresh_fix')
before=json.loads((p/'before_sha.json').read_text());after=json.loads((p/'after_sha.json').read_text())
for f in before:
    assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==after[f],f+' has later changes'
    assert hashlib.sha256((p/'backup'/f).read_bytes()).hexdigest()==before[f],f+' backup mismatch'
for f in before:shutil.copy2(p/'backup'/f,f)
PY
sudo systemctl restart agv-mobile-api.service
```

Reload only this API service once; do not reload Bridge/MUX/core/Nav2. Verify ROSreadytrue/mockfalse, sole /command/control API publisher, sole /cmd_vel MUX publisher +Bridge subscriber, no-owner/ZERO/disarmed/PWM0, sameUSB owners. Hard refresh browser. This rollback restores the prior2s refresh bug and lacks the newWEB020 intent/fallback/cache protection; use only for a demonstrated new regression. Rollback does not grant motion or bypass any physical gate.
