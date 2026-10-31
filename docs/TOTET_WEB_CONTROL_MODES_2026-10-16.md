# TOTET — Web control theo chế độ, 16/10/2026

Scope P0 của totet: sửa Web/API, không AI/encoder audit/motion/flash. Motor OFF
operator-confirmed; ARM=false, MOTION_NO_GO, COMMISSIONING_PENDING, encoder
DEFERRED_NOT_VERIFIED. Quyền startup/reload tĩnh đã có, không xin lại. Không có
approval cấp commissioning/motion/Pi power acceptance.

## Bug và thay đổi

- ARM gate chung đã dùng navigation_ready cho mapping. Tách MAPPING_MANUAL
  (WEB/KEYBOARD trên stack MAPPING), NAVIGATION_AUTO và MONITOR_ONLY. Mode lấy
  từ stack/source thực, không lấy một flag do browser tự chọn. Mapping bỏ đúng
  điều kiện AMCL/Nav2 lifecycle; Nav2/Goal giữ readiness hiện hữu. Không cần goal
  hoặc global path cho mapping manual. NAV2 source bị từ chối trong mapping.
- Giữ/tăng kiểm tra Bridge strict/owner, MUX/key/lease, UART R1 + STOP ACK sau
  STOP send/stationary, freshness/zero telemetry/physical faults/STOP latch,
  commissioning/hardware và motion approval. live_commands_enabled vẫn false.
  Không ACK/release/ARM/motion authorization từ bất kỳ test live nào.
- PIN có TTL/remaining riêng; STOP/chuyển nguồn/409 không revoke PIN. Session
  hết hạn đóng WS4401, hiển thị đúng lý do. Reconnect cùng backend giữ PIN còn
  hạn, nhưng lease/ARM không auto-resume. Reload/reboot API mất session memory:
  đây là lý do cần đăng nhập lại một lần sau deploy, không là đổi PIN.
- WS chỉ giám sát trước đây cũng gọi transport_lost của phiên đang lái. Nay
  chỉ mất WS owner mới kích hoạt đường thu hồi; explicit STOP vẫn ưu tiên toàn
  cục. Regression riêng chứng minh observer disconnect không STOP owner.
- Web hiển thị sáu nhóm: truy cập Web/PIN, chọn nguồn, STOP/deadman,
  commissioning/safety, ARM/motion, Nav2. Mapping ghi NOT_REQUIRED_IN_MAPPING;
  monitor không cần ARM/PIN để xem. Nút source/ARM/manual disabled có title/lý do.
  HTTP status, reason code và hint hiển thị; lỗi transport/mode không xóa PIN.
- Ultrasonic tách phép đo hợp lệ/fresh, hardware nghiệm thu, guard hazard và
  latch/freshness. Thiếu commissioning không bị gọi là cả hệ thống cảm biến hỏng.
  -1/TIMEOUT/INVALID/STALE vẫn fail closed; không đổi ngưỡng hay hardware_verified.

Files: mobile_app/backend/agv_mobile_api.py; mobile_app/web_control/{app.js,
index.html,style.css}. Tests mới test_mapping_control_modes.py,
test_pin_session_lifecycle.py, browser_mapping_control_modes.py. Hai fixture
source-route cũ trong test_command_mux_api.py bổ sung MUX available/key/graph
synthetic cần thiết; không nới production gate. Package MUX/Bridge/UART/firmware
source, thresholds, TF geometry/encoder calibration/maps không thay trong task.

## Verification

27 unique targeted unit/regression PASS: mapping17 + PIN/WS3 + source-related7.
Source batch đầu có2 FAIL do fixture MUX cũ thiếu, sửa fixture rồi chạy riêng2
FAIL→PASS. Full suites192/41/50 không rerun. Một scan fallback fixture unchanged
bị chọn kèm do filter -k source; đã ghi ledger, không lặp lại. AnyIO deprecation
warning hiện hữu; không là test failure. Syntax Python PASS, không build lại ROS
packages vì source ROS không đổi; giữ colcon overlay receipt đã có.
Chromium synthetic 1366×768/390×844 PASS: WEB→KEYBOARD→monitor, ARM disabled,
HTTP409 code/hint, PIN giữ qua reconnect, không ARM/teleop/Goal POST, no JS exception.
Live browser hai layouts PASS GET/WS only: map/scan/TF/safety + bảng NOT_REQUIRED.
Nguồn real authenticated sau deploy còn PENDING: không lấy synthetic thay proof.

## Runtime thật và startup

Lúc tiếp nhận boot mới205ebba6..., chỉ API985, không tmux/Bridge/EKF/LiDAR/SLAM;
USB ports free. Reload đúng API (hiện PID19406), giữ PIN/config private keys.
Dựng một MUX9739 + passive Nav2 input; một keyboard-static9554 chỉ private zero
(không là keyboard keystroke/motion acceptance; phải dừng trước teleop thật).
Cold UART nhận binary/unterminated oversize; probe ros2 echo /odom9793 treo>230s
vì timeout SIGTERM không kết thúc child. Xác minh PID/PPID/command, thu hồi CHỈ
readonly probe, không kill Bridge trong thao tác đó. Existing helper retry riêng
Bridge1 lần; UART/odom/IMU hồi phục. Lần chờ EKF đầu hết120s trước khi UART hồi;
khởi động helper EKF sau khi input ổn định, không reset odom hoặc sửa EKF.
Tiếp tục đúng stage LiDAR/filter/TF/SLAM/chassis từ original pinned wrapper bằng
resume_mapping_static_sensors.sh, không tạo thêm Bridge/EKF. Passive readers dùng
timeout -k2s để bounded; không chạy lại mapping preflight/encoder checks hoặc gọi
stack motion-ready. Không thêm autostart và không ghi đè saved map.

Capture15s:150scan/9map/99guards; sole /totet_command_arbiter /cmd_vel publisher;
0Twist mới khi idle và nonzero0 (last_output=[0,0], status20Hz). USB0 Bridge13381,
EKF15055, các owners còn lại xem owners.json. Strict true/owner_fault false;
STOP ACK settled ~10.3ms, stationary=true. UART error_count1 TOO_LONGseq0 ở startup
còn lịch sử; root cause cold UART NOT_VERIFIED, không claim đã chữa vĩnh viễn.
LEFT/CENTER VALID ~.3615/.5753m, RIGHT CAUTION~.1665m; commissioning/hardware/
motion_authorized vẫn false. Source switching real/PIN chưa ghi phase proof.

## Blockers và bước tiếp

1. Totet tải lại http://192.168.137.189:8765/control, mở PIN hiện tại sau API reload;
   thử WEB→chờ2–3s→KEYBOARD→chờ2–3s→CHỈ GIÁM SÁT. Không ARM/nút lái. Cần capture
   signed source/status/STOP ACK/allzero của operator thật để chốt acceptance.
2. Tận dụng valid wiring/near-far evidence12–15Oct, chỉ bổ sung CENTER pitch/beam
   vật cản thấp/near<5cm/release>=.22m còn thiếu, current-boot firmware proof và
   commissioning/operator motion approval. RIGHT đang CAUTION/đôi lúc invalid;
   không hạ ngưỡng hoặc coi -1 là CLEAR. Không chỉnh mounting/wiring tự động.
3. Nguồn Pi cho motion chưa nghiệm thu; cfg motion false vẫn khóa. Encoder giữ
   DEFERRED_NOT_VERIFIED; nếu thành blocker cần quyết định riêng, không audit/bypass.
4. Sau đủ safety/commissioning/Pi/UART evidence mới xin motion approval riêng;
   teleop deadman/STOP tốc độ thấp rồi saved map tên timestamp mới. Không auto-map-save.

## Rollback

MotorOFF/ARM=false, giữ live_commands_enabled=false. Khôi phục đúng Web/API files
qua backup/SHA/diff trong logs/web_control_modes_20261016/; reload chỉ API. Không
khôi phục Web publisher /cmd_vel legacy cạnh MUX. MUX source không đổi nên không
cần reload Bridge/EKF/SLAM/LiDAR cho rollback UI. Giữ strict boundary, tất cả keys,
firmware/maps/evidence. Missing MUX/Bridge phải NO_GO, không dùng fallback bypass.

## Independent review đã đóng

Reviewer phát hiện ngoại lệ mapping trong COMMAND_IDLE có thể cho phép action
NAVIGATING/UNKNOWN bên ngoài khi không có goal_id. Hai regression mới RED2→GREEN2;
khôi phục chặn cả hai trạng thái ở mọi mode, frontend thống nhất với teleop/arbiter.
Chỉ bỏ readiness AMCL/Nav2 trong mapping; không bỏ kiểm soát action đang chạy.
Reviewer xác nhận NO_BLOCKING_FINDINGS cho delta. Bốn protected node/startticks
không đổi qua reload API cuối: protected_preserved.json. API hiện19406, motorOFF/
ARMfalse/cfgmotionfalse. Không có ARM hoặc command nonzero để kiểm chứng gate.
