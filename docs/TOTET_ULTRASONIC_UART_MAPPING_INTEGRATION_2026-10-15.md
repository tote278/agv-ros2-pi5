# TOTET — Ultrasonic, UART và Mapping — 15/10/2026

Trạng thái: **OFFLINE_PATCH_VERIFIED; RUNTIME_NOT_VALIDATED; MOTION_NO_GO**.
Phạm vi được duyệt: sửa source, regression tests, build cách ly và hồ sơ commissioning.
Không thực hiện restart, flash, ARM, acknowledge guard, Goal, vận tốc hoặc mở serial.
Evidence: `logs/ultrasonic_uart_mapping_20261015/` (các đường dẫn log bên dưới tính từ đây).

## 1. Hiện trạng thật và thay đổi ngoài phiên Codex

Lúc 04:23 UTC: `agv-map-ekf` đang hoạt động; launch15175 → Bridge15225,
EKF15502, LiDAR15604, SLAM15982. `/scan`, `/odom`, `/imu/data_raw` mỗi topic có
một publisher. Bridge không publish TF khi launch `publish_odom_tf:=false`.
Hai endpoint `/tf` cùng tên SLAM không tự chứng minh hai writer của cùng frame.
Không có RViz process để nghiệm thu GUI trực tiếp.

Đọc `/ultrasonic/status` 10 lần trong khoảng3,64s, không gửi command:

| Kênh | Quan sát | Ý nghĩa |
|---|---|---|
| LEFT | 7 snapshot VALID, 3 TIMEOUT; mẫu cuối0,415m | Có lỗi đo, không phải 30% phép đo độc lập thất bại |
| CENTER | VALID0,2164–0,2167m | Chưa đạt khoảng release0,22m; hướng chùm tia chưa xác minh |
| RIGHT | CAUTION0,1140–0,1147m | Dưới early-stop0,20m, chặn chuyển động đúng |

`hardware_verified=false`, blocked/latched=true, releasable=false.
UST có sequence, uptime, measurement age; relative UART lag≈0,0206s. HELLO=null,
không đủ chứng minh binary firmware hiện tại. TEL diagnostics chỉ có freshness
arrival; không nhầm với companion UST measurement freshness. Log Bridge còn nhiều
encoder-counter discontinuity với delta trái rất lớn; không sửa calibration hay
lọc để che. Odom20Hz/preflightPASS không chứng minh encoder chính xác.

**Khi tiếp tục lúc06:37 UTC, hệ thống đã boot lại lúc06:24:03 UTC ngoài thao tác
Codex.** Không còn tmux hay Bridge/SLAM/EKF/LiDAR nêu trên. Kiểm tra mới06:38 UTC:
Web PID984, OLED976; API GET báo IDLE/ARM=false/noGoal/STOP=true, sensor rates0.
Domain7 discovery xác nhận `/scan`, `/odom`, `/imu/data_raw`, `/tf` không có publisher.
Có publisher `/cmd_vel` thuộc **API hiện có**, không phải Codex tạo. Subscriber chỉ
đọc trong5,016s nhận0 message; không suy rộng ra ngoài khoảng đo này.
Tên service ultrasonic được discovery thấy nhưng client `service_is_ready=false`;
tên service/client không chứng minh Bridge đang chạy.

Motor power OFF là điều kiện phải do operator xác nhận, Codex không đo công tắc.
Evidence: `runtime_readonly.json`, `bridge_pane_before.txt`, `tmux_before.txt`,
`runtime_handoff_http.json`, `runtime_handoff_ros.json`.

## 2. Nguyên nhân đã xác nhận và giới hạn kết luận

1. **Xe bị khóa bởi commissioning chưa hoàn tất**, cộng với RIGHT trong vùng
   dừng. Đây là bảo vệ đúng, không được đổi false→true để xe chạy.
2. `CmdVelUSB.send_command` override bỏ qua finite/clamp có trong lớp legacy.
   Giá trị hữu hạn rất lớn có thể tạo fixed-point frame dài vượt RX firmware.
   Bản sửa giới hạn trước encode: tiến≤0,10m/s, lùi≥−0,08m/s, góc±0,30rad/s;
   NaN/Inf thành zero. Regression tái hiện trước sửa.
3. USB bỏ qua số byte `serial.write` trả về; partial write từng bị coi là thành
   công. Giờ đóng port theo đường recovery cũ, xóa lệnh cache và latch.
4. Reconnect/ERR/HELLO thiếu chính sách đầy đủ hủy lệnh/commissioning cũ. Giờ
   không replay motion; HELLO luôn tạo epoch guard mới uncommissioned. Reconnect
   khóa và chỉ gửi STOP. Chỉ ACK đúng sequence/status xác nhận transaction STOP,
   không mở guard, không ARM, không cấp commissioning.
5. Teleop reverse từng là−0,10 trong khi giới hạn robot−0,08; đã sửa KeyLease.
6. **Watchdog lớp cha đã dispatch đúng R1 qua `self.send_command`.** Chuỗi log
   `sent CMD,0.000,0.000` gây hiểu nhầm, không phải bằng chứng wire legacy. Chỉ sửa
   log này, không bỏ watchdog. Regression kiểm chính xác bytes/checksum STOP.

Firmware candidate có `RX_LINE_CAPACITY=192`: chứa tối đa191byte trước LF;
overflow thì bỏ đến LF, gửi checksummed `ERR,0,TOO_LONG`, rồi nhận frame mới.
Legacy command ngắn riêng lẻ không giải thích TOO_LONG; thiếu LF/tích lũy prefix
cũng có thể overflow. In-memory parser review tái hiện cơ chế, **không xác nhận
nguyên nhân chính xác của lỗi ngoài hiện trường**. Cần trace TX/RX đúng owner nếu
lỗi còn xuất hiện; không tăng buffer chỉ để che lỗi.

STOP mẫu thực: `b'$R1,CMD,0,0.0000,0.0000,120*06\n'`.
Đây là31byte gồm LF; sequence65535 là35byte. Firmware nhận CMD trả ACK `OK`
hoặc `OUTPUT_DISABLED`, không phải ACK `CMD`/PING `PONG`.

Review độc lập phát hiện thêm hai khe hở và đã có regression RED→GREEN:
STOP bị ERR từ chối một lần có thể không retry; và parameter read-only vẫn cho
initial override=true. Đã thêm pending STOP retry theo timer dùng chung deadline
0,5s với ERR, matching ACK mới kết thúc retry; global ERR warning budget2s kể cả
mã lỗi luân phiên. Chi tiết/counter mới nhất vẫn ở status `uart`.
Initial override bị bỏ qua bằng `ignore_override=True`; dynamic override bị từ chối.

## 3. Ultrasonic semantics và commissioning

TEL/UST raw distance **mm**; `/ultrasonic_*/` legacy vẫn mm; các topic
`/ultrasonic/{left,center,right}/distance_m` và status dùng **m**.
`-1` là sentinel không có khoảng cách hợp lệ, không phải CLEAR hoặc khoảng cách âm.
UST nguồn:0UNAVAILABLE,1VALID,2INVALID,3TIMEOUT,4STALE.
Firmware hiện gộp không có rising edge và rising nhưng không falling vào TIMEOUT;
**NO_ECHO riêng: NOT_EXPOSED**, không được suy diễn host để phân loại chắc chắn.
INVALID/TIMEOUT/STALE/UNAVAILABLE cho null và chặn; <0,05m DANGER,
0,05–<0,20m CAUTION; release cần cả3≥0,22m ổn định≥1s và acknowledge mới.
Ngưỡng early-stop hiện là provisional, chưa phải kiểm chứng quãng đường phanh.
Sequence/uptime/order/wrap, source-age và relative UART backlog được giữ nguyên;
clock offset tuyệt đối và trường hợp backlog ngay từ sample đầu vẫn có giới hạn.

Historical12/10 đã flash và có static-critical/STALE recovery evidence thật.
8/8 hash candidate manifest vẫn khớp. Application SHA256:
`3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d`.
Nguồn candidate: `logs/ultrasonic_firmware_prep_20261012_0725/candidate/esp32_robot/`.
**Không dùng `/home/nhomtote/esp32_robot` để flash:** đó là backup lịch sử
ULTRASONIC=0, không phải bằng chứng firmware đang chạy. HELLO111 lịch sử không
chứng minh exact binary hoặc pinout sau boot hiện tại. Không sửa/build/flash
firmware trong nhiệm vụ này. Fail-closed hiện có không cần firmware mới; tách
NO_ECHO và fingerprint cần thiết kế diagnostic version riêng nếu operator chọn.

CENTER hơi ngửa là rủi ro bỏ sót vật thấp, vật gần và phản xạ lệch; số đo hợp lệ
không chứng minh quan sát vùng trước robot. Operator cần ghi XYZ/yaw/pitch so với
base_link, độ cao mặt sensor, mục tiêu/ruler và vùng chùm tia đo thực. Ưu tiên
trục hướng vào vùng cần bảo vệ, gần song song sàn ở độ cao phù hợp; không tự chọn
một góc/FOV, sửa TF, dây hoặc vặn cảm biến. Thử bảng phẳng theo trục tia ở nhiều
khoảng cách/độ cao/vị trí ngang, rồi góc mặt bảng0/±5/±15/±30° để ghi thất bại.
Đếm unique `sampled_uptime_ms` mỗi kênh, giữ cả null/timeout; snapshot lặp không
phải phép đo độc lập. Không coi số đo <5cm là đáng tin chỉ từ một lần đo.

Công cụ mới `tools/ultrasonic_commissioning_check.py` chỉ đọc JSON/artifacts,
giới hạn kích thước, không ROS/serial/subprocess, không ghi hay tự cấp quyền.
Schema1 yêu cầu session/boot/robot/operator, manifest SHA, readback hiện tại tách
khỏi image, HELLO111, geometry/coverage cả3kênh, fault matrix, reboot invalidation
và status nguồn mới. Hồ sơ phải gần thời điểm review (30phút). SHA/provenance
khai báo không chứng minh authenticity; reviewer phải xem nội dung và vật lý.
`GO_FOR_OPERATOR_REVIEW` **không** phải GO_FOR_MOTION. `grants` luôn false.
Template và dữ liệu runtime thật hiện trả **NO_GO**.

**Cơ chế kích hoạt commissioning vào Bridge chưa được triển khai**, vì chưa có
bằng chứng phần cứng/current-boot và operator phê duyệt. Bản sửa cố ý giữ gate
false ngay cả YAML/CLI true. Restart không tự khôi phục khả năng di chuyển.
Cần hoàn tất evidence và quyết định operator rồi mới thiết kế đường cấp/revoke
commissioning được review, không bool switch hoặc auto-ACK.

## 4. File thay đổi, diff và backup

| File | Thay đổi |
|---|---|
| `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py` | Clamp/finite, partial-write failure, no replay, boot revoke, pending STOP/ACK/retry, commissioning gate, UART status/rate-limit |
| `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py` | Sửa duy nhất thông điệp log watchdog cho đúng codec |
| `tools/safe_keyboard_teleop.py` | Reverse cap−0,08; self-test tương ứng |
| `src/pi_esp32_bridge/test/test_mapping_transport_safety.py` | Mới17 regressions, bao gồm ROS constructor fake-serial/domain181 |
| `src/pi_esp32_bridge/test/test_commissioning_evidence.py` | Mới72 kiểm tra evidence/mock, không chứng nhận hardware |
| `src/pi_esp32_bridge/test/test_ultrasonic_guard.py` | FakeSerial trả len như pyserial |
| `src/pi_esp32_bridge/test/test_ultrasonic_diagnostics.py` | Fixture bổ sung trạng thái disconnected cho HELLO mới |
| `tools/ultrasonic_commissioning_check.py` | Mới offline evidence validator/template |
| Báo cáo này, master/daily/receipt | Trạng thái hiện hành, audit và bàn giao |

Workspace không có Git repository (`git_status.log` fatal128); không có git
reset/clean. `source_before.json` + `backup/*.before` giữ file trước sửa.
`source_changes.diff`, `source_final_ledger.json`, `delivery_bundle.tar.gz` và
`delivery_sha256.json` là diff/checksum/backup bàn giao, không giả Git diff.
Production baseline14file:12 nguyên SHA; USB/UART2file đổi theo phạm vi đã duyệt.
Nav2/DWB/maps/robot.yaml/launch/mapping/guard/calibration/TF/firmware giữ nguyên.
RViz config `config/agv_mapping_clean.rviz` đã có TopDownOrtho,20FPS, diagnostic
TF/odom/grid tắt; không sửa hay khởi động RViz để kiểm UI.

## 5. Kết quả kiểm thử có chứng cứ

| Kiểm tra | Kết quả / log |
|---|---|
| Regression ban đầu trước sửa | 9FAIL/1PASS; `regression_red.log` |
| Retry/backpressure trước sửa | 2FAIL; `error_backpressure_red.log` |
| Review R1/R2 trước sửa | 3FAIL/1PASS; `review_red.log` |
| Shared retry timer/ERR trước sửa | 1FAIL; `shared_retry_red.log` |
| Commission tool RED | 1FAIL/1PASS, hardening2FAIL/1PASS, readback1FAIL; logs riêng |
| Final toàn package, ROSdomain181 LOCALHOST | **192PASS/1,40s**; `package_final.log`, `package_tests_final.xml` |
| Trong final: new transport17 + evidence72 + existing103 | VALID/INVALID/STALE/UNAVAILABLE, timeout-not-CLEAR, <5cm/early-stop, recovery/ACK/latch, order/duplicate/wrap, checksum/TOO_LONG, reconnect/reboot |
| ROS constructor thật, transport fake | 2 initial parameterfalse/true; một fake port owner exclusive, không publisher cmd_vel/bridgeTF; có trong192PASS |
| Syntax Python, bash và keyboard self-test | PASS; `syntax_selftest.json` |
| Colcon package staged symlink-install | PASS package3,67s/total4,54s; `build_staged_final.log` |
| Source staged import và install hiện có | PASS import-only; `install_resolution.json` |
| Current physical commissioning | **NO_GO**, chưa thử vật lý mới; `commissioning_tool_summary.json` |
| Independent source review closure | Chấp nhận targeted offline patch, không finding chặn mới; `final_review_closure.txt/json` |
| UART thật sau patch, braking/motion/physical beam | **NOT_TESTED**, chưa được duyệt |

Lần chạy package đầu11FAIL/170PASS có6test đang TDD và5fixture cũ không đủ
contract; đã sửa fixture đúng pyserial/trạng thái mới, không xóa assertion.
Không ghi lỗi đó thành PASS. Các logs RED/GREEN vẫn lưu. Unit NO_ECHO chỉ kiểm
semantics không coi timeout là CLEAR; chưa có state NO_ECHO độc lập trên wire.
Không tuyên bố real-time/CPU improvement hoặc safety vật lý từ thời gian pytest.

## 6. Build, triển khai có duyệt và rollback

Đã build **cách ly**, không build lại production install hay restart stack:

```bash
source /opt/ros/jazzy/setup.bash
colcon --log-base logs/ultrasonic_uart_mapping_20261015/colcon_log build \
  --build-base logs/ultrasonic_uart_mapping_20261015/staging/build \
  --install-base logs/ultrasonic_uart_mapping_20261015/staging/install \
  --symlink-install --packages-select pi_esp32_bridge
source logs/ultrasonic_uart_mapping_20261015/staging/install/setup.bash
```

Import kiểm chứng, không tạo node. **Production hiện dùng editable egg-link →
build/pi_esp32_bridge → source**, nên lần khởi động được operator duyệt tiếp theo
có thể nạp ngay source mới dù không rebuild install. Không nói source patch hoàn
toàn cô lập với mọi lần startup tương lai. Bridge15225 trước reboot đã nạp module
cũ trong RAM; nay không còn process để áp dụng/restart.

Quy trình tiếp theo, **chưa thực thi và phải được operator duyệt**:

1. Xác nhận motorOFF/robot đứng yên, ARM=false; kiểm lại boot/PID/tmux/port owner,
   hash đúng bản review và map hiện có. Không dùng PID cũ hoặc killall/pkill.
2. Vì stack hiện OFFLINE, cần duyệt riêng **khởi động phiên mapping ekf_promoted**.
   Nếu operator đã tự mở lại stack thì chỉ đề xuất restart đúng Bridge owner sau
   kiểm tra; giữ SLAM/EKF/LiDAR/session. Không mở Bridge thứ hai. Giữ BridgeTF=false
   để EKF sở hữu odom→base_link, SLAM map→odom.
3. Port reopen có thể ảnh hưởng DTR/RTS/ESP reset; không bảo đảm không reboot.
   Giữ watchdog; ghi HELLO/current boot, sourceage, lags, ACK STOP, UART counters.
   Host write/ACK không thay thế kiểm PWM/RPM/physical cutoff. Không ARM/ACKguard.
4. Chạy read-only validation: một Bridge, đúng topic/rate/TF, odom/gyro mới,
   không encoder discontinuity/UART lỗi; fault recovery không tự resume.
   EKF hiện fusion encoder vx và IMU wz, không thay config để che lỗi encoder.
5. Operator duyệt riêng stationary target/mounting/current-boot evidence; dùng
   template/evidence checker + manual review. Readback/reset/esptool cũng cần
   scope riêng, không cạnh tranh serial. Không flash canonical backup.
6. Chỉ sau commissioning/activation review và operator duyệt **motion riêng**
   mới kiểm teleop/deadman/braking tốc độ giới hạn để lấy map mới.

Rollback source có thể review qua `source_changes.diff`; file cũ ở `backup/`.
Sau khi operator duyệt, xác minh SHA `.before`, phục hồi **đúng từng file đã sửa**
và kiểm import/build, rồi restart đúng owner nếu có process. Không restore cả
workspace/build/install, không xóa evidence/model/map. File mới có thể để nguyên
không gọi; không cần xóa lịch sử. Rollback có thể khôi phục bug cũ: giữ motorOFF,
commissioningfalse và motionNO_GO. Không rollback firmware/config ngoài phạm vi.

## 7. Điều kiện GO / NO-GO

**NO-GO hiện tại:** stack OFFLINE; commissioningfalse; current firmware/HW boot
identity và CENTER beam geometry chưa xác minh; snapshot trước có RIGHT11,4cm,
CENTER21,6cm và LEFT timeout; encoder discontinuities chưa chốt nguyên nhân.
Không dùng số cũ như khoảng cách hiện tại sau reboot.

**GO cho kiểm tra đứng yên:** operator duyệt đúng scope startup/restart/hardware,
motorOFF, ARM=false; một serial owner; guard vẫn chặn; dữ liệu đo có tuổi/order
hợp lệ và lỗi hiển thị rõ. Đây chưa phải GO cho xe chạy.

**GO cho motion:** bằng chứng FW/HW/geometry/fault/reboot được operator chấp nhận,
đường activation commissioning đã review/test và revoke theo epoch; cả3kênh mới
hợp lệ≥22cm≥1s, acknowledge mới theo quy trình, không stale/UART/encoder fault,
TF/SLAM/EKF đúng ownership, deadman/STOP/cutoff được kiểm thực và operator duyệt
motion riêng. Cần kiểm quãng dừng thực tế; không tự ARM hoặc resume từ điều kiện này.
Hybrid AI tiếp tục không tham gia đường điều khiển; không thay production services,
autostart, DWB/MPPI, ESP32 firmware, bản đồ hay hardware.
