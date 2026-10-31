# Web PIN / STOP / ARM / Goal — 2026-10-11

## Kết luận và nguyên nhân

Đã bổ sung quyền ARM riêng cho phiên PIN và kết nối WebSocket, đồng thời giải
thích các điều kiện khóa ngay trong modal. ARM không gửi Goal, vận tốc hoặc kích
hoạt lifecycle. Kiểm thử thao tác điều khiển chỉ dùng adapter **NO_ROS**.

Bằng chứng từ source trước sửa:

- `canCommand()` kiểm tra `commands_enabled`, token phía trình duyệt, freshness,
  foreground, hủy lệnh, đổi map, STOPPING/UNCONFIRMED và nav UNKNOWN. Nó **không**
  kiểm tra `safety_stop === true`. Vì vậy chưa chứng minh header STOP là nguyên
  nhân duy nhất của nút xám trong phiên người vận hành.
- `execute()` đặt `state.executing=true` và vô hiệu hóa nút trong khi HTTP còn
  xử lý. Modal trước đây thiếu danh sách blocker cập nhật; có thể mở lại trong
  lúc request trước chưa kết thúc. Trạng thái trình duyệt của lần lỗi cũ không
  được ghi lại: nguyên nhân cụ thể của lần nút xám đó **UNVERIFIED**.
- Không có ARM latch/API; `commands_enabled` chỉ là cấu hình cho phép và PIN
  đã được cấu hình, không phải quyền điều khiển đã được operator mở khóa.
  GET readiness cũ không chứng minh phiên PIN/ARM hợp lệ.
- Firmware hiện có (`/home/nhomtote/esp32_robot/esp32_robot.ino`, khoảng dòng
  198–203) đặt safety STOP khi command watchdog hết hạn. Đây là STOP khi idle,
  không phải tín hiệu công tắc ngắt nguồn vật lý. Không sửa firmware.

Không có telemetry độc lập xác nhận công tắc vật lý. Web yêu cầu operator
xác nhận đã kiểm tra công tắc và khu vực vận hành; **không** quảng cáo điều này
là phản hồi E-Stop phần cứng. Nếu backend nhận `hardware_stop`/`safety_fault`,
giá trị phải rõ ràng là false; true hoặc không xác định bị từ chối.

## Thay đổi

### Backend hiện có

`mobile_app/backend/agv_mobile_api.py`:

- GET `/api/v1/control/state`: PIN/session, ARM, epoch, kết nối sở hữu, blocker.
- POST `/api/v1/control/arm`: PIN hợp lệ, xác nhận vật lý, đúng một WebSocket
  đã xác thực/fresh, connection ID + command epoch, safety ESP32 xác định,
  RPM/PWM đứng yên, AMCL/TF/map/Nav2 READY, không lệnh xung đột.
- ARM chỉ cấp quyền nhận lệnh; không publish Twist, initialpose, Action hoặc
  bật Nav2. Watchdog STOP khi idle vẫn giữ nguyên.
- Goal/readiness/manual nonzero bắt buộc ARM; initialpose vẫn được phép trước
  ARM theo gate định vị hiện có, không yêu cầu Planner/Controller active.
- STOP thu hồi ARM và tăng epoch ngay trước khi chờ command lock; tiếp tục dùng
  cơ chế gốc `bridge.stop()` / `agv_stop.sh` (cancel, zero lặp, lifecycle stop).
  Request ARM cũ, kể cả trên cùng WebSocket, không được mở lại sau STOP.
  Kiểm tra ARM lại sau khi chờ Action Server và ngay trước Action dispatch;
  STOP đến trong thời gian chờ ngăn gửi Goal.
- PIN hết hạn/logout, heartbeat quá 3 s hoặc mất kết nối thu hồi ARM; nếu đang
  có lệnh thì gọi cơ chế STOP gốc. Reconnect/restart không tự ARM hay resume.
- CANCEL dùng Action, giữ quyền ARM đã hợp lệ nếu không có STOP/mất kết nối;
  không biến cancel bình thường thành hard STOP ngoài ý muốn.
- `sequence/resume` chỉ tiếp tục chuỗi đã tạm dừng sau khi ARM. ARM một chuỗi
  PAUSED giữ nguyên PAUSED, không gửi waypoint. Không dùng resume để mở STOP.
- Kết quả Action FAILED vẫn là FAILED. Chỉ sau STOP đã xác nhận và ARM rõ ràng
  mới cho phép xác nhận đã xử lý lỗi cũ tại arbiter; không tạo SUCCEEDED giả.

### Frontend hiện có

`web_control/app.js`, `index.html`, `style.css`:

- Nút **MỞ KHÓA ĐIỀU KHIỂN** ở panel và modal; checkbox kiểm tra vật lý.
- Phân biệt PIN/session, ARM và WATCHDOG STOP trên header.
- Modal hiển thị blocker: PIN, ARM, safety/STOP, freshness, AMCL/TF/Nav2,
  preview/map thay đổi, readiness, lệnh đang gửi/đang hoạt động.
- Một lần xác nhận chỉ tạo một request; STOP vẫn truy cập được trong khi gửi.
  Timeout ARM/Goal đóng kết nối điều khiển và yêu cầu ARM lại; bỏ callback cũ.
- Refresh/reconnect không tự mở quyền; token được xác thực qua message
  WebSocket, frontend không đưa token vào URL.

## Kiểm thử và giới hạn

- Python: **167 PASS**, gồm 26 ca STOP/ARM/PIN/Goal mới; một warning dependency
  Starlette/anyio, không phải lỗi test.
- Python compile và JS syntax: PASS.
- JS: coordinate round-trip; 75 screen/map cases; 720 chassis/yaw points;
  48 laser/costmap yaw/zoom/pan cases: PASS.
- Chromium/NO_ROS: PIN → modal khóa → ARM → xác nhận đúng một Goal; STOP,
  reconnect, refresh, ARM timeout và response muộn. Desktop 1920×1080,
  1440×900, 1366×768; mobile 390×844, 412×915: PASS, không overflow/mất STOP.
- Regression Initial Pose trên fixture: preview/confirmation tách biệt, không
  cần ARM, không Goal; PASS. Chỉ fixture nhận initialpose, không ROS.
- Production: chỉ HTTP GET/WebSocket và browser read-only; không đăng nhập
  PIN thật, không ARM, không POST Goal/initialpose/nonzero Twist.
- Thử robot di chuyển, Action thật, STOP phần cứng và hội tụ AMCL sau thao tác
  thật: **NOT TESTED**. Không dùng kết quả mock để đánh PASS phần cứng.

Evidence: `mobile_app/test_reports/arm_goal_20261011/`, gồm browser JSON/ảnh,
production before/after reload, protected SHA256 và trạng thái ROS.

## Production

API trên port 8765 được reload riêng khi không có hành trình/ARM và không có
publisher odom/scan. Không restart hay khởi động ROS core. Cuối phiên runtime
chỉ có API/OLED, map TF/AMCL/Nav2 không hoạt động; safety và RPM/PWM unavailable
(**không** ghi 0 giả). API vẫn phục vụ `/control`; ARM bị khóa đúng với lý do
thiếu telemetry/localization/Nav2/PIN. Các file ROS startup/Nav2, map YAML/PGM
và PIN giữ nguyên SHA256 trước/sau reload.

STOP gốc có thể deactivate Nav2. ARM **không** activate lại các server; cần
quy trình Nav2 hiện có của operator đưa lifecycle READY trước khi ARM tiếp.
Không tự sửa BT, DWB hoặc lỗi `Failed to make progress` trong nhiệm vụ này.

## Sử dụng

1. Mở `http://tote-pi.local:8765/control`, Ctrl+F5 để lấy JS mới.
2. Nhập PIN ở CÀI ĐẶT. Nếu cần định vị, đặt preview robot và xác nhận Initial
   Pose; chờ AMCL/TF thật. Initial Pose không cần ARM.
3. Khi telemetry/safety/Nav2 READY và robot đứng yên, kiểm tra công tắc vật lý,
   khu vực vận hành, tick xác nhận rồi **MỞ KHÓA ĐIỀU KHIỂN**.
4. Chọn đích, xem trước; modal phải có PIN/ARM/SAFETY/AMCL/TF/NAV2/readiness
   PASS. **XÁC NHẬN THỰC HIỆN** mới gửi NavigateToPose.
5. HỦY dùng Action. DỪNG ROBOT thu hồi quyền ngay, không cần PIN/xác nhận.
   Sau refresh/reconnect/STOP phải kiểm tra lại và ARM chủ động.

## Backup, diff và rollback

Backup trước sửa: `mobile_app/backups/arm_goal_20261011_083420/`.
Diff: `CHANGES.diff` (file đã tồn tại), `NEW_FILES.diff` (test và báo cáo mới).
Các file đã sửa ngoài code: `tests/live_web_fixture.py`,
`tests/browser_navigation.py`, `docs/CONTROL_CENTER.md`.
File mới: `tests/test_web_arm_goal.py`, báo cáo này.

Rollback source/runtime chỉ khi robot đã dừng, không có Action/ARM đang hoạt
động. Lệnh khôi phục code Web từ đúng backup, không đụng cấu hình robot:

```bash
cd /home/nhomtote/robot_ws
cp -p mobile_app/backups/arm_goal_20261011_083420/mobile_app/backend/agv_mobile_api.py mobile_app/backend/agv_mobile_api.py
cp -p mobile_app/backups/arm_goal_20261011_083420/mobile_app/web_control/app.js mobile_app/web_control/app.js
cp -p mobile_app/backups/arm_goal_20261011_083420/mobile_app/web_control/index.html mobile_app/web_control/index.html
cp -p mobile_app/backups/arm_goal_20261011_083420/mobile_app/web_control/style.css mobile_app/web_control/style.css
sudo systemctl restart agv-mobile-api.service
```

Rollback bỏ ARM mới, nên không dùng để tiếp tục điều khiển trước khi review.
Giữ test/report/evidence để truy vết; không xóa map hoặc PIN.
