# TOTET — ultrasonic OPTIONAL, 16/10/2026

**OFFLINE_VERIFIED / STAGED_NOT_DEPLOYED / MOTION_NO_GO**.
Quyết định mới của totet thay thế các TODO commissioning/đặt vật CENTER cũ:
ngừng sửa/commissioning sensor; ba cảm biến chỉ là telemetry/diagnostic tùy chọn.
Không encoder/power/AI/Web UI work, không thay mounting/firmware hoặc thresholds.

## Dependency đã sửa

- Reuse guard/parser/diagnostic hiện hữu, không thêm serial owner hay ROS Bridge.
  `optional_ultrasonic.py` chỉ adapter AUX, dữ liệu mất/lỗi là UNAVAILABLE/INVALID;
  không giả VALID hay CLEAR. Checksum và core TEL parser giữ nguyên.
- Bridge có readonly `ultrasonic_role`: `OPTIONAL_TELEMETRY` (default mới) hoặc
  `LEGACY_INTERLOCK` để rollback. Optional không load commissioning key hay cấp
  receipt; commission/motion-authorize/acknowledge routes bị từ chối, không đọc
  approval files. Invalid/reordered UST không đổi transport connection context.
- `/robot/safety_status` cung cấp UART/STOP ACK, stationary, command boundary và
  boot/source/connection context, không gọi optional sensor snapshot. Sonar
  status riêng giữ ba kênh; mất/exception optional không làm mất core status.
- MUX đọc endpoint robot trước, legacy endpoint chỉ compatibility. API poll
  transport riêng và dùng context đó cho lease chưa ARM. Web/source access và
  SLAM quan sát không yêu cầu sonar commissioning. Không sửa frontend.
- Profile optional hiện **luôn khóa nonzero ở Bridge**, MUX health=false cho
  motion, API ARM/worker deny với `INDEPENDENT_STOP_NOT_VALIDATED`. Diagnostic
  commissioning `NOT_REQUIRED`. Không dùng parameter boolean để mở motor;
  không tự cấp motion khi sensor trở thành optional.
- AUX TEL malformed/nonfinite/ngoài miền Float32 được đánh dấu sentinel -1,
  giữ safety/PWM/core telemetry. Chỉ sau checksum hợp lệ; core numeric/checksum
  lỗi vẫn reject. Không sửa parser/counter/CPR/calibration encoder.

Files: `src/pi_esp32_bridge/pi_esp32_bridge/{cmd_vel_usb.py,optional_ultrasonic.py}`;
launch `usb_serial_bridge.launch.py`; `src/totet_command_arbiter/.../node.py`;
`mobile_app/backend/{agv_mobile_api.py,web_ultrasonic.py}`; hai test files mới
`test_optional_ultrasonic_dependency.py`, `test_optional_sonar_transport.py`.
Guard, authorization implementation, protocol parser, Web UI và firmware không đổi.

## Interlock còn thật và điều kiện trước motion

Legacy host Bridge/MUX/API gắn motion với guard hardware_verified/release,
commissioned + motion_authorized; UST order fault từng revoke transport context.
Những dependency đó được tách trong profile mới. Legacy được giữ để rollback,
không tiếp tục commissioning hay khai thác các key/cert đó cho profile optional.

Candidate firmware source trên disk có sonar poll/TEL/UST, còn safetyStop được
điều khiển trong motor watchdog path. Đây không phải attestation binary đang
chạy; không flash/readback/reset hoặc sửa firmware trong nhiệm vụ này.

Không Nav2 trong manual mapping, nên LiDAR đưa vào SLAM không tự tạo protection.
Phải nghiệm thu lớp hazard/STOP độc lập Nav2 trước cấu hình cho phép motion:

1. Scan/TF timestamp + stale/invalid/missing handling và coverage phù hợp
   tiến/lùi/quay, vật thấp/near-field/blind zones. UNKNOWN phải chặn motion.
2. Đường dừng sole-MUX→strict Bridge→R1 STOP/ACK, fault latch/reconnect/reboot,
   watchdog và deadman; emergency cutoff thật giữ độc lập Web.
3. Đo phản ứng dừng và khoảng dừng thực trong phạm vi vận tốc hiện hành, dưới
   tải mapping, với motor/motion approval riêng. Không lấy pytest làm chứng cứ.
4. Motion authorization riêng theo boot/connection, không gắn sonar certificate;
   vẫn cần explicit ARM, source lease và STOP handshake. Chưa triển khai gate này.

Đây là blocker **INDEPENDENT_STOP_NOT_VALIDATED**, không phải yêu cầu tiếp tục
commissioning ultrasonic. Chưa có protector thay thế nên code không có nhánh
cấp motion trong profile optional, dù người dùng sửa flags của sensor.

## Verification và runtime

13 unique unit tests mới PASS: run12 trước và case biên Float32 cuối1PASS;
ROS domain181/loopback1PASS, fake serial và module optional unavailable, status
robot vẫn trả về, MUX đọc đúng endpoint, sole publisher và motion=false.
Không chạy lại UART192/commissioning41/arbiter50 hay suite cũ khác.
Build2packages PASS6.38s; sau sửa biên Float32 chỉ rebuild BridgePASS3.31s.
Python syntax/import kiểm tra; review độc lập đóng finding Float32 overflow.
Source bound theo setter Jazzy `3.402823466e38`, không dùng FLT_MAX rộng hơn.

Runtime production **chưa reload**: Bridge11931/MUX10248/API6630 giữ code RAM
legacy; EKF12334/LiDAR12560/SLAM13349 giữ owner. Motor OFF theo operator,
ARM=false, commands_enabled=false. Không gọi service commissioning, không ARM,
không mở thêm serial; isolated smoke dùng fake transport/domain181, không LIVE.
Không khẳng định robot runtime đã vận hành ở profile optional.

## Migration/rollback tối thiểu

Staging: `logs/ultrasonic_optional_20261016/install/setup.bash` (Bridge và MUX).
Trước migrate kiểm đúng owner/port, motor OFF/ARM=false, output zero/STOP ACK;
không chạy thêm launcher legacy cạnh MUX. Reload đúng Bridge+MUX+API bằng staged
code theo ownership, giữ EKF/SLAM/LiDAR/TF/map và sole publisher `/cmd_vel`.
Bridge args giữ USB0, `publish_odom_tf:=false`, `require_command_arbiter:=true`,
thêm `ultrasonic_role:=OPTIONAL_TELEMETRY`; profile này **locked**, không motion.
Kiểm general status mới trước source switching; không fallback sensor status
như bằng chứng motion. Không provisioning sonar key/certificate nữa.

Chuyển sang cấu hình thực sự motion-capable independent là bước khác, cần các
bằng chứng protector và approval trên; không được mở bằng một flag unchecked.
Rollback controlled: dùng `LEGACY_INTERLOCK` cùng correct overlay/owner hoặc
backup trước patch; giữ commissioning legacy fail-closed, thresholds và UART
unchanged, không restore quyền motion. Source SHA thay đổi không tái dùng grant
cũ. Không delete models/maps/evidence/key hoặc restart protected nodes vô cớ.

Evidence/backup/SHA/diff/ledger: `logs/ultrasonic_optional_20261016/`.


## Milestone offline tiếp nối — motion binding, 16/10/2026

Chỉ sửa `totet_command_arbiter/node.py` và thêm5cases trong
`test_node_health.py`. Equality cũ có thể chấp nhận binding hai phía cùng thiếu
ID (`None == None`), nonce rỗng hoặc sai kiểu. Nay4field host_boot_id/source_sha256/
epoch_nonce/connection_epoch_nonce phải là string không trắng trước khi so sánh.
Đây là kiểm tra presence/type, không là xác minh firmware/physical approval hoặc
motion authority mới. Không đổi topic, thresholds, STOP/ACK/watchdog/deadman,
source lease, ARM, Bridge/API/ultrasonic hoặc kiến trúc safety.

RED3→GREEN5; old test1deselected. Python syntaxPASS; build riêng MUX1packagePASS
4.54s và staged prefix kiểm tra. Không chạy lại13unit/1ROS hoặc suites cũ; SHA
checkpoint matched trước sửa. Synthetic health evaluation không tạo ROS node,
serial hoặc publisher. Runtime không kiểm thử/restart/deploy trong chặng này.

Hazard detector và hazard→independent STOP chưa có implementation; source chỉ
có STOP ưu tiên/watchdog/ACK hiện hữu và khóa optional motion. Authority nguồn
HMAC/lease/epoch đã có, authority motion độc lập chưa có. Missing/stale/invalid
ultrasonic vẫn telemetry optional; giữ hard motor deny đã PASS. Không tiếp tục
commissioning. Lớp dừng thực/coverage/braking và motion authority vẫn BLOCKED/
NOT_TESTED; cần thống nhất phạm vi implementation theo thiết kế đã ghi trước
trước tích hợp vào safety path. MOTOR OFF/ARM=false/MOTION_NO_GO giữ nguyên.

Evidence/backup/SHA/diff: `logs/motion_binding_20261016/`; không tạo báo cáo lặp.
