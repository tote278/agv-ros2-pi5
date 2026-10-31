# Rollback riêng speed020 — NOT EXECUTED

Backup trước task: `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/speed020_completion_073550Z/backup/<relative path>`; danh sách đúng12file `changed_files.json`, SHA trước/sau `before_sha.json`/`after_sha.json`. Baseline trước task đã bao gồm NAV2/V3.2/keyboard/UART fixes.

1. Operator MOTOR OFF, disarmed/noowner/noGoal/PWM00. Resolve PID hiện tại. Dùng one_stop_handshake.py hiện hữu qua MUX, yêu cầu ACK currentUART≤5sec; thiếuproof không reload.
2. Stop riêng agv-mobile-api.service; Ctrl+C đúng Bridge pane agv-core:1 và MUX+adapter launch agv-command:0. Chờ oldowners exit và USB0 rảnh. Không kill Nav2/AMCL/EKF/LiDAR hoặc cả tmux.
3. Kiểm tra currentfiles so với afterSHA; nếu khác thì dừng để giữ thay đổi mới. Restore CHỈ12file trong changed_files.json từ backup và kiểm tra beforeSHA. Không restore toànworkspace/maps/keys/config calibration. Không restore14file backup toàn bộ vì có file không đổi.
4. Start một MUX+adapter bằng overlay cũ `logs/mit_web_authority_20261020/nav2_completion/install/setup.bash` trong paneagv-command:0, `ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key`. Source agv_env trước overlay.
5. Start một Bridge cùng overlay nav2_completion trong paneagv-core:1: `ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY`. API cùng service. USB1/LiDAR/EKF/Nav2 giữ nguyên.
6. Nếu trước rollback từng có validNAV020 config active, KHÔNG giữ .20 cho profilecũ: trong disarmed/noowner set FollowPath.max_vel_x/.max_speed_xy về .10 và velocity_smoother.max_velocity [ .10,0.,.30 ], đọc lại bắtbuộcPASS. Hiện chưa kích hoạt .20 nên runtime đang .10. Không đổiaccel/decel/angular/reverse.
7. FreshACK/core/solecmdvel+commandcontrol/noduplicate/outputZERO/preflight. Receipt cũ vôhiệu saureload; không reuse/ARM. Dừng nếuUARTfault/handshakefail, không reset latch/flash.

MITrollback: dùng AIA V3.2 nguyênvẹn trong releases/v3_2 thay V3.3 trên thiết bị; không xóa artifacts. Không đưa operator secret/PIN vàoAIA.

BT additive rollback: sau khi API đãrestorebảntrướctask (khôngdùngnewtree) vàkhôngactiveGoal, kiểmtraSHAfile src/pi_esp32_bridge/config/totet_nav_wait_recovery.xml theoafter_sha.json rồi chuyểnfile mới sang thưmụclogrollback đểbảotoàn, khôngxóacâygốc totet_nav_direct.xml. new_production_files.json liệtkêfilemới; khôngrestorefilekhôngcóbackup.
