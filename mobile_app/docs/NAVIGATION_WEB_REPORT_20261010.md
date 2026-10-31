# TOTET AGV — nghiệm thu nâng cấp Web, 2026-10-10

## Kết quả

Đã nâng cấp đúng ứng dụng `mobile_app/web_control` và FastAPI backend hiện có.
URL/service/port giữ nguyên: `http://tote-pi.local:8765/control`,
`agv-mobile-api.service`, 8765. Service đã reload riêng và active.
Không tạo project UI/server/ROSBridge mới. Không khởi động/retune robot stack.

## Files

Sửa:
- `mobile_app/backend/agv_mobile_api.py`
- `mobile_app/web_control/index.html`, `style.css`, `app.js`
- `mobile_app/web_map/coordinates.js` (bổ sung screen/map vào math dùng chung)
- `mobile_app/docs/CONTROL_CENTER.md`
- Tests regression `test_control_center.py`, `test_live_integration.py`,
  `test_web_hardening.py`, `live_web_fixture.py`: cập nhật contract pose-map,
  metadata identity và thay assertion freeze UI bằng yêu cầu UI mới.

Tạo:
- `mobile_app/backend/web_maps.py`, module gắn vào API hiện có.
- `mobile_app/tests/test_navigation_web.py`, `test_screen_coordinates.cjs`,
  `browser_navigation.py`.
- Báo cáo này, report JSON và screenshots trong
  `mobile_app/test_reports/navigation_web_20261010/`.

Backup nhỏ theo file, diff:
`mobile_app/backups/navigation_web_20261010_1452/`.
Không tạo PIN/password thật trong phiên. `control_pin.json` chỉ được tạo khi
operator chủ động chạy CLI thiết lập. Không sửa config an toàn hiện tại trong phiên.

## Chức năng hoàn thiện

- Layout sáng ba cột, responsive, STOP luôn truy cập được cả fullscreen.
- OccupancyGrid thật từ `/map` + PNG revision cache. Cell centers, Y inversion,
  origin yaw, zoom/pan/screen dùng cùng module; robot14x26cm, hướng +X, không thêm pi.
- Pose chính chỉ TF map-base còn hạn. Odom/EKF riêng trong diagnostics;
  thiếu publisher filtered odom không bị coi là yêu cầu bật EKF.
- Click chỉ chọn đích, drag chỉ đặt yaw. Preview và dialog xác nhận riêng;
  live API bắt buộc `confirmed:true`, preview token, phiên PIN và gate hiện có.
- Action phase, feedback distance/time, error_code/error_msg; success chỉ từ
  Nav2 SUCCEEDED/status4. Một goal; cancel chưa terminal vẫn giữ khóa.
- Action/server hoặc WS mất quan sát khi đang chạy: UNKNOWN, không tuyên bố xe đã dừng.
- STOP chạy cơ chế `agv_stop.sh` hiện có trong worker: cancel/zero, deactivate
  nguồn Nav2; chỉ xác nhận STOPPED khi lifecycle inactive và RPM thật bằng0.
  Nếu chưa xác nhận thì UNCONFIRMED và giữ zero; không tự resume. Manual release
  dùng teleop zero/deadman, không gọi deactivation toàn Nav2 cho mỗi lần thả nút.
- Danh sách/preview map thật; upload kiểm tra file/path/size/YAML/image, tên riêng
  không ghi đè. LoadMap service async không giữ command lock khi chờ; verify
  result và digest `/map`, persist qua helper map selection hiện có, khóa AMCL
  cho tới initialpose xác nhận + cập nhật AMCL mới. Timeout mơ hồ giữ UNKNOWN/khóa.
- TF scan/path/costmap dùng timestamp dữ liệu; layers/opacity riêng, không dùng
  inflation làm kích thước vật cản. Parameter BT/tolerance chỉ đọc, controller
  chưa active không bị query những tolerance chưa khai báo.
- `/control?demo=1` bị từ chối410. Logic demo cũ không được kích hoạt trong trang
  operator. Test mocks/fixtures chỉ phục vụ kiểm thử loopback, không kết nối ROS.

## Kiểm thử

| Nhóm | Kết quả |
|---|---|
| Python regression + FastAPI/service/action adapters | PASS —117 tests |
| Syntax Python/JavaScript | PASS |
| Shared coordinate regression | PASS |
| Screen/map corners + center, five origin yaws, three pan/zoom views | PASS —75 cases |
| Chromium1920x1080,1440x900,1366x768,390x844,412x915 | PASS |
| Không tràn ngang, STOP visible, map visible | PASS trên fixture và production GET-only |
| Click không goal, drag giữ X/Y, yaw đúng | PASS trên fixture và production GET-only |
| Mất TF không robot giả, mất telemetry goal -> UNKNOWN | PASS trên fixture |
| Live HTTP/WS, map metadata/PNG đúng | PASS |
| Live LoadMap/upload thay đổi map đang dùng | NOT TESTED — chủ động không đổi map thật |
| AMCL initialpose/convergence vật lý | NOT TESTED — không publish initialpose |
| Goal/cancel/STOP khi xe thật đang chạy | NOT TESTED — không gửi robot command |
| Đến đích/Failed to make progress/Recovery trên sàn | NOT TESTED |

Các test adapter PASS chứng minh request/response/state logic; không thay thế
kiểm chứng robot vật lý. Core PIDs trước/sau API reload giống nhau, evidence
`core_before_reload.txt`, `core_after_reload.txt`. Không build package ROS vì
không sửa ROS package. Không có nonzero cmd_vel, NavigateToPose hoặc initialpose
từ Codex. Map YAML/PGM đang dùng không thay đổi trong task.

## Runtime thật sau reload

- Map selected/loaded identity: `maps/totet_20261010_102243.yaml`.
- `/map` source LIVE:104x105, resolution0.05, origin[-1.457,-3.192,0].
- Map Server và AMCL active.
- Planner/controller/behavior/bt_navigator/smoother/velocity_smoother unconfigured.
- Odom~20Hz, scan~10Hz, IMU~19Hz; filtered odom0 publishers.
- Pose map unavailable; localization WAITING_FOR_INITIAL_POSE.
- Laser static TF z0.15, yaw180deg, được giữ nguyên.
- Action server chưa ready; không có active goal. RPM L/R bằng0.
- PIN server chưa configured, live command lock LOCKED.
- NAVIGATION_READY: NO; Web hiển thị đúng trạng thái này.

BT parameter đang trỏ tới `src/pi_esp32_bridge/config/totet_nav_direct.xml`.
BT node chưa active nên chưa chứng minh XML đã được sử dụng trong hành trình.
Tolerance controller runtime hiện không đọc được vì chưa configure/activate;
không lấy giá trị source để giả thành runtime. Web sẽ hiển thị khi có dữ liệu.
Lỗi tiến triển/quay vòng ở Nav2 vẫn cần xử lý tại tầng Nav2 nếu tái diễn;
phiên này không sửa Behavior Tree, DWB, NavFn hoặc thông số điều khiển.

## Handoff

Mở URL trên và Ctrl+F5 để lấy frontend mới. Operator cấu hình PIN một lần bằng
CLI trong CONTROL_CENTER.md. Khôi phục Nav2 active bằng quy trình đã có sau
STOP, rồi thao tác map -> initial pose -> chờ TF/AMCL -> chọn đích -> preview
-> xác nhận. Không khởi động thêm EKF/SLAM hoặc tự đổi TF trong quá trình này.
GO vẫn bị từ chối cho tới khi lifecycle, map identity, localization, sensor và
`agv-goal-ready` đều đạt. Bài điều hướng thật đầu tiên vẫn cần operator giám sát.

Rollback Web: khôi phục từng file đã sửa từ thư mục backup bằng `cp -a`, rồi
restart riêng `agv-mobile-api.service`. File module/test mới có thể để nguyên
khi backend cũ không import chúng; không cần xóa dữ liệu/maps hoặc restart ROS.

## Tiếp tục hoàn thiện AMCL/chassis — 2026-10-11

Đã xử lý UI dùng chung goal selection/initial-pose selection, tách preview
cam khỏi ĐÍCH P1 và robot thật. Initial pose không còn gọi Nav2 goal readiness;
gate định vị riêng chỉ yêu cầu Map Server/AMCL và dữ liệu/safety liên quan.
Backend chỉ xác nhận request sau AMCL mới + TF mới, không phải ngay callback
AMCL. Covariance, age, RPM, heading/TF và Goal ID được hiển thị thực tế.
Chassis/bánh/trục/base center/LiDAR và hướng +X được vẽ đúng math dùng chung.
Mobile pinch, toolbar44px không cắt, mode exclusion, STOP trong modal được sửa.

134 Python regression PASS; JS syntax PASS, 75 screen/map round trips và720
chassis geometry points PASS; Chromium5 viewports PASS. Initialpose/Action
chỉ qua adapters/fixture NO_ROS. Production browser chỉ GET/WS; không có
initialpose/goal/nonzero command. Service reload riêng; không khởi động ROS core.
Runtime mới ngày11/10 khác ngày10/10: chỉ API/OLED, AMCL/Nav2/Map Server OFF,
TF không có, odom/scan không có; PIN đã configured và được giữ nguyên.
Map selected104x105/.05m vẫn hợp lệ nhưng chưa được xuất `/map`.
Kiểm chứng AMCL vật lý và goal thật: NOT TESTED. Xem báo cáo mới
`POSE_CHASSIS_WEB_REPORT_20261011.md` và evidence folder cùng tên ngày11.
