# TOTE AGV — supervised autonomous short mapping probe

Ngày: 2026-10-10 UTC. **LIVE NOT RUN — safety gate refused current scan coverage.**

## Đã triển khai

Source mới: `/home/nhomtote/robot_ws/tools/short_mapping_probe.py`.
Không thay file core, firmware, calibration, EKF/SLAM/Nav2 tuning, teleop,
Control Center hoặc laser yaw đã sửa. Không restart bất kỳ subsystem nào.
Không làm lại calibration hoặc các bài motor/encoder/teleop đã PASS.

- Default `--mode dry-run`: **không tạo publisher /cmd_vel**. Trace ghi rõ
  requested command và published command; dry-run luôn published_v/w=0 và
  ros_published=false. Không thay pose thật bằng mock.
- `--mode live` cần `--operator-safe-confirmed`; Codex chỉ được dùng flag sau
  xác nhận mới robot trên sàn bằng, khoảng trống và người giám sát sẵn sàng
  ngắt nguồn motor. Đã hỏi xác nhận; chưa nhận tại thời điểm báo cáo.
- Script không Nav2, không exploration, không lùi, không khởi động bridge.
- Seed/tag cố định 1009; sequence **cố định**, không random movement:

| Phase | linear.x | angular.z | Pulse |
|---|---:|---:|---:|
| forward_1 | +0,04 m/s | 0 | 0,30 s |
| turn_left | 0 | +0,12 rad/s | 0,15 s |
| forward_2 | +0,04 m/s | 0 | 0,30 s |

Quan sát stationary 5 s; giữa xung STOP 3 s và kiểm chứng RPM/PWM, displacement
wheel/EKF/map trước cho phép xung sau. Không cố hoàn tất sequence khi gate lỗi.
Expected command distance mỗi pulse forward=0,012 m; đó **không phải** cam kết
quãng đường vật lý (mapping PWM floor đã chốt, không retune).

### Guard và giới hạn

- Validate envelope linear 0…0,08, |angular|≤0,18, duration≤0,7 s; không arc/lùi.
- 20 Hz heartbeat thread riêng; lease main-loop 120 ms hết hạn thì STOP latch,
  không tự resume. Hard pulse deadline độc lập với renew lease.
- STOP lặp ≥1,1 s trong live, kể cả Ctrl+C/SIGTERM/error; ROS context được giữ
  sống trong cleanup để không mất khả năng publish zero do handler SIGINT.
- Runtime trip tại 28 s để dành repeated STOP trước ngân sách test 30 s.
  Phân tích offline/lưu file sau dừng không nằm trong thời gian điều khiển.
- Tích lũy path cả wheel và EKF; trip tổng 0,20 m để dự phòng stopping distance
  trước ceiling 0,30 m; trip forward pulse 0,08 m; turn thực >0,15 rad thì STOP.
  Không giả định vận tốc thực bằng numerical cmd_vel.
- TF map/odom/base/laser freshness; laser yaw π/z=0,15/roll,pitch=0, offset XY=0.
- Chuyển **từng tia** sang base_link: front không phải laser 0°.
- Hành lang X≥0, |Y|≤0,30 m (chassis half-width 0,13 + buffer 0,17), return
  gần nhất phải X≥0,8 m. Forward observed ≥90%, không gap invalid >2°.
- Quay cần circle observed≥90%, không gap >10°, radial clearance≥0,45 m
  (chassis half-diagonal≈0,148 m + safety buffer).
- Fresh scan/odom/EKF/IMU/encoder/RPM/safety/map; timestamps finite/increasing,
  odom quaternion unit, RPM/PWM zero trước và sau xung.
- Exactly one bridge, input topic owners, dynamic TF owner set EKF+SLAM,
  static publisher=1, SLAM ACTIVE; Nav2/AMCL OFF.
- Live own command publisher=1; dry command publisher=0. Competing source→STOP.
- New encoder discontinuity/serial/TF/SLAM errors→STOP; raw step >100 cũng
  abort probe. Đây là guard riêng của probe, **không đổi threshold bridge**.
- Forward pose backward >3 mm/sample→STOP; pose step >35 mm→STOP;
  map→odom jump >70 mm hoặc 0,12 rad→STOP.
- JSONL writer queue bounded 4096; lỗi ghi log/full queue→STOP.

Đây không phải safety-certified collision avoidance. 2D LiDAR không đảm bảo
phát hiện vật thấp/hố/người ngoài mặt phẳng quét; vẫn bắt buộc operator giám sát
và emergency power stop. Linux/Python không hard real-time; ESP32 watchdog giữ
nguyên để STOP nếu heartbeat ngừng.

## Kiểm thử phần mềm

`python3 -m py_compile tools/short_mapping_probe.py`: PASS.
`--self-test`: **16 tests PASS** (`unit_tests.txt`):

1. laser yaw π/body-forward obstacle;
2. rear obstacle không nhầm thành front;
3. scan timeout;
4. unknown forward coverage;
5. forward missing-beam gap;
6. rotation missing-beam gap;
7. wrong laser TF;
8. bounds/NaN/negative/arc commands;
9. competing publisher;
10. ±π yaw wrap;
11. forward projection 0/±90/180°;
12. lease expiry latches STOP;
13. hard pulse end không bị lease renew kéo dài;
14. dry never nonzero;
15. mock Ctrl+C/finally sends zero ≥1 s;
16. negative map-forward displacement abort.

Mocks dùng fake publisher, không ROS motion requests. Không coi mock PASS là
physical probe PASS. CLI `--mode live` **không** có confirmation flag đã kiểm
tra bị từ chối trước ROS init (`live_without_confirmation_refused.txt`).

## Hai dry-run với stack thật — cùng lỗi coverage, không chuyển động

- `20261010_044048_584480_dry-run/`: refused sau 1,402 s.
- `20261010_044254_186041_dry-run/`: sau hardening log/cleanup/save path,
  refused sau 2,089 s. Không nới safety threshold để làm lần hai PASS.
- Cùng lý do: **forward corridor has unobserved angular gap >2 deg**.
- Chưa hết stationary 5 s, không arm pulse thực, không có phase motion.
- Wheel/EKF path=0 m. Command trace lần cuối 36 entries, **0 ROS publishes**,
  **0 nonzero actual commands**. Final RPM L/R=0/0, PWM L/R=0/0.
- Graph /cmd_vel publishers=0, bridge subscriber=1. Core PID giữ nguyên:
  bridge3856, EKF4025, LiDAR4125, static17428, SLAM17611.
- Observed front corridor clearance≈1,1946 m; minimum radius≈0,471 m;
  observed forward fraction 95…97%. Có đủ distant returns nhưng không được
  xem gap invalid là free space.

### Cách ly nguồn gap, không retune filter

Dùng tool có sẵn `heading_lidar_snapshot.py` chỉ để ghi raw/filtered 3 s,
lưu `scan_gap_snapshot/`. Ghép **30 cặp scan có cùng header timestamp**:

- 130 forward beam observations invalid ở **cả /scan và /scan_filtered**.
- 0 filtered-invalid beams có raw return thật để thay thế.
- Ví dụ body angles −18,53…−15,02°, và vài tia 0/+2…+3°.

Evidence `scan_gap_analysis.json`. Đây không phải bằng chứng scanner hỏng hoặc
filter tuning sai. Có thể là no-return/reflectivity/occlusion; chưa phân biệt.
Không nội suy, không coi infinity là khoảng trống, không đổi tuning/driver.
Vì raw cũng không có return, chưa có nguồn quan sát bổ sung đáng tin để cho live.

## Dữ liệu và map

Mỗi run timestamped không overwrite: `samples.jsonl`, `summary.json`.
Ghi command, odom, EKF pose+covariance, gyro, TF/static, map pose/correction,
full scan_filtered, raw encoders/RPM/PWM/safety, ROS errors, graph, STOP events.

Run mới nhất đã lưu **snapshot map tại safety STOP**, không phải map sau chuyển
động: `map_at_stop.json`. Metadata 87×88, 0,05 m, origin
(−1,756512,−2,258827). Dùng lại `map_quality_report.occupied_components`:

- 7656 cells; known2089 (27,286%), unknown5567 (72,714%).
- Occupied190 (2,482% tổng cells), free1899 (24,804%).
- Known area5,2225 m²; occupied components47, tiny≤5 cells38.

Đây là map RAM mới/single-area, không phải chất lượng final map. Wall continuity,
double walls, loop closure/yaw drift sau motion: **UNVERIFIED** vì chưa chạy.
Không lưu YAML/PGM, không chọn final map, không khởi động AMCL/Nav2.

Script đã có nhánh **chỉ sau live PASS và fresh final STOP** dùng đúng
`nav2_map_server map_saver_cli` như tooling project, nhưng lưu độc lập tại
`<timestamped_run>/saved_map/probe_<timestamp>.yaml/.pgm`, không overwrite.
Sau đó gọi lại `tools/map_quality_report.py`. Nhánh live/save này chưa được
kiểm thử vật lý; không giả báo READY dựa vào dry-run bị chặn.

Offline scan registration/residual dùng lại
`rviz_forward_mapping_20261010/analyze_scan_motion.py` sau live, không replay.
Các phase chỉ được tiến tiếp nếu wheel/EKF/map displacement/yaw phù hợp;
scan registration là thêm diagnostic sau dừng, không laboratory ground truth.

EKF pose variance X/Y/yaw ở run gần nhất:
1,1053e14 m² / 1,4879e14 m² / 210,679 rad². **WARNING**.
Không có dịch chuyển trong sample này; chưa có bằng chứng covariance gây pose
ngược. Không reset/retune EKF hoặc che warning.

## Thay đổi / rollback

- File source mới duy nhất: `tools/short_mapping_probe.py`.
- Tạo log/test/report trong thư mục này; không sửa file nguồn đã PASS.
- Không cần backup baseline vì không edit baseline. Muốn không dùng probe,
  chỉ không chạy script; mapping runtime không phụ thuộc nó.
- LiDAR yaw π, marker offset0, TF architecture và profiles giữ nguyên.
- Không restart, không chạy production mapping/goal/initial pose trong task.

## Next

1. Operator giữ robot STOP, kiểm tra vùng **trước-phải khoảng −18…−15°**:
   kính/bề mặt tối/mép vật/che khuất có thể tạo no-return. Không chạm LiDAR,
   không sửa dây/config. Cần scan corridor quan sát đủ trước khi live.
2. Khi scene/returns đủ và operator xác nhận một lần floor/clear-area/supervisor/
   ready-to-cut-motor-power, Codex chạy lại dry-run; chỉ PASS mới bật live.
3. Không chạy lệnh live bên dưới hiện tại; đây là workflow sau khi đủ mọi gate.

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
python3 tools/short_mapping_probe.py --self-test
python3 tools/short_mapping_probe.py --mode dry-run
# ONLY after dry PASS + fresh operator safety confirmation:
python3 tools/short_mapping_probe.py --mode live --operator-safe-confirmed
```

Mapping stack vẫn ACTIVE, nhưng probe không xác nhận post-fix motion hoặc
final-map readiness. Không quay lại calibration đã PASS.

```text
LIDAR_ALIGNMENT: PASS (accepted physical target/control and yaw pi)
MOTION_SAFETY: FAIL (current forward observation gate; STOP worked)
AUTONOMOUS_PROBE: NOT_RUN
ODOM_FORWARD: PASS (accepted prior evidence; live not retested)
EKF_FORWARD: PASS (accepted prior evidence; live not retested)
MAP_FRAME_MOTION: UNVERIFIED (NOT_RUN)
SLAM_SCAN_MATCHING: UNVERIFIED (NOT_RUN)
EKF_COVARIANCE: WARNING
NEW_MAP_QUALITY: UNVERIFIED
READY_FOR_MANUAL_MAPPING: NO (post-fix motion proof pending; passive stack remains up)
NAV2_READY: NO
ROBOT_MOVEMENT_BY_CODEX: NONE
NONZERO_CMD_VEL: NONE
```

## Tiếp tục coverage diagnostic — 2026-10-10, snapshot 04:50 UTC

**Cập nhật mới nhất, thay thế điều kiện confirmation còn thiếu ở phần lịch sử
phía trên:** totet đã xác nhận robot trên sàn phẳng, khu vực trống, có người
giám sát và sẵn sàng STOP. Không yêu cầu xác nhận lại trong phiên thử này.
Tuy nhiên, xác nhận thực địa không thay thế coverage gate: **LIVE vẫn NOT_RUN**.
Không chạy lại 16 mock tests đã PASS, không chạy motor hoặc restart subsystem.

### Phép đo mới và kiểm chứng cách xử lý

Ghi bằng tool read-only hiện có `tools/heading_lidar_snapshot.py`, duration=6 s,
04:50:20.329–04:50:26.334 UTC. Evidence mới:

- `coverage_recheck_20261010_1/samples.jsonl` và `summary.json`;
- `analyze_scan_coverage.py`: phân tích offline, không ROS init/publisher;
- `coverage_recheck_analysis_1.json`: từng tia/từng scan và kết quả gate;
- `coverage_command_graph.txt`: command graph sau phép đo.

61 raw scans, 60 filtered scans, **60 cặp cùng timestamp**. Header/frame,
angular metadata, range limits và độ dài mảng đều khớp: **0 mismatch**.
Static TF ghi được yaw=180°, z=0,15 m. Đã tính góc từng tia trong `base_link`
theo `wrap(angle_min + index*angle_increment + laser_yaw)`, không nhầm laser
0° là phía trước thân xe. Vùng body −18,526…−15,021° tương ứng laser
+161,474…+164,979°. Bước góc thực 0,500695448°, scan length=720.

**0 khác biệt raw/filtered trên 6.000 quan sát tia phía trước trong 60 cặp**,
bao gồm 277 quan sát invalid ở cả hai topic. Vậy range/speckle filter không
tạo ra vùng mất dữ liệu đang chặn probe. Các giá trị invalid là `+inf`,
intensity=0; không phải finite return bị probe hiểu nhầm thành invalid.

| Góc trong base_link | Invalid / 60 scans | Range trung vị khi có return |
|---|---:|---:|
| −18,526° | 24 / 60 | 1,174 m |
| −18,025° | 26 / 60 | 1,240 m |
| −17,524° | 22 / 60 | 1,241 m |
| −17,024° | 48 / 60 | 1,300 m |
| −16,523° | 24 / 60 | 1,329 m |
| −16,022° | 10 / 60 | 1,334 m |
| −15,522° | 24 / 60 | 1,344 m |
| −15,021° | 35 / 60 | 1,277 m |

Tia hai bên −19,026° và −14,520° có return ở cả 60 cặp. Trên toàn bộ
61 raw scans, intensity trung vị **của các return hợp lệ** ở −17,024°,
−16,523°, −16,022°, −15,522° chỉ khoảng **1** (đơn vị driver); lân cận
−19,026° khoảng24, −13,018° khoảng46. Đây là bằng chứng phản hồi yếu/biên
bề mặt hoặc khâu lấy mẫu, **không tự chứng minh sensor hỏng**. Mỗi góc nghi
vấn vẫn có những scan đo được vật ở 1,17–1,38 m: không phải vùng mù cố định
100%. Chưa có quan sát vật lý đủ để kết luận dây/khung che ngang tia; cũng
chưa loại trừ che một phần, kính/vật tối/bóng hoặc mép vật.

Khoảng cách giữa header scans 96,52–102,15 ms: không có scan timeout/dropout
toàn frame trong phép đo. Driver đang chạy `angle_compensate=true`,
`inverted=false`, `scan_frequency=10`, `scan_mode=Standard`; không đổi config.

### Điểm mất thông tin ở driver, không phải lỗi math của probe

Source liên quan đã đọc tại
`/home/nhomtote/sllidar_ws/src/sllidar_ros2/src/sllidar_node.cpp`:

- Lines374–389: angular-compensation array khởi tạo bằng zero; chỉ SDK nodes
  có `dist_mm_q2 != 0` được ghi vào bin. Bin không được điền giữ nguyên zero.
- Lines237–251: `dist_mm_q2/4/1000` thành mét; giá trị0 được publish thành
  infinity, quality được chuyển thành intensity bằng `quality >> 2`.
- Binary runtime resolve tới
  `/home/nhomtote/sllidar_ws/build/sllidar_ros2/sllidar_node`, PID4125.
  Source và binary đều có mtime 2026-09-13; không rebuild/restart driver.

Vì vậy `/scan` là dữ liệu **sau bù góc của driver**, không phải danh sách SDK
nodes nguyên gốc. Chỉ từ `/scan` không phân biệt chắc chắn zero-range
measurement với bin thiếu SDK sample sau bù góc. Không đọc serial song song,
không thêm driver, không gắn debugger làm ngưng driver đang chạy.
**SDK_ZERO_RETURN_VS_UNFILLED_BIN: UNVERIFIED.**

Không tìm thấy return thật trong `/scan` để thay thế những tia thiếu của
`/scan_filtered`; không có bằng chứng cho phép sửa logic xử lý để khôi phục
measurement. Nội suy/đổi infinity thành free sẽ giấu unknown và không được làm.

### Coverage vẫn FAIL — không phải chỉ lỗi làm tròn

Áp dụng **nguyên trạng** hàm `short_mapping_probe.clearance()` offline cho
60 scans và static TF đã ghi: 40 scans PASS, **20 scans FAIL** với cùng lỗi
`forward corridor has unobserved angular gap >2 deg`.

- 17 scans có missing run4 tia, cell-width2,002782°.
- 3 scans có missing run5 tia, cell-width**2,503477°**; span tâm tia
  đầu–cuối2,002782°, worst run −17,023623…−15,020841°.
- Forward observed fraction raw scans 91–98% đạt minimum90%, nhưng **coverage
  fraction không thay thế max-gap gate**.
- Có return phía trước khoảng1,195 m không chứng minh phần thiếu là trống.
- Tại X=0,8 m, các hướng thiếu đi qua Y≈−0,268…−0,215 m, nằm **trong** swept
  corridor |Y|≤0,30 m. Không thể loại sector này khỏi safety bằng lý do ngoài
  chiều rộng thân xe.

Worst case vẫn vượt ngưỡng kể cả khi xét span tâm tia; không được chỉ sửa
làm tròn/bước góc để ép PASS. Không đổi threshold2°, không union lịch sử
scan nhằm coi vật cản mới xuất hiện trong unknown là không tồn tại.

Đã chặn trước arming. Không chạy thêm dry-run sequence với hy vọng gặp vài
scan may mắn, vì cửa sổ stationary6 s hiện đã chứng minh gate không duy trì
PASS. Hai dry-run runtime đã ghi trước đó vẫn là evidence FAIL hợp lệ; phép
đánh giá offline mới không được gọi là dry-run PASS hoặc live PASS.

### Trạng thái giữ an toàn

121 samples RPM/PWM mỗi bên trong snapshot đều bằng0; ESP32 safety=true.
/cmd_vel không có sample; graph kiểm tra sau đo: publishers0,
subscriber1=/cmd_vel_usb. Encoder counters không đổi trong dữ liệu ghi kèm;
không tổ chức lại bài encoder calibration/test. Không có warning trong
snapshot. Core PID giữ nguyên: bridge3856, EKF4025, LiDAR4125,
static17428, SLAM17611. Không gửi zero/nonzero Twist, goal hoặc initial pose.
Map đang chạy giữ nguyên, không lưu/select final map, không mở Nav2.

### Phép đo vật lý còn thiếu và bước tiếp theo

Đã yêu cầu totet chỉ kiểm tra vật/dây/khung ở hướng trước-phải, **không yêu
cầu xác nhận an toàn lại**. Phép đối chứng mới: giữ robot STOP, đặt một tấm
bìa sáng/phẳng sao cho cắt mặt phẳng LiDAR ở độ cao0,15 m, khoảng X=1,0 m,
Y=−0,30 m trong thân xe. Không chạm bộ phận quay. Báo `ĐÃ ĐẶT BÌA` để Codex
tự ghi snapshot tiếp; không yêu cầu người dùng chạy lại các tests cũ.

Nếu strong-target vẫn mất bin, cần kiểm tra line-of-sight vật lý rồi mới
quyết định có cần ghi SDK nodes riêng để phân biệt hardware/driver. Chưa có
cơ sở restart driver hoặc sửa source core trong phiên này.

Lệnh đầy đủ cho phép đo đối chứng tiếp theo (Codex thực hiện sau báo đã đặt):

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
probe_card_log="logs/diagnostics/autonomous_mapping_probe_20261010/front_right_card_$(date -u +%Y%m%d_%H%M%S)"
python3 tools/heading_lidar_snapshot.py --duration 10 --output "$probe_card_log"
python3 logs/diagnostics/autonomous_mapping_probe_20261010/analyze_scan_coverage.py "$probe_card_log"
# Chỉ sau cửa sổ coverage PASS ổn định, tiếp tục dry-run, không chạy lại mocks:
python3 tools/short_mapping_probe.py --mode dry-run
# Chỉ sau dry-run PASS và safety/readiness hiện tại vẫn đạt mới được live:
python3 tools/short_mapping_probe.py --mode live --operator-safe-confirmed
```

Hai lệnh probe cuối là **bước có điều kiện**, không được chạy với coverage
hiện tại. Operator confirmation đã có nhưng sensor gate chưa đạt.

File tạo trong lượt tiếp tục: analyzer offline và evidence mới nêu trên.
File chỉnh: chỉ append `REPORT.md`. `tools/short_mapping_probe.py`, các
configs/firmware/UI đều không sửa. Python syntax analyzer PASS; không lặp16
mocks. Chưa có bản vá do chưa xác định lỗi phần mềm có bằng chứng.

```text
LIDAR_ALIGNMENT: PASS (accepted yaw pi; unchanged)
SCAN_RAW_FILTERED_CONSISTENCY: PASS
COVERAGE: FAIL (20/60 scans)
MOTION_SAFETY: FAIL
AUTONOMOUS_PROBE: NOT_RUN
ODOM_FORWARD: PASS (accepted previous evidence)
EKF_FORWARD: PASS (accepted previous evidence)
MAP_FRAME_MOTION: UNVERIFIED
SLAM_SCAN_MATCHING: UNVERIFIED
EKF_COVARIANCE: WARNING (previous observation; not retuned)
NEW_MAP_QUALITY: UNVERIFIED
READY_FOR_MANUAL_MAPPING: NO (probe/post-fix motion proof pending)
NAV2_READY: NO
ROBOT_MOVEMENT_BY_CODEX: NONE
NONZERO_CMD_VEL: NONE
CORE_FILES_MODIFIED: NONE
CORE_RESTARTS: NONE
```

## Đối chứng sau `ĐÃ ĐẶT BÌA` — 2026-10-10 04:57:54–04:58:04 UTC

Đã thực hiện phép đo thật, read-only 10 s với tool hiện có; không lặp mocks,
không publish Twist/initial pose/goal và không restart subsystem.
Log mới: `front_right_card_20261010_045753/`, gồm `samples.jsonl`,
`summary.json`, `coverage_analysis.json`, `comparison_summary.json`.

### Kết quả đo và đối chiếu

- 101 `/scan`, 100 `/scan_filtered`, ghép được **100 cặp cùng timestamp**.
- Metadata/header/range limits/độ dài mảng: **0 mismatch**.
- **0 khác biệt raw/filtered phía trước**; 578 observations invalid ở cả hai.
- Scan intervals95,61–102,91 ms; raw/filter rates10,026/10,031 Hz.
- Giữ nguyên yawπ và tính góc trong `base_link`; không đổi laser alignment.
- Coverage: **91/100 scans PASS, 9/100 scans FAIL**. Tất cả lỗi vẫn là
  `forward corridor has unobserved angular gap >2 deg`.
- 8 scans có missing run4 tia (2,002782°), 1 scan5 tia (2,503477°).
  Worst gap mới nằm ở body **+1,502°…+3,505°**, không chỉ sector phải cũ.

| Góc base_link | Invalid trước (60 cặp) | Invalid sau (100 cặp) | Range trung vị sau khi có return |
|---|---:|---:|---:|
| −18,526° | 24/60 | 47/100 | 1,273 m |
| −18,025° | 26/60 | 48/100 | 1,337 m |
| −17,524° | 22/60 | 13/100 | 1,352 m |
| −17,024° | 48/60 | 37/100 | 1,360 m |
| −16,523° | 24/60 | 57/100 | 1,294 m |
| −16,022° | 10/60 | 0/100 | 1,288 m |
| −15,522° | 24/60 | 0/100 | 1,285 m |
| −15,021° | 35/60 | 0/100 | 1,281 m |

Vật đối chứng theo vị trí yêu cầu X=1,0 m,Y=−0,30 m phải nằm khoảng
**body −16,699°, range1,044 m**. Snapshot hiện tại **chưa xác nhận một cụm
return mới ở range này trong sector cần đối chứng**. Phần scan liên quan
vẫn là1,27–1,36 m và mất tia gián đoạn. Không coi lời xác nhận đã đặt bìa là
bằng chứng rằng bìa đã cắt đúng mặt phẳng/sector quét.

So sánh toàn scan với baseline cho thấy cụm nearer returns mới ở
**−5,007°…+1,502° (~0,983 m)** và **+3,004°…+6,008° (~0,995 m)**,
gần chính diện, giảm khoảng0,22–0,24 m so với trước. Đây là quan sát cụm
điểm, không dựa vào một tia. **Danh tính cụm điểm (bìa hay vật/người khác)
UNVERIFIED**; không từ đó suy đoán lại TF/mounting đã được xác nhận.

### Thêm blocker hiện trường: khoảng trống quay không đạt

Snapshot còn có cụm nearer returns bên phải, khoảng body−96°…−80°, median
~0,392 m. Range minimum từng filtered scan0,2575–0,38325 m, nhỏ hơn
rotation clearance0,45 m đã chốt. Có thể là operator/vật mới trong lúc đặt
bìa, nhưng không có đủ bằng chứng xác định danh tính từ LaserScan.

Áp dụng nguyên trạng `clearance(..., rotating=True)` offline cho100 scans:
**0 PASS**; 9 bị chặn ngay bởi forward gap, 91 bị chặn bởi rotation ring.
Forward corridor return gần nhất khi coverage tạm đạt khoảng0,967–0,970 m
không thay thế coverage và rotation checks.

Vì vậy **không chạy dry-run sequence hoặc live để thử may mắn**: current
stationary window chứng minh chưa đủ điều kiện cho sequence đã duyệt.
Không giảm ngưỡng, không nội suy infinity, không lấy tỷ lệ91% scan PASS để
cho rằng safety PASS. Chưa có lỗi xử lý phần mềm nào đủ chứng cứ để patch.

### Robot vẫn STOP

RPM L/R=0/0, PWM L/R=0/0 trong toàn bộ200 samples mỗi bên; safety=true.
/cmd_vel publishers0, không nhận command trong snapshot. Encoder counters
giữ nguyên trong evidence ghi kèm, không tổ chức lại encoder test.
Warnings0. Map/SLAM/TF chạy giữ nguyên; không sửa core/config/UI hoặc lưu map.

### Bước tiếp theo — đối chứng đúng sector, không hỏi lại safety confirmation

Đã yêu cầu totet chỉnh bìa sáng/phẳng, rộng≥0,40 m, từ **tâm LiDAR** đo1 m
về phía đầu xe và0,30 m sang **phải của xe**, cắt mặt phẳng quét cao0,15 m.
Sau khi đặt, operator đứng ra ngoài vùng0,8 m quanh robot để tránh tự tạo
rotation obstacle, không chạm LiDAR đang quay. Robot giữ STOP.
Báo `BÌA TRƯỚC-PHẢI ĐÃ CHỈNH`; Codex sẽ tự ghi snapshot và so sánh tiếp.
Không yêu cầu người dùng chạy lại16 mocks hoặc các bài đã PASS.

Lệnh thực hiện sau báo đã chỉnh (output unique, không overwrite):

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
probe_card_log="logs/diagnostics/autonomous_mapping_probe_20261010/front_right_card_corrected_$(date -u +%Y%m%d_%H%M%S)"
python3 tools/heading_lidar_snapshot.py --duration 10 --output "$probe_card_log"
python3 logs/diagnostics/autonomous_mapping_probe_20261010/analyze_scan_coverage.py "$probe_card_log"
```

Sau đó phải đủ forward coverage **và** rotation clearance ổn định mới chạy
`python3 tools/short_mapping_probe.py --mode dry-run`; chỉ DRY_RUN_PASS mới
được cân nhắc live với confirmation thực địa đã có trong phiên.

```text
LIDAR_ALIGNMENT: PASS (accepted; unchanged)
STRONG_TARGET_IN_REQUIRED_SECTOR: UNVERIFIED
COVERAGE: FAIL (9/100 scans)
ROTATION_CLEARANCE: FAIL (observed minimum 0.2575–0.38325 m < 0.45 m)
MOTION_SAFETY: FAIL
AUTONOMOUS_PROBE: NOT_RUN
ODOM_FORWARD: PASS (accepted previous evidence)
EKF_FORWARD: PASS (accepted previous evidence)
MAP_FRAME_MOTION: UNVERIFIED
SLAM_SCAN_MATCHING: UNVERIFIED
EKF_COVARIANCE: WARNING (previous observation; unchanged)
NEW_MAP_QUALITY: UNVERIFIED
READY_FOR_MANUAL_MAPPING: NO (probe/post-fix motion proof pending)
NAV2_READY: NO
ROBOT_MOVEMENT_BY_CODEX: NONE
NONZERO_CMD_VEL: NONE
CORE_FILES_MODIFIED: NONE
CORE_RESTARTS: NONE
```
