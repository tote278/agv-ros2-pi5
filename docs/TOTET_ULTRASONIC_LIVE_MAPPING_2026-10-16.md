# TOTET — mapping tĩnh và ultrasonic LIVE, 16/10/2026

Checkpoint: 2026-10-16T20:37:49.219755+07:00. **RUNTIME_VALIDATED_STATIONARY / MOTION_NO_GO**.
Motor OFF theo xác nhận thường trực của operator; không tuyên bố có phép đo
nguồn motor độc lập. Không ARM, cấp approval, flash, audit encoder/power/AI,
rerun tests/build hoặc sửa source production. CENTER đã chỉnh hướng xuống theo
operator; chỉnh góc không tự chứng minh coverage vật thấp.

## Runtime thực

Mapping **PASS**: `agv-map-ekf`, `ekf_promoted`; map/scan_filtered/odom/IMU/TF thật.
Bridge **11931** duy nhất USB0, MUX **10248** sole `/cmd_vel`, EKF **12334**,
LiDAR **12560** duy nhất USB1, SLAM **13349**. API6630/OLED hiện hữu được giữ.
Bridge prefix là `logs/ultrasonic_blocker_20261016/install/pi_esp32_bridge`;
MUX prefix `logs/command_arbiter_runtime_20261016/install/totet_command_arbiter`.
`require_command_arbiter=true`, `publish_odom_tf=false`; EKF giữ odom→base_link,
SLAM map→odom, laser static TF giữ nguyên. Graph có một SLAM process/node;
2 endpoint `/tf` của chính SLAM không được gọi là 2 stack. Không Bridge `/tf`.
Không Nav2/AMCL/teleop tự chạy; cấu hình motion disabled, MUX armed=false.

Tái sử dụng launcher migrate trong copy evidence. Chỉ pin overlay mới đã build,
chặn startup khi session tồn tại và thêm kill-after cho passive ROS CLI probes.
Không chạy final preflight chứa encoder theo scope; không biến bước bỏ qua thành
PASS và không in motion-ready. Không thay launcher/helpers production. Trước
Bridge đã xác nhận sole MUX publisher; không tạo giai đoạn 2 output publishers.

## Dữ liệu thật và STOP

Cửa sổ steady20s: ultrasonic topic khoảng20Hz (publish TEL; không khẳng định
mỗi message là phép đo mới), mỗi topic1publisher `/cmd_vel_usb`, 99guard RPC.
Cả ba kênh99/99VALID, tuổi phép đo tối đa0.245s. Odom/EKF~20Hz,
scan/scan_filtered~10Hz; map11messages. Cửa sổ tiếp65s:320guard,
LEFT/CENTER/RIGHT đều320/320VALID, tuổi đo tối đa0.250s. Không coi đây là
commissioning hay phép thử coverage có vật chuẩn.

Snapshot Web cuối, tuổi đã cộng RPC cache:

| Kênh | cm | State | Tuổi s |
|---|---:|---|---:|
| LEFT | 43.7 | VALID | 0.26 |
| CENTER | 47.1 | VALID | 0.39 |
| RIGHT | 63.0 | VALID | 0.325 |

R1 hiện hoạt động; STOP ACK sau send~18.94ms, pending=false,
stationary_verified=true. Một **BAD_FRAME seq0 lúc startup** được giữ trong
log; error_count=1 không tăng trong20s+65s. Không thấy TOO_LONG mới trong những
cửa sổ này; không kết luận cold UART đã chữa tận gốc. Không reset/làm sạch lỗi
để báo PASS. Bridge/MUX PASS ở mức transport tĩnh, chưa motion acceptance.
Observer không có publisher command; không ghi nhận nonzero, MUX last_outputzero.

## Blocker chính xác

Guard blocked/latched=true, hardware_verified=false; commissioned và
motion_authorized=false. Ba approval paths đã cấu hình nhưng key/commissioning/
motion files đều NOT_PROVISIONED. Không tạo key/cert, không gọi acknowledge,
commission hoặc authorize_motion. Authorization reason còn UART_ERR: BAD_FRAME
lịch sử; không nhầm đó là lỗi UART đang lặp. GPIO không có status riêng, không
kết luận hỏng từ commissioning pending. Measurement release diagnostic ready
không cấp motion và không gỡ latch.

## Phép thử CENTER cần operator, motor OFF

Sẵn sàng nhận dữ liệu thật. Đặt vật thấp đủ rộng ở hành lang giữa, cách mặt
CENTER khoảng30cm; báo chiều cao vật, khoảng cách đo tay và khi đã đặt. Không
chạm robot, không ARM/lái. Quan sát số đo/source_state/measurement age trước,
khi có vật và sau lấy vật ra; giữ pose/mounting của boot hiện tại. Tiếp theo chỉ
bổ sung rìa coverage/low-beam và release còn thiếu, tái dùng proof12–15Oct hợp lệ.
Không coi -1/TIMEOUT/INVALID/STALE là khoảng cách an toàn; không dùng mock.

Đã mở capture cửa sổ65s sau câu hỏi operator, nhưng chưa nhận xác nhận đặt vật
và chiều cao/khoảng cách: **LOW_OBJECT_COVERAGE_NOT_TESTED**. Không gắn nhãn các
khoảng cách tự biến thiên là phản hồi vật chuẩn. Phép thử này không tự cấp quyền
motion; firmware/context/provenance và operator approvals vẫn phải hoàn tất.

Evidence: `logs/ultrasonic_live_20261016/` chứa launcher provenance, source SHA
unchanged, process/graph/USB owners, samples.jsonl, steady/ và
center_trial_window/, guard/raw/STOP/UART, logs tmux và progress.json.
Stack giữ chạy để operator thử tĩnh; không đổi firmware/config/maps hoặc lưu đè map.
Rollback startup chỉ khi cần: theo owner snapshots, dừng đúng những owner vừa
khởi động với motor OFF/ARM=false và zero/STOP ACK; không tạo legacy producer cạnh
MUX, không xóa evidence/key/maps hay tự restore receipt motion.
