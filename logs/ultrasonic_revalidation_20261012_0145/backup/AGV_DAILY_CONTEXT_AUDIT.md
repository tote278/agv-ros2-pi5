# TOTET — nhật ký đọc tài liệu đầu phiên

## Phiên 2026-10-11, UTC+7

Kiểm kê/đọc từ khoảng 23:03, hoàn tất full-read tài liệu ban đầu trước 23:21 UTC+7.
Snapshot inventory trước thay đổi: **57 Markdown: 47 tài liệu dự án đọc đầy đủ,
10 file không đọc nội dung** (4 license .venv, 2 pytest cache, 4 symlink doc
build/install; canonical source đã đọc). Không bỏ backup dự án.
Các file audit/hướng dẫn/checkpoint mới sẽ được kiểm kê và ack sau khi viết.
Receipt: docs/AGV_CONTEXT_READ_RECEIPTS.json. Hash là của snapshot trước sửa,
script check dùng hash hiện hành để phát hiện thay đổi. Không có scheduler.

## Sự thật hiện hành và mâu thuẫn

- ROS2 Jazzy/domain7/CycloneDDS. Nav: AMCL map->odom; Bridge odom->base_link;
  EKF OFF bình thường. Mapping có quyền TF khác, không trộn hai mode.
- Laser yaw pi/z .15 được đo bằng đối chứng 68/68 tia; FRONT(+X) offset0.
  Các tài liệu cũ yaw0/marker+pi/domain50 đã superseded, không rollback.
- Chassis X±.07/Y±.13, radius .034, separation .218, CPR747.8/749.2,
  PWM1000Hz, OPEN_LOOP: giữ nguyên. Operator xác nhận mô hình/hướng đúng.
- Inflation source hai lớp .15, scaling4/padding.02, không retune. Radius
  padded corner .17493>.15; collision checking không được bỏ.
- Web InitialPose/Goal yaw/LiDAR/PIN/ARM/STOP và UART3×18s đã PASS phần mềm.
  253 Python/JS/browser/build PASS là kết quả phiên trước, không phải test mới.
- Ultrasonic production chưa nghiệm thu. Operator xác nhận hardware tốt;
  firmware lưu trên disk enable0/pin thiếu không chứng minh firmware flash.
  Raw -1 là dữ liệu không hợp lệ, không chứng minh lỗi dây hay model sensor.
- **Tài liệu09-24 có pinout lịch sử L13/36,C21/39,R22/23**, khác source disk
  hiện có L-1/36,C23/39,R-1/-1. Đây là bằng chứng tham khảo, KHÔNG cho phép đổi
  GPIO/flash hoặc mặc định pinout đó vẫn là wiring hôm nay.
- Tài liệu ROBOT_PARAMETERS cũ nói motors disabled/Nav2 absent; bản mới/runtime
  cho biết đã chạy Nav2. Không sử dụng lời cũ để thay hệ thống hiện hành.
- Map hiện chọn totet_20261010_102243; map09-09 cũ bị operator xóa, không phục hồi.
- Thông tin PIN chưa cấu hình/demo được giữ như lịch sử; Web production demo410,
  PIN đã cấu hình, không đọc secret. STOP không tự ARM/resume.

## Công việc và trạng thái

PASS: full-read47 tài liệu và ledger SHA; IN_PROGRESS: audit/checksum tests,
truy nguyên telemetry ultrasonic/firmware actual. BLOCKED trước đó:3sonar thật,
measurement freshness/commissioning. Không mở lại chassis/encoder/yaw task.
Bước tiếp: đọc source sonar/TEL/parser/adapter/guard; runtime chỉ GET/read-only
nếu đã chạy. Không tự khởi động stack hoặc mở serial.

## Inventory đầy đủ (snapshot ban đầu)

| File | Phân loại | Nội dung | SHA256 | mtime_ns |
|---|---|---|---|---|
| .pytest_cache/README.md | GENERATED | CHƯA ĐỌC: Build/install/cache artifact; source docs remain required | 73fd6fccdd802c419a6b2d983d6c3173b7da97558ac4b589edec2dfe443db9ad | 1791343938014740000 |
| AGENTS.md | PROJECT | ĐỌC ĐẦY ĐỦ | 302aadc71f6c38777130c97319f82e1691b8cec1614a40db118c78ce0e6ef0e1 | 1791450835071967000 |
| AGV_MAPPING_FIX_2026-09-29.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | fe2fe2060d3704f830890136e2c347924f48eb8aee9af7f624164b496c0d4f3e | 1790668938684619800 |
| AGV_MASTER_PROGRESS_LATEST.md | PROJECT | ĐỌC ĐẦY ĐỦ | bf3bf1bbed796e1f8ff7bcb7ca961552ceb4fb1a7f6428ded23574251b004640 | 1791734563042749000 |
| AGV_PROGRESS_2026-09-23.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | 084579262535838d3e3500ba5eb5541a69eb4a59f3129da3b337d0bd18fd9dd4 | 1790236634140403200 |
| AGV_PROGRESS_2026-09-24.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | b89f1ef5f2f4ab95feb615636298f703103333200230040250a3b7db0bf55f89 | 1790247027165216800 |
| AGV_PROGRESS_2026-09-25.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | b215d75afa15145a2747a8f659ed91ae6acdd8dcbb0abf22bd95e5bf06beac80 | 1790336491755165200 |
| AGV_PROGRESS_2026-09-26.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | 4f6c25a1cbd7278bcea96addd9ab15f29983d9d8221e49cf1fb01d2381371bbd | 1790403624228674000 |
| AGV_PROGRESS_2026-10-06.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | 5113076049f46ed4f90b0257333def920c86e98597df04c0ab63fd95c723670d | 1791336109772766700 |
| AGV_PROGRESS_2026-10-07.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | 518a8ef67942ff0422c14c4f5ac2a9800d1dc30e90b1b8702552bba9102348d8 | 1791344330234835700 |
| AGV_PROGRESS_2026-10-08.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | 1dd885e68294b5450005746ddfe63ad977d62c20dd4ceffac5a47ef2acb460ff | 1791475304361904000 |
| AGV_PROGRESS_2026-10-09.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | 00a4336f91636f07ce795f53c7c1800097ce127f541d0f997bebc0ce35de88e0 | 1791567846684987400 |
| AGV_PROGRESS_2026-10-11_UART_AUTOSTART.md | PROJECT | ĐỌC ĐẦY ĐỦ | ea89ac9d787efeb9abe3253c15f78917fe5bf5ff5f7ea195dcd663efa3628d40 | 1791721080399883000 |
| AGV_PROGRESS_2026-10-11_ULTRASONIC_WEB_YAW.md | PROJECT | ĐỌC ĐẦY ĐỦ | f84149e6382ad51f067d8fd9ab156843a5fc6f8269008062dfd1bb7a15a1ddda | 1791734519019163400 |
| AGV_SLAM_TUNING_2026-09-29.md | HISTORICAL | ĐỌC ĐẦY ĐỦ | 7ffc022e0bce0c06dbf27f69a5cc4817c0cc0c09e2ac199819e2ae3515c95144 | 1790673638263530000 |
| build/pi_esp32_bridge/ROBOT_PARAMETERS.md | GENERATED | CHƯA ĐỌC: Build/install/cache artifact; source docs remain required | ae0f9dadc1af312610432d8ffb365fe096310f26f006ffda02b64ffe2cc9507c | 1790163120474772000 |
| build/pi_esp32_bridge/USB_SERIAL_ROS2.md | GENERATED | CHƯA ĐỌC: Build/install/cache artifact; source docs remain required | cbbf057b0b02b69a1d8c537ecf8021e077aee2a9954174fa3a62b8e1a42ff379 | 1790163120475772000 |
| docs/EKF_MAPPING_RUNBOOK.md | PROJECT | ĐỌC ĐẦY ĐỦ | 61b993794cc6951568128ba45f90b29127a8c5d9499f8461853928086a4dffff | 1791335980427942100 |
| docs/NAV2_STARTUP_RUNBOOK.md | PROJECT | ĐỌC ĐẦY ĐỦ | 113edc6aee1155128e9539dca591b9960c5db535ef688bcb85be1a024987d30c | 1791439426234164000 |
| install/pi_esp32_bridge/share/pi_esp32_bridge/doc/ROBOT_PARAMETERS.md | GENERATED | CHƯA ĐỌC: Build/install/cache artifact; source docs remain required | ae0f9dadc1af312610432d8ffb365fe096310f26f006ffda02b64ffe2cc9507c | 1790163120474772000 |
| install/pi_esp32_bridge/share/pi_esp32_bridge/doc/USB_SERIAL_ROS2.md | GENERATED | CHƯA ĐỌC: Build/install/cache artifact; source docs remain required | cbbf057b0b02b69a1d8c537ecf8021e077aee2a9954174fa3a62b8e1a42ff379 | 1790163120475772000 |
| logs/diagnostics/autonomous_mapping_probe_20261010/REPORT.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | 12557da8e8f4193bc06defa4e0e5f7eb59159cceb0cd81bfc3d6e2d6cebbfc3a | 1791608445598985000 |
| logs/diagnostics/heading_lidar_teleop_20261009/FORWARD_RVIZ_DIRECTION_FIX.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | 79270863ffcf37ec86d9818e0fad4919d99fb9ef861ec5cfa11592b5d1d2b1a7 | 1791567846682987500 |
| logs/diagnostics/heading_lidar_teleop_20261009/HEADING_DISPLAY_180_FIX.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | c5153333b0a8016c9af6d7a094138752620071cb7d8bff789169b65228cf3adf | 1791567846682987500 |
| logs/diagnostics/heading_lidar_teleop_20261009/REPORT.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | d6ded8332e094384cf470c1b5763530c6e337a04794d120503cd152c3b9992c8 | 1791562700713692700 |
| logs/diagnostics/heading_lidar_teleop_20261009/TF_ODOM_NAV2_READINESS.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | 59f06912ff8e12861765d1271907009b2feda30168be4f96e278a48eea75847a | 1791566348194704600 |
| logs/diagnostics/rviz_forward_mapping_20261010/REPORT.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | 0d0aa1e9208fd198914d4994c53a2061a03428918f1cf2ae8569c7a3fee87b99 | 1791606594082458000 |
| logs/diagnostics/rviz_forward_mapping_20261010/ROBOT_DIRECTION_ROOT_CAUSE.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | e1bda0ddd13e14139deff404d8ba6a1023b65d422c02ea9f17a399a150d12038 | 1791625810786796300 |
| logs/master_v2_20261011_140409/TEST_RESULTS.md | TEST_REPORT | ĐỌC ĐẦY ĐỦ | 17f95123bfc56281ebd6d1319c47bcac6b5c1cd3c8f78066ade07adf509eb875 | 1791734563041749000 |
| logs/master_v2_20261011_140409/backup/mobile_app/docs/CONTROL_CENTER.md | BACKUP | ĐỌC ĐẦY ĐỦ | d18acbfdb6c0273b47dbec3563de225a6cc2ab46c115b1fce3dcb49da7ee785d | 1791715907163887400 |
| mobile_app/.venv/lib/python3.12/site-packages/httpcore-1.0.9.dist-info/licenses/LICENSE.md | THIRD_PARTY | CHƯA ĐỌC: Dependency/license/VCS metadata; no robot truth | fdcb59154c74cbaba16a11242f7740bea9f23d6feb5547917d8c5f94a80392a5 | 1791343929616051000 |
| mobile_app/.venv/lib/python3.12/site-packages/httpx-0.28.1.dist-info/licenses/LICENSE.md | THIRD_PARTY | CHƯA ĐỌC: Dependency/license/VCS metadata; no robot truth | 4ec59d544f12b5f539a3a716fd321ac58ccd8030b465221f2c880200cdf28d8d | 1791343930397021200 |
| mobile_app/.venv/lib/python3.12/site-packages/starlette-0.46.2.dist-info/licenses/LICENSE.md | THIRD_PARTY | CHƯA ĐỌC: Dependency/license/VCS metadata; no robot truth | dcb95677a02240243187e964f941847d19b17821cf99e5afae684fab328c19bf | 1791343929870041300 |
| mobile_app/.venv/lib/python3.12/site-packages/uvicorn-0.34.2.dist-info/licenses/LICENSE.md | THIRD_PARTY | CHƯA ĐỌC: Dependency/license/VCS metadata; no robot truth | efe1acf3e62fb99c288b0ec73e5a773b7268ef4320fe757ea994214e4b63c371 | 1791343929455057200 |
| mobile_app/README.md | PROJECT | ĐỌC ĐẦY ĐỦ | 22e8f919ee2ddf7e16adbef3cfe36b8026683071dfe17a65e19d4d371f91303a | 1791456635680380200 |
| mobile_app/backups/arm_goal_20261011_083420/mobile_app/docs/CONTROL_CENTER.md | BACKUP | ĐỌC ĐẦY ĐỦ | 7ed91a894bd7c3f28419ecc92f4bfabb4eb2c7ea382061791151018a8dc0441a | 1791706101594485000 |
| mobile_app/backups/initialpose_lidar_20261011_075211/mobile_app/docs/CONTROL_CENTER.md | BACKUP | ĐỌC ĐẦY ĐỦ | e9abb688108161089ac9cd2ffc40feb112a968e3fa61ad77dad963ffc108a957 | 1791695636504839000 |
| mobile_app/backups/navigation_web_20261010_1452/mobile_app/docs/CONTROL_CENTER.md | BACKUP | ĐỌC ĐẦY ĐỦ | babcab85eb54c071184be7ba0ea7172f460f0d82dd4142aeadc86febf15b47c1 | 1791643857289720600 |
| mobile_app/backups/pose_chassis_20261010_155516/mobile_app/docs/CONTROL_CENTER.md | BACKUP | ĐỌC ĐẦY ĐỦ | 5f278bdf2d722a1012416dff9aa979b1c7684171afb0de4ba311010da7bac6c1 | 1791645370145916200 |
| mobile_app/backups/pose_chassis_20261010_155516/mobile_app/docs/NAVIGATION_WEB_REPORT_20261010.md | BACKUP | ĐỌC ĐẦY ĐỦ | 10c454e7fb4f2a4e578be6546cea1cad9fcc6716499098a11004ebe4792b367d | 1791645370156916200 |
| mobile_app/docs/API.md | PROJECT | ĐỌC ĐẦY ĐỦ | 5b3301c025266f654e2b067874214c3ae3ae7274be3c3ad89b26c8e543a113a5 | 1791456678077388300 |
| mobile_app/docs/CONTROL_CENTER.md | PROJECT | ĐỌC ĐẦY ĐỦ | c921b8426f8c96935e78a14bdb76ee02d9a8ddf2a0a9c44c08a82ab311511ce0 | 1791734265191300600 |
| mobile_app/docs/NAVIGATION_WEB_REPORT_20261010.md | PROJECT | ĐỌC ĐẦY ĐỦ | f0d4668546ecd2ba20cfe6452c1156160b61e2dd87281d34ca1fc9ebb798fdd9 | 1791695636515839200 |
| mobile_app/docs/OBSTACLE_COSTMAP_REVIEW_20261011.md | PROJECT | ĐỌC ĐẦY ĐỦ | 3b12796946996a6bc0d021f7c312b6ece13f228cdf892b585b4495da383b0242 | 1791706101593484800 |
| mobile_app/docs/POSE_CHASSIS_WEB_REPORT_20261011.md | PROJECT | ĐỌC ĐẦY ĐỦ | cc30fd69f847aaab77abfb5c675e750e7ae035e23c2f4559886932ff60ee79da | 1791695636526839300 |
| mobile_app/docs/WEB_ARM_GOAL_FIX_20261011.md | PROJECT | ĐỌC ĐẦY ĐỦ | 67f191ca3cd0ddd1e54686e2c22d9bafdfbd3e2ec1e8f3e78b1d369b7c7caed7 | 1791715907162887400 |
| mobile_app/docs/WEB_HARDENING_2026_10_08.md | PROJECT | ĐỌC ĐẦY ĐỦ | 78f7a6594ad87270e33dff98991081ea4cd85555946807633a1965ca415b8885 | 1791472358928667400 |
| mobile_app/docs/WEB_INITIALPOSE_LIDAR_OPTIMIZATION_20261011.md | PROJECT | ĐỌC ĐẦY ĐỦ | 5f29b8ca03724dd9f14638a80cbdf021e47f3517572ac9ec8ffb0905297e75ed | 1791706197311628300 |
| mobile_app/encoder_diag_backend/README.md | PROJECT | ĐỌC ĐẦY ĐỦ | bd9b3aa0238f3802076828a994dc709dc058c1f359a1ad04a10cd268de20307d | 1791480925465700000 |
| mobile_app/encoder_diag_backend/VALIDATION.md | PROJECT | ĐỌC ĐẦY ĐỦ | da214105b4b561f66b3592fd4d639c3c260d9345be9ea7f8bfc2240a1c1383f5 | 1791481358314642200 |
| mobile_app/mit_tote_agv_v2/API_CONTRACT.md | PROJECT | ĐỌC ĐẦY ĐỦ | 2d3a240c12f38a046d44d8e2fac03aa8c1eaa2b877700a0391056282c1364e3d | 1791546475995731500 |
| mobile_app/mit_tote_agv_v2/BUILD_REPORT.md | PROJECT | ĐỌC ĐẦY ĐỦ | b37193c772726d7437bab8a57cefd0f5daea65625e7956453d2021bcdcd55006 | 1791547024135055000 |
| mobile_app/mit_tote_agv_v2/README.md | PROJECT | ĐỌC ĐẦY ĐỦ | 0bc8ebdb406e55b856169705f7871346d7b87512a3dd9e2a265853ca38f884ab | 1791547024135055000 |
| src/pi_esp32_bridge/.pytest_cache/README.md | GENERATED | CHƯA ĐỌC: Build/install/cache artifact; source docs remain required | 73fd6fccdd802c419a6b2d983d6c3173b7da97558ac4b589edec2dfe443db9ad | 1790230906401601800 |
| src/pi_esp32_bridge/ROBOT_PARAMETERS.md | PROJECT | ĐỌC ĐẦY ĐỦ | ae0f9dadc1af312610432d8ffb365fe096310f26f006ffda02b64ffe2cc9507c | 1790163120474772000 |
| src/pi_esp32_bridge/USB_SERIAL_ROS2.md | PROJECT | ĐỌC ĐẦY ĐỦ | cbbf057b0b02b69a1d8c537ecf8021e077aee2a9954174fa3a62b8e1a42ff379 | 1790163120475772000 |
| src/pi_esp32_bridge/network/README.md | PROJECT | ĐỌC ĐẦY ĐỦ | d7e2ecb48601e5483d9c919e0935f0912dc9a34105c721139ba8d08a46a1c41e | 1789918165109951500 |

Symlink-directory aliases được ghi đầy đủ bởi `inventory` trong JSON; chúng
không được follow đệ quy. Cần kiểm tra canonical target trước kết luận bao phủ.

## Đối chiếu alias và cập nhật cuối giai đoạn

7 directory aliases: `.venv/lib64 -> lib` (dependency); build package ->
src/pi_esp32_bridge/pi_esp32_bridge (canonical source, không có .md riêng);
log/latest -> latest_build -> build_2026-10-11_15-58-30;
log/latest_list -> list_2026-09-13_16-05-48;
log/latest_test -> test_2026-10-06_02-28-11;
log/latest_test-result -> test-result_2026-09-25_10-20-43.
Các canonical log directories được walk trực tiếp; không có tài liệu dự án
ẩn trong alias chưa đọc. Danh sách paths/targets chính xác lưu cùng inventory
JSON: logs/ultrasonic_revalidation_20261011_1628/markdown_inventory.json.

Inventory sau bổ sung audit:58 .md,48 project đọc đầy đủ,10 exclusions như
bảng trên. File mới `docs/AGV_DAILY_CONTEXT_AUDIT.md` đọc đầy đủ; AGENTS,
checkpoint và báo cáo ultrasonic thay đổi được đọc/ack lại. Hash hiện hành
trong receipt JSON/`check`, không lặp hash tự tham chiếu trong nội dung audit.
Các snapshot SHA/mtime của mọi .md nằm trong inventory JSON, kể cả file này.

Source ultrasonic đã đối chiếu: ESP32 distanceMm[0/1/2] -> TEL5/6/7 mm ->
checksummed parser -> Float32 legacy mm -> Web m/cm và UART guard cùng nguồn.
Firmware trên disk compile disable, nhưng firmware đang flash UNKNOWN. Không
tìm được boot HELLO được ghi trong các nav-startup logs kiểm tra. Source
formatter HELLO có M/E/U digits, nay Bridge lưu diagnostic qua service cũ.
Thiếu realtime sonar vì BridgeOFF; service status chỉ có API client,0provider.
Không tự khởi động hệ thống/serial, không chỉnh hardware hoặc chức năng PASS.

Tests mới: audit8/diagnostics11; toàn bộ272Python PASS, build/import PASS,
JS5bộ trênChromium PASS. WebproductionGET-only5viewportPASS. Guard/sonar thật
NOT_TESTED, không kết luận hardwarehỏng hoặc robot được bảo vệ vật lý.

