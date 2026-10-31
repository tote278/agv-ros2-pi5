# Rollback chỉ giao diện Web của phiên này

Không rollback bản vá MUX ZERO/lease, API, Bridge, MIT hoặc Pi keyboard. Không reload service/ROS.

Từ `/home/nhomtote/robot_ws`, kiểm SHA toàn bộ hai file trước khi khôi phục:

```bash
python3 - <<'PY'
from pathlib import Path
import json,hashlib,shutil
r=Path('/home/nhomtote/robot_ws')
d=r/'logs/mit_web_authority_20261020/web_nav2_only'
expected=json.loads((d/'after_sha.json').read_text())
for f,sha in expected.items():
    assert hashlib.sha256((r/f).read_bytes()).hexdigest()==sha, 'File đã đổi sau phiên này: '+f
for f in expected:
    shutil.copy2(d/'backup'/f,r/f)
print('Đã khôi phục đúng hai static files; không đổi runtime owner.')
PY
```

Ctrl+F5 browser sau rollback. API tự trả SHA mới của app.js; không restart production. Rollback NOT_EXECUTED.
