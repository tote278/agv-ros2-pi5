# TOTET AGV MIT V3.4.2 — P0 tự trả quyền

Import **TOTET_AGV_MIT_V3_4_2.aia**; giữ nguyên giao diện, 5 tab, Light/Dark,
D-pad, STOP, API và các giới hạn an toàn. V3.4.1 không bị ghi đè.

1. Mở MIT App Inventor, **Projects → Import project (.aia) from my computer**.
2. Chọn AIA V3.4.2 trong thư mục này, mở Screen1 Designer/Blocks.
3. Dùng **Connect → AI Companion**; hoặc **Build → Android App (.apk)**.

Phiên này **Android/AI Companion/import chính thức: NOT VERIFIED; APK: NOT BUILT**.
ZIP/Blocks interpreter và Chromium PASS không thay kiểm thử Android thật.

Nhận quyền/ARM riêng như trước. Thả nút, pointercancel, mất focus WebViewer,
gap Clock/render, phản hồi motion/ZERO chậm hoặc sequence cũ → PAUSE/ZERO,
không tự trả phiên đang hợp lệ. Muốn lái tiếp phải có dữ liệu mới và nhấn lại.
Background thật, đổi tab, Back, ngắt phiên, STOP hoặc fault/lease mất thật vẫn
khóa/release theo policy; không tự nhận lại hoặc tự ARM. Backend vẫn quyết định
owner/ARM; heartbeat không gia hạn idle hoặc signed TTL.

Chẩn đoán RELEASE trên điện thoại: console `TOTET_MIT`, hoặc DevTools
`window.TotetApp.controller.releaseDiagnostics`. Có caller, trigger, connection_id,
nativeTrip, generation, phase, thời điểm và điểm dispatch JS/native. Chỉ giữ
RAM tối đa 128 sự kiện RELEASE; không ghi PIN/token/key. Cần lấy log trước khi
đóng app, ghép timestamp/connection_id với GET `/api/v1/events`. App không thêm
endpoint hoặc gửi log bí mật lên backend. Không đổi backend reason: mọi
`action=release` backend vẫn có thể ghi `OPERATOR_RELEASE`, kể cả client fault;
caller/trigger phía app dùng để phân biệt.

Đặc biệt cần kiểm tra Android thật: TIẾN → nhả → TRÁI → nhả → TIẾN, 30 nhấn/thả,
mất focus WebViewer với trang còn hiển thị, background/khóa màn hình, độ trễ
Wi-Fi/Tailscale, ZERO thực tại MUX/Bridge, STOP và không replay. Không suy từ
`NORMAL_ZERO` riêng lẻ thành đã dừng vật lý.

Xem [CHECKPOINT.md](CHECKPOINT.md) cho bằng chứng, kết quả, SHA và giới hạn.
Rollback: import `../v3_4_1/TOTET_AGV_MIT_V3_4_1.aia`. Không có service, backend,
ROS, Nav2 hoặc firmware cần rollback.

Chạy lại sau khi source thay đổi:

```bash
cd /home/nhomtote/robot_ws
python3 mobile_app/mit_tote_agv_v2/build_v342.py
/home/nhomtote/.local/share/pi-node/current/bin/node mobile_app/mit_tote_agv_v2/tests/test_v342_control.cjs
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 mobile_app/.venv/bin/python -m pytest -q -p no:cacheprovider mobile_app/mit_tote_agv_v2/tests/test_v342_native.py mobile_app/mit_tote_agv_v2/tests/test_v342_bridge.py
PYTHONDONTWRITEBYTECODE=1 mobile_app/.venv/bin/python mobile_app/mit_tote_agv_v2/tests/browser_v342.py
```
