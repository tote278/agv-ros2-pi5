# TOTET — kiểm chứng ultrasonic UART-only, 2026-10-12

Operator cho phép UART-only, không LiDAR/Nav2/ARM/Goal/initialpose/motion.
Đã chạy trên Pi thật bằng startup hiện có, không bridge/node điều khiển mới.

## Kết luận

**UART recovery PASS; telemetry TEL→ROS→Web→guard PASS về truyền dữ liệu.
Ba phép đo khoảng cách thật vẫn INVALID, chưa khôi phục được ultrasonic.**
ESP32 đưa sentinel -1 qua các TEL đã được kiểm checksum; không phải Web làm
mất số dương hoặc parser bỏ ba trường. Nguyên nhân cụ thể phía ESP32 chưa
phân biệt disable/timeout/cấu hình image: không nhận boot HELLO.
Không suy ra firmware trên ESP từ source disk và không kết luận lỗi dây.

## Startup và ownership

- Trước start: API/OLED; không tmux/Bridge/Nav2/LiDAR, ESP32 CP2102_0001
  →ttyUSB0, cổng không owner. API IDLE/ARMfalse nhưng quảng bá cmd_vel.
- Stop riêng agv-mobile-api.service trước Bridge; không disable hoặc sửa
  service. Không publisher cmd_vel trong phép đo chính.
- Lệnh: `source ./agv_env.sh; AGV_NO_ATTACH=1 ./start_nav2_tmux.sh --uart-check`.
- Supervisor PID7307, session agv-uart-check. Attempt1 launch7920/Bridge7925:
  01:51:02.758631→01:51:20.945459 UTC, odom/IMU samples0. Log-tail có22
  oversized unterminated mentions, prefix_hex không có R1. Gate từ chối đúng.
- Supervisor SIGINT đúng child group7920, xác nhận cổng tự do trước retry.
  Attempt2 launch8258/Bridge8291, bắt đầu01:51:21.498446; READY
  01:51:24.165447 UTC. Odom20.191/IMU20.195Hz ở cửa sổ gate.
- CLI sample odom/IMU PASS; không start phần LiDAR/static laser/AMCL/Nav2.
  Một owner serial8291, một publisher mỗi sonar. Không Bridge trùng.
- Attempt2 có một ESP32 BAD_FRAME seq0 ở startup, sau đó telemetry sạch.
  Không quy baudrate sai hoặc nguyên nhân vật lý từ prefix; nguyên nhân
  corrupt startup stream vẫn UNVERIFIED. Recovery hiện có đã xử lý hữu hạn,
  không cần thay UART recovery hoặc đọc serial bằng pyserial thủ công.

Startup log gốc: `../nav_startup/uart_20261012_015053_0Qw0MX/` từ logs root,
đường tuyệt đối `/home/nhomtote/robot_ws/logs/nav_startup/uart_20261012_015053_0Qw0MX/`.
`uart_ready_before_shutdown.json` giữ kết quả PASS trước cleanup; supervisor
ghi ABORT/operator interrupt khi Codex SIGINT để kết thúc, không phải lỗi
startup mới. Không diễn giải ready.json sau cleanup như startup thất bại.

## Số liệu ROS thật

Bag `passive_uart_bag/`: sonar window01:51:22.895092→01:51:57.335134 UTC,
34.440042s; bag duration36.330864s, có khoảng discovery trước dữ liệu.

| Kênh logical | Samples | Min/max mm | Sentinel -1 | Dương | Receive Hz |
|---|---:|---|---:|---:|---:|
| left | 690 | -1/-1 | 690 | 0 | 20.0058 |
| center | 690 | -1/-1 | 690 | 0 | 20.0063 |
| right | 690 | -1/-1 | 690 | 0 | 20.0064 |

Tên logical không chứng minh hướng lắp thực tế. ROS Float32 legacy giữ đơn
vị mm; -1 là invalid, không phải khoảng cách an toàn hoặc số0.
Odom690samples/header20.0059Hz, IMU670/header19.4478Hz; stamp tăng100%.
IMU max interval.239905s được ghi nguyên trạng, không retune IMU.
RPM/PWM mỗi bên690samples đều0; safety690samples đềutrue (watchdog STOP).
Không nhận cmd_vel message trong cửa sổ này; graph publisher0, subscriber1.
Không làm lại encoder/geometry/calibration hoặc phát command test.

## TEL, Web và commissioning

Trigger status tại701 TEL: mỗi kênh701 sentinel,0 valid; tuổi TEL.042909s.
Snapshot Web cuối khi Bridge chạy:2740 TEL accepted, mỗi kênh2740 sentinel,
0 valid; tuổi TEL.008652s. Không uptime decrease, sequence repeat/gap.
Giữa hai snapshot: seq23092→25131 (+2039), uptime1154674→1256624ms
(+101950ms); phù hợp2039×50ms, không có reset trong đoạn này.
HELLO null: không có identity/capability mới để chứng minh disable tại boot.

API được khôi phục bằng service cũ khi guard đã xác nhận blocked và ARMfalse,
để kiểm chứng Web read-only. Bag `passive_web_bag/` có266samples/kênh,
tất cả -1, RPM/PWM0, safetytrue; không cmd_vel/nonzero observed. Publisher
cmd_vel lúc này là API duy nhất, không teleop/Nav2 hoặc publisher của Codex.
API trả3 INVALID/distance_m=null, guard_fresh=true, blocked/latched=true,
releasable=false, hardware_verified=false, measurement_age_verified=false.
Diagnostics2740 TEL đi xuyên service→API, không bị schema validation loại.
ARMfalse, IDLE, ros_readyfalse vì scan/stack navigation không chạy.

Source đã đối chiếu: firmware distanceMm[0/1/2]→TEL fields5/6/7,
decode_frame checksum→parse_telemetry→diagnostics+guard+Float32 topics→
Web mm→m/cm. Disk robot_config.h enable0 và pin mapping không đầy đủ;
điều này giải thích -1 NẾU flashed image tương ứng, chưa chứng minh identity.
Không có lý do sửa parser/Web để biến invalid thành VALID.

## Tests và giới hạn

- Analyzer offline mới `analyze_passive_bag.py`: syntax PASS, chạy hai bag
  thật PASS; không rclpy.init, không replay, không serial/publisher.
- Assertions dữ liệu hai bag: rates/stamps,3 sentinel channels, RPM/PWM0,
  safetytrue, nonzero0 PASS. Web/TEL/ROS/guard consistency PASS.
- Regression272Python/JS/build/browser ngày11 giữ nguyên, không chạy lại
  phần đã PASS khi không đổi code production. Đây không phải test mới.
- Threshold<.05m/timeout/STOP/ARM: đã test offline trước; sensor<5cm và
  bảo vệ va chạm trên robot thật NOT_TESTED, không gọi sentinel là PASS.
- Không flash/build firmware, reset ESP/Pi, đổi GPIO hoặc gate commissioning.

## Cleanup và trạng thái cuối

Xác minh PID/PPID/PGID rồi SIGINT supervisor7307, supervisor SIGINT group8258;
Bridge8291 exited cleanly, cổng được giải phóng. Sau đó xóa riêng tmux
session agv-uart-check do phép đo tạo, chỉ còn shell; không đụng session khác.
API active PID9003, OLED giữ nguyên. ROS nodes chỉ API/OLED; sonar pub0 và
status provider0. Web chuyển STALE theo tuổi mẫu cuối, guard_fresh=false,
ARMfalse. Không giữ Bridge diagnostic gây duplicate cho startup sau.
Không gửi nonzero/Goal/initialpose/ARM; Bridge chỉ có zero watchdog/cleanup.

## Bước tiếp theo — cần thông tin/quyền firmware riêng

Đã loại trừ mất telemetry ở ROS/Web trong cửa sổ đo. Cần đối chiếu firmware
thực tế và pinout đang đấu, không thiết kế lại hardware. Reference lịch sử:
L TRIG13/ECHO36; C21/39; R22/23. Disk hiện L-1/36,C23/39,R-1/-1.
Operator cần xác nhận ba cặp TRIG/ECHO hiện hành trước khi chuẩn bị patch.

Nếu image hiện chạy thực sự disable/incomplete: patch nhỏ nhất sẽ là enable
và đúng pin constants trong firmware hiện hành, giữ motor/encoder/BNO/UART.
Chỉ đề xuất có điều kiện; CHƯA sửa hoặc flash. Phải xin quyền firmware riêng,
compile/test offline trước; sau cập nhật mới commissioning tĩnh từng kênh,
timeout/invalid/freshness và object<5cm mà không chạy xe sát vật.
Không bật hardware_verified để vượt gate, không dùng mock để cấp ARM.

### Đính chính sau xác nhận operator — 2026-10-12 09:36 UTC+7

Pinout tài liệu CONFIRMED; yêu cầu xác nhận lại ba cặp TRIG/ECHO ở đoạn
trước đã hoàn thành. Firmware đang chạy vẫn NOT_YET_VERIFIED; nguyên nhân
-1mm vẫn UNRESOLVED, không kết luận firmware disable hoặc cảm biến timeout.

| Kênh | Pinout tài liệu đã xác nhận TRIG/ECHO | Source disk và cache build |
|---|---|---|
| LEFT | 13 / 36 | -1 / 36 |
| CENTER | 21 / 39 | 23 / 39 |
| RIGHT | 22 / 23 | -1 / -1 |

Source /home/nhomtote/esp32_robot/robot_config.h dòng8 enable0, dòng67–72
khai báo pin như trên. Cache sketch/robot_config.h tại
/home/nhomtote/.cache/arduino/sketches/42A91F7C8E9F0D55B5BEC18A705E7752/
chỉ khác một dòng #line; build.options.json trỏ /home/nhomtote/esp32_robot,
FQBN esp32:esp32:esp32/core3.3.12. Đây là bằng chứng về SOURCE/BUILD,
không xác minh image hiện đang chạy.

esp32_robot.ino.bin (mtime06/10 02:28:17 UTC) và esp32_robot.ino_flashed.bin
(02:22:12 UTC) đều294368bytes, SHA256
fa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4.
Báo cáo AGV_PROGRESS_2026-10-06.md ghi compile/upload PASS nhưng không có
liên kết hash image này với flash hiện tại. Tên _flashed.bin không đủ chứng
minh; chưa đọc flash, reset hoặc upload. HELLO không nhận ở phép đo trước;
ngay cả HELLO feature flags cũng không chứa pinout/build hash.

GET /api/v1/status hiện control.armed=false/IDLE, guard blocked/latched=true,
releasable=false. Guard lưu mẫu cuối3INVALID; channels hiện STALE và
guard_fresh=false vì Bridge OFF. Giữ fail-closed, không biến thành CLEAR.
Chỉ đọc source/cache/GET, không gửi command hay thay runtime.

Tiếp theo cần xác minh provenance firmware đang flash: bản build/upload
gắn image hash và config, hoặc bằng chứng định danh tương đương. Không yêu
cầu lại pinout, không sửa GPIO/firmware dựa trên cache. Chưa được phép flash.
Backup4 tài liệu tại pinout_confirmation_20261012_0236/*.before;
diff cùng thư mục. Physical sensor/critical5cm vẫn NOT_TESTED.

## Files / rollback

Chỉ thêm analyzer/report/evidence tại thư mục này; append checkpoint,
progress và daily audit. Backup3docs trước append tại `backup/*.before`;
không đổi Web, firmware, UART/guard source, Nav2 YAML, TF hoặc map.
Checksum source_identity phiên11 đối chiếu lại PASS.
Không có core patch cần rollback; có thể phục hồi từng tài liệu từ backup
nếu cần, nhưng giữ history/evidence. Không cần restart robot hoặc flash.

```text
UART_AUTO_RECOVERY: PASS_ON_PI (attempt2)
TEL_ROS_WEB_GUARD_PATH: PASS_ON_PI (sentinel fidelity, not valid distance)
THREE_ULTRASONIC_MEASUREMENTS: INVALID / NOT_RESTORED
ACTUAL_FIRMWARE_ULTRASONIC_ENABLE: UNKNOWN
GUARD_FAIL_CLOSED_FOR_INVALID: PASS_ON_PI (status)
CRITICAL_5CM_PROTECTION_PHYSICAL: NOT_TESTED
CORE_FILES_MODIFIED: NONE
NONZERO_CMD_VEL/GOAL/INITIALPOSE/ARM/FLASH/REBOOT_BY_CODEX: NONE
FINAL_BRIDGE: OFF; PORT_FREE
FINAL_API: ACTIVE; ARMFALSE
NAV2_READY: NO
```
