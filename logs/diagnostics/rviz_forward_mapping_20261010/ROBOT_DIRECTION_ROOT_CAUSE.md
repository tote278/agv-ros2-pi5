# TOTE AGV — robot tiến thật, RViz có biểu hiện lùi

Ngày: 2026-10-10 UTC. **ROOT CAUSE: UNVERIFIED — thiếu mẫu tiến sau sửa laser yaw π.**
Không coi số0 ở stationary là bằng chứng chiều tiến PASS.

## Phạm vi hiện tại

Dừng nhánh đặt bìa và autonomous mapping probe theo yêu cầu mới. Không yêu
cầu operator dịch chuyển vật chắn; không chạy autonomous probe/motor/goal.
Không dùng dữ liệu09/10 hoặc trước sửa laser TF làm bằng chứng kết luận
chuyển động hiện tại. Các kết quả calibration đã PASS giữ nguyên.

Đã đọc `FORWARD_RVIZ_DIRECTION_FIX.md`, `REPORT.md` của LiDAR alignment và
autonomous probe. Đã tìm các MCAP/DB3 và JSONL hiện có. MCAP mới nhất trong
workspace là09/10; không có bag chuyển động10/10 sau sửa. Các JSONL sau sửa
04:28,04:40,04:42,04:44,04:50,04:57 đều có laser yawπ, **0 command tiến
dương**, X/Y wheel/EKF không đổi. Không có dữ liệu live probe vì chưa chạy.

## Phép đo hiện tại và số liệu cùng timestamp

Ghi read-only10 s mới bằng **tool sẵn có**, không tạo recorder implementation
thứ hai: `tools/heading_lidar_snapshot.py`.
Evidence: `direction_current_20261010_050554/samples.jsonl`, `summary.json`.

Tool phân tích mới trong thư mục diagnostic: `analyze_robot_direction.py`.
Tái sử dụng SE(2) compose/projection từ analyzer09/10; chỉ đọc file, không ROS
init, publisher, replay, motor hoặc API command. Pose và dynamic TF ghép theo
**header timestamp**, nội suy X/Y và shortest yaw; không extrapolate, không
chấp nhận gap>250 ms. `/cmd_vel` là Twist không header: ghi receipt UTC và
nêu rõ giới hạn timestamp này. Không ghép bằng thứ tự đến rồi giả là đồng bộ.

Kết quả máy đọc: `post_fix_direction_analysis.json`. Gồm04:28,04:50,04:57 và
snapshot hiện tại; tất cả đều `NO_POST_FIX_FORWARD_COMMAND_SAMPLE`.

### Cửa sổ hiện tại: 05:05:55.642760 → 05:06:05.542190 UTC

Header epoch seconds: **1791608755.642760 → 1791608765.542190**.
Mỗi endpoint dùng cùng timestamp cho wheel, EKF, odom→base_link và map→odom.
Pose trong bảng là (X m,Y m,yaw deg).

| Nguồn | Pose bắt đầu | Pose kết thúc | Chiếu lên +X lúc bắt đầu |
|---|---|---|---:|
| wheel `/odom` | (0,403565;0,582212;123,7773°) | (0,403565;0,582212;123,7773°) | **0,000000 m** |
| EKF `/odometry/filtered` | (0,708016;−0,425639;57,1439°) | (0,708016;−0,425639;57,1183°) | **0,000000 m** |
| TF odom→base_link | như EKF tại cùng timestamp | như EKF tại cùng timestamp | **0,000000 m** |
| TF map→base_link | (0,708016;−0,425639;57,1439°) | (0,708016;−0,425639;57,1183°) | **0,000000 m** |

```text
ODOM_FORWARD_PROJECTION: 0.000000 m — STATIONARY, not a forward test
EKF_FORWARD_PROJECTION: 0.000000 m — STATIONARY, not a forward test
MAP_FORWARD_PROJECTION: 0.000000 m — STATIONARY, not a forward test
MAP_ODOM_TRANSFORM_DELTA: dx=0.000000 m, dy=0.000000 m, dyaw=0.000000 deg
MAP_FORWARD_FROM_ODOM: 0.000000 m
MAP_FORWARD_FROM_CORRECTION: 0.000000 m
CMD_VEL_POSITIVE_SAMPLES: 0
```

Wheel/EKF frame_id=`odom`, child_frame_id=`base_link`. Wheel vx=0; EKF vx
~−1e−323 m/s (numerical underflow-level value, **không phải xe chạy lùi**).
Wheel yaw khác EKF yaw trong cùng frame được ghi nguyên trạng; chỉ sự chênh
heading tĩnh này chưa chứng minh đảo180° hoặc chiều displacement. Không
reset/retune EKF, thay covariance hoặc quy dấu odom từ hình ảnh.

## Điều đã loại trừ bằng bằng chứng hiện tại

- MarkerArray FRONT không còn +π offset: **49 marker** ghép với TF map→base_link
  tại marker header time, sai lệch yaw tối đa **0,008421°**, position error
  ~5,55e−17 m. Trong4 snapshots phân tích, max yaw error<0,009°. Không có
  mâu thuẫn180° giữa marker FRONT và TF trong dữ liệu này. Điều đó không tự
  xác minh hướng vật lý hoặc motion sau sửa LiDAR.
- Runtime scan và filtered scan có frame=`laser`, không phải `base_link`.
  Static laser quaternion (0,0,1,~0), yawπ, z=0,15. Filter không chuyển frame
  hoặc áp yaw thêm. Chuyển **một lần** laser+163° → body−17°; laser180° →
  body0°. Marker đọc map→base_link trực tiếp, không cộng laser yaw. Không tìm
  thấy double180° ở chuỗi hiển thị/đổi frame này.
- `map→odom` không dịch/nhảy trong stationary interval. Không thể suy ra nó
  ổn định khi tiến vì không có pulse ghi sau sửa.
- Profile Pi `config/agv_mapping_clean.rviz` đã đúng TopDownOrtho,
  Map/Scan/Polygon/Marker ON, TF/Odometry/Covariance OFF. Không sửa profile
  đang đúng; bản sao WSL/RViz đang mở chưa được Codex xác nhận đang dùng nó.
- Không thể phân loại A/B/C khi displacement=0. Không tuyên bố lỗi camera
  chỉ vì marker khớp TF; không đảo180° TF/encoder để đáp ứng cảm giác hình ảnh.

## Còn thiếu để sửa đúng nguồn

**Đúng một đoạn tiến do operator thực hiện sau sửa LiDAR**, với baseline trước
lệnh và≥3 s sau STOP, ghi cùng `/cmd_vel`, `/odom`, `/odometry/filtered`,
`/tf`, `/tf_static`, `/scan_filtered`, MarkerArray. Công cụ recorder sẵn có
đã ghi đủ các topic này; analyzer mới tính các phép chiếu/decomposition trên
một cửa sổ command, không cần chạy lại calibration hoặc chuỗi test dài.

- A: wheel/EKF dương, map âm → đo correction map→odom và scan registration;
  giữ encoder/odom. Analyzer tách đóng góp odom và SLAM bằng phép compose.
- B: wheel/EKF âm khi physical forward → khoanh nguồn pose/twist/frame;
  không chỉ đảo quaternion.
- C: cả3 dương → đối chiếu RViz view và scan/tường thực, không sửa ROS pose
  để đẹp hình. Nếu scan registration mâu thuẫn thì điều tra đúng registration.
- D: chỉ kiểm chứng đổi laser→body một lần; không cộngπ lần thứ hai.

Scan registration sau khi có motion sẽ tái sử dụng `analyze_scan_motion.py`
(`register`/`fixed_residual`), không lấy ICP tĩnh hoặc bag cũ để giả chứng minh
hướng chuyển động hiện tại.

### Không cho chạy thử ở trạng thái hiện tại

Trong snapshot mới, min scan return **0,3805–0,3830 m**. Kiểm tra barrier hiện
có offline cho100 scan:87 đạt forward check,12 thiếu gap>2°,1 thiếu tỷ lệ
observed. Không chạy probe, không thay barrier và **không xin operator nhấn i
ngay khi điều kiện hiện tại chưa đạt**. Đây chỉ là ghi nhận lý do chưa có thể
thu sample chuyển động an toàn, không mở lại task đặt bìa.

Khi vùng di chuyển thực sự đạt an toàn, chỉ cần **một** lần tiến ngắn có giám
sát, operator tự điều khiển rồi STOP; Codex chỉ ghi. Không cần hỏi lại những
điều kiện/calibration đã PASS, nhưng không lấy confirmation trước đó để bỏ
qua scan obstacle hiện tại. Không tạo publisher test hoặc tự phát vận tốc.

## Lệnh cụ thể cho sample duy nhất sau khi đủ an toàn — CHƯA CHẠY

Codex sẽ khởi động read-only recorder, không yêu cầu operator tự chạy test cũ:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
direction_log="logs/diagnostics/rviz_forward_mapping_20261010/operator_forward_after_pi_$(date -u +%Y%m%d_%H%M%S)"
python3 tools/heading_lidar_snapshot.py --duration 120 --output "$direction_log"
python3 logs/diagnostics/rviz_forward_mapping_20261010/analyze_robot_direction.py "$direction_log/samples.jsonl" | tee "$direction_log/direction_analysis.json"
```

Sau tín hiệu recorder READY và barrier/hiện trường an toàn, operator dùng
teleop duy nhất ở window10; nếu chưa chạy, lệnh **operator** dùng:

```bash
cd /home/nhomtote/robot_ws
./tools/manual_teleop.sh --linear 0.05 --angular 0.12
```

Chỉ một lần `i` rất ngắn, tối đa0,3 s, rồi Space/k STOP; không quay, không
lùi, không chuỗi test. Numerical speed không đảm bảo speed vật lý do PWM
floor đã chốt; dừng ngay nếu đi quá gần vật hoặc có lỗi. Để STOP≥3 s, báo
DONE. **Không thực hiện bước này ngay với scan safety còn FAIL.**

Để mở profile mapping sạch ở Ubuntu WSL (không điều khiển robot):

```bash
scp nhomtote@tote-pi.local:/home/nhomtote/robot_ws/config/agv_mapping_clean.rviz ~/agv_mapping_clean.rviz
rviz2 -d ~/agv_mapping_clean.rviz
```

Mở profile chỉ giúp nhìn rõ, **không được gọi là sửa lỗi motion**.

## File, diff, kiểm thử và map

- Core/config/marker/teleop/RViz/source robot sửa: **NONE**. Không có core
  diff/backup/restart vì chưa tìm ra nguồn lỗi đủ bằng chứng để patch.
- File mới: analyzer offline này và `ROBOT_DIRECTION_ROOT_CAUSE.md`, JSON
  analysis, snapshot read-only. Không viết recorder hoặc UI thứ hai.
- Python syntax PASS; **4 tests math mới PASS**: projection0/±90/180°,
  yaw wrap179→−179, reject extrapolation/gaps, correction làm map lùi trong
  khi odom/EKF tiến. Không chạy lại16 probe mocks hoặc motor/encoder tests.
- Runtime RPM/PWM=0/0, cmd publishers0, warnings0 trong snapshot.
- Không restart bridge/EKF/SLAM/LiDAR/static/marker; không goal/initial pose.
- Map RAM hiện tại giữ nguyên. **Chưa có căn cứ yêu cầu tạo lại map lần nữa**:
  extrinsicsπ và map sạch đã được áp dụng trước đây, không thay calibration
  trong task này. Nếu phát hiện nguồn lỗi mới làm map không tương thích sẽ
  báo ảnh hưởng trước sửa. Không save/overwrite/select final map hoặc Nav2.

```text
PHYSICAL_FORWARD: CONFIRMED_BY_OPERATOR
CMD_VEL_FORWARD: UNVERIFIED_IN_POST_FIX_MOTION_RECORDING
ODOM_FORWARD: UNVERIFIED_POST_FIX
EKF_FORWARD: UNVERIFIED_POST_FIX
MAP_FRAME_MOTION: UNVERIFIED_POST_FIX
MAP_ODOM_CORRECTION: STABLE_IN_STATIONARY_INTERVAL_ONLY
MARKER_TF_ALIGNMENT: PASS (no remaining visual pi offset)
LASER_TO_BODY_SINGLE_TRANSFORM: PASS
ROOT_CAUSE: UNVERIFIED (missing post-fix forward motion sample)
SOFTWARE_DIRECTION_FIX_APPLIED: NO
MAPPING_READY: NO (direction and current motion safety unresolved)
NAV2_READY: NO
CORE_FILES_MODIFIED: NONE
ROBOT_MOVEMENT_BY_CODEX: NONE
NONZERO_CMD_VEL_BY_CODEX: NONE
```

## Giai đoạn A mới — đuôi xe sát tường, 2026-10-10 09:36 UTC

**Trạng thái mới nhất: A chưa thể hoàn tất vì mapping runtime không chạy
sau reboot. Không sử dụng tọa độ05:05 ở trên làm pose của vị trí mới.**

Operator xác nhận đuôi sát tường, đầu hướng khoảng trống và robot ban đầu
đứng yên. Codex chỉ kiểm tra A; không xin nhấn i và không bắt đầu B.

### Kiểm tra thực tế

- Pi boot lúc **2026-10-10 09:28:12 UTC** (`uptime -s`).
- `tmux list-windows -t agv-map-ekf`: không có tmux server/socket.
- ROS env đã source đúng domain7, CycloneDDS, URI hiện có.
- `ros2 node list`: chỉ `/agv_oled_status` trong graph quan sát được.
- Process inspection: không bridge/cmd_vel_usb, EKF, SLAM, LiDAR driver,
  static TF hoặc heading publisher. Không phải duplicate process.
- Hai thiết bị serial/by-id đang có: CP2102_0001→ttyUSB0 và
  CP2102N_c25e5748536eef11a030e5c2c169b110→ttyUSB1. Không suy ra sensor đang
  publish chỉ vì device node có mặt.
- `agv-mobile-api.service` active sau reboot, encoder-diag inactive,
  OLED active. Không stop/restart các service này trong A.

Dùng đúng recorder read-only đã có10 s, evidence:
`stage_a_rear_wall_20261010_093653/`.
`summary.json`: **0 messages**, không map/scan/odom/EKF/TF/marker/RPM/PWM;
cmd publisher count0. Recorder thoát với `No map received`, không tạo
`full_map.json` hoặc giả dữ liệu. ROS discovery có thể biết tên topic từ
subscription của status service; điều đó không chứng minh có sensor publisher.

Không thể xác nhận watchdog/motor telemetry từ dữ liệu rỗng. Robot stationary
ở giai đoạn này là xác nhận của operator, không phải ROS telemetry PASS.

### Kết quả A và bảng test

Marker source giữ nguyên: đọc `map→base_link`, publish trong frame `map`,
FRONT=local+X, offset0. Đây là kiểm tra source; **không có marker runtime hiện
tại để đối chiếu tường**. Laser startup yawπ vẫn giữ nguyên, không hoàn tác.

| Tiêu chí | Kết quả hiện tại |
|---|---|
| Robot thật tiến | CHƯA XÁC ĐỊNH — B chưa chạy |
| Odom tiến đúng | CHƯA XÁC ĐỊNH — không có odom runtime |
| EKF tiến đúng | CHƯA XÁC ĐỊNH — không có EKF runtime |
| Mũi tên hướng về khoảng trống | CHƯA XÁC ĐỊNH — không có marker/TF/map |
| Mũi tên có hướng vào tường | CHƯA XÁC ĐỊNH |
| Xe trên RViz đi cùng chiều mũi tên | CHƯA XÁC ĐỊNH — không có motion sample |
| Bức tường nằm phía sau xe trên map | CHƯA XÁC ĐỊNH — không có map/scan |
| SLAM cập nhật nhất quán | CHƯA XÁC ĐỊNH — SLAM không chạy |

Pose/yaw trước–sau, vector FRONT, vector displacement và dot product:
**CHƯA XÁC ĐỊNH**, không ghi0 giả khi không có measurement.

### Handoff

Không khởi động tự động SLAM mới trong bước quan sát A; không reset/xóa/load
map hoặc đổi calibration. Cần khôi phục runtime bằng mode đã có trước khi
ghi A với vị trí đuôi sát tường. Điều này tạo phiên mapping runtime mới,
không chứng minh map RAM trước reboot đã được khôi phục. Không ghi đè map
trên đĩa hoặc tự chọn map final.

Lệnh đã có để khôi phục, chỉ chạy sau khi operator đồng ý:

```bash
cd /home/nhomtote/robot_ws
source ~/.bashrc
agv-map-ekf
```

Sau đó Codex sẽ tự ghi A gồm full OccupancyGrid, scan và các TF để xác định
tường/FRONT. Nếu A và đường tiến an toàn thì báo lại rồi **đợi xác nhận mới
của operator trước B**, không tự nhấn teleop/publish hoặc chạy autonomous.

```text
STAGE_A: BLOCKED_BY_STOPPED_MAPPING_RUNTIME
REAR_WALL_IN_SCAN: UNVERIFIED
REAR_WALL_IN_MAP: UNVERIFIED
FRONT_TOWARD_FREE_SPACE: UNVERIFIED
STAGE_B: NOT_RUN / WAITING_FOR_A_AND_OPERATOR_CONFIRMATION
CORE_FILES_MODIFIED: NONE
CORE_RESTARTS: NONE
ROBOT_MOVEMENT_BY_CODEX: NONE
NONZERO_CMD_VEL_BY_CODEX: NONE
NAV2_READY: NO
```

## 2026-10-10 09:46–09:50 UTC — authorized restoration and rear-wall observation

This entry supersedes the preceding permission-wait handoff. Operator authorized
startup and a conditional forward-only test. No further permission was requested.
Actual movement remains blocked by measured scan coverage, not by authorization.

### Runtime actions and recovery

- Post-reboot audit: no existing mapping session or core processes; only OLED ROS
  node. ESP32 by-id CP2102 `0001` -> ttyUSB0; C1 CP2102N
  `c25e5748536eef11a030e5c2c169b110` -> ttyUSB1, matching startup USB paths.
- Stopped `agv-mobile-api.service` temporarily; did not disable it or modify UI.
  Encoder diagnostic service already inactive; OLED remains active.
- Ran existing `bash -ic 'AGV_NO_ATTACH=1 agv-map-ekf'`. No alternate bridge
  or individual stack implementation. Existing startup retried bridge once:
  initial PID7697 logged unterminated UART input/no valid telemetry, exited
  cleanly on startup's SIGINT; replacement PID8137 received odom/IMU.
  Replacement logged one initial BAD_FRAME at 09:47:18, no later warning in
  the recorded 12-second observation. Startup transient cause is UNVERIFIED;
  baudrate, parser and firmware were not changed. Original logs retained.
- Full startup/final log checks: **MAPPING PREFLIGHT PASS**. Core stack remains
  running. No autonomous, teleop, reverse, rotation or navigation command sent.

Evidence directory: `direction_execution_20261010_0947/`:
`startup.log`, `bridge_pane.txt`, `final_runtime.txt`, `standing_snapshot/`
(`samples.jsonl`, `summary.json`, `full_map.json`), `direction.json`,
`wall.json`, `coverage.json`.

Actual nodes: cmd_vel_usb, ekf_filter_node, imu_gyro_base_relay, sllidar_node,
scan_to_scan_filter_chain, slam_toolbox, static_transform_publisher,
chassis_outline_publisher, agv_heading_display, agv_oled_status and TF listeners.
Nav2/AMCL OFF. One publisher each odom/filtered odom/map/heading; cmd_vel zero.
TF ownership unchanged: SLAM map->odom; EKF odom->base_link; one static
base_link->laser with yaw pi, z0.15. Bridge TF OFF. No duplicate edges.

Measured rates: odom20.046Hz, EKF20.051Hz, IMU19.413Hz,
scan10.036Hz, filtered scan10.035Hz, map0.514Hz, markers5.000Hz.
RPM0/0, PWM0/0, safety=true (existing watchdog STOP semantics).
No encoder jumps or rosout warnings during snapshot. This was ordinary passive
runtime capture, not a repeat of encoder calibration or motor tests.
Power readings before/after startup: EXT5V5.12148V and5.11344V;
get_throttled=0x0 at repeated checks. No motor-load power test performed;
these spot readings do not rule out future transient voltage dips.

### Synchronized direction evidence, stationary only

Common header-time interval: 09:48:18.408396–09:48:30.274045 UTC.

| Source | Initial x,y (m), yaw | Final x,y (m), yaw | Forward projection |
|---|---|---|---|
| Wheel odom | 0,0; 0deg | 0,0; 0deg | 0m |
| EKF / TF odom-base | 0,0; 0.18555deg | 0,0; 0.28390deg | 0m |
| Map-base | 0,0; 0.18555deg | 0,0; 0.28390deg | 0m |

MAP_ODOM_TRANSFORM_DELTA: dx0m, dy0m, dyaw0deg. No map-frame translation
or opposing SLAM correction observed at rest. No positive-command samples.
Zero displacement/dot product is NOT a forward-motion PASS.

60 marker samples matched to TF by timestamp: max yaw difference0.003243deg,
position difference0m. FRONT vector in map near first scan:
(0.99999448, 0.00332368). Marker has no added pi offset and agrees with +X.

### Wall and map correspondence

118 timestamp-matched scans transformed laser->body exactly once using yaw pi.
Body sector +/-10deg range medians: front2.213m, left0.31425m,
right1.70350m, rear0.11375m. These are observed returns, NOT certification
that all intervening/unobserved space is free.

Rear cluster (14,160 returns, repeated scans): median body point
(-0.113197, +0.0000011)m. Fitted line distance0.113096m,
median residual0.000401m. Samples across time are not independent physical
measurements. Wall identity follows operator's tail-near-wall placement;
the scan independently establishes a close, straight surface at body -X.

Map has7 occupied cells in rear neighborhood x[-0.25,0], |y|<0.15m;
their median center is(-0.107899,-0.024207)m. Thus rear surface is represented
behind the robot, not ahead. FRONT points away from this surface.

Map89x96, resolution0.05m, origin(-0.832899,-3.049207), origin yaw0.
Known cells20.915%. Sampled scan-endpoint to nearest occupied-cell center:
median0.02315m, 98.591% within0.10m. This is static consistency with a map
built from the same sensor, not independent accuracy, loop-closure or final-map
validation. Map remains incomplete and unselected; no map file overwritten.

### Real safety blocker — no live pulse

Applying the EXISTING forward-only clearance gate to121 paired scans:
**4 PASS / 117 FAIL**. All117 failures first trip insufficient observed
forward beams (<90%). Observed fraction across frames: min79%, median85%,
max92%. Longest missing run also exceeds the existing2deg limit:
5 cells =2.503477deg, body angles+1.502081 to+3.504863deg.

Raw/filtered forward difference count0; both contain1,802 invalid beam
observations. This isolates the missing returns upstream of the ROS scan
filter, but cannot distinguish scene non-return, occlusion, or driver angular
compensation empty bins without additional evidence. It does NOT prove a
driver defect and does not justify interpolation, raising thresholds or
changing laser yaw. No additional cardboard experiment requested.

MOTION_SAFETY FAIL, so no live script, no motor pulse and no forward-only
modification of the old forward/turn probe was necessary. In particular its
rotation sequence was NOT run with the tail next to a wall.

### Changes, tests and remaining work

Only new code: `analyze_stationary_wall.py` in this diagnostic directory,
offline analysis reusing existing timestamp/SE2 helpers; syntax check PASS,
real captured-data execution PASS (118 matched scans). No ROS interfaces,
startup/config/core files or existing scripts edited. This report appended;
generated evidence files are unique. No backup needed for core: none edited.

Static evidence does NOT support another180deg inversion in marker/laser TF.
Dynamic forward direction after today's fix is still UNVERIFIED: no motion
can safely be used to distinguish odom/EKF/map cases while coverage fails.
Next technical action: diagnose missing raw returns/driver bins passively,
without treating infinity as free space; do not use teleop to bypass the gate.
No new map reset required by this observation. Existing mapping remains alive.
No final-map approval, AMCL start, initial pose or Nav2 goal performed.

RViz WSL can load the already prepared clean view (no ROS changes):

```bash
scp nhomtote@tote-pi.local:/home/nhomtote/robot_ws/config/agv_mapping_clean.rviz ~/agv_mapping_clean.rviz
rviz2 -d ~/agv_mapping_clean.rviz
```

```text
RUNTIME_RESTORATION: PASS
MAPPING_PREFLIGHT: PASS
MARKER_TF_ALIGNMENT: PASS
REAR_WALL_IN_SCAN: PASS
REAR_WALL_IN_MAP: PASS
FRONT_POINTS_AWAY_FROM_REAR_WALL: PASS
MOTION_SAFETY: FAIL — forward scan coverage
RESULT: BLOCKED
ODOM_FORWARD: UNVERIFIED (no new motion)
EKF_FORWARD: UNVERIFIED (no new motion)
MAP_FRAME_MOTION: UNVERIFIED (no new motion)
MAP_ODOM_CORRECTION: STABLE_WHILE_STATIONARY
ROBOT_MOVEMENT_BY_CODEX: NONE
NONZERO_CMD_VEL_BY_CODEX: NONE
CORE_FILES_MODIFIED: NONE
NAV2_READY: NO
```
