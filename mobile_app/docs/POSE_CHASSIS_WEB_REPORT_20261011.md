# TOTET AGV — initial pose, pose thật, chassis và yaw

## Nguyên nhân gốc

- Ngày10/10: Map Server/AMCL active nhưng chưa initial pose, thiếu `map->odom`.
  Vì vậy không có TF `map->base_link`; không thể vẽ robot thật/X/Y/yaw.
  Planner/Controller unconfigured là blocker Nav2 riêng, không phải blocker
  bắt buộc của Initial Pose.
- UI dùng chung `selectedTarget`/goal fields cho initial pose, nên chọn vị trí
  tạo marker đích, chuyển mode không xóa đầy đủ preview cũ. Nút đặt vị trí cũ
  không tự vào mode và confirmation gọi chung Nav2 readiness.
- Backend trước đây bỏ cờ relocalization ngay sau AMCL callback mới, chưa xác
  minh TF sau request. AMCL subscription volatile bỏ lỡ pose latched khi API
  restart; publisher đã kiểm tra trực tiếp là RELIABLE/TRANSIENT_LOCAL.
- Chassis cũ chỉ rectangle/heading. Toolbar mobile bị co chiều cao bởi map
  panel cố định, dù page không tràn ngang. Các lỗi UI này đã được sửa ở Web,
  không đổi ROS frames/calibration.

## Thay đổi

- `backend/agv_mobile_api.py`: GET localization readiness độc lập Planner/
  Controller, giữ endpoint initialpose và covariance cũ. Chờ AMCL mới hợp lệ
  (frame/quaternion/timestamp/covariance) và TF map-base/map-odom mới; sau10s
  không đủ chứng cứ vẫn UNCONFIRMED. Không giả convergence/pose. Subscription
  AMCL nhận Transient Local; diagnostics/covariance và Goal ID bổ sung vào WS.
- `web_control/index.html`, `app.js`, `style.css`: INITIAL_POSE selection,
  fields và dashed orange chassis riêng. Single click, two clicks, drag/touch;
  confirmation riêng; một gesture/mode. Không tạo P1 khi initial pose. Đích
  xanh và robot xanh dương độc lập. Robot chỉ từ TF map live; không yaw offset.
  Chassis .14x.26m, hai bánh schematic, axle, centerbase, LiDAR translation thật,
  +X heading. HUD/TF age/AMCL quality/RPM thật; missing data là unavailable.
  Layers riêng; fit/pan/pinch/follow; theo robot zoom toàn view đủ thấy chassis.
  Modal có STOP sử dụng đúng handler/cơ chế cũ. PIN/config/STOP không bị thay thế.
- `web_map/coordinates.js`: robot geometry dùng cùng transform ROS/shared math,
  không tạo conversion thứ hai.
- Tests cũ cập nhật contract AMCL+TF, fixtures cô lập PIN và live config của
  operator. Test server loopback không start ROS, không gọi script stop thật.
- Docs `CONTROL_CENTER.md`, báo cáo navigation10/10 bổ sung kết quả mới.

Tạo tests: `tests/test_pose_chassis_web.py`, `tests/test_chassis_geometry.cjs`.
Mở rộng browser test hiện có `tests/browser_navigation.py`, không tạo Web mới.

## Kiểm thử

| Hạng mục | Kết quả |
|---|---|
| Python/FastAPI/regressions | PASS134, gồm17 regression initial pose mới |
| Python/JS syntax | PASS |
| Shared math regression | PASS |
| Screen/map origin yaw, zoom/pan, corners/center | PASS75 cases |
| Footprint14x26cm, +90/-90/±180, screen Y, zoom/pan | PASS720 points |
| No TF -> không robot giả / pose số0 giả | PASS trên fixture và runtime OFF |
| Click1/click2/drag initial, không P1/goal gửi ngầm | PASS Chromium fixture |
| Confirmation -> đúng frame/quaternion/covariance | PASS memory publisher, NO_ROS |
| AMCL chưa cập nhật / TF chưa có / future timestamp / invalid covariance | PASS, giữ khóa |
| Planner/Controller inactive vẫn được initial pose | PASS FastAPI + browser fixture |
| Pinch/fit, chuyển mode xóa preview, TF loss khóa goal | PASS fixture |
| 1920x1080,1440x900,1366x768,390x844,412x915 | PASS, STOP visible, không tràn ngang |
| Mobile toolbar touch44px không bị cắt | PASS |
| Production HTTP/WS/browser | PASS read-only, không mutation request |
| Production click map/pose/yaw từ ROS đang chạy | NOT TESTED: ROS core/map OFF hôm nay |
| AMCL hội tụ và scan khớp map vật lý | NOT TESTED: không gửi initialpose thật |
| Goal/cancel/đến đích/Nav2 thực tế | NOT TESTED: không gửi goal/motion |

Browser fixtures chứng minh logic, không chứng nhận định vị hay điều hướng
robot vật lý. Kết quả production không có map sẽ ghi NOT TESTED cho conversion,
không dùng default goal fields0 để giả thành test coordinate PASS.

Lệnh test:

```bash
cd /home/nhomtote/robot_ws
mobile_app/.venv/bin/python -m pytest -q mobile_app/tests
/home/nhomtote/.local/share/pi-node/current/bin/node mobile_app/tests/test_coordinates.cjs
/home/nhomtote/.local/share/pi-node/current/bin/node mobile_app/tests/test_screen_coordinates.cjs
/home/nhomtote/.local/share/pi-node/current/bin/node mobile_app/tests/test_chassis_geometry.cjs
```

Browser evidence/screenshot JSON: `mobile_app/test_reports/pose_chassis_20261011/`.
Production browser blocks command URLs and asserts every request GET.

## Runtime thực tế / bảo toàn

Ngày11/10 sau reload riêng `agv-mobile-api.service`: active, API PID7342.
Nodes `/agv_mobile_api` duy nhất và `/agv_oled_status`; không bridge/EKF/LiDAR/
Map Server/AMCL/Nav2. Mode IDLE, TF map unavailable, map_loaded false, odom/
scan0Hz (không có publisher). PIN configured=true; cấu hình và PIN không sửa.
Selected map trên disk: `maps/totet_20261010_102243.yaml/.pgm`,104x105,.05m,
origin[-1.457,-3.192,0]; file nguyên vẹn, chưa có OccupancyGrid runtime hôm nay.

Map SHA256 trước/sau giống nhau:

```text
yaml: be5ce56df18a8f51b77075f316181d576f3d1a9a4b9432c519a3e6bdf61d2e03
pgm: 5da55e4f3deb478ae665abffa6327690892bf1115d652e3eb39b614698c89042
```

Không chỉnh firmware/bridge/encoder/PWM/EKF/AMCL/Nav2/BT/static laserTF yawpi/
startup scripts hoặc maps. Không bật robot stack, không tự gửi initialpose,
NavigateToPose hay nonzero cmd_vel. Không tuyên bố RPM0 khi telemetry unavailable.
NAV2_READY: NO, thiếu runtime và định vị thật, không nới safety gate.

## Backup / diff / rollback

Backup file trước khi sửa: `mobile_app/backups/pose_chassis_20261010_155516/`.
`CHANGES.diff` trong thư mục đó chứa diff các file hiện hữu so với backup.
Các file mới có `NEW_FILES.diff`. Không copy toàn workspace hay ghi đè map.
Khôi phục phần Web chạy thực tế nếu cần:

```bash
cd /home/nhomtote/robot_ws
cp -a mobile_app/backups/pose_chassis_20261010_155516/mobile_app/backend/agv_mobile_api.py mobile_app/backend/agv_mobile_api.py
cp -a mobile_app/backups/pose_chassis_20261010_155516/mobile_app/web_control/index.html mobile_app/web_control/index.html
cp -a mobile_app/backups/pose_chassis_20261010_155516/mobile_app/web_control/style.css mobile_app/web_control/style.css
cp -a mobile_app/backups/pose_chassis_20261010_155516/mobile_app/web_control/app.js mobile_app/web_control/app.js
cp -a mobile_app/backups/pose_chassis_20261010_155516/mobile_app/web_map/coordinates.js mobile_app/web_map/coordinates.js
sudo systemctl restart agv-mobile-api.service
```

Chỉ rollback/reload khi không có goal/manual đang hoạt động. Không cần xóa
test/report mới, không cần restart ROS core hoặc build package robot.

## Operator tiếp tục

Mở URL cũ và Ctrl+F5. Khởi động runtime Nav2 bằng quy trình robot hiện có
(phiên sửa Web không tự khởi động). Mở phiên PIN, đặt vị trí thật và hướng
trên map, xác nhận trong dialog, chờ AMCL+TF. Kiểm tra chassis/scan khớp thực
tế. Chỉ khi đầy đủ Nav2 lifecycle và goal gate PASS mới chọn/xác nhận đích.
SUCCEEDED vẫn chỉ từ result NavigateToPose. Lỗi `Failed to make progress`/
Spin Recovery ở tầng Nav2 không được sửa trong nhiệm vụ Web này.
