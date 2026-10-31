# TOTET AGV V2 — checkpoint 2026-10-11

## TIẾP PHIÊN — audit đầy đủ, 2026-10-11 ~23:21 UTC+7

Phần này ưu tiên hơn kết luận pinout/hardware lịch sử bên dưới.
PASS: đã kiểm kê57 Markdown, đọc đủ47 tài liệu dự án kể cả backup;10
dependency/build/cache được liệt kê lý do. AGENTS đã bổ sung quy trình đầu
phiên; daily audit/ledger SHA trong docs. Không có job tự chạy khi Codex nghỉ.
Operator xác nhận chassis/hướng đúng và3ultrasonic đấu dây/cấp nguồn/physical
hoạt động: giữ nguyên hardware, chassis/TF/calibration/Web đã PASS.
Phát hiện tài liệu09-24 ghi pinout L13/36,C21/39,R22/23. Không còn kết luận
"không có tài liệu pinout"; đây là reference lịch sử, chưa chứng minh firmware
đang flash hoặc wiring hiện hành. Diskfirmwareenable0 khác reference.
Runtime read-only: chỉ API/OLED, Bridge/Nav2/tmux OFF; /ultrasonic_left pub0,
3kênh WebUNAVAILABLE, ARMfalse. Không startstack/serial/reboot/motion.
IN_PROGRESS: tests audit và diagnostic firmware/TEL trong Bridge hiện có.
Chưa đủ bằng chứng kết luận sensor/wiring hỏng, parser sai hoặc firmware flash
disabled. Guard default commissioning giữ nguyên; không dùng physical
confirmation để tự bypass nguồn telemetry/freshness chưa xác minh.
Backup phiên: logs/ultrasonic_revalidation_20261011_1628/backup/*.before.
Bước kế: bổ sung lưu identity HELLO và thống kê TEL vào status guard hiện có,
test bằng fake transport; khi Bridge đã chạy mới đọc status/sensor thật.
Không flash firmware hoặc tự khởi động robot để lấy bằng chứng.

### Giai đoạn diagnostic/TEL — 23:23 UTC+7

PASS offline:59 tests tập trung, parser10/14fields, mappingmm/m/cm,4.8cm
critical, checksumreject, stale/noautoARM, auditnewdayUTC+7/changedhash.
Sửa nhỏ CmdVelUSB: HELLO checksumvalid lưu3featuredigits M/E/U và TEL thống
kê từng kênh vào /ultrasonic/status hiện có. Không thêmROSnode/topic/publisher,
không đổi controlpath, guardthreshold/commissioning. HELLO vắng=UNKNOWN;
TEL -1=invalid/disabled/timeout chưa phân biệt; không quy hardwarehỏng.
IN_PROGRESS: toàn bộ regression/build; service không cần reload vì API/Web
không sửa. Bridge mới chưa runtime-test, chỉ cóAPI/OLED. Bước tiếp đọc kết
quả build/test, appendreport/rootcheckpoint và lưudiff/rollback.

### Tổng kiểm thử — 23:26 UTC+7

PASS:272 Python (253baseline+11diagnostics+8audit),1warningdeprecation.
Syntax/buildsymlink/importPASS. JS5bộ cũ chạy offlineChromiumPASS:75screen/
720geometry/48laser/180yaw; Nodekhông còntrênPATH sau reboot, không càiOS.
ProductionGET-onlyChromium5viewportPASS; mapTFabsent nên realrenderNOT_TESTED.
Browserposefixture lần đầuFAIL do dùng sai biến env PIN/commands test; đã
xác định fixture dùng TOTE_FIXTURE_PIN/COMMANDS, không dùng AGV_CONTROL_PIN.
Đã dừng đúngtestPID20083 và khởi độngfixture đúngconfig, đang chạy lại.
Không sửaPIN/Webproduction để ép testPASS; no actualcommands/sourcefwchanges.

### BÀN GIAO MỚI NHẤT — 2026-10-11 23:29 UTC+7

PASS: audit toàn bộ tài liệu và cơ chế đầu phiên; diagnostic HELLO/TEL đã
triển khai, build/import và 272 Python tests PASS. JS5 bộ chạy trên Chromium
PASS (Node CLI không còn sau reboot). Browser pose/ARM fixtures và production
GET-only đều PASS 5 viewports. Lỗi fixture PIN ban đầu đã giải quyết bằng
đúng biến TOTE_FIXTURE_*, không sửa PIN production. Test server đã dừng.

Đã sửa: AGENTS.md; cmd_vel_usb.py (chỉ diagnostic); checkpoint và báo cáo root.
Đã tạo: tools/agv_context_audit.py, tools/tests/test_agv_context_audit.py,
src/pi_esp32_bridge/pi_esp32_bridge/ultrasonic_diagnostics.py,
src/pi_esp32_bridge/test/test_ultrasonic_diagnostics.py,
mobile_app/tests/run_js_chromium.py, docs/AGV_DAILY_CONTEXT_AUDIT.md và ledger.
Không sửa firmware, pinout, Web production, source guard, TF hoặc Nav2 YAML.

BLOCKED_RUNTIME_OFF: Bridge/Nav2/LiDAR chưa chạy; 3 sonar UNAVAILABLE, guard
service provider0; API/OLED vẫn chạy, ARM false. Actual firmware identity
UNKNOWN. Source disk enable0 giải thích -1 NẾU image đang chạy trùng source,
nhưng không được kết luận firmware thực tế disable hoặc dây/sensor hỏng.
Pinout lịch sử L13/36,C21/39,R22/23 đã tìm thấy; không tự áp GPIO này.

TODO chính xác: khi operator khởi động bằng quy trình cũ, giữ STOP/không ARM;
đọc ba topic, Trigger /ultrasonic/status và API GET. Chẩn đoán mới lưu HELLO
capability M/E/U và raw TEL mm/counters/age; thiếu HELLO=UNKNOWN. Không reboot
hay reset ESP để ép HELLO. Nếu evidence thật yêu cầu firmware update, trình
bản sửa theo firmware/pinout thực và đợi phép flash. Không yêu cầu lại chassis.

Backup/diff/evidence: logs/ultrasonic_revalidation_20261011_1628/;
rollback chỉ restore cmd_vel_usb.py.before rồi build, giữ guard và baseline.
Tests: python_regression.txt, javascript_regression.json, build.txt,
browser_pose_verified/browser_arm_verified/browser_production. Daily receipt
check phải được ack lại sau khi đọc các tài liệu vừa đổi, không autoack.

NOT_TESTED: 3 sonar thật sau reboot, measurement age, commissioning và bảo vệ
va chạm trên robot. Firmware flash/Goal/Initial Pose/ARM/nonzero cmd_vel/reboot/
motion thật do Codex: NONE. Không tự khởi động stack hoặc sửa gate để ép PASS.
Chi tiết/rollback: mục tiếp phiên trong AGV_PROGRESS_2026-10-11_ULTRASONIC_WEB_YAW.md.

## Mục tiêu / quy tắc

Inflation 0.15 m, yaw/preview Web nhất quán ROS/RViz, telemetry ba ultrasonic,
bảo vệ dưới 5 cm, regression và bàn giao. Không tự motion/Goal/initialpose/ARM,
flash firmware, GPIO, reboot, đổi calibration/TF/map/OPEN_LOOP hoặc tạo stack mới.
Không mất UART recovery 3 lần ×18 s, PIN/STOP/ARM và Web thật.

## Giai đoạn hiện tại

1. Audit: PASS — đã đọc sáu báo cáo yêu cầu và source tương ứng.
2. Inflation: PASS source — đã lưu đúng hai radius .15, deep YAML diff chỉ
   hai giá trị; scaling4/padding.02/footprint/Obstacle/OPEN_LOOP giữ nguyên.
   Install YAML symlink và launch FindPackageShare nạp file này. Runtime
   read-only lúc kiểm tra: Local .18 / Global .15 (mixed runtime), không gửi
   SetParameters. YAML/install đúng cả hai .15 cho startup sau.
   Padded inscribed .09, circumscribed .17493 >.15: không chứng nhận an toàn.
3. Web yaw: PASS offline — immediate down/move, anchor map cố định, bỏ
   quantization .1°, resize không xóa Canvas khi kích thước0; JS180 round
   trip +DPR PASS. Chromium5size/Initial Pose/Laser/chassis/mode exclusivity
   PASS: logs/master_v2_20261011_140409/browser_yaw/browser_report.json.
   Bản thử đầu FAIL vì fixture thiếu env PIN; khởi động lại đúng fixture-only
   PIN thì PASS. Không thay PIN production.
4. Ultrasound thật: BLOCKED — source firmware enable0, L TRIG=-1/ECHO36,
   C TRIG23/ECHO39, R=-1/-1. Kênh logical không chứng minh hướng lắp vật lý.
   TEL fields5/6/7 là mm; ROS Float32 legacy mm; runtime fresh -1 cả ba.
5. Guard: PASS offline 15 tests — pure policy +UART boundary/service đã viết,
   chưa deploy/restart Bridge. Source guard fail-closed sẽ khóa motion vì raw -1.
   Không thêm cmd_vel publisher;
   unknown/invalid/stale không phải vùng trống. Không auto reverse/turn/resume.
6. Web telemetry: PASS software/production UNAVAILABLE — adapter mm→m/cm +UNAVAILABLE/INVALID/STALE/
   CAUTION/DANGER; poll guard async250ms, ARM ack hữu hạn, không tự resume.
   13 test Web ultrasonic PASS, tổng mới28 PASS. Không vẽ sensor geometry giả.
7. Regression/build/browser: PASS offline — tổng253 Python, JS tọa độ75/
   chassis720/Laser48/yaw180, syntax/compile/build/installed import PASS.
   Browser pose/ARM tách biệt5size/DPR1.25 PASS; production GET-only PASS,
   production map/TF thiếu nên live sonar/motion/ROS guard NOT_TESTED.
8. Report/diff/rollback: PASS — báo cáo root và CONTROL_CENTER append;
   CHANGES.diff928lines, production_readonly_final.json và browser reports.

## Checkpoint tổng kiểm thử 15:59 UTC

Python toàn bộ253 PASS, 1 warning Starlette deprecated không phải lỗi test.
Guard16 tests (bao gồm hardware chưa commissioning dù số dương, UART zero),
Web ultrasonic/yaw/STOP preempt mới24 tests; Inflation1 test. Tổng baseline212.
Build package PASS, installed import PASS. Browser pose và ARM riêng PASS
5 viewports/DPR1.25, yaw9góc preview ngay, Canvas hide/restore, density, LiDAR,
STOP/reconnect/refresh/timeout. Fake ROS adapters chỉ trên127.0.0.1:18766.
Tolerances: pure math<1e-9 degree, Chromium<.002 degree do PointerEvent float32;
không suy ra độ chính xác physical từ fixture. No production commands.

Bridge thêm commissioning gate read-only `ultrasonic_hardware_verified=false`
mặc định: số dương thôi không đủ mở latch, chưa verified vẫn khóa cả motion.
Không có switch bypass Web; firmware vẫn giữ nguyên enable0/pins thiếu.
Không triển khai RangeSensorLayer/CollisionMonitor khi không biết mounting/FOV.
Không auto steering; sẵn policy STOP .20 /critical<.05, stale>.5 s,
release≥.22 liên tục1s và explicit ARM. Early STOP chưa đo braking thật.

API reload15:53:10 và15:58:03 (chỉ API, ARMfalse/activeGoalnull/coreOFF). Hiện chỉ
API/OLED, không tmux, noBridge/Nav2/LiDAR; sonarUNAVAILABLE, ARM khóa có lý do.
Không phải Codex reboot; không khởi động stack để thay operator. Frontend đang
serve trực tiếp file sửa. Final GET-only browser PASS sau reload cuối.

## Checkpoint 15:54 UTC — runtime đổi do reboot bên ngoài

Pi uptime10min, không có tmux/Bridge/LiDAR/Nav2; chỉ API/OLED. Codex không
reboot và không khởi động stack mới. Build PASS sau COLCON_IGNORE. Python
240 PASS. API đã reload riêng15:53 sau GET xác nhận ARMfalse/noactiveGoal;
production trả ba UNAVAILABLE, guard null/freshfalse, ARM bị khóa có lý do.
Bridge guard mới đã build cho lần startup sau, CHƯA kiểm thử hardware.
Browser production GET-only5size PASS (map/TF thiếu nên realrender NOT_TESTED).
Browser pose workflow PASS; ARM riêng đang tiếp tục. Lần thử combined flags
không được hỗ trợ và fixture giữ counters làm FAIL; đã thêm resetfixture
test-only, không thay API production. Chạy pose/ARM tách biệt, không song song
hai fixture workflow. Phần firmware/geometry vẫn BLOCKED.

## Kiến trúc/runtime xác minh 14:04 UTC

agv-nav đang chạy do operator khởi động lúc13:33, một Bridge PID33508,
LiDAR33654, AMCL/Nav2/map_server/velocity_smoother hiện có. TF Nav: AMCL
map→odom, Bridge odom→base_link, static laser yawpi; EKF không cần bật.
Web API8765 có TF thật, selected map totet_20261010_102243, Action SUCCEEDED
không active goal, RPM/PWM0. Đã thấy ARM true rồi false do heartbeat; không
reload/đụng runtime khi ARM hoặc lệnh đang active. Không chạy test motion.

## File/backup

Backup đúng file trước sửa: `logs/master_v2_20261011_140409/backup/`:
Nav YAML, cmd_vel_usb.py, backend API, app.js/index/style, coordinates.js.
Chưa sửa firmware; không backup/overwrite toàn workspace.
File sửa: Nav YAML/chính CmdVelUSB/package.xml, API, app.js/style.css,
coordinates.js, fixture/browser tests, CONTROL_CENTER.md. index.html không sửa.
File mới: ultrasonic_guard.py, web_ultrasonic.py, guard/Web/Inflation/yaw tests,
checkpoint/báo cáo root; full diff và backup dưới logs/master_v2_20261011_140409.

## Lỗi còn thiếu / bước tiếp

Không đủ pinout/hình học/firmware enable để có ba sonar thật; đã hỏi operator
ảnh/bảng dây/model/ECHO level shifting, không xin phép đổi dây hay flash.
Tiếp chính xác: lấy bảng/ảnh US1/2/3 model/vị trí/hướng/TRIG/ECHO/VCC/GND và
ECHO level shifting từ operator; đối chiếu firmware đang flash và xin phép
riêng nếu cần enable/pinout/measurement age. Không tự sửa/flash. Trước khi bật
hardware_verified phải commissioning thật và được operator duyệt; không ép
true để bypass ARM. Sau đó mới kiểm thử3sonar thật/nguy hiểm/timeout tĩnh,
hình học Range integration và stopping distance cần motion permission riêng.
Chưa đủ để đánh dấu toàn bộ dự án hoàn tất hoặc Nav2 READY.

Firmware/3real sonars/directional low obstacle avoidance: BLOCKED.
No production Goal/initialpose/ARM/nonzero cmdvel. No Codex reboot/motion.

## Lệnh

`source ./agv_env.sh`; `mobile_app/.venv/bin/python -m pytest -q mobile_app/tests`;
Bridge tests: `mobile_app/.venv/bin/python -m pytest -q src/pi_esp32_bridge/test`.
Build nếu package thay đổi: `colcon build --symlink-install --packages-select pi_esp32_bridge`.
Khởi động về sau vẫn `source ~/.bashrc; agv-nav`; không chạy lúc session đang có.
Lưu ý guard mới default hardware_verified=false khóa motion ở startup sau;
không dùng teleop/RViz để lách. Web http://tote-pi.local:8765/control đang active.
Tests/evidence: browser_pose_final/browser_arm_final/browser_production_final
trong logs/master_v2_20261011_140409; báo cáo đầy đủ và rollback ở
AGV_PROGRESS_2026-10-11_ULTRASONIC_WEB_YAW.md. Không làm lại253 tests/yaw nếu
source không đổi; xác minh source/runtime với checkpoint khi tiếp phiên mới.
Không test lại calibration/encoder/PWM/LiDAR yaw/teleop đã PASS.

## FINAL 16:02 UTC

Tổng test chạy lại lần cuối253 PASS/11.70s; TEST_RESULTS.md đã lưu. Fixture
loopback đã dừng đúng PID10237, không còn test server. Production API active,
core OFF, ARMfalse; no motion/Goal/initialpose/firmware/reboot bởi Codex.
Không còn code/test TODO độc lập cần operator; còn BLOCKED sensor commissioning,
measurement freshness/hình học và thử hardware/motion có phép. Tiếp phiên sau
đọc checkpoint + báo cáo root, lấy pinout/model thực; không tự bật gate.
