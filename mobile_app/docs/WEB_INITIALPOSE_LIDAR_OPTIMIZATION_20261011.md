# TOTET AGV — Initial Pose, TF live và LiDAR — 2026-10-11

## Kết quả và phạm vi

Hoàn thiện trực tiếp FastAPI/Canvas hiện có, URL `/control`, port8765. Không
khởi động lại ROS core, gửi Initial Pose/Goal thật hoặc phát nonzero cmd_vel.
Không sửa cấu hình động cơ, encoder, IMU, TF yaw laserπ, AMCL, EKF, Nav2,
Velocity Smoother OPEN_LOOP, map hoặc PIN. Chỉ reload `agv-mobile-api.service`.
Robot đang có TF thật được hiển thị; điều này **không** chứng nhận scan/map
alignment vật lý, AMCL đã hội tụ hoặc Nav2 sẵn sàng chạy.

## 1. Nguyên nhân và số liệu trước sửa

Backend cũ yêu cầu `amcl_pose.header.stamp >= initial_pose_requested_at` và
AMCL pose luôn mới dưới1s. Nhưng AMCL Jazzy đóng dấu pose bằng timestamp
LaserScan, không phải thời điểm xử lý HTTP/initialpose. Khi đứng yên, AMCL có
thể tiếp tục broadcast TF mà không publish pose mới mỗi scan. Xác minh từ
[source AMCL Jazzy](https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_amcl/src/amcl_node.cpp).

Request operator trước đó: ROSstamp1791704929.4246404. AMCLstamp
1791704929.345167, sớm hơn **79.4734ms**. TF map/base_link thực tế vẫn mới.
Trong `production_before.json`, API còn UNCONFIRMED sau **813.419s**;
`pre_reload_safety.json` ghi890.960s. Đây không phải sleep10s hay bằng chứng
AMCL cần813s để hội tụ: predicate timestamp đã bỏ qua cập nhật, rồi không có
AMCL mới để vượt gate. Vì `localization_required` che `pose`, UI không thấy
robot dù TF hợp lệ. Không suy ra thời điểm nhận T4 từ header cũ.

Một lớp chậm độc lập ở startup: `nav2_activate.sh` dùng command substitution
`timeout 8 ... tf2_echo map base_link`, chỉ xét output khi lệnh8s kết thúc,
cộng retry1s nếu chưa có TF và các bước configure/activate. Đây là code ngoài
phạm vi Web; **không sửa** hoặc chạy lại. Lifecycle chưa active không được
giả thành READY trên Web.

## 2. Sửa backend và luồng UI

- `/initialpose` giữ ROS clock, frame map, quaternion từ yaw nguyên bản,
  covariance X/Y .25m², yaw(15°)². Không dùng clock trình duyệt làm ROSstamp.
- Lưu sequence/timestamp AMCL trước publish; chỉ xét callback sau request,
  sequence mới, measurement timestamp tiến lên và mới tại lúc nhận. Cho phép
  timestamp scan nằm trước request trong cửa sổ freshness1s hiện có. Reject
  replay/latched cùng stamp, stale/future, pose/covariance lỗi. Một cập nhật
  hợp lệ đã nhận được giữ làm bằng chứng khi chờ TF; stationary AMCL không
  phải republish liên tục. Vẫn cần TF map/base_link và map/odom sau request.
- AMCL callback kiểm tra TF ngay; timer100ms cũ làm fallback khi TF đến sau.
  Bỏ việc che TF thật chỉ vì còn chờ AMCL. TF quá cũ/invalid hoặc map đang
  thay đổi vẫn unavailable, không vẽ preview thành robot live.
- Robot HUD cập nhật mỗi WS packet thay vì chờ vòng HUD tổng500ms.
  PREVIEW cam nét đứt, LOCALIZING có tiến trình, READY chỉ theo AMCL/TF và
  lifecycle thật. Có TF thật thì vẽ ngay, vẫn khóa Goal khi chưa xác nhận.
- Không gọi thêm GET localization/readiness khi đã nhấn final-confirm: POST
  kiểm tra lại mọi gate authoritative. Preview/review vẫn kiểm tra readiness.
  Không bỏ PIN, motion/STOP check, preview token hay serialized command lock.
- Disable final-confirm lúc xử lý; server consume token chống replay. Một
  click chỉ publish một message; refresh/timeout không tự gửi lại.
- 10s là mốc cảnh báo chưa xác nhận, không phải minimum wait hay auto-success.
  AMCL/TF đến sau vẫn có thể được xác nhận; UI không bị khóa toàn bộ.

QoS runtime đã kiểm tra: `/initialpose` API reliable/volatile/depth10;
AMCL subscriber reliable/volatile/depth1. `/amcl_pose` publisher và subscriber
đều reliable/transient-local/depth1. Tương thích, không cần đổi QoS.

## 3. Trace monotonic T1–T8

Status/WS bổ sung `localization_timing`, không phá API v1.

| Mốc | Đo ở đâu |
| --- | --- |
| T1 | performance.now tại nút final-confirm |
| T2_RECEIVED / AUTHORIZED | Middleware nhận HTTP / kiểm tra session PIN hợp lệ |
| T3_PUBLISHED | Sau lời gọi publish ROS trả về, không đồng nghĩa AMCL nhận |
| T4_AMCL | Callback AMCL mới đạt điều kiện nhân quả/freshness |
| T5_TF | Lần đầu thấy map/base_link mới sau request |
| T6_LOCALIZED | AMCL và TF xác nhận đạt gate backend |
| WS_SNAPSHOT | Server tạo snapshot cho WS |
| T7 | Canvas vẽ TF thật sau packet có cùng request_id |
| T8_LIFECYCLE / NAV_READY | Lifecycle active thật / toàn bộ readiness đạt |

Server dùng time.monotonic, browser dùng performance.now, liên kết bằng
client_request_id tùy chọn. Không trừ hai miền clock; không dùng wall-clock
counter để tích lũy elapsed. Mỗi backend chỉ giữ trace request gần nhất.
T8 được quan sát qua lifecycle polling hiện có1Hz; không thể chứng nhận thời
điểm activation chính xác hơn chu kỳ đó. Không có T8 thì hiển thị chưa READY.

### Đo sau sửa — chỉ fixture NO_ROS, không AMCL vật lý

Run cuối `browser_report.json`, Chromium mobile412×915:

- T2 authorize4.783ms, T3publish5.703ms tính từ T2.
- HTTP về browser15.2ms từ T1.
- TF fixture chủ động bật muộn: T5=408.944ms; Canvas T7=520.9ms từ T1.
- **WS packet tới vẽ TF:14.1ms**, không đợi AMCL.
- AMCL fixture chủ động bật sau: T4=770.378ms, T6=770.474ms;
  **T4→T6=0.096ms**. Các độ trễ chèn fixture không phải thời gian hội tụ AMCL.
- Navigation lifecycle OFF trong phép đo: không có T8_READY. Test riêng
  bật lifecycle fixture xác nhận T8 chỉ xuất hiện khi lifecycle active thật.

Predicate cũ loại stamp−79ms; test mới xác nhận same causal/fresh scenario
ngay callback, không chờ timeout. Không công bố tốc độ hội tụ robot trước/sau
vì Codex **không gửi Initial Pose thật**; operator có thể đo trace ngay trên Web.

## 4. LiDAR và Costmap visualization

Laser mặc định cyan#00e5ff, size3.5px ở fit-map, opacity.95; size theo zoom
được giới hạn2–6px. Toolbar ĐỘ RÕ LiDAR có brightness30–100%, Nhỏ/Vừa/Lớn và
tương phản cao; bỏ tương phản cao dùng cam#ff872c. Viền tối mảnh .5px, không
glow tốn CPU, không DOM mỗi tia. Laser render **sau Costmap**; timestamp/TF
projection và downsample gốc giữ nguyên. Stale scan bị xóa, không giữ thành
vật cản thật. Toolbar và checkbox layer đã đồng bộ.

Sửa lỗi Costmap Web: decimation stride2 từng vẽ cell.05m thành.10m. Bây giờ
cell giữ resolution thật, orientation gồm origin yaw và frame transform;
stride chỉ giảm mẫu hiển thị, không dilation. Thay đổi này **không** đổi Nav2
Costmap, không nới collision gate. Sparse overlay không dùng để kết luận
hành lang an toàn. OccupancyGrid cost100=lethal,99=inscribed,1..98=inflation,
phân màu đỏ/cam/tím; tắt inflation chỉ giữ100, không gộp99 vào vật cản cứng.
[Nav2 Jazzy cost translation](https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_costmap_2d/src/costmap_2d_publisher.cpp).

Marker LiDAR trên chassis đọc `tf_health.translation` thực, sửa lỗi UI đọc
nhầm keyx/y. Không đổi offset/TF hay yaw chassis.

## 5. Files, kiểm thử và production

Files sửa: backend/agv_mobile_api.py; web_control/app.js,index.html,style.css;
web_map/coordinates.js; tests/test_pose_chassis_web.py,live_web_fixture.py,
browser_navigation.py; docs/CONTROL_CENTER.md.
Files mới: tests/test_lidar_costmap_display.cjs, tests/audit_navigation_readonly.py;
báo cáo này và OBSTACLE_COSTMAP_REVIEW_20261011.md.

- **141 Python PASS** (134 cũ +7 mới); syntax Python/JS PASS.
- JS coordinate/relative tests PASS,75 screen/map roundtrips,720 chassis
  points,48 laser/costmap yaw/zoom/pan cases PASS.
- Chromium fixture/production1920×1080,1440×900,1366×768,390×844,412×915 PASS:
  no horizontal overflow, STOP visible, touch toolbar44px, không JS errors.
- Preview nhanh, double-confirm chỉ1 message, TF-before-AMCL paint, không
  fake convergence/READY, refresh không resend, scan bật/tắt/size/contrast,
  stale points removal, costmap overlay, TF loss khóa Goal PASS fixtures.
- Production browser chỉ GET/WS, block command URLs, **realRobot=true**,
  actual TF X=.334889m,Y=−1.482729m,yaw90.74145°;316–318 laser points cyan3.5px,
  opacity.95 trong các snapshot read-only. Không có ROS Initial Pose/Goal test thật.
- AMCL physical convergence, runtime T1→T8 mới, tránh vật cản khi chạy và
  dynamic clearing sau nhấc vật: **NOT TESTED**. Scaling7.0 chỉ offline.
- Legacy browser .cjs cần Node package playwright hiện không cài; không đánh
  PASS cho chúng. Chromium CDP suite hiện có đã chạy và chụp ảnh thay thế.

Chỉ API reload lúc IDLE/no active goal, RPM/PWM L/R0, velocity0. API PID
7342→27087, service active. Core PID trước/sau và SHA256 map/YAML/PIN/startup
scripts không đổi. Map thật104×105,res.05,origin[-1.457,-3.192,0]. Odom≈20Hz,
scan≈10Hz, IMU≈19Hz; filtered odom không publisher, không tự bật EKF.
**bt_navigator inactive** đã có trong pre-reload evidence và sau reload;
Nav2 NOT READY được giữ đúng, không tự activate/ARM. TF robot mới vẫn vẽ được.
Backend không expose endpoint ARM độc lập; không thêm hoặc giả trạng thái ARM
trong task này. PIN/session, live-command lock, arbiter và STOP gốc giữ nguyên.

Evidence: `../test_reports/initialpose_lidar_20261011/`, gồm navigation_readonly,
production_before/pre_reload_safety/production_after/production_final JSON,
browser_report/live_browser_report và screenshots5 kích thước.

## 6. Backup, diff và rollback

Backup: `mobile_app/backups/initialpose_lidar_20261011_075211/`.
`CHANGES.diff` lưu diff file hiện hữu, `NEW_FILES.diff` lưu file mới.
YAML Nav2 được backup để đối chiếu; **không sửa** và không cần rollback YAML.

Chỉ rollback khi robot đã dừng, không manual/goal active:

```bash
cd /home/nhomtote/robot_ws
cp -a mobile_app/backups/initialpose_lidar_20261011_075211/mobile_app/backend/agv_mobile_api.py mobile_app/backend/agv_mobile_api.py
cp -a mobile_app/backups/initialpose_lidar_20261011_075211/mobile_app/web_control/index.html mobile_app/web_control/index.html
cp -a mobile_app/backups/initialpose_lidar_20261011_075211/mobile_app/web_control/style.css mobile_app/web_control/style.css
cp -a mobile_app/backups/initialpose_lidar_20261011_075211/mobile_app/web_control/app.js mobile_app/web_control/app.js
cp -a mobile_app/backups/initialpose_lidar_20261011_075211/mobile_app/web_map/coordinates.js mobile_app/web_map/coordinates.js
sudo systemctl restart agv-mobile-api.service
```

Mở `http://tote-pi.local:8765/control`, Ctrl+F5, login PIN hiện có. ĐẶT VỊ TRÍ
ROBOT→click/kéo hoặc nhập yaw→preview→final-confirm. Theo dõi trace và scan/map
thực; robot xanh chỉ TF thật, cam là preview. Không tự gửi lại nếu AMCL chậm.
LiDAR rõ hơn qua ĐỘ RÕ LiDAR. Lifecycle inactive cần quy trình ARM/activation
do operator chủ động, không dùng Web để bypass safety hoặc auto-resume STOP.
