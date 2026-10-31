# TOTET AGV MIT V3.4.3 — ARM/HTTP409

Import **TOTET_AGV_MIT_V3_4_3.aia** bằng MIT App Inventor:
**Projects → Import project (.aia) from my computer**. Mở Screen1 Designer/Blocks,
Connect → AI Companion hoặc Build → Android App (.apk).
V3.4.2 được giữ nguyên để rollback. Không cần đổi backend hoặc service.

Giữ giao diện 5 tab, Light/Dark, D-pad và STOP; chỉ sửa hành vi nút ARM và trạng
thái handshake. API mặc định `http://100.109.41.107:8765`, TinyDB chỉ API/theme.

- Nhận quyền, xác nhận vật lý, ARM riêng một lần, chờ server xác nhận.
- Khi server đã ARM cho phiên này, nút ARM bị vô hiệu hóa. Thả nút lái chỉ ZERO,
  không cần ARM lại, không logout/trả quyền nếu phiên còn hợp lệ.
- Nếu STOP ACK chưa mới hoặc đã tiêu thụ: dùng **Làm mới STOP ACK** hiện có,
  chờ server. Nếu server trả `requires_arm=false`, giữ ARM và nhấn lái mới.
  Nếu server yêu cầu ARM mới, bấm ARM riêng khi gate sẵn sàng.
- App không tự ARM từ acquire/prepare, không thử lại ARM tự động, không replay
  lệnh lái sau lỗi hoặc sau khi STOP proof được làm mới.
- 409 ARM được phân biệt với 409 teleop/ZERO; fault/revoke thật vẫn khóa.

Chẩn đoán console `TOTET_MIT`; DevTools:
`window.TotetApp.controller.httpDiagnostics` (128 request/result/error gần nhất),
`releaseDiagnostics` (128 release), `diagnostics` (160 sự kiện).
Log có endpoint/request_id, code backend khi có, detail, sequence, connection,
command epoch, source/phase, lease, grant, ACK timestamps và UART epoch từ snapshot.
Không PIN/token/key/request body/receipt. Ghép timestamp + request_id với API
access log, connection với `/api/v1/events`; request_id trong URL không phải
sequence teleop/UART. Log RAM mất khi app đóng, chưa có persistent Android log.

**Android/AI Companion/import chính thức: NOT VERIFIED. APK: NOT BUILT.**
Software tests dùng Blocks thực qua interpreter, Chromium DOM và backend thật
trong ASGI với signed state/transport/ROS giả lập; chưa chứng minh xe chạy PASS.
Trên Android cần thử 30 nhấn/thả, ACK hết hạn/prepare, delay/callback cũ,
background, STOP và đối chiếu MUX/Bridge ZERO thật; không dùng NORMAL_ZERO log
riêng lẻ làm ACK vật lý.

Xem [CHECKPOINT.md](CHECKPOINT.md) cho root cause/bằng chứng, SHA và giới hạn.
Rollback: import `../v3_4_2/TOTET_AGV_MIT_V3_4_2.aia`.

```bash
cd /home/nhomtote/robot_ws
python3 mobile_app/mit_tote_agv_v2/build_v343.py
/home/nhomtote/.local/share/pi-node/current/bin/node mobile_app/mit_tote_agv_v2/tests/test_v343_control.cjs
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 mobile_app/.venv/bin/python -m pytest -q -p no:cacheprovider mobile_app/mit_tote_agv_v2/tests/test_v343_native.py mobile_app/mit_tote_agv_v2/tests/test_v343_bridge.py mobile_app/mit_tote_agv_v2/tests/test_v343_arm_contract.py
PYTHONDONTWRITEBYTECODE=1 mobile_app/.venv/bin/python mobile_app/mit_tote_agv_v2/tests/browser_v343.py
```
