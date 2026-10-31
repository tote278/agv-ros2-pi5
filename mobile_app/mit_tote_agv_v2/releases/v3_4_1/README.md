# TOTET AGV MIT V3.4.1 — sửa mất quyền khi nhấn/thả

File import: **TOTET_AGV_MIT_V3_4_1.aia**. Bản V3.4 và V3.2/V3.3 giữ nguyên.
Giữ nguyên giao diện 5 tab, Light/Dark, D-pad, STOP và giới hạn tốc độ.

## Import

1. Mở [MIT App Inventor](https://ai2.appinventor.mit.edu/).
2. **Projects → Import project (.aia) from my computer**, chọn AIA V3.4.1 trong thư mục này.
3. Mở Designer/Blocks của Screen1. Có một ForegroundClock 100 ms, WebHeartbeat riêng, OperatorUI, TinyDB1 và nút NativeEmergency.
4. **Connect → AI Companion** để kiểm tra trên Android; hoặc **Build → Android App (.apk)**.

Phiên sửa này chưa có Android/Companion, chưa import/compile bằng MIT chính thức,
chưa build APK. Kiểm tra cấu trúc ZIP/SCM/BKY và thực thi Blocks bằng interpreter
không thay thế kiểm thử Android thật.

## Hành vi

- API mặc định `http://100.109.41.107:8765`; chỉnh trong Cài đặt. PIN nhập thật, không lưu PIN/token vào TinyDB hoặc AIA.
- Nhận quyền, chờ READY, xác nhận vật lý và bấm ARM riêng. Không tự ARM.
- Giữ nút lái → intent theo Clock. Thả/rời nút/PointerCancel → ZERO, xóa input giữ; **không release owner, không logout, không xóa ARM** nếu backend vẫn cho phép.
- Clock/render/HTTP motion chậm → dừng input, yêu cầu nhấn lại khi dữ liệu mới; không tự replay. Thông báo watchdog mới phân biệt dừng input với mất quyền.
- Heartbeat HTTP_APP chạy từ native Blocks, độc lập render/motion, vẫn dùng một Clock. Timeout và lease phía server giữ nguyên.
- Mất lease/fault thật, đổi tab/rời app/mất focus/ngắt kết nối hoặc STOP → khóa và release phiên riêng theo policy; cần nhận quyền/ARM lại nếu server đã thu hồi.
- Idle 30 giây, signed TTL, PIN, STOP ACK, MUX deadman 250 ms và watchdog không đổi. Heartbeat không làm mới thời gian hoạt động của phiên.
- Nếu backend yêu cầu START_PROOF_REQUIRED, làm mới STOP ACK bằng nút hiện có. Chỉ ARM lại khi backend yêu cầu, không tự chạy lại.
- Telemetry cũ nhưng HTTP còn hoạt động hiển thị **CHỜ TELEMETRY**; không coi mỗi lần render chậm là mất kết nối.

TinyDB tiếp tục namespace V3.4 và chỉ lưu API/theme. Project/package V3.4.1
có tên riêng; một app Android cài riêng có vùng dữ liệu riêng, không cam kết
tự chuyển tùy chọn giữa hai APK khác package.

## Xác minh và rollback

Xem [CHECKPOINT.md](CHECKPOINT.md) để biết root cause, log backend thật, ma trận A–I,
SHA và giới hạn. Đã kiểm thử JS, Blocks của AIA, contract HTTP_APP thực trong
ASGI và Chromium DOM thật với transport/approval/ROS giả lập, không chạy động cơ.
**Android thật: NOT VERIFIED.** Không suy từ software PASS thành physical PASS.

Rollback bằng cách import lại `../v3_4/TOTET_AGV_MIT_V3_4.aia`; không có backend,
ROS, firmware hoặc service cần rollback. Không mở đồng thời hai app để xin quyền.

## Chạy kiểm tra lại khi source đổi

```bash
cd /home/nhomtote/robot_ws
python3 mobile_app/mit_tote_agv_v2/build_v341.py
/home/nhomtote/.local/share/pi-node/current/bin/node mobile_app/mit_tote_agv_v2/tests/test_v341_control.cjs
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 mobile_app/.venv/bin/python -m pytest -q -p no:cacheprovider mobile_app/mit_tote_agv_v2/tests/test_v341_native.py mobile_app/mit_tote_agv_v2/tests/test_v341_bridge.py
PYTHONDONTWRITEBYTECODE=1 mobile_app/.venv/bin/python mobile_app/mit_tote_agv_v2/tests/browser_v341.py
```

Chẩn đoán: controller lưu tối đa 160 sự kiện trong RAM tại
`window.TotetApp.controller.diagnostics`, đồng thời ghi console `TOTET_MIT`.
Có wall timestamp, trip/input generation, reason/backend phase và sequence;
không ghi PIN/token/body/receipt. Muốn đối chiếu Android cần lấy console/logcat
trong lần thử thực tế; phiên này chưa lấy được log Android.
