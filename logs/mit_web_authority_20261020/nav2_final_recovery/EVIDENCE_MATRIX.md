# Evidence matrix — NAV2 final recovery

Bốn phân loại yêu cầu được dùng nguyên tên. “Đã chạy được trước đây” không đồng nghĩa receipt hiện tại hoặc nghiệm thu số đo. Không phát hiện CURRENT_RUNTIME_FAILURE trong lượt read-only này; không gán nhãn đó cho thiếu dữ liệu vật lý.

| Điều kiện | Phân loại | Nguồn, thời điểm, dữ liệu | Hiệu lực / xử lý |
|---|---|---|---|
| map_environment_verified | `VALID_EXISTING_EVIDENCE` | Operator chấp nhận map10/10 trong phiên20/10; rawmapserver11/10 cũng nạp đúng tên/104×105/.05/origin. Map hiện tại và SHA không đổi. Nguồn: map; map_server_33780_1791725627350.log; live_context. | Tái dùng, không làm lại map/pose khi thực tế không đổi. |
| physical_cutoff_verified | `EVIDENCE_PRESENT_BUT_INSUFFICIENT` | 17/10 11:14:00UTC operator xác nhận physicalcutoff;18/10 11:46:42UTC approved manual review xác nhận cùng hardware. Đây là bằng chứng cutoff đã kiểm chứng, không tự hết hiệu lực chỉ vì reboot. Chưa có lời xác nhận áp dụng/continuity cutoff cho NAV review hiện tại. Nguồn: cutoff17; cutoff18. | Tái dùng 2file gốc khi operator xác nhận không đổi trong review, không mặc định bắt thử hardware lại. |
| odometry_validated | `EVIDENCE_PRESENT_BUT_INSUFFICIENT` | 09/10 UTC=10/10UTC+7: wheel+.284338m/EKF+.254816m/map+.212090m, không phép đo thước. Báo cáo07/10 dùng bag06/10: EKF342.1611°/gyro342.2258°, wheel323.8542°; góc360° là nominal NOTGROUNDTRUTH và gyro là inputEKF, không reference độc lập. Bằng chứng Nav2 đi thật cũ không phải accuracy metric. Nguồn: forward09; bag09; yaw07_report; yaw07_analysis. | Thiếu khoảng cách và góc đo độc lập ở cấu hình sử dụng hiện tại. Không encoder audit/calibration. |
| stop_under_load_verified | `EVIDENCE_PRESENT_BUT_INSUFFICIENT` | Operator đã thấy tiến/dừng09/19/20;11/10 Bridge gửi zero ~.99s sau result nhưng không ghi physical stopdistance/time/load. ACK19.741ms hiện có là old stationary transport, không phải stopping under load. Nguồn: forward09; web20; python3_33508_1791725610772.log; live_verification. | Thiếu quãng dừng/thời gian dừng đo độc lập ở giới hạn NAV2.10/tải thực và clearance. |
| costmap_obstacle_verified | `EVIDENCE_PRESENT_BUT_INSUFFICIENT` | 10/1068/68tia/range+.897750m xác nhận targetscan;20/10 map/costmap có dữ liệu/ObstacleLayer/marking/clearing đang enabled.11/10 có path/controller/Goal reached, không có chướng ngại có nhãn +số đo khoảng trống/dừng hiện tại. Nguồn: scan10; costmap20; controller_server_33782_1791725627024.log; live_context. | Thiếu đối chiếu vật thật với scan/costmap mark/clear và khoảng dừng/clearance được operator chấp nhận. Không đòi Goal hoàn thành trước cấp grant; tránh vòng lặp. |
| supervised_navigation_trial | `EVIDENCE_PRESENT_BUT_INSUFFICIENT` | 18/10 supervised_trial=true chỉ MANUAL_SUPERVISED/INITIAL_TRIAL.11/10 lịch sử Goal succeeded không chứng nhận khu vực/giám sát cho thử NAV2 hôm nay. Nguồn: cutoff18; bt_navigator_33786_1791725627092.log. | Operator xác nhận readiness giám sát/STOP/cutoff trong NAVreview hiện có, không phải lặp commissioning. |
| current_boot_UART_source_map | `VALID_EXISTING_EVIDENCE` | Quan sát 2026-10-20T15:25:16.240524+00:00; currentboot81e8e443-3d1b-430e-a6b8-2e484a6f4449, R1/corefresh, map10/10 và sourceSHA hiện có. Chỉ là context live, không receipt. Nguồn: live_context; live_verification. | Giữ nguyên; issuer lấy context mới từ đúng PIN/WebSocket khi operator gửi review. |
| current_PIN_client_NAV2_session | `NO_EVIDENCE` | Không có PIN/token của operator trong turn; GETreview anonymous401AUTH_REQUIRED, WS anonymous chỉ telemetry/pong. Không giả identity/client_sha/session. Nguồn: live_verification. | REAL_PIN_NOT_VERIFIED; operator dùng PIN riêng trên workflow hiện hữu, không gửi secret cho agent. |
| NAV2_runtime_stack | `VALID_EXISTING_EVIDENCE` | Currentnavpreflight LOCALIZED_READY;8lifecycleactive, soleBTactionserver, noactiveGoal/owner; exact maxforward.10. Không CURRENT_RUNTIME_FAILURE phát hiện trong phạm vi kiểm tra. Nguồn: live_context; live_verification. | Giữ runtime, không restart. |
| independent_measurement_records | `NO_EVIDENCE` | MEASUREMENTS.csv vẫn4dòng PENDING; không file số đo grounddistance/yaw/stopload mới được cung cấp. Nguồn: measurements; draft. | Dùng checklist/logger đã có, không tạo công cụ/checklist trùng. |

## Nav2 thực sự từng chạy — kết quả mới tìm được

Raw log11/10/2026:
- BT begin13:40:41.025526UTC từ(.40,-1.53) tới(.44,-.26); controller nhận13:40:41.046874, `Reached the goal!`13:40:53.347421; BT `Goal succeeded`13:40:53.376191,12.350665s. Đây là tọa độ/yaw theo ROS, không sai số đo thước.
- BT begin13:55:30.096828UTC từ(.30,-.29) tới(-.02,-.77); controller `Reached the goal!`13:55:42.309220; BT `Goal succeeded`13:55:42.337314,12.240487s.
- Mapserver nạp đúngtotet_20261010_102243.yaml/PGM; Bridge thực kết nốiUSB0/115200, gửizero theo timeout sauGoal. Master đoạn14:04UTC ghi operatoragv-nav, TF thật, ActionSUCCEEDED vàRPM/PWM0. Kết hợp với lời operator vềNav2V2 đến đích, đây là bằng chứng thực thi Nav2 lịch sử, không chỉ fixture/launcher.
- 10/10 rawBT có3success phiên29173 và24success phiên4851; nhiều Goal thành công trong.03–.05s vì tọa độ rất gần: không dùng countSUCCESS để khai24lượt robot chạy hay độ chính xác. Một lượt.35/-.62m khoảng6.05s có duration nhưng không có groundtruth physicalerror.
- 07/10 báo cáo đúng mappingEKF và nói chưatestNav2 trong mode đó, không phủ nhận11/10Goal sau đó.15/10softwarecommissioningreport explicitlyNOTTESTEDmotion, không bổ sung nghiệm thu tự hành.17/18cutoff/manualacceptance,19/20manualphysical giữ nguyên. Không gán cũsource/TF/firmware thành cấu hình hôm nay:11/10 Bridge publishodomTFtrue/legacyCMD, hôm nay EKFownsodomTF/UARTR1/MUXsignedauthorization.

## Provenance và SHA

Timestamp trong raw ROS log dùng UNIX/UTC; +7 là ngàygiờ địa phương. File mtime chỉ nhận diện file, không thay observedtime. Toàn bộ path/fullSHA/mtime nằm evidence_provenance.json. Đường dẫn nguồn raw~/.ros giữ nguyên, bản copy exactbyte dưới historical/ để truy vết.

| ID nguồn | File | SHA256 |
|---|---|---|
| map | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_completion/operator_map_acceptance.txt` | `76778620f0cf98c452c92af5ee85e4fb9c19ff1ee67244f4ea59aa8ec5a9bced` |
| cutoff17 | `/home/nhomtote/robot_ws/logs/manual_policy_20261017/resume_20261017T110630Z/operator_cutoff_confirmation.json` | `fa2957daf76aec9598292044f913f8754576d745fc4e68bac377d96db839c315` |
| cutoff18 | `/home/nhomtote/robot_ws/logs/manual_policy_20261018/local_keyboard_113555Z/approved_operator_review/review.json` | `fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a` |
| forward09 | `/home/nhomtote/robot_ws/logs/diagnostics/heading_lidar_teleop_20261009/FORWARD_RVIZ_current_projection.json` | `512ffd43fcc96d938a44adc084b679db6cb6cb450097f09cf4a464a464e2f204` |
| bag09 | `/home/nhomtote/robot_ws/logs/motion_tests/20261009_173059_forward_rviz_current/metadata.yaml` | `6d757f9961b3cff9d56faba349139b89e177524a3cba0a7a0373c0e616ed1d1b` |
| forward10_report | `/home/nhomtote/robot_ws/logs/diagnostics/rviz_forward_mapping_20261010/REPORT.md` | `0d0aa1e9208fd198914d4994c53a2061a03428918f1cf2ae8569c7a3fee87b99` |
| scan10 | `/home/nhomtote/robot_ws/logs/diagnostics/rviz_forward_mapping_20261010/target_removal_control.json` | `cab47885f69b13d19f441a7e24caeed4bb039815d364d3a50a5fd88fe740d47a` |
| stationary10 | `/home/nhomtote/robot_ws/logs/diagnostics/rviz_forward_mapping_20261010/direction_execution_20261010_0947/direction.json` | `78cd2c6d6abd74396dd6ddea01c2becb6dec6d3a4359f43de74d5fee63c0f490` |
| keyboard19 | `/home/nhomtote/robot_ws/logs/session_checkpoints/AGV_PROGRESS_2026-10-19.md` | `cdbf2ed3c059d2ea6b9a8c41a9ecec4f468df938fdc2b0e816e5350d9246342f` |
| web20 | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/web_release_nav2_fix/CHECKPOINT.md` | `30aa02802422e78ab2d612c10071c15e5c48482b1ed6a77ba06b47dc02765168` |
| costmap20 | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/speed020_completion_073550Z/costmap_readonly.json` | `523712f9a38c80192b78f6f7221d896e782027adc134cdf6619a663fc27f9d4f` |
| yaw07_report | `/home/nhomtote/robot_ws/AGV_PROGRESS_2026-10-07.md` | `518a8ef67942ff0422c14c4f5ac2a9800d1dc30e90b1b8702552bba9102348d8` |
| yaw07_analysis | `/home/nhomtote/robot_ws/logs/motion_tests/20261006_125546_turn_360_pure/analysis.txt` | `e5338b54d837c8c437c3e07ebc4a4282c784f805588a972603b26465783ca5e4` |
| commission15 | `/home/nhomtote/robot_ws/docs/TOTET_TELEOP_COMMISSIONING_2026-10-15.md` | `528d633d4e53f8f13d70addb2bd1d86378a692a460fba56d8bc05dc697bfecc5` |
| master | `/home/nhomtote/robot_ws/AGV_MASTER_PROGRESS_LATEST.md` | `6769240b46b5e01e58bd078a8326bd759452162672d26bfd04bcc8fecc28708a` |
| nav_issuer | `/home/nhomtote/robot_ws/tools/commissioning_operator_approval.py` | `f62c5222cd0a207ab92768ff71a31a6e902b4f25937fcc6c89c7cc646d409b9a` |
| nav_api | `/home/nhomtote/robot_ws/mobile_app/backend/mit_sessions.py` | `6524036a0a60af9fa770e40c9484acafa97e2f5825f2cfc777004eebdd4c86ee` |
| live_context | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_final_recovery/status_final.json` | `1dae2c69758a43b5a402580144f1beab04a9ba3e572eb904dbe05c2bda1d4e68` |
| live_verification | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_final_recovery/runtime_verification.json` | `ed3a83810ae4fb10b8b823e47bfc2e9498adc5880e755068d5987e32a770766a` |
| draft | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_acceptance/NAV_REVIEW_DRAFT_NOT_APPROVED.json` | `e29a1aea31e9ffe1099c0480990f387f04d95e1662ab70e272fd02f3d31b501a` |
| measurements | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_acceptance/MEASUREMENTS.csv` | `108306761e0e738936a3367ee719bf1021346d100622632b988d496cb64e15b1` |
| fake_chain_receipt | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_acceptance/fake_chain.log` | `869c6ec05310f96fd71cef50ab5dd8dca716b60b4058559657f07bcd73266200` |
| fake_chain_test | `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_acceptance/test_navigation_chain.py` | `862713148418f50df8db2c65f4da5ac2e7bbab0066f0da931af29cacc03714d5` |
| bt_navigator_33786_1791725627092.log | `/home/nhomtote/.ros/log/bt_navigator_33786_1791725627092.log` | `a0079828dd50d93f3914376ffdeeb7ecd95bc4c4dceb71b53be4ff4a49b139a7` |
| controller_server_33782_1791725627024.log | `/home/nhomtote/.ros/log/controller_server_33782_1791725627024.log` | `ab67e55c1bbde28778c8178105dfde8e4ac443897cabaa7ccc974e2936764a6c` |
| map_server_33780_1791725627350.log | `/home/nhomtote/.ros/log/map_server_33780_1791725627350.log` | `53504f71b84976d313e2d3623f8f286c2ce8553819c34811c91f27929059fc54` |
| python3_33508_1791725610772.log | `/home/nhomtote/.ros/log/python3_33508_1791725610772.log` | `bfb47217c17541706346917547451eae6e720a5811868c5a5608a58cb04e03cf` |
| bt_navigator_29173_1791632705013.log | `/home/nhomtote/.ros/log/bt_navigator_29173_1791632705013.log` | `301631028c05031d9b2870ae2b7804f015ec2a5900e4315d0929158a627b2169` |
| bt_navigator_4851_1791641009144.log | `/home/nhomtote/.ros/log/bt_navigator_4851_1791641009144.log` | `8f03b4eb31f2c6df084c2ba2987b5194c83fe01d254ddb0e72d7e9c616acfd36` |
