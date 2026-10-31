# TOTE AGV V2 — ứng dụng MIT App Inventor

File import: [TOTE_AGV_V2.aia](TOTE_AGV_V2.aia).

Đây là project App Inventor mới, không ghi đè `mit_app/TOTE_AGV_Controller.aia`.
Project có Designer `.scm`, blocks `.bky`, TinyDB, bốn Web component, Clock,
Notifier và các asset offline. Giao diện lai dùng WebViewer/Canvas để có bố cục
điện thoại gọn; HTTP điều khiển đi qua **MIT Web component**, không phải trang
web remote hay link tới Control Center. Không có extension cần cài thêm.

## Import và mở app

1. Mở MIT App Inventor: https://ai2.appinventor.mit.edu/.
2. Projects → Import project (.aia) from my computer → chọn `TOTE_AGV_V2.aia`.
3. Mở project `TOTE_AGV_V2`; Connect → AI Companion hoặc Build → Android App.
4. Mặc định app vào DEMO, pose đứng yên. Mật khẩu ứng dụng lần đầu: `1234`.
5. Thử bảy trang và giữ/nhả nút điều khiển trong demo trước.

`Screen1` chứa bảy trang: TRANG CHỦ, ĐIỀU KHIỂN, BẢN ĐỒ, TỰ HÀNH, CẢM BIẾN,
NHẬT KÝ, CÀI ĐẶT. Dùng một Activity tránh race khi chuyển Screen. STOP có nút
native riêng bên dưới WebViewer để vẫn bấm được khi phần UI gặp lỗi.

## DEMO offline

- Không gọi Pi, không dùng ROS, không mở WebSocket.
- Pose không tự chạy khi mở app. Giữ TIẾN/LÙI/TRÁI/PHẢI mới có chuyển động.
- Chạm map chỉ chọn điểm; preview rồi GO và xác nhận mới chạy tới đích demo.
- Robot có thân, hai bánh, LiDAR, hướng tiến, trail và vật cản mô phỏng.
- Obstacle demo làm robot dừng; đây không phải thuật toán Nav2.
- ĐẶT LẠI MÔ PHỎNG khôi phục pose xác định.
- Biểu tượng xe có kích thước hiển thị tối thiểu để đọc được khi zoom out;
  tâm/yaw/tọa độ map vẫn chính xác. Không thay đổi footprint ROS.

## Kết nối live sau này

1. CÀI ĐẶT: nhập hostname/IPv4 và port; mặc định `tote-pi.local:8765`.
2. Tắt DEMO và LƯU CÀI ĐẶT. App chỉ đọc dữ liệu trước.
3. Nhập PIN đã được operator cấu hình **trên backend Pi**, bấm XÁC THỰC.
4. Bật Cho phép gửi lệnh thật và xác nhận trên app khi thực sự muốn vận hành.
5. Backend vẫn phải mở live command lock và đạt readiness. App không có quyền
   tự mở khóa server, chọn final map, khởi động Nav2 hoặc đặt initial pose.

Mật khẩu `1234` chỉ là khóa UI cục bộ; không phải PIN Pi. Đổi mật khẩu app trong
Cài đặt. TinyDB lưu hash mật khẩu cục bộ, cấu hình và cờ ghi nhớ; không lưu PIN
Pi/token session. Ghi nhớ đăng nhập không ghi nhớ quyền chạy robot. Mỗi lần mở
app mới, quyền gửi lệnh thật trở lại KHÓA. TinyDB không phải kho bí mật mã hóa.

API production hiện bị khóa; app hiển thị nguyên lý do từ backend. Trong phiên
build này không có request nào gửi tới production, mapping stack không restart.

## Điều khiển và an toàn

- Thẳng mặc định 0.10 m/s, quay 0.30 rad/s; giới hạn cài đặt không vượt 0.30 và
  0.80. Không thay đổi clamp/deadman backend.
- Teleop dùng heartbeat 150 ms, TTL 300 ms, một request motion đang chờ mỗi lần.
- Nhả/cancel/leave pointer, đổi trang, app chuyển nền, lỗi HTTP/telemetry cũ:
  ngừng heartbeat và yêu cầu STOP. STOP không có hộp xác nhận.
- `IDLE → SENDING → EXECUTING`; STOP ưu tiên `STOPPING`; lỗi là `ERROR`.
  Chuyển hướng khi đang giữ bị chặn: nhả/dừng trước rồi giữ nút mới.
- Request có epoch/id riêng trong URL. Callback cũ không được đổi lại trạng thái
  sau STOP; response motion về muộn được nối tiếp bằng STOP.
- Clock native chỉ tick khi app trên màn hình; gateway và JS kiểm tra tick.
  Khi resume sau khoảng ngắt, phải chạm giữ lại, không tự tiếp tục lệnh.
- Không thể bảo đảm HTTP STOP tới Pi khi mất mạng. Deadman server TTL là hàng
  bảo vệ cuối. Cần kiểm tra Android nền/khóa màn hình bằng mock trước vận hành.
- Safety STOP/không có safety telemetry chặn heartbeat. Trạng thái watchdog STOP
  lúc idle là bình thường. App không tự đánh lái tránh vật cản khi manual.

## Map / Nav2

Canvas dùng chính `web_map/coordinates.js` hiện có: resolution, origin x/y/yaw,
pixel-center và đảo Y ảnh. Dữ liệu live lấy PNG/meta, pose frame map và visual
layers read-only qua WebSocket; không lấy odom frame rồi giả thành pose map.

GO live: chọn X/Y/Yaw → preview backend → hộp xác nhận → readiness backend
→ gửi `preview_id` đúng một lần. Đổi tọa độ/STOP làm preview hết hiệu lực.
Initial pose có mode riêng và xác nhận; không tự gửi khi app mở. Chưa localize
hoặc chưa chọn final map thì không giả READY. AMCL hội tụ do operator kiểm tra.

Mapping start, save map, LiDAR on/off có UI và confirmation nhưng backend hiện
trả `503 NOT_READY`. App không chạy shell thay thế để né khóa.

## Timer / Sensor MultiTool / log

Timer dùng `performance.now()` và `elapsed = accumulated + now - start`, không
cộng tick Clock. Pause giữ thời lượng, reset về `00:00:00`; chuyển nền pause.
Sensor hiển thị encoder, RPM, PWM, IMU gyro, heading map, odom/EKF, TF/lifecycle,
CPU/RAM/nhiệt độ và pin INA219 nếu backend expose; thiếu dữ liệu là N/A.
Log giới hạn 200 dòng; XUẤT LOG hiện JSONL để sao chép, không cần storage quyền.

## Source và kiểm tra

```bash
python3 mobile_app/mit_tote_agv_v2/build_aia.py
python3 mobile_app/mit_tote_agv_v2/tests/validate_aia.py
```

Trên Pi hiện tại, dependency test đã có trong môi trường mobile và Node riêng:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 mobile_app/.venv/bin/python -m pytest -q mobile_app/mit_tote_agv_v2/tests/test_mock_contract.py
/home/nhomtote/.local/share/pi-node/node-v22.23.3-linux-arm64/bin/node mobile_app/mit_tote_agv_v2/tests/test_engine.cjs
mobile_app/.venv/bin/python mobile_app/mit_tote_agv_v2/tests/browser_test.py
```

Browser test chỉ chạy asset server localhost tạm thời và native-bridge fixture;
không gọi production API, không khởi động ROS.

`build_aia.py` tái sử dụng helper schema blocks từ builder cũ nhưng không chạy
builder cũ hay sửa app cũ. `assets/` là UI source; `src/` là source MIT unpacked;
`youngandroidproject/` chứa project properties.

Kết quả và screenshot xem [BUILD_REPORT.md](BUILD_REPORT.md), `validation/`.
Kiểm tra trên MIT/Companion/điện thoại vẫn cần thực hiện; build offline không
tuyên bố đã import trên tài khoản MIT hoặc đã thử robot thật.
