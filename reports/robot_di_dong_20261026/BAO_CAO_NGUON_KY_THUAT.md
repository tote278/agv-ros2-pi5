# Nguồn kỹ thuật báo cáo TOTET

Ngày tổng hợp26/10/2026 UTC+7. Chỉ đọc source/log; không thử chuyển động.

## Phạm vi và nguồn operator
U1: yêu cầu operator trong cuộc trò chuyện: HUTECH, lớp23DRTA1, nhóm6, ba họ tên, GVThS.Phạm Quốc Phương; thông số GA25 từ ảnh sản phẩm được operator chép lại. Ảnh catalogue và rubric gốc chưa định vị. MSSV đã được đối chiếu bảng Robot di động - 23DRTA1, Trang tính1!B19:E21, xemS39. Không dùng ngày ghi báo cáo làm ngày đo.
U2: operator xác nhận Nav2 chạy thật Web/RViz, đổi pose thành công; va chân bàn/gá đã xảy ra; khung ngang; LiDAR150mm; gá nhô khoảng20mmước lượng. Đây là xác nhận trực tiếp, không phải metricgroundtruth có chuẩn đo.
## Bảng nguồn code/log có SHA256
| Mã | File tuyệt đối | Nội dung | SHA256 |
|---|---|---|---|
|S1|/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/robot.yaml|Hình học, CPR, dấu, serial và LiDAR|ce27a6412485daf27722ef408e8a0d51794d4c34e89bfbdec95e314bfabc5849|
|S2|/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/nav2_conservative.yaml|Navfn/DWB/costmap/AMCL/smoother|ee100d45cdd9991e17672e11d676f8131032a7239d6431d4bbf48c5c42a26dee|
|S3|/home/nhomtote/esp32_robot/robot_config.h|Firmware trên đĩa; chân và tham số, không xác nhận binary flash|a7c10cb1abc08b57dc41fb5d8709222d9bdbd7a7a91216d7f7d14345c7264760|
|S4|/home/nhomtote/esp32_robot/esp32_robot.ino|ISR x2; mapping PWM vòng hở; watchdog|ba8e18ec36eef1f7e46e412c34439d6451fedaca20c87875ef9c7e1d91ed1fe2|
|S5|/home/nhomtote/robot_ws/src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py|Tích phân điểm giữa, count/dt, publisher odom|bc0bb92711fcba807766a56f88fd358d09931a8d6118cd572deb45963d395d27|
|S6|/home/nhomtote/robot_ws/src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py|Bridge USB R1, admission và STOP ACK|856d6af873433303d0c3651c11f4f4e9e2e8b8a5bfc7951e4bb7f3ae5f61e8e7|
|S7|/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/ekf_wheel_imu_promoted.yaml|EKF chỉ chọn vx encoder và yaw-rate gyro|26d9473655b85132a8aea8007ee7bdddf3401ae011bfd26bcbc10ce353a27fe0|
|S8|/home/nhomtote/robot_ws/src/pi_esp32_bridge/urdf/tote_robot.urdf|URDF placeholder không dùng làm kích thước thực|6c964bf343d6cf1306e4c9438cd0f4ceaab1adfa2fb49a9e537bf5fd68dccdf4|
|S9|/home/nhomtote/robot_ws/start_mapping_tmux.sh|Launcher TF laser và EKF ownership|1a60fb36f69c52677069881734faace94c9f4a7d05746f5c2129311f25bd9f82|
|S10|/home/nhomtote/robot_ws/logs/room_mapping_20261023/CHECKPOINT.md|Xác nhận CPR10vòng và LiDAR150mm đã chốt|aba3518e51a5dc5e3b9d491c5dc77984e25cd4f4d9940b41976ccbb7f4c98e3e|
|S11|/home/nhomtote/robot_ws/AGV_PROGRESS_2026-10-06.md|BNO UART16/17, OLED/battery, lịch sử tích hợp|5113076049f46ed4f90b0257333def920c86e98597df04c0ab63fd95c723670d|
|S12|/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/oled_battery.yaml|INA2190x41; pin3S; ước lượng dung lượng|21e97eedd1d12e0d2881038d45f77fbf6c983023a13214e71842d56b8688b61f|
|S13|/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/robot_config.h|Candidate siêu âm khác firmware trên đĩa|feaea013f0e5db12ef96839ba1eadb482085b853f163d05f38c113799a948aae|
|S14|/home/nhomtote/robot_ws/logs/web_rviz_dual_20261025/CHECKPOINT.md|Mode WEB/RVIZ, gate Goal/InitialPose và log lịch sử|028479f19eb250d7fcde10ac2dc94fb8ab3f2dc3e6c34d2985f834dcf0f9f071|
|S15|/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/slam_tuned.yaml|SLAM Toolbox/Ceres/profile mapping tuned từ launcher|7379a788e7983cdad06266373e94ea36809ee393088ca9fa4bac1c469b682bdc|
|S16|/home/nhomtote/robot_ws/maps/totet_20261010_102243.yaml|Map đã được ghép với lịch sử GoalSUCCESS|be5ce56df18a8f51b77075f316181d576f3d1a9a4b9432c519a3e6bdf61d2e03|
|S17|/home/nhomtote/robot_ws/maps/final_navigation/totet_ekf_test_20261023_081441.yaml|Map23/10, không thay cho map10/10|89d01cec6f67887cd0513b392cd86b1bcfe0141535c6125bb862afee6451288c|
|S18|/home/nhomtote/robot_ws/logs/nav2_restore_old_map_20261024/CHECKPOINT.md|Ghép lịch sử map_server với BT11/10|266b655b8a467b7355fcf90bb29908ec8b8fcaa409aba00be55f858f83227b2e|
|S19|/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_final_recovery/historical/bt_navigator_33786_1791725627092.log|Raw log Goal succeeded11/10|a0079828dd50d93f3914376ffdeeb7ecd95bc4c4dceb71b53be4ff4a49b139a7|
|S20|/home/nhomtote/robot_ws/logs/rviz_session_zero_20261024/CHECKPOINT.md|MUX ZERO và command deadman250ms|310cb27fabd1e36c6624ed827c8d8f7f83657cd52c28e534a22a0a09e4340d41|
|S21|/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/totet_nav_direct.xml|BT replanning1Hz, không có RecoveryNode|8d0cf58f86ce24f24ef01a96d935c447591119caae816827db470e54d8aa9dfb|
|S22|/home/nhomtote/robot_ws/logs/nav2_follow_path_abort_20261024/CHECKPOINT.md|FAILED_TO_MAKE_PROGRESS105, quyền chặn motor|110097e8f75a857b0c9f0b8aa16e5ec6000ca7b267a5ef80390ee59a5a14e3f4|
|S23|/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/FINAL_REVIEW_TABLE.md|Phân đoạn quãng đường, giới hạn đồng bộ, lịch sử superseded|cb045db7546067ce2a5991a594446c2c1065ef160d5c7e2dcd27c4e1fcbf8350|
|S24|/home/nhomtote/robot_ws/logs/nav2_odom_acceptance_20261024/CHECKPOINT.md|Góc thực xấp xỉ, EKF/gyro/wheel;6evidenceVALID|ce8a130ef953994e782ecf8b6ab5bf8459ea6943c2292107ba7ee3439e34859a|
|S25|/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/space_stop/CHECKPOINT.md|Video/bag STOP và telemetry73/313ms|387d9b88b44fb0b0e47df018275b2c53a642ed7f3ec6259a9cf931e9cd26c1e6|
|S26|/home/nhomtote/robot_ws/logs/totet_ai_classroom_20261026/benchmark_v1/summary.json|50scenario AI V1 và A*tracker|3a373735f55c87962566ce86d867872225ce4b06dacf22f5e3a384ff83aa8934|
|S27|/home/nhomtote/robot_ws/totet_nav_ai_v1/checkpoints/classroom_reward_v2/20261025T173447_218112Z/validation_390000_20261025T174638_548360Z.json|V2validation390k|10e2acc2b772612715dd61df6c78f47e61c1209ca95b97b2285ec7fdc2dcca1b|
|S28|/home/nhomtote/robot_ws/totet_nav_ai_v1/checkpoints/classroom_reward_v2/20261025T173447_218112Z/validation_340000_20261025T173644_495516Z.json|V2validation340k|492716dd19ed30fe81853517c1d6566f53dd8506bfda306815ac17e1b7b7ddb3|
|S29|/home/nhomtote/robot_ws/src/pi_esp32_bridge/launch/nav2_conservative.launch.py|Remap Goal và vận tốc qua gate/MUX|391a4fae64592ff930b6404bb60f7ec1394995a9fc241d06a8ce50c1b7ac1a92|
|S30|/home/nhomtote/robot_ws/logs/web_rviz_dual_20261025/historical_bt_navigator_73634_1792865439547.log|Raw log Goal succeeded24/10UTC|d5add4068edf7da3d9874685e45b817869e68cf6518d2d52ca849f76cf3b8a07|
|S31|/home/nhomtote/robot_ws/logs/nav2_functional_stop_policy_20261024/CHECKPOINT.md|Chính sách STOPchức năng0,10m/s; bản cập nhật triển khai|9ed376f15c3d61482f19e39f37f988e1b9c43f5a30cf2846474cb0ac94cc34f1|
|S32|/home/nhomtote/robot_ws/logs/web_rviz_dual_20261025/ros_baseline.json|Snapshot node/topic/tham số trước dualdeploy|ec364964c5a343dd92bc8d67fc47dd4e9a7545beee0c6168f011589db6e5e579|
|S33|/home/nhomtote/robot_ws/src/pi_esp32_bridge/pi_esp32_bridge/protocol.py|Cấu trúc R1 và parser|e0ad45221a4c7c46cf94243e138b7391b75dd86067cb6690cac5fbe7e623833b|
|S34|/home/nhomtote/esp32_robot/bno055_uart.h|UART BNO, IMUPLUS và đơn vị gyro|c672423025b0182d1635285f8c3c646462041f0effa659d93c58c8e30b73d170|
|S35|/home/nhomtote/robot_ws/src/pi_esp32_bridge/tools/oled_status.py|OLED bus/address|979eafce52f6c62c2c2ebe7f0ba47f6951db3003009f714523d4658c05494e65|
|S36|/home/nhomtote/robot_ws/logs/post_reboot_validation/20261009_110958/final_snapshot.txt|Snapshot ROS ngày09/10, trước điều chỉnh TFyaw vềπ|7f37eed231c04dbed8a6e15e999ca20a5445282a5b646d22da71a388ec3813aa|
|S37|/home/nhomtote/robot_ws/logs/manual_policy_20261019/input_smooth_024631Z/CHECKPOINT.md|Keyboard ZERO và giữ quyền; heartbeat tách vòng đọc|c9106006d7731a3488f632cf1dd64391c26a6ec71f799401a823d7cf997759a3|
|S38|/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/laser_filter_mapping.yaml|Bộ lọc /scan thành /scan_filtered cho SLAM|534d5bb001c699255b741ec431a5dd7ff05287d12e8d0cf30d77a7a1a9222828|
|S39|/home/nhomtote/robot_ws/reports/robot_di_dong_20261026/roster_verified.json|Đối chiếu nhóm6/MSSV từ bảng lớp Google Sheets, tênThủy được operator xác nhận|84c77d449c2a873d7798a6bd1930b7ffa943080b5a51b4a322b37da7b54ddade|

## Đoạn source đối chiếu theo số dòng

### S1: /home/nhomtote/robot_ws/src/pi_esp32_bridge/config/robot.yaml
```text
4:     baudrate: 115200
7:     wheel_radius: 0.034
8:     wheel_separation: 0.218
9:     cpr_left: 747.8
10:     cpr_right: 749.2
11:     left_sign: 1
12:     right_sign: -1
38:     baudrate: 115200
41:     wheel_radius: 0.034
42:     wheel_separation: 0.218
43:     cpr_left: 747.8
44:     cpr_right: 749.2
45:     left_sign: 1
46:     right_sign: -1
58:     serial_baudrate: 460800
```

### S2: /home/nhomtote/robot_ws/src/pi_esp32_bridge/config/nav2_conservative.yaml
```text
31:     controller_frequency: 10.0
46:       xy_goal_tolerance: 0.10
47:       yaw_goal_tolerance: 0.70
53:       max_vel_x: 0.10
55:       max_vel_theta: 0.30
72:       xy_goal_tolerance: 0.10
76:       critics: [RotateToGoal, Oscillation, BaseObstacle, GoalAlign, PathAlign, PathDist, GoalDist]
77:       BaseObstacle.scale: 0.02
92:       update_frequency: 5.0
93:       publish_frequency: 2.0
101:       footprint: "[[0.07, 0.13], [0.07, -0.13], [-0.07, -0.13], [-0.07, 0.13]]"
102:       footprint_padding: 0.02
121:         inflation_radius: 0.15
129:       update_frequency: 1.0
130:       publish_frequency: 1.0
135:       footprint: "[[0.07, 0.13], [0.07, -0.13], [-0.07, -0.13], [-0.07, 0.13]]"
136:       footprint_padding: 0.02
159:         inflation_radius: 0.15
166:     expected_planner_frequency: 5.0
171:       use_astar: false
189:     local_footprint_topic: local_costmap/published_footprint
190:     global_footprint_topic: global_costmap/published_footprint
191:     cycle_frequency: 10.0
230:     smoothing_frequency: 20.0
```

### S3: /home/nhomtote/esp32_robot/robot_config.h
```text
8: #define ROBOT_ENABLE_ULTRASONIC 0
15: constexpr int BNO055_RX_PIN = 16;  // BNO SDA/TX -> ESP RX
16: constexpr int BNO055_TX_PIN = 17;  // BNO SCL/RX <- ESP TX
21: constexpr float LEFT_COUNTS_PER_REV = 747.8f;
22: constexpr float RIGHT_COUNTS_PER_REV = 749.2f;
34: constexpr int PWM_MAX_MAPPING = 140;
35: constexpr uint32_t PWM_FREQUENCY_HZ = 1000;
37: constexpr float MAPPING_MAX_LINEAR_MPS = 0.10f;
38: constexpr float MAPPING_MAX_ANGULAR_RADPS = 0.30f;
41: constexpr int RIGHT_PWM_PIN = 25;
42: constexpr int RIGHT_IN1_PIN = 26;
43: constexpr int RIGHT_IN2_PIN = 27;
44: constexpr int LEFT_PWM_PIN = 14;
45: constexpr int LEFT_IN1_PIN = 18;
46: constexpr int LEFT_IN2_PIN = 19;
49: constexpr int LEFT_ENCODER_A_PIN = 34;
50: constexpr int LEFT_ENCODER_B_PIN = 35;
51: constexpr int RIGHT_ENCODER_A_PIN = 32;
52: constexpr int RIGHT_ENCODER_B_PIN = 33;
67: constexpr int ULTRASONIC_LEFT_TRIG_PIN = -1;
68: constexpr int ULTRASONIC_LEFT_ECHO_PIN = 36;
69: constexpr int ULTRASONIC_CENTER_TRIG_PIN = 23;
70: constexpr int ULTRASONIC_CENTER_ECHO_PIN = 39;
71: constexpr int ULTRASONIC_RIGHT_TRIG_PIN = -1;
72: constexpr int ULTRASONIC_RIGHT_ECHO_PIN = -1;
74: constexpr unsigned long COMMAND_TIMEOUT_MS = 500;
78: constexpr unsigned long ULTRASONIC_TIMEOUT_US = 25000;
```

### S4: /home/nhomtote/esp32_robot/esp32_robot.ino
```text
31: int appliedLeftPwm = 0;
141:   appliedLeftPwm = 0;
149: int pidOutput(float targetRpm, float actualRpm, float dt, float& integral,
171: int mappingPwmForWheel(float normalizedWheel) {
181: void updateMotorControl(unsigned long nowMs) {
217:   appliedLeftPwm = mappingPwmForWheel(leftNormalized);
218:   appliedRightPwm = mappingPwmForWheel(rightNormalized);
410:   attachInterrupt(digitalPinToInterrupt(LEFT_ENCODER_A_PIN), leftEncoderIsr, CHANGE);
411:   attachInterrupt(digitalPinToInterrupt(RIGHT_ENCODER_A_PIN), rightEncoderIsr, CHANGE);
```

### S5: /home/nhomtote/robot_ws/src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py
```text
35: def integrate_diff_drive(x, y, theta, distance_left, distance_right,
39:     delta_theta = (distance_right - distance_left) / wheel_separation
40:     heading_midpoint = theta + delta_theta / 2.0
41:     x += distance * math.cos(heading_midpoint)
42:     y += distance * math.sin(heading_midpoint)
515:         distance_left = delta_left / self.cpr_left * circumference
516:         distance_right = delta_right / self.cpr_right * circumference
```

### S7: /home/nhomtote/robot_ws/src/pi_esp32_bridge/config/ekf_wheel_imu_promoted.yaml
```text
4:     frequency: 20.0
5:     sensor_timeout: 0.25
8:     publish_tf: true
18:     odom0: /odom
19:     odom0_config: [false, false, false, false, false, false,
22:     odom0_queue_size: 5
23:     odom0_differential: false
24:     odom0_relative: false
25:     imu0: /imu/gyro_ekf
26:     imu0_config: [false, false, false, false, false, false,
29:     imu0_queue_size: 5
30:     imu0_differential: false
31:     imu0_relative: false
32:     imu0_remove_gravitational_acceleration: false
```

### S9: /home/nhomtote/robot_ws/start_mapping_tmux.sh
```text
118:         echo " BRIDGE TF: OFF (publish_odom_tf=false)"
295: echo 'BRIDGE /odom: ON'; echo 'BRIDGE publish_odom_tf: $BRIDGE_PUBLISH_TF'; \
319: esp32_port:=$ESP32_PORT publish_odom_tf:=$BRIDGE_PUBLISH_TF \
379:         if ! ros2 param get /cmd_vel_usb publish_odom_tf 2>/dev/null | \
381:             echo "[ERROR] Bridge publish_odom_tf is not false. STOP before SLAM."
430: --x 0 --y 0 --z 0.15 --roll 0 --pitch 0 --yaw 3.141592653589793 \
```

### S29: /home/nhomtote/robot_ws/src/pi_esp32_bridge/launch/nav2_conservative.launch.py
```text
64:             name='controller_server', remappings=[('cmd_vel', 'cmd_vel_nav')],
77:             name='behavior_server', remappings=[('cmd_vel', 'cmd_vel_nav')],
84:             remappings=[('goal_pose','/navigation/rviz_goal_admitted')], **common,
89:             remappings=[('cmd_vel', 'cmd_vel_nav'),
90:                         ('cmd_vel_smoothed', command_output)],
```

### S19: /home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_final_recovery/historical/bt_navigator_33786_1791725627092.log
```text
14: [INFO] [1791726053.376191196] [bt_navigator]: Goal succeeded
16: [INFO] [1791726942.337314196] [bt_navigator]: Goal succeeded
```

### S30: /home/nhomtote/robot_ws/logs/web_rviz_dual_20261025/historical_bt_navigator_73634_1792865439547.log
```text
14: [INFO] [1792868860.562636978] [bt_navigator]: Goal succeeded
16: [INFO] [1792868874.354828015] [bt_navigator]: Goal succeeded
21: [INFO] [1792868922.558663161] [bt_navigator]: Goal succeeded
```

## Phân loại dữ liệu
| Đại lượng | Giá trị | Nhãn | Giới hạn |
|---|---|---|---|
|CPRx2|747,8 /749,2|THỰC ĐO được hồ sơ/operator xác nhận|10vòng; không suy độ chính xác tuyệt đối|
|r /s|0,034 /0,218m|CẤU HÌNH và dữ liệu hình học đã chốt|Chưa có phiếu đo gốc trong tập nguồn|
|Footprint|X±0,07;Y±0,13m|CẤU HÌNH|Không phải bao ngoài đo thực|
|LiDAR150mm so sàn|0,15m|Xác nhận operator|Không tự đồng nhất TFz so base_link|
|GA25|12V;35,5:1;11xung;170/131rpm;21mm|CATALOGUE qua operator|Ảnh gốc chưa định vị; mô-men chưa xác minh|
|Khối lượng bảng1–5kg|m=1,2,3,4,5kg|GIẢ ĐỊNH|Không dùng làm khối lượng TOTET|
|Crr;η;K|0,02;0,70;1,5|GIẢ ĐỊNH|Chỉ bảng độ nhạy mô-men|
|rpm28,086;count-distance|Từr/CPR|TÍNH TOÁN|Không là phép đo tốc độ|
|58/65cm;46/52cm|Hai lượt khác nhau|THỰC ĐO operator|Tổng hành trình; không phải quãng phanh|
|Góc≈90°|Mốc ngoài ROS|THỰC ĐO xấp xỉ/quan sát|Không biết độ phân giải|
|73/313ms|ZERO→PWM0/odom0|LOG TELEMETRY|Không phải latency bàn phím hay phanh vật lý|
|39/50;11/50AI|Frozen classroom|MÔ PHỎNG|Không là Nav2thật|

## Bảng mâu thuẫn và quyết định
| Nguồn cũ/khác | Source/evidence chọn | Quyết định |
|---|---|---|
|SLAMonline_async.yaml .5s/.10rad|Launcherpromoted dùngslam_tuned.yaml .2s/.05rad,/scan_filtered|Chọntuned, giữbaselinecũlàlịch sử|
|URDF bánhY±0,070|robot.yaml s=0,218|Dùngs=0,218; URDFghi placeholder|
|robot.launch mặc định laserz/yaw0|Launcher mapping/nav: z0,15 yawπ|Giữlauncher, không thay hướng thân|
|Chú thích EKF experimental-only|Launcherpromoted +checkpointdual|EKF được dùng ởcore tái sử dụng; không bậtBridgeTFtrùng|
|Header max0,60m/s /5rad/s|Mapping/Nav2 .10/.30|Không lấytrầnheader làmvận tốcNav2|
|Có hàmPID|updateMotorControl gọi mappingPwmForWheel|Không ghi điều khiển kínPIDđangchạy|
|Siêu âm candidateenable1/pin13,21,22|Firmwarediskenable0/pinkhác|GiữUNKNOWNflash/wiring; hai bảng riêng|
|Map23/10lớn hơn|Mapserver/BT11/10ghépmap10/10|Không dùngmapmới làmminh chứngGoal cũ|
|MDSTOPcũyêucầu số phanh|PolicyfunctionalSTOPđãdeploy|Ghi thayđổi policy, không bịa0ms/0cm|
|MDodomPARTIALcũ|Operatorxấp xỉ90°/checkpointchốt|VALIDcho reviewgiám sát; metricchính xác vẫn thiếu|
|Snapshot25/10READY|GETread-onlylúcviết ros_ready=false/Navinactive|READYlà lịch sử; không tự khởi động hệ thống|

## Còn thiếu để chốt bản nộp
- MSSV ba thành viên đã đối chiếu theoS39; phiếu rubric/mẫu bìa chính thức chưa có.
- Ảnh catalogue GA25 gốc, định nghĩa0,6kg/3,3kg và mô-men đúng đơn vị.
- Khối lượng/trọng tâm, hình bao đầy đủ, ảnh trên xuống có nhãn module.
- Ảnh wiring thật, mức điện áp encoder/ECHO và mạch chuyển mức; identitybinaryfirmware đangflash.
- Ảnh RViz đúng phiên Goal nếu muốn minh họa; không thay bằng fixture.
- Không yêu cầu chạy/đo lại trong lượt này. Báo cáo đã dùng dữ liệu có sẵn và đánh dấu giới hạn.

## Tài liệu tham khảo ngoài dự án
- [R1] Foote, T.; Purvis, M. REP103: Standard Units of Measure and Coordinate Conventions. https://raw.githubusercontent.com/ros-infrastructure/rep/master/rep-0103.rst — truy cập26/10/2026UTC+7; sourcechính thức, không dùng thông sốtutorial thayYAML.
- [R2] Meeussen, W. REP105: Coordinate Frames for Mobile Platforms. https://raw.githubusercontent.com/ros-infrastructure/rep/master/rep-0105.rst — truy cập26/10/2026UTC+7; sourcechính thức, không dùng thông sốtutorial thayYAML.
- [R3] ROS Navigation. NavfnPlanner, nhánh Jazzy, README chính thức. https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_navfn_planner/README.md — truy cập26/10/2026UTC+7; sourcechính thức, không dùng thông sốtutorial thayYAML.
- [R4] ROS Navigation. DWB Controller, nhánh Jazzy, README chính thức. https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_dwb_controller/README.md — truy cập26/10/2026UTC+7; sourcechính thức, không dùng thông sốtutorial thayYAML.
- [R5] robot_localization. State Estimation Nodes, tài liệu source chính thức. https://raw.githubusercontent.com/cra-ros-pkg/robot_localization/ros2/doc/state_estimation_nodes.rst — truy cập26/10/2026UTC+7; sourcechính thức, không dùng thông sốtutorial thayYAML.
- [R6] Macenski, S.; Jambrecic, I. SLAM Toolbox: SLAM for the dynamic world. JOSS6(61),2783,2021; README dự án. https://raw.githubusercontent.com/SteveMacenski/slam_toolbox/ros2/README.md — truy cập26/10/2026UTC+7; sourcechính thức, không dùng thông sốtutorial thayYAML.