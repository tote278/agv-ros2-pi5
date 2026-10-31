# UART autostart / odom — 2026-10-11

## Kết luận nghiệm thu

- **STARTUP UART + ODOM + IMU TRÊN PI: PASS.**
- **BOUNDED RECOVERY TRÊN PI: PASS**, gồm Bridge thoát sớm và startup không có
  mẫu ROS đến hết timeout. Lần 2 nhận dữ liệu thật, không dùng mock để báo READY.
- **NGUYÊN NHÂN CHÍNH XÁC CỦA COLD-BOOT UART GARBAGE: CHƯA XÁC ĐỊNH.** Không có
  raw-byte capture ở lần lỗi cũ; chưa tái hiện sau một cold boot mới.
- **HẾT LỖI SAU MỌI LẦN BẬT NGUỒN: CHƯA ĐƯỢC CHỨNG MINH.** Không tự reboot Pi.
  Cần operator nghiệm thu lần bật nguồn tiếp theo; không cần đọc pyserial tay.
- Full startup LiDAR/AMCL/Nav2 trong phiên này: **NOT TESTED**; đã kiểm chứng
  pha UART và hai topic gate bằng `start_nav2_tmux.sh --uart-check` trên Pi.

Đã sửa điểm thiếu trong startup: trước đây chỉ chờ `/odom` rồi hủy cả phiên;
không có vòng phục hồi serial/Bridge khi UART chưa đồng bộ. Nay tự phục hồi có
giới hạn, nhưng không đổi baudrate hoặc coi dữ liệu lỗi là telemetry hợp lệ.

## 1. Bằng chứng và phân lớp nguyên nhân

Đã đọc `start_nav2_tmux.sh`, `cmd_vel_uart.py`, `cmd_vel_usb.py`, USB launch,
protocol/IMU receiver và log `logs/nav_startup/` ngày 10–11/10.

Log 11:47:32 UTC: Bridge PID 19633 mở `/dev/ttyUSB0 @ 115200`; từ
11:47:34 đến 11:47:49 lặp `Discarding oversized unterminated UART input`.
`poll_serial()` chỉ phát thông báo này khi buffer >4096 byte và không có LF.
Vì vậy dữ liệu bị loại **trước** `handle_serial_line()` / checksum decoder R1,
không phải do parser TEL đòi sai field count hoặc do odometry/EKF/Nav2.

Launch đang chạy executable `cmd_vel_usb`, subclass dùng codec R1 thực sự;
không nhầm parser legacy `TEL,` của lớp cha. `decode_frame()` vẫn xác minh
checksum trước khi chấp nhận TEL/IMU. Không sửa codec, threshold hoặc sensor.
Operator từng mở pyserial rồi nhận R1 TEL/IMU khoảng 20 Hz. Mở/đóng cổng còn
thực hiện cấu hình tty/control transfer, không chỉ đọc byte; hiện chưa đủ dữ
liệu để phân biệt nguyên nhân cấp USB, modem-line/ESP boot state hay framing
của lần cold boot. Không kết luận baudrate/hardware hỏng dựa vào suy đoán.

Phiên này mở Bridge nguyên bản trước sửa cũng nhận `/odom` và IMU thật. Không
có duplicate Bridge/serial reader ban đầu; `/dev/serial/by-id/` xác định CP2102
ESP32 là ttyUSB0, CP2102N LiDAR là ttyUSB1. Giữ nguyên cách chọn USB physical
path trong script. Một ERR BAD_FRAME xuất hiện ở lần mở đầu, sau đó telemetry
vẫn hoạt động; không dùng một ERR này để kết luận nguyên nhân lỗi cũ.

Kernel `6.8.0-1065-raspi` có một log 12:07:15 UTC:
`cp210x ttyUSB0: failed set request 0x12 status: -110`. Request 0x12 là PURGE
trong [source Linux 6.8 CP210x](https://github.com/torvalds/linux/blob/v6.8/drivers/usb/serial/cp210x.c),
được dùng trong close để xóa queue; -110 là timeout. Log xảy ra lúc đóng Bridge
chẩn đoán, **không phải** bằng chứng nó gây lỗi 07:11/07:19/11:47. Không có USB
disconnect/reconnect trong truy vấn kernel cùng khoảng thời gian. Không sửa
driver USB, network hoặc reset/rebind thiết bị.

## 2. Bản vá tối thiểu theo phạm vi UART/startup

### File đã sửa

1. `start_nav2_tmux.sh`: pane odom chạy supervisor thay cho launch trực tiếp;
   tối đa 3 attempts, mỗi attempt chờ dữ liệu tối đa 18 s. Chỉ tiếp tục các bước
   LiDAR/TF/Nav2 cũ sau READY và hai kiểm tra topic cũ. Có giới hạn ngoài 150 s
   và phát hiện pane chết. Thêm `--uart-check` để nghiệm thu đúng đường startup
   UART mà không bật LiDAR/AMCL/Nav2, không cần chọn map.
2. `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py`: mở pyserial với
   `exclusive=True`; bổ sung số byte/prefix hex 48 byte và dấu `$R1,` trong
   warning unterminated. Không thay đổi cách chia dòng, checksum, 4096-byte
   limit, baud 115200, DTR/RTS mặc định, encoder/odom math hay watchdog.

### File mới

- `tools/uart_startup_guard.py`: chỉ subscribe ROS, không mở serial và không
  tạo publisher/Action. Mỗi lần dùng launch USB Bridge hiện có trong process
  group riêng; Ctrl+C/TERM/HUP dọn group do mình sở hữu. SIGINT trước, TERM/KILL
  chỉ khi tiến trình do supervisor tạo không thoát; không dùng broad pkill.
- `src/pi_esp32_bridge/test/test_uart_startup.py`: regression không dùng cổng
  robot hoặc signal PID thật. Báo cáo này là file mới theo yêu cầu.

`fuser` xác định owner trước khi mở và sau khi dừng; không giết owner ngoài.
Supervisor có lock theo port; Bridge dùng exclusive pyserial. Exclusive là
advisory lock, không thay thế quy tắc không mở pyserial thủ công khi Bridge
đang chạy. Nếu group cũ còn process sống sau escalation, không retry. Chỉ mở
Bridge tiếp theo khi group do mình sở hữu đã dừng và port không còn owner.

READY yêu cầu mẫu Odometry/IMU thực có timestamp tăng, hợp lệ/fresh, ít nhất
1 s quan sát, tốc độ 15–25 Hz; mỗi topic có đúng một publisher cmd_vel_usb.
ESP32 safety phải STOP, RPM/PWM trái/phải bằng 0 và mới. Nonzero `/cmd_vel`
quan sát được trong startup bị coi là lỗi; supervisor không tự publish Twist.
Không dùng publisher count đơn thuần hoặc tên node để tuyên bố odom đã lên.

Mỗi attempt có `attempt_N.log`; `recovery.jsonl` ghi UTC/monotonic, PID launch,
start/fail/stop/ready, health reasons và phân loại bounded UART log tail 8 KB.
`ready.json` được ghi atomically. Hết thử/owner conflict trả failure; script
hủy startup, không bỏ qua safety gate hoặc tiếp tục Nav2 với odom mất.
Recovery là close/reopen launch/serial hiện có, không flash firmware, không
đổi baud, không dùng script pyserial thứ hai hay chế độ USB reset đặc biệt.

## 3. Kết quả kiểm thử thật trên Pi

| Bài kiểm tra | Kết quả / số liệu |
|---|---|
| UART-only startup lần đầu | PASS attempt 1; odom 19,998 Hz, IMU 20,393 Hz |
| Bridge thoát sớm có kiểm soát | PASS attempt 1 không mẫu; PID 25567 thoát sạch; attempt 2 lên thật |
| Timeout ROS có kiểm soát | PASS: suspend PID 29425 trước khi khởi tạo xong; 18,227 s không mẫu bị từ chối; dừng group 29406; attempt 2 group 29653 lên thật |
| Timeout recovery attempt 2 | odom 19,882 Hz, IMU 17,537 Hz ở cửa sổ startup; 21/19 mẫu; zero RX/checksum/I/O-error mentions trong log tail |
| Đo tiếp 10 s sau recovery trước đó | odom 20,044 Hz; IMU 19,412 Hz trên buffer 100 mẫu mỗi topic |
| Safety thực | ESP32 STOP; RPM L=0/R=0, PWM L=0/R=0; một publisher/topic |
| Supervisor thứ hai cùng port | REFUSED exit 2; không đổi owner, không tạo Bridge thứ hai |
| Dừng session diagnostic | Port được trả lại, không giữ diagnostic Bridge cũ |

Fault injection chỉ dừng/suspend **PID Bridge do bài thử sở hữu**, sau khi đối
chiếu PPID/process group/path executable. Không gửi command hoặc sửa dữ liệu.
Pause lúc constructor chưa hoàn tất khiến first-attempt log có context-invalid
khi nhận SIGINT/CONT; đây là artifact do kiểm thử, không phải lỗi sản xuất mới
để retune IMU. Không coi các bài injection là đã tái hiện UART garbage sau
cold boot. Timeout vẫn thất bại dù có tên process hoặc cổng serial đã mở.

Evidence thực:

- `logs/nav_startup/uart_20261011_120845_AKjhdP/`: warm startup.
- `logs/nav_startup/uart_20261011_121035_QUTZLl/`: early-exit recovery.
- `logs/nav_startup/uart_20261011_121348_XIO7A3/`: startup với code/log tail mới.
- `logs/nav_startup/uart_20261011_121503_lHEGPP/`: actual no-sample timeout + recovery.
- `logs/nav_startup/uart_autostart_20261011_120332/`: backup, diff, lỗi gốc.

## 4. Build / regression / phần không thay đổi

- `bash -n start_nav2_tmux.sh`: PASS.
- Python compile UART/supervisor/tests: PASS.
- `colcon build --symlink-install --packages-select pi_esp32_bridge`: PASS;
  source `install/setup.bash` và chạy đúng package install trên Pi.
- Bridge/protocol/IMU/odometry/startup regression: **45 PASS**, gồm 24 test mới.
- Existing mobile regression: **167 PASS**, một warning Starlette/anyio cũ.
- Ba-attempt exhaustion, dữ liệu cũ/không hợp lệ, thiếu IMU, duplicate publisher,
  foreign owner, Ctrl+C, surviving child, raw noise/diagnostic và safety: PASS
  offline. Không coi các ca mock này là nghiệm thu hardware.

Không sửa ESP32 firmware, encoder/CPR/PWM, LiDAR/config/driver, AMCL, laser TF
yaw pi, Nav2 YAML/BT, mapping, EKF, Velocity Smoother, map hoặc Web/PIN/service.
Không chạy LiDAR/SLAM/AMCL/Nav2 trong bài thử; chỉ Bridge và subscriber health.
Không gửi Goal, Initial Pose, ARM hoặc `/cmd_vel` khác 0. Watchdog/destructor
Bridge có gửi STOP serial bằng 0 theo cơ chế cũ. Không reboot/ngắt nguồn Pi.

## 5. Khởi động về sau

Sau khi operator bật Pi, chạy như cũ; startup tự xử lý UART, không cần mở
pyserial tay:

```bash
cd /home/nhomtote/robot_ws
source ~/.bashrc
agv-nav
```

Chẩn đoán riêng UART khi cần, không khởi động navigation:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
AGV_NO_ATTACH=1 ./start_nav2_tmux.sh --uart-check
```

Dừng session kiểm tra trước normal startup: `tmux kill-session -t agv-uart-check`.
Chờ không còn owner của ttyUSB0; không chạy diagnostic Bridge song song Nav2.
Nếu ba lần đều fail, đọc đường log startup vừa in, `recovery.jsonl` và
`attempt_N.log` (prefix_hex nếu framing hỏng); robot giữ STOP, không gửi goal.

**Bước nghiệm thu còn thiếu:** operator thực hiện một lần bật nguồn/cold boot
được phê duyệt rồi chạy `agv-nav`. Xác nhận không phải dùng pyserial và lưu log
từ attempt đầu. Nếu vẫn fail, raw hex mới cho phép phân biệt framing/USB/ESP
boot-state; chưa có bằng chứng cho phép chỉnh firmware hoặc baudrate.

## 6. Backup, diff và rollback

Backup trước sửa:
`logs/nav_startup/uart_autostart_20261011_120332/backup/`.
Diff: `CHANGES.diff`; file mới: `NEW_FILES.diff` cùng thư mục evidence.

Chỉ rollback khi robot STOP và diagnostic/navigation Bridge đã dừng; không
kill process chưa rõ owner. Khôi phục đúng hai file rồi rebuild package:

```bash
cd /home/nhomtote/robot_ws
cp -p logs/nav_startup/uart_autostart_20261011_120332/backup/start_nav2_tmux.sh start_nav2_tmux.sh
cp -p logs/nav_startup/uart_autostart_20261011_120332/backup/src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py
source ./agv_env.sh
colcon build --symlink-install --packages-select pi_esp32_bridge
source install/setup.bash
```

Giữ supervisor/test/report/log để truy vết; sau khôi phục script cũ không gọi
supervisor nữa. Không xóa map hay build/install/log.
