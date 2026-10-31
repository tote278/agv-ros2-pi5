# Rollback riêng bản NAV2 này — CHƯA THỰC HIỆN

Trước thao tác: operator MOTOR OFF, fresh STOP/ACK, disarmed, không owner/lease/Goal; resolve PID tại thời điểm thực hiện, không dùng PID trong checkpoint làm hằng số.

1. Dừng riêng `agv-nav:4` lifecycle helper và `agv-nav:3` Nav2 launch, chờ Nav2 nodes kết thúc. Không dừng `agv-core`/LiDAR/EKF/TF, không tạo SLAM chồng Nav2.
2. Dừng riêng `agv-mobile-api.service`, Bridge pane `agv-core:1`, MUX+adapter launch trong `agv-command:0`; chờ đúng USB0 owner/ROS owners rời graph. Không mở serial song song, không kill toàn tmux core.
3. Dùng `before_sha.json`, kiểm tra từng `backup/<relative path>` đúng SHA; kiểm tra file hiện hành so với `after_sha.json` trước restore. Chỉ restore các file nằm trong `diff_summary.json`, không toàn workspace và không restore map PGM/YAML. `config/final_map_path.txt` trước/sau đều map10/10 nên không cần restore.
4. Khởi động một MUX+adapter với overlay trước task `logs/mit_web_authority_20261020/recovery_fix/install/setup.bash`, cùng operator_key_path hiện hữu. Khởi động một Bridge với overlay trước task `logs/mit_web_authority_20261020/install/setup.bash`, launch `usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY`. Dùng các pane cũ sau khi chủ cũ đã thoát; không new-session duplicate.
5. Start API cùng service owner. Kiểm tra fresh core/R1, ACK/PWM00/STOP, /cmd_vel soleMUX+Bridge, /command/control soleAPI. Tất cả authority cũ vô hiệu sau reload; không reuse receipt. Giữ disarmed.
6. Core được giữ nguyên nhưng Nav2 đã tắt. Không tự khởi động Mapping/Nav2 để che lỗi rollback. Nếu cần Mapping, dùng launch SLAM hiện hữu vào pane9 sau khi xác nhận Nav2/AMCL/map_server đã OFF, không reset EKF/LiDAR/geometry. Tên `agv-core` chỉ là session core giữ lại.

Không rollback các fix V3.2/WEB/keyboard/UART trước task; backup của task này đã bao gồm chúng. Rollback không flash firmware/đổi key/map hoặc cấp motion.
