# Rollback chỉ2staticfiles

KhôngAPI/MUX/Bridge reload. Khôngrestorelegacy11/10source. KhôngrollbackMUXZERO/ACKfix/KEYBOARDtiming/overlay/Navconfig/map.

```bash
cd /home/nhomtote/robot_ws
python3 - <<'PYCODE'
from pathlib import Path
import json,hashlib,shutil
r=Path.cwd();d=r/'logs/mit_web_authority_20261020/nav2_restore_working_baseline'
expected=json.loads((d/'after_sha.json').read_text())
for f,h in expected.items():
    assert hashlib.sha256((r/f).read_bytes()).hexdigest()==h, 'File changed later: '+f
for f in expected:shutil.copy2(d/'backup'/f,r/f)
print('Restored exact2static files; no service restart.')
PYCODE
```

Ctrl+F5 browser; API tự trảapp.jsSHA mới. Khôngđụngreceipt/operator.key/owner. RollbackNOT_EXECUTED.
