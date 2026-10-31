# TOTET AGV V2 — Ultrasonic, Web yaw, Inflation

Ngày 2026-10-11 UTC. Trạng thái: **phần mềm PASS; khôi phục ba cảm biến thật BLOCKED**.
Checkpoint tiếp tục: `AGV_MASTER_PROGRESS_LATEST.md`.

## 1. Nguyên nhân và bằng chứng

### Ultrasonic: không phải Web làm mất số đo

Source `/home/nhomtote/esp32_robot/robot_config.h`: `ROBOT_ENABLE_ULTRASONIC=0`.
Logical LEFT: TRIG=-1/ECHO36; CENTER: TRIG23/ECHO39; RIGHT: -1/-1.
`esp32_robot.ino` đọc tuần tự non-blocking khi enable; timeout25,000us trả -1;
distanceMm=echo_us×.343/2. Ba field5/6/7 của TEL là mm, không phải battery/pose.
Parser R1 kiểm checksum rồi finite/type/range trước nhận TEL. Topic legacy
Float32 `/ultrasonic_left`, `/ultrasonic_center`, `/ultrasonic_right` dùng mm.
Giữ các interface này, không âm thầm đổi đơn vị topic đang được client sử dụng.

Audit khi agv-nav còn chạy khoảng14:04 UTC: cả ba raw topic = -1.0, telemetry
arrival mới; không có ba khoảng cách hợp lệ. Firmware trên đĩa không chứng minh
chắc chắn binary đang flash, nhưng runtime -1 nhất quán với chưa có đo sonar.
Chưa có pinout đầy đủ, model, ECHO voltage/level shifting, hướng lắp thật.
Tên logical không đủ kết luận sensor nào nằm trước/trái/phải vật lý.
R1 hiện không có timestamp/sequence phép đo riêng từng sonar: TEL freshness
không chứng minh hardware measurement freshness. Không giả geometry/FOV/TF.

### Web yaw: lỗi precision và gesture, không chứng minh lỗi calibration

`setFields`/`setInitial` làm tròn yaw đến0.1° trước khi gửi: ví dụ5.037492°
thành5.0°, sai0.037492°. Goal không cập nhật lúc pointermove; preview chỉ xuất
hiện khi thả. Điểm neo cũ được suy ngược từ màn hình tại pointerup nên dễ bị
ảnh hưởng nếu viewport theo robot/resize giữa gesture. Map origin/Y inversion
và quaternion hiện có đúng; không tìm được bằng chứng cần thêm180°.

Bản vá giữ điểm neo map ở pointerdown, preview ngay, update cả hai mode khi
kéo, giữ yaw đầy đủ, dùng chung headingFromMapPoints. Initial Pose click hai
lần vẫn chỉ chọn hướng, không biến thành Goal. DPR dùng backing/CSS scale thực;
không xóa Canvas/viewport khi ResizeObserver nhận size0. Thêm nhãn X/Y/Yaw và
arrowhead ngắn cho Goal; robot live/laser không đổi pose hay offset.

## 2. Tích hợp guard, không điều khiển cạnh tranh

`ultrasonic_guard.py` là pure policy nằm trong **CmdVelUSB hiện có**, chặn trước
encode/write UART, không thêm node hoặc publisher cmd_vel. Zero luôn được phép.
Timer20ms gửi zero khi đang có lệnh và guard phát hiện hazard/stale; xóa cached
command, không tự quay/lùi/resume khi khoảng cách tốt trở lại.

- Critical: `<0.05 m` DANGER; 0.05 m không bị gọi DANGER nhưng vẫn CAUTION.
- Early STOP: `<0.20 m`, thận trọng tạm thời; không phải slowdown PWM giả.
- Stale: tuổi nhận TEL `>0.5 s`; -1/0/NaN/Inf/ngoài timeout range => INVALID.
- Release: cả ba≥0.22 m liên tục≥1 s, rồi ARM chủ động. Hysteresis/latch không
  tự clear sau nhiễu/giá trị dao động. Một mẫu nguy hiểm không bị filter mất.
- Commissioning gate `ultrasonic_hardware_verified` default false, read-only
  parameter. Không bật để ép ARM; cần xác minh sensor/wiring/firmware/freshness
  và operator chấp thuận. Dù ba giá trị dương vẫn khóa nếu chưa commissioning.

Service trên Bridge cũ: Trigger `/ultrasonic/status` JSON mét/status/age/latch;
Trigger `/ultrasonic/acknowledge` chỉ xóa latch sau healthy window, không phát
lệnh hoặc replay cached motion. ROS graph là trust boundary như cmd_vel hiện có;
PIN/WS/physical confirmation/epoch được kiểm tại API ARM. ACK không giữ command
lock trong thời gian đợi tối đa0.8s, STOP được ưu tiên và epoch được kiểm lại.
RPC status250ms, timeout1s/future cũ bỏ; missing/stale/malformed không cho ARM.
Web safety worker disarm và dùng STOP gốc nếu đang có hành trình; UART guard
vẫn chặn nonzero khi API không hoạt động. Không thay watchdog/velocity limits.

Web hiển thị US1/2/3 cm/status và mounting UNVERIFIED. Backend normalize mm→m.
Không dùng preview làm robot thật, không fake AMCL/Nav2 READY, không giữ scan
cũ như obstacle live. PIN/STOP/ARM/Initial Pose và Action confirmation giữ nguyên.

**Né vật cản thấp theo hướng: BLOCKED**. Chưa đưa Range vào Costmap/Collision
Monitor vì chưa có mounting/FOV/measurement freshness; không bịa sensor_msgs
Range hoặc steer tránh giả. LiDAR/Nav2 ObstacleLayer hiện có giữ nguyên.
Source protection đã build, chưa chạy Bridge mới trên hardware; deployment
runtime guard và khoảng dừng thực tế **NOT_TESTED**. Không chứng nhận an toàn.

## 3. Inflation lưu vĩnh viễn

`src/pi_esp32_bridge/config/nav2_conservative.yaml`: đúng hai radius0.15 m,
scaling4.0, footprint X±.07/Y±.13, padding.02, marking/clearing/Obstacle plugins
và OPEN_LOOP giữ nguyên. Deep YAML comparison với backup chỉ hai radius khác.
Install config symlink trỏ source; Nav launch mặc định FindPackageShare nạp
YAML này, overlay hiện có không ghi đè. Không gửi runtime SetParameters.
Trước reboot read-only thấy Local .18/Global .15; sau reboot Costmap OFF,
giá trị runtime startup mới **NOT_TESTED**, không suy ra đã live nạp cả hai.

Footprint padded: nửa kích thước .09/.15 m; inscribed=.09 m;
circumscribed=sqrt(.09²+.15²)=.17492856 m >.15 m. Radius nhỏ hơn góc bao ngoài,
không bảo đảm corner clearance hay mọi hướng quay; collision footprint checks
phải giữ nguyên. Độ phân giải.05 m còn lượng tử hóa vùng inflation.
5cm sonar tính từ mặt sensor, chưa có offset bumper; không suy ra clearance
thân xe. Số liệu stopping distance, error sonar và end-to-end latency chưa đo.
Ước lượng cập nhật3sonar60ms+timeout25ms mỗi kênh≤~255ms từ source là giả thiết
firmware chạy bình thường, không phải thời gian dừng đã được đo thực tế.

## 4. Files, backup, diff

File sửa:

- `src/pi_esp32_bridge/config/nav2_conservative.yaml`
- `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py`
- `src/pi_esp32_bridge/package.xml` thêm std_srvs dependency
- `mobile_app/backend/agv_mobile_api.py`
- `mobile_app/web_control/app.js`, `style.css`
- `mobile_app/web_map/coordinates.js`
- `mobile_app/tests/live_web_fixture.py`, `browser_navigation.py`
- `mobile_app/docs/CONTROL_CENTER.md` append bàn giao

File mới: pure guard, `web_ultrasonic.py`, guard/Web/yaw/Inflation tests,
checkpoint và báo cáo này. `index.html` đã backup nhưng không sửa.
Backup timestamp: `logs/master_v2_20261011_140409/backup/` đúng files cần sửa;
`COLCON_IGNORE` tránh colcon discover package.xml trong backup. Không xóa backup.
Diff: `logs/master_v2_20261011_140409/CHANGES.diff`.

Không sửa firmware, GPIO, UART core/parser codec, CPR/sign/geometry, PWM,
LiDAR driver/TF yawpi, encoder/IMU/EKF/AMCL, BT/DWB/NavFn, map, startup scripts,
network hay calibration. Không tạo robot project/API server khác.

## 5. Kiểm thử

- **253 Python PASS**: baseline212 +guard16 +Web sonar/yaw/STOP24 +Inflation1.
  Một warning Starlette anyio deprecated, không test FAIL còn tồn tại.
- JS: shared coordinates, screen75, chassis720, laser/costmap48,
  yaw180 round trips +DPR/zero-size PASS; syntax PASS.
- Yaw0/±5/±45/±90/±180 +fractional5.037492; origin yaw0/.47/-1.9,
  zoom.7/5/17 vàpan±: pure math residual<1e-9°. Quaternion round trips PASS.
- Chromium pose và ARM chạy **tách biệt**, NO_ROS fixture loopback: 1920×1080,
  1440×900,1366×768,390×844,412×915, DPR1.25 PASS. 9góc drag live preview
  sai số<.002° do CDP PointerEvent float32 (không phải độ chính xác robot).
  Preview before release, mode exclusivity, nofakeTF, pinch/fit, size0 restore,
  density, chassis/Laser/costmap, PIN/STOP/ARM, timeout/reconnect/refresh PASS.
- Guard tests đi qua **hàm encode/write UART thật với fake serial**, nonzero
  bị đổizero khi critical/stale/invalid/latch. Test zero khi Nav command đang
  active, timeout,3channels,noise/hysteresis,noautoResume,unknown hardware.
- `colcon build --symlink-install --packages-select pi_esp32_bridge`: PASS;
  source install/setup.bash và installed import: PASS.
- Production browser GET-only5sizes PASS; HTTP localhost vàtote-pi.local/control
  PASS. Map/TF/Nav2 hiện OFF nên live map/Goal/initialpose/sonar action NOT_TESTED.
  Không gửi production Goal, Initial Pose, ARM hoặc nonzero cmd_vel.

Các FAIL trong quá trình làm đã xử lý: backup package.xml bị discover (thêm
COLCON_IGNORE); fixture thiếu PIN/GOAL_TEST env và counters từ lần chạy cũ
(resetfixture test-only và chạy workflow riêng); browser PointerEvent precision
(tolerance.002°, pure math vẫn1e-9); YAML test giả định enabled key luôn explicit
(kiểm plugin hiện hữu/không bị disabled). Không nới safety gate robot.

## 6. Runtime cuối / triển khai

Pi được reboot bên ngoài phiên Codex (~15:42); Codex không reboot. Hiện chỉ
`/agv_mobile_api`, `/agv_oled_status`, không tmux/Bridge/Nav2/LiDAR. API reload
riêng15:53:10 và15:58:03 UTC sau kiểm ARMfalse/noGoal/coreOFF; service active.
Production ba sonarUNAVAILABLE/guardmissing, noTF/noMAP/noNav, ARM khóa rõ lý do.
Chưa restart Bridge/Nav2 hoặc thử sensor hardware. Source Bridge mới đã build
và sẽ fail-closed **khóa motion ở startup sau** cho tới commissioning được duyệt.
Không chạy recovery motor/di chuyển để lấy số liệu. Không đánh NAV2_READY.

Sau bật Pi vẫn dùng quy trình cũ `source ~/.bashrc; agv-nav` khi operator cần
khởi động và không có session cũ; không tạo stack thứ hai. YAML.15 sẽ được đọc
ở startup. Tuy nhiên **không được thử Goal/teleop để bypass ultrasonic block**.
Mở `http://tote-pi.local:8765/control`, refresh để nhận JS mới; initial pose vẫn
có gate định vị riêng, không cần ultrasonic/ARM, nhưng operator tự thao tác.

## 7. Bước tiếp cần operator

1. Cung cấp model và bảng/ảnh US1/2/3: vị trí/hướng lắp, TRIG/ECHO GPIO, GND/VCC,
   mức điện áp ECHO/level shifting. Không tự suy đoán hoặc đổi dây.
2. Đối chiếu firmware đang flash; cấp phép riêng nếu cần enable sonar/sửa pinout
   và bổ sung measurement freshness. Không flash trong phiên này.
3. Sau khi có3kênh đo thật, commissioning tĩnh có giám sát (không chạy xe sát
   vật), xác minh invalid/timeout/critical; chỉ lúc đó cân nhắc cấp hardware gate.
4. Đo stopping distance/latency cần phép motion riêng; trước đó không chứng nhận
   early .20m hoặc Inflation.15 là an toàn. Range costmap còn cầngeometry/FOV.

## 8. Rollback đầy đủ, robot idle trước

Không rollback trong lúc hành trình active. Không tự restart ROS core khi rollback.

```bash
cd /home/nhomtote/robot_ws
cp -p logs/master_v2_20261011_140409/backup/src/pi_esp32_bridge/config/nav2_conservative.yaml src/pi_esp32_bridge/config/nav2_conservative.yaml
cp -p logs/master_v2_20261011_140409/backup/src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py
cp -p logs/master_v2_20261011_140409/backup/src/pi_esp32_bridge/package.xml src/pi_esp32_bridge/package.xml
cp -p logs/master_v2_20261011_140409/backup/mobile_app/backend/agv_mobile_api.py mobile_app/backend/agv_mobile_api.py
cp -p logs/master_v2_20261011_140409/backup/mobile_app/web_control/app.js mobile_app/web_control/app.js
cp -p logs/master_v2_20261011_140409/backup/mobile_app/web_control/style.css mobile_app/web_control/style.css
cp -p logs/master_v2_20261011_140409/backup/mobile_app/web_map/coordinates.js mobile_app/web_map/coordinates.js
cp -p logs/master_v2_20261011_140409/backup/mobile_app/tests/live_web_fixture.py mobile_app/tests/live_web_fixture.py
cp -p logs/master_v2_20261011_140409/backup/mobile_app/tests/browser_navigation.py mobile_app/tests/browser_navigation.py
cp -p logs/master_v2_20261011_140409/backup/mobile_app/docs/CONTROL_CENTER.md mobile_app/docs/CONTROL_CENTER.md
source ./agv_env.sh
colcon build --symlink-install --packages-select pi_esp32_bridge
# Giữ test mới làm evidence, đưa khỏi bộ regression của phiên bản rollback:
mkdir -p logs/master_v2_20261011_140409/rollback_tests
mv src/pi_esp32_bridge/test/test_ultrasonic_guard.py logs/master_v2_20261011_140409/rollback_tests/
mv mobile_app/tests/test_web_ultrasonic.py logs/master_v2_20261011_140409/rollback_tests/
mv mobile_app/tests/test_master_inflation.py logs/master_v2_20261011_140409/rollback_tests/
mv mobile_app/tests/test_yaw_gestures.cjs logs/master_v2_20261011_140409/rollback_tests/
# Chỉ khi xác nhận idle/no ARM/no Goal:
sudo systemctl restart agv-mobile-api.service
```

File mới có thể giữ để bảo toàn evidence; module không còn import sẽ không tự
kích hoạt guard. Test mới cần chạy với phiên bản tương ứng, không xóa log/checkpoint.

**Kết luận:** INFLATION_SOURCE PASS; WEB_YAW PASS offline; SAFETY_SOFTWARE PASS
offline; THREE_REAL_ULTRASONICS BLOCKED; DIRECTIONAL_LOW_OBSTACLE_AVOIDANCE BLOCKED;
REAL_BRAKING/SONAR_COMMISSIONING NOT_TESTED; NAV2_READY NO.

## Tiếp phiên theo đính chính operator — 2026-10-11 23:27 UTC+7

Mục này ưu tiên hơn kết luận hardware/pinout và yêu cầu ảnh dây ở lịch sử.
Operator xác nhận chassis/hướng/chân bánh đúng, ba ultrasonic đấu dây/cấp
nguồn và hoạt động vật lý. Không mở lại các nhiệm vụ chassis, calibration,
TF, Web yaw hoặc thiết kế phần cứng. Không tự đổi GPIO hay flash ESP32.

### Audit toàn bộ tài liệu, không chỉ sáu báo cáo

Inventory ban đầu57Markdown; đã đọc đến EOF47 tài liệu dự án bao gồm6backup
và các báo cáo09/10, không chỉ headings.10file không đọc nội dung:4license
dependency,2pytestcache,4build/install aliases tài liệu đã đọc ở source.
Thêm daily audit =>58Markdown/48project; SHA/mtime/exclusions/receipts trong
docs/AGV_DAILY_CONTEXT_AUDIT.md và AGV_CONTEXT_READ_RECEIPTS.json. AGENTS giữ
nội dung cũ, thêm quy trình đầu phiên theo UTC+7. Scriptagv_context_audit.py
chỉ inventory/check; explicitack cần full-read/hashkhớp. Không chạy job hằng
ngày khi không có phiên Codex.8tests mới kiểm ngàyVN, hashchange, khôngautoack,
symlinkcycle/backup/exclusions/readerror đềuPASS.

**Tìm lại được pinout lịch sử** tại AGV_PROGRESS_2026-09-24.md: L13/36,
C21/39,R22/23. Không còn kết luận “không có reference pinout”. Không coi bảng
lịch sử là wiring hôm nay hoặc permission chỉnh GPIO. Source disk hiện vẫn
L-1/36,C23/39,R-1/-1/enable0; sự mâu thuẫn này cần đối chiếu firmware đang
flash, không đổ lỗi cảm biến hoặc yêu cầu operator đấu lại dây.

### Truy nguyên -1 và đường dữ liệu

1. `/home/nhomtote/esp32_robot/esp32_robot.ino:48`: arraydistanceMm init-1.
2. `updateUltrasonic`: chỉ compile nếu ROBOT_ENABLE_ULTRASONIC; pinsnegative
   skip, echo timeout25ms gán-1; validpulse tínhmm bằngus×.343/2. Sourcedisk
   robot_config.h enable0 nên **nếu build đúng source này**,3kênh giữ-1.
3. `sendTelemetry`: array0/1/2 vào TELfield5/6/7 sau uptime/encoder/RPM;
   50ms/frame, mm, không có timestamp riêng của từng phép đo siêu âm.
4. protocoldecode checksum trướcaccept; parse10/14field, finitevalidate;
   -1 được giữ sentinel, không bị parser chuyển thành0 hoặc khoảngtrống.
5. CmdVelUSB cùng một parseTelem cập nhậtGuard và3Float32topicslegacy mm.
   Không có subscriber hoặc parser nào đang bỏ riêng ultrasonicfields.
6. API `_telemetry_callback` lưu raw+receiptmonotonic; web_ultrasonic.py
   mm→m, Webm→cm; invalid/stale/unavailable không fakeVALID/CLEAR.
7. Guard cùng rawTEL, DANGER<.05m; earlySTOP.20m, latch/explicitack/PIN/ARM.
   `hardware_verified=false` là commissioning chưa xác minh từ phần mềm,
   không phải kết luận operator đấu dây sai hoặc sensorhỏng.

**Chưa chứng minh firmware đang flash trùng source.** Không tìm được bootHELLO
đã ghi trong nav_startup logs kiểm tra; firmware không có binarybuildID/pinout
telemetry. Không flash/reboot/serialopen để ép tạoHELLO. Các -1 lịch sử chỉ
chứng minh dữ liệu khônghợp lệ tại thời điểm ghi, không chẩn đoán wiringhỏng.

### Bản sửa tối thiểu: quan sát firmware/TEL, không đổi điều khiển

- CmdVelUSB lưu checksummedHELLO và acceptedTEL vào diagnostic boundedO(3),
  bổ sung key `telemetry_diagnostics` vào `/ultrasonic/status` hiện có.
- HELLO3digitsM/E/U, không parse như sốbinary:110 nghĩa motors+encodersenabled,
  ultrasonicdisabled. KhiHELLOvắng/unknownlayout:UNKNOWN, không suy từ disk.
- Uptime giảm làm mất hiệu lực identitybootcũ; chỉ ghi reset/wrapsuspect,
  không khẳng định ESP32reset. CountTELsequencegaps/repeats, perchannelrawmm,
  valid/invalid/-1counts/minmax, receiptage. Không claim measurementfreshness.
- Không thêmROSnode/topic/commandpublisher/service mới, không đổiparser fields,
  UARTrecovery/odometry/watchdog/thresholds/commissioning hoặc safetybehavior.
- API đã pass-through guarddict nên diagnostics tới status/WS tự nhiên; API/
  Websource không cần sửa/reload. BridgeOFF nên runtime diagnosticNOT_TESTED.

Sửa file: src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py, AGENTS.md,
AGV_MASTER_PROGRESS_LATEST.md và báo cáo này.
Tạo: ultrasonic_diagnostics.py, test_ultrasonic_diagnostics.py,
tools/agv_context_audit.py, tools/tests/test_agv_context_audit.py,
mobile_app/tests/run_js_chromium.py (test-only fallback khiNodekhông còn),
daily audit/receiptJSON. Không chỉnh bất kỳ frontend/hardwareconfig nào.

Backup/diff/evidence: logs/ultrasonic_revalidation_20261011_1628/.
cmd_vel_usb.diff chỉ7 dòng thêm diagnostic và mở rộng read-only status;
NEW_FILES.diff lưu module/tools/tests mới. Firmware SHA đọc trongsource_identity,
không backup/overwrite firmware vì không sửa nó. Bản backup*.before chỉ file
được chỉnh; không duplicateworkspace và không xóa các backupcũ.

### Tests và runtime thật

- 59testtập trungPASS; toàn bộ272PythonPASS=253baseline+11diagnostic+8audit,
  1warningStarlette/AnyIO deprecated. Compile/buildsymlink/importPASS.
- JS math5bộ cũPASS trên offlineChromium với explicitCommonJSassertion shim:
  screen75,geometry720,Laser48,yaw180+DPR. NodeCLI NOT_AVAILABLE sau reboot;
  không cài systempackage hoặc đổi productionruntime để chạytests.
- Chromium fixtureInitialPose vàARM/STOP mỗi bộ5viewports/DPR1.25PASS,
  preview9góc/resize/density, sonarUI, timeout/noautoARM/reconnect/refresh.
  Lần đầufixtureposeFAIL vì sai envPIN/commands; đúngTOTE_FIXTURE_* thìPASS,
  không thay PINproduction. ProductionGET-only5viewportsPASS/noJSerrors;
  realmap/TF không có nên realrender/realInitialPose/realGoalNOT_TESTED.
- Fakeframe110/-1 trong hello_tel_fixture.json **chỉ fixture**, tuyệt đối
  không coi đó là HELLO ESP32 thật hoặc bằng chứng disablefirmwareflash.
- Runtime23:27: chỉ /agv_mobile_api, /agv_oled_status; khôngtmux/Bridge/Nav2.
  /odom và cả3ultrasonic publishers0; guardstatusservices0/client1(API).
  APIactivePID10900 khôngreload; ESPunavailable,3sonarUNAVAILABLE, ARMfalse.
  Serialby-id cóESP32CP2102_0001 vàC1CP2102N; không mởcổng hoặc startdriver.
- Fixture loopback đã dừng đúngPID20657. Không restart ROS, không reboot,
  firmware/GPIO/chassis/TF/map/Inflation/Web/ARM/PIN/STOP modificationsNONE.
  ActualnonzeroCMDVEL/Goal/InitialPose/ARM/movementNONE.

### Bước tiếp và điều kiện chưa đủ

BLOCKED:3kênh realtime chưa nghiệm thu vì ROSBridgeOFF, actualfirmwareidentity
UNKNOWN, measurementage/mountingcommissioning chưa xác minh. Không có căn cứ
để sửa parser hoặc flash firmware ngay, không bỏgate nhằm tạoVALID.

Khi operator khởi động bằng quy trình hiện có (`source ~/.bashrc; agv-nav`),
giữ STOP/ARMoff/khônggoal, Codex đọc3topics và `/ultrasonic/status`, rồi đối
chiếu `GET /api/v1/status` với `ultrasonic.guard.telemetry_diagnostics`.
Lệnh kiểm tra read-only sau khi Bridge cóprovider (chưa chạy lúcBridgeOFF):

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
ros2 service call /ultrasonic/status std_srvs/srv/Trigger '{}'
curl -fsS http://127.0.0.1:8765/api/v1/status
```

HELLO chỉ phát khi ESPboot và có thể chưa được listener nhận; thiếuHELLOkhông
cho phép reset ESP hoặc kết luậndisabled. Nếu nhận110 thật trongbootlog hoặc
đối chiếuimagebuild chứng minh disable, mới trình sửa enable+pinout đúng bản
firmware hiện hành và xin phép flash riêng. Không tự apply bảngpinout cũ.
Không cần operator gửi lại chassis/calibration hoặc thử chạy sát vật cản.

### Rollback riêng phần diagnostic — không loại bỏ guard

Chỉ nếu cần, trước khi Bridgeđược khởi động; khi runtimeđang chạy phải kiểmtra
owner/STOP và không tựrestartstack:

```bash
cd /home/nhomtote/robot_ws
cp -p logs/ultrasonic_revalidation_20261011_1628/backup/cmd_vel_usb.py.before src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py
source ./agv_env.sh
colcon build --symlink-install --packages-select pi_esp32_bridge
```

Module/test mới có thể giữ làm evidence; không xóa map/log. AGENTS/docs riêng
có*.before trongbackup; không rollbackdailycontext vô cớ. Không dùng rollback
phiên master cũ để bỏguard hoặc mở lạimotion; giữ toàn bộbaseline đãPASS.

LATEST: CONTEXT_AUDIT PASS; TELEMETRY_SOFTWARE_PATH PASS_OFFLINE;
FIRMWARE_ACTUAL_IDENTITY UNKNOWN; THREE_REAL_ULTRASONICS BLOCKED_RUNTIME_OFF;
GUARD_PHYSICAL_PROTECTION NOT_TESTED; NAV2_READY NO (runtimeOFF).

## Tiếp tục ngày12/10 — 08:45 UTC+7

PASS context: ban đầu58 Markdown/48project/10exclusions; sau3 backup tài
liệu là61 Markdown/51project/10exclusions, đọc lại ngày mới và đối
chiếu backup toàn-file, receipts SHA ngày12. Daily audit ghi phương pháp,
danh sách và exclusions; không scheduler hoặc autoack khi chưa đọc.

Source firmware/robotconfig/NavYAML/Web không đổi so source_identity phiên11.
Diagnostic HELLO/TEL đã có trong Bridge; chưa có dữ liệu mới mâu thuẫn để
viết lại parser/Web hoặc đổi guard. Không áp pinout09-24, không flash.
ROBOT_ENABLE_ULTRASONIC=0 trên disk giải thích sentinel CHỈ NẾU image đang
flash trùng source; actual firmware UNKNOWN. Xác nhận phần cứng của operator
được giữ nguyên, -1 không được dùng để quy kết sensor/wiring hỏng.

Runtime read-only: chỉ API/OLED, không tmux/Bridge; sonar publisher0,
/ultrasonic/status service provider0 dù API có client. Web cả3 UNAVAILABLE,
guardnull, ARMfalse. Không tự mở serial/start Bridge/Nav2/LiDAR/reload API.
Tests272Python/build/JS/browser ngày11 giữ nguyên, không test lại phầnPASS.
Node binary còn ở /home/nhomtote/.local/share/pi-node/current/bin/node;
chỉ PATH thiếu, đính chính nhận định toolchain trước. Không cài dependency.

Đã hỏi operator cho phép UART-only bằng startup có sẵn. Chưa nhận quyền
thì không chạy. Lệnh sau CÓ ĐIỀU KIỆN, không phải lệnh operator phải tự chạy:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
AGV_NO_ATTACH=1 ./start_nav2_tmux.sh --uart-check
# Sau khi Bridge khỏe, chỉ đọc:
ros2 service call /ultrasonic/status std_srvs/srv/Trigger '{}'
curl -fsS http://127.0.0.1:8765/api/v1/status
```

Trước chạy kiểm tra owner/PID và không stack trùng; giữ supervisor3x18s,
UART-only không LiDAR/Nav2. Không reset ESP để ép HELLO, không ACKcommissioning/
ARM/nonzero. Cần raw3kênh/mm/timestamp/freshness/identity trước quyết định sửa.

Backup/diff/evidence: logs/ultrasonic_revalidation_20261012_0145/.
Hôm nay chỉ append3docs và cập nhật receipt/evidence. Rollback tài liệu nếu
cần: restore từng file từ backup cùng tên, đọc/ack hash lại; không rollback
diagnostic/guard/core đãPASS, không xóa history/oldbackup.

THREE_REAL_ULTRASONICS: BLOCKED_RUNTIME_OFF
ACTUAL_FIRMWARE_IDENTITY: UNKNOWN
GUARD_ON_REAL_ROBOT: NOT_TESTED
CORE_FILES_MODIFIED_TODAY: NONE
ROBOT_COMMANDS/REBOOT/FLASH/RUNTIME_STARTS_TODAY: NONE

## UART-only sau operator cho phép — 2026-10-12 08:55 UTC+7

Đã thực thi startup cũ --uart-check trên Pi thật. Lần1 không valid TEL/IMU,
22 oversized mentions trong log-tail; supervisor dừng sạch owned child7920.
Lần2 launch8258/Bridge8291 PASS readiness01:51:24UTC, không LiDAR/Nav2/SLAM.
Không đổi UART recovery; không serial probe song song hoặc firmware reset.

Bag34.44s:690samples mỗi sonar, toàn-1mm; RPM/PWM0/safetytrue, odom20.0059/
IMU19.4478Hz, timestamps tăng, không nonzero cmd_vel. Guard701 rồi2740 TEL
accepted đều-1 cả3kênh,0valid; seq/uptime liên tục, HELLO null. Web khi API
khôi phục đọc đúng INVALID/null/guardblocked/ARMfalse. Chứng minh dữ liệu
không bị parser/Web bỏ: nguyên nhân phía ESP32/measurement, chưa phân biệt
disable/timeout/image. Disk enable0 chưa chứng minh flashedfirmware.

Stop API riêng trước phép đo chính để bỏ cmd_vel publisher, khôi phục API
cũ sau guardblocked để đối chiếu Web GET-only; bag bổ sung266samples/kênh
giữ-1/zero/STOP, không nonzero. Sau đo SIGINT đúng supervisor7307→group8258,
Bridge thoát sạch, portfree; kill riêng owned diagnostic tmux chỉ còn shell.
Final chỉ API/OLED, sonar0publisher, WebSTALE/guard_freshfalse/ARMfalse.
Không để diagnostic Bridge làm duplicate khi agv-nav khởi động sau.

Analyzer read-only mới syntax và2bag data assertions PASS; Web/TEL/ROS/guard
consistency PASS_ON_PI. Critical<5cm protection vật lý NOT_TESTED vì không
có khoảng cách hợp lệ; không nhận firmware capability HELLO. No core changes,
no flash/GPIO/nonzero/Goal/initialpose/ARM/reboot. Không rerun calibration.

Chi tiết/backup/dữ liệu/rollback: logs/ultrasonic_revalidation_20261012_0150/
REPORT.md. Bước tiếp: xác nhận pinout TRIG/ECHO hiện hành, reference L13/36,
C21/39,R22/23; đối chiếu image đang flash, chuẩn bị patch có điều kiện và
xin quyền firmware riêng nếu cần. Không tự enable/pinout/flash hoặc bỏ gate.

## 2026-10-12 09:36 UTC+7 — pinout tài liệu đã CONFIRMED

Operator xác nhận bảng L13/36,C21/39,R22/23; không hỏi lại pinout. Disk/cache
build vẫn L-1/36,C23/39,R-1/-1, enable0. Cache config chỉ thêm #line;
bin và _flashed.bin cùng hash fa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4.
Không đủ liên kết với ESP32 hiện tại: firmware đang chạy NOT_YET_VERIFIED,
nguyên nhân -1mm UNRESOLVED (disable/timeout chưa phân biệt).
GET Web IDLE/ARMfalse, last guard3INVALID/blocked; hiện STALE/freshfalse vì
BridgeOFF. Không giả freshness/CLEAR. Không thay source/core/firmware/GPIO,
dây/nguồn/commissioning; không start/reload/flash/reset/motion/Goal/ARM.
Chỉ4 tài liệu được cập nhật và backup *.before trong run0150/
pinout_confirmation_20261012_0236/. Bước kế tiếp: xác minh image provenance,
không dùng tên cached _flashed.bin hoặc mock để cấp điều khiển thật.

## 2026-10-12 14:05 UTC+7 — firmware thực tế đã xác minh

Operator motorpower ngắt độc lập/robotđứngyên/ESP32powered, readback/reset
có phép.02dump4MiB identical, actualOTAseq1 chọnapp0; activeimage294368bytes
SHAfa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4
khớp candidate+ELF. ActualHELLO110/protocol2,354TEL3US=-1; matchedELF TEL
3constantdouble-1.0. RUNNING_FIRMWARE_IDENTIFIED:YES, -1CAUSE:US_DISABLED.
CachedUSpins compile-out, không có activeUSGPIO, pinoutdoc giữCONFIRMED.
Không sửa/flash/erase/eFuseburn firmware hoặcGPIO;3distancesNOT_RESTORED.

NEW passiveLEFTraw0→-1478/111steps/PWM0, RIGHTstable; finalRPM0/0. Cause
UNRESOLVED (encoderpower lúcmotorOFF chưa xác minh), không retune/ẩn/testmotor.
Giữnguồnđộngcơngắt/ARMfalse/readinessBLOCKED. Appcũrestored/HELLO+TEL+IMU,
serialclosed/free, chỉAPI/OLED, Bridge/Nav/LiDAR vẫnOFF.09unitanalyzer,
capturemock/syntax/realhash/OTA/image/HELLO PASS; sourceidentityunchanged.
Report/evidence/backup/diff: logs/firmware_readback_20261012_0646/REPORT.md.
NEXT trìnhfirmwareenable/pinoutpatch xinphêduyệt riêng; commissioning tĩnh
3sonar vànewstationaryleft evidence trướcARM. Không khởi độngstack/motion.
