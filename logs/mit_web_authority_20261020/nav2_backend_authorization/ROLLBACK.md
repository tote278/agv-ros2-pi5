# Rollback riêng backend NAV2

**Chưa thực hiện rollback.** Bản deploy PASS, chỉ thay 3 file Python và restart API một lần. Không rollback Web, UART, keyboard, MUX hoặc Nav2 đã PASS.

Trước rollback: operator kiểm soát motor OFF hiện thời; MUX disarmed/no owner/lease/output ZERO, PWM 0/0, không active Goal. Lấy một STOP/ACK mới bằng cơ chế priority STOP hiện hữu qua MUX; kiểm tra đúng UART context/sequence và ACK ≤5 giây tại bước thay đổi owner. Không dùng `/api/v1/stop`/agv_stop.sh tạo publisher khác. Không dùng ACK trong báo cáo này như proof fresh.

Kiểm tra SHA production bằng `after_sha.json` và backup bằng `before_sha.json` trước khi khôi phục. Nếu SHA khác, dừng: không ghi đè thay đổi của phiên sau.

```bash
cd /home/nhomtote/robot_ws
python3 - <<'PY'
from pathlib import Path
import hashlib,json
d=Path('logs/mit_web_authority_20261020/nav2_backend_authorization')
for f,h in json.loads((d/'after_sha.json').read_text()).items():
    assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h,f
for f,h in json.loads((d/'before_sha.json').read_text()).items():
    assert hashlib.sha256((d/'backup'/f).read_bytes()).hexdigest()==h,f
print('Production/backup SHA matched; proceed only with current physical/STOP gates satisfied')
PY
```

Sau khi các gate trên đạt, khôi phục đúng 3 file rồi restart riêng API:

```bash
cp -a logs/mit_web_authority_20261020/nav2_backend_authorization/backup/tools/commissioning_operator_approval.py tools/commissioning_operator_approval.py
cp -a logs/mit_web_authority_20261020/nav2_backend_authorization/backup/mobile_app/backend/mit_sessions.py mobile_app/backend/mit_sessions.py
cp -a logs/mit_web_authority_20261020/nav2_backend_authorization/backup/mobile_app/backend/agv_mobile_api.py mobile_app/backend/agv_mobile_api.py
sudo systemctl restart agv-mobile-api.service
```

Kiểm tra restore SHA đúng `before_sha.json`, API ROS ready/mock=false, sole `/command/control` API publisher, sole `/cmd_vel` MUX publisher/Bridge subscriber; lấy STOP proof mới và kiểm tra ZERO/disarmed/no-owner. Không restart MUX/Bridge/Mapping/Nav2/Pi, không ARM, không tự thử Goal. Reload API ngắt WebSocket/PIN trong memory; operator đăng nhập lại, không phục hồi hay replay quyền/Goal cũ.
