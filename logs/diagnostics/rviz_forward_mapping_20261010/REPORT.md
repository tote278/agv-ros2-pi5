# TOTE AGV — RViz tiến về tường / LiDAR alignment

Ngày: 2026-10-10 UTC. Hoàn thiện đánh giá sau yêu cầu tiếp tục bị ngắt.
Workspace: `/home/nhomtote/robot_ws`.

**Cập nhật mới nhất: mục 10 — đối chứng đã xác nhận LiDAR front/back lệch gần
180°, đã sửa startup và runtime laser TF; SLAM map sạch và preflight PASS.
Chưa thực hiện xung chuyển động sau sửa. Các mục trước giữ lịch sử chẩn đoán.**

## 1. Kết luận và giới hạn

**Có bằng chứng mạnh rằng quan hệ hướng laser–thân xe hiện không đúng với
TF yaw=0; sai lệch gần 180°. Không phải chỉ do camera RViz.**

Kết quả độc lập từ scan trong bag đã ghi: robot tiến vật lý theo xác nhận
operator; EKF dịch +0,37443 m dọc +X của thân xe, nhưng scan-to-scan registration
cho sensor dịch −0,45077 m theo X của laser. Scan gốc và filtered cho cùng kết quả.
Góc quan hệ laser→body suy từ hai vector là **177,73655°**.

Đây **không phải phép hiệu chuẩn góc tuyệt đối**, không đủ để khẳng định offset
chính xác 180,000° hoặc tự phân biệt cách lắp LiDAR với hiểu nhầm mốc SDK/driver.
Không hardcode 177,74° từ một lần tiến. Chưa có vật chuẩn được operator gắn nhãn
trước/trái/phải trong dữ liệu; chưa xác nhận LiDAR có bị xoay giữa hai ngày.

Phân loại hiện tại: **LIDAR/BODY EXTRINSIC ALIGNMENT SUSPECT — HIGH CONFIDENCE**.
Giữ nguyên TF hoạt động, SLAM, EKF và toàn bộ calibration. Chưa áp dụng bản vá.

## 2. Bằng chứng đã giữ và phương pháp

Đã đọc các báo cáo ngày 09/10:

- `FORWARD_RVIZ_DIRECTION_FIX.md`
- `TF_ODOM_NAV2_READINESS.md`
- `HEADING_DISPLAY_180_FIX.md` (đã superseded; không phục hồi offset marker).

Phân tích offline, KHÔNG replay ROS:
`logs/motion_tests/20261009_173059_forward_rviz_current/`.

Phương trình ghép scan: `p_before = R * p_after + t`.
Vì thế **t là chuyển động sensor trong trục laser trước chuyển động**; không
nhầm nó với chiều dịch ngược của vật cản trong scan. Đã kiểm thử synthetic
rotation/translation để xác nhận đúng dấu. Không dùng odometry làm prior để
ép ICP ra kết quả mong muốn: chạy 15 khởi tạo với X −0,6…+0,6 m, yaw ±0,15/0 rad.
Nearest-neighbor ICP loại 25% correspondences xa nhất, range 0,12…6 m,
downsample 2; kết quả kiểm tra lại trên 5 cặp scan độc lập trong cùng cửa sổ.
Các cặp này không phải 5 lần vận động vật lý mới.

Trước/sau scan ghép tốt nhất: chọn scan trong khoảng 1,5…0,2 s trước lệnh tiến,
và 1…3 s sau lệnh tiến cuối. Odometry chọn theo **header timestamp** của scan,
sai số ghép trước −1,04 ms, sau +13,75 ms. Lệnh positive-straight từ bag:
1791567188,6911094…1791567193,7011576 s; angular.z=0.

| Đại lượng | Kết quả |
|---|---:|
| EKF, displacement trong body frame ban đầu | X +0,374429 m; Y +0,006962 m |
| EKF yaw delta | +0,95604° |
| Scan registration, displacement trong laser frame ban đầu | X −0,450774 m; Y −0,026218 m |
| Scan registration yaw delta | +0,82485° |
| Scan registration median residual | 0,01356 m |
| Scan registration inliers <8 cm | 78,71% |
| Scan registration inlier RMSE | 0,02239 m |
| 5 cặp kiểm tra: X | −0,451232…−0,449117 m |
| 5 cặp kiểm tra: median residual | 0,01345…0,01455 m |
| Estimated laser→body yaw | +177,73655° |

Một số khởi tạo dương bị kẹt ở nghiệm X +0,376…+0,472 m nhưng residual
0,291…0,312 m, inliers chỉ 9,7…13,9%: kém rõ rệt so với nghiệm âm.
Hai yaw delta cùng dấu và gần nhau; không có cơ sở đổi gyro sign hoặc
scan reversal để chữa dịch chuyển đối nhau.

### So sánh hai giả thuyết extrinsics, không sửa TF

Dùng chính displacement và yaw EKF, **không tối ưu lại khoảng cách**:

| Giả thuyết laser yaw | Median residual | Inliers <8 cm |
|---|---:|---:|
| 0 (đang chạy) | 0,311595 m | 13,55% |
| π (chỉ tính offline) | 0,069910 m | 65,48% |

Giả thuyết π giảm residual **77,56%**. Nó vẫn không khớp hoàn hảo:
độ dài displacement scan 0,45154 m và EKF 0,37449 m khác nhau. Chưa quy lỗi
cho CPR/geometry; ICP, vật chuyển động, odometry và distortion trong lúc scan
đều có giới hạn. Không dùng một mẫu này để retune phần đã PASS.

Kiểm tra sector trong laser frame, median từng scan rồi median cửa sổ:

| Góc scan | Trước (m) | Sau (m) |
|---|---:|---:|
| 0° | 0,24175 | 0,68525 |
| +90° | 0,38475 | 0,99106 |
| −90° | 1,93125 | 1,92937 |
| 180° | 1,81075 | 1,36594 |

Sector là hỗ trợ, không tự gán mỗi điểm trả về thành một tường vật lý.
ICP toàn cảnh là bằng chứng chính; static target có nhãn vẫn cần để xác nhận.

File tái lập: `analyze_scan_motion.py`, `historical_scan_registration.json`.
Phép chiếu odom/map cũ giữ trong `historical_forward_projection.json`.

## 3. Vì sao kết quả +0,212 m ngày 09/10 chưa loại trừ lỗi này

Kết quả ngày 09/10 vẫn giữ nguyên: wheel +0,284338 m, EKF +0,254816 m,
đóng góp map từ EKF +0,254815 m, SLAM correction −0,042725 m,
tổng map-forward +0,212090 m trong cửa sổ command fresh.

Đó là tính nhất quán **nội bộ theo heading ROS**, không chứng minh quan hệ
heading ROS với hướng scan của tường vật lý. Hướng chuyển động scan độc lập
mới được đo trong đánh giá này. Bỏ offset marker π là đúng để không che lỗi,
nhưng không thể sửa sai extrinsics bằng thay marker/camera.

## 4. Runtime 10/10 — quan sát thụ động đã thực hiện

Snapshot 20 s, khoảng 03:59:55…04:00:15 UTC, dùng tool có sẵn
`tools/heading_lidar_snapshot.py`; không tạo tool bridge mới.

- Bridge PID 3856, EKF PID 4025, SLAM PID 4503, LiDAR PID 4125.
- Static laser PID 4273: x/y=0, z=0,15 m; roll/pitch/yaw=0.
- Marker PID 4570; source không còn offset π, không chỉnh lại.
- `/cmd_vel`: đúng một publisher `agv_safe_keyboard`; đúng một bridge subscriber.
  401 command samples trong snapshot đều zero. **Không chạy idle preflight
  yêu cầu 0 publisher khi teleop đang mở.**
- Bridge publish_odom_tf=false; EKF publish_tf=true; SLAM active,
  scan_topic=/scan_filtered. Không có Nav2/AMCL/map_server trong node list.
- Không cleanup/restart process; không phát thêm transform.
- `/odom` 20,039 Hz; filtered odom 20,043 Hz; IMU 19,498 Hz;
  scan 10,016 Hz; scan_filtered 10,015 Hz; map 0,520 Hz; heading 5,004 Hz.
- map metadata khớp ảnh 10/10: 136×123, resolution 0,05 m,
  origin (−4,843403, −3,401009), yaw=0.
- map→odom translation và yaw **không đổi trong snapshot**;
  odom→base_link X/Y không đổi, yaw span 0,18345°.
- RPM/PWM cuối snapshot =0/0, không có cảnh báo mới trong `/rosout` của snapshot.
  Encoder được tool hiện có ghi kèm; không làm lại bài test encoder.

Timestamp đều tăng, không thấy future stamp:

| Topic | Median receive age | Max receive age |
|---|---:|---:|
| /odom | 2,54 ms | 38,29 ms |
| /odometry/filtered | 19,43 ms | 75,39 ms |
| /scan | 104,90 ms | 115,74 ms |
| /scan_filtered | 110,70 ms | 127,01 ms |
| /imu/data_raw | 1,43 ms | 15,63 ms |

Scan header là thời điểm bắt đầu lượt scan; khoảng 0,1 s ở 10 Hz không tự
chứng minh timestamp lỗi. IMU có một interval tối đa 0,2004 s; không che số liệu.
`tf2_echo` ban đầu báo chưa có frame khi listener mới tạo rồi nhận TF bình thường;
không coi dòng discovery đầu tiên là mất TF liên tục.

**Không có sample chuyển động hôm nay để xác nhận map correction khi xe chạy.**
STABLE dưới đây chỉ là stationary 20 s, không chứng nhận SLAM mọi trạng thái.

### Covariance — ghi nhận riêng, không retune

Filtered pose variance X/Y/yaw đầu snapshot:
4,0434e10 m² / 1,6943e11 m² / 55,4706 rad²;
cuối: 4,7399e10 / 1,9278e11 / 56,6741.
Đây là uncertainty rất lớn và gây covariance overlay khổng lồ trong RViz.
Chưa chứng minh nó gây chuyển động ngược hoặc scan extrinsic sai; không sửa
covariance/gain, không reset EKF. Frame rate và TF nhất quán không chứng nhận
uncertainty đã hợp lý. Cần đánh giá riêng trước khi dùng EKF cho navigation.

Evidence: `passive_snapshot/`, `passive_timing_motion.json`, `topic_endpoints.txt`,
`current_nodes.txt`, `processes.txt`, `tf_*.txt`.

## 5. RViz — không sửa profile đang đúng

`config/agv_mapping_clean.rviz` đã đúng: Fixed Frame map, TopDownOrtho,
Map/LaserScan/Polygon/MarkerArray ON; TF/Odometry/Covariance/Grid OFF;
scan_filtered Points nhỏ, một màu. YAML/defaults kiểm tra PASS.
Ảnh WSL với Orbit và covariance ON không dùng các defaults này.
Không sửa Control Center; không sửa marker hoặc profile Pi.

Operator chạy tại **Ubuntu WSL**, không phải Pi:

```bash
scp nhomtote@tote-pi.local:/home/nhomtote/robot_ws/config/agv_mapping_clean.rviz ~/agv_mapping_clean.rviz
rviz2 -d ~/agv_mapping_clean.rviz
```

Mở profile sạch loại nhiễu hiển thị, **không chữa sensor alignment**.

## 6. Bản vá tối thiểu ĐỀ XUẤT — CHƯA ÁP DỤNG

Nếu static target xác nhận front scan≈180°, left≈−90°, right≈+90°,
đổi **duy nhất** yaw của static base_link→laser từ 0 thành π:

```diff
---x 0 --y 0 --z 0.15 --roll 0 --pitch 0 --yaw 0
+--x 0 --y 0 --z 0.15 --roll 0 --pitch 0 --yaw 3.141592653589793
```

File mapping startup: `start_mapping_tmux.sh`, dòng 383.
Translation, driver/ranges, motor, odom, IMU, EKF, SLAM và marker giữ nguyên.
Patch minh họa lưu tại `PROPOSED_ONLY_laser_yaw_pi.patch`, **chưa apply**.
Đây là script dùng chung các mapping mode: thay đổi này sẽ ảnh hưởng tất cả
mode sử dụng startup đó; phải ghi nhận/duyệt phạm vi sau xác nhận mounting.
Nav startup và startup tổng hiện cũng dùng laser yaw=0; chưa sửa chúng.
Sau khi xác nhận calibration thật, navigation phải dùng cùng extrinsics,
không để mapping π mà navigation 0 trên cùng robot/map.

Backup trước mọi sửa tiềm năng:
`start_mapping_tmux.sh.before_laser_alignment_20261010_040820`
trong thư mục báo cáo này. SHA256 của backup và source hiện tại đều:
`5bd54e5fdb5c23ed1a81af301bcfaf42c2666bd96bafe1186b6dc0f79fad06bf`.
Backup không đồng nghĩa source đã được sửa.

### Tác động phải biết trước khi áp dụng

- **Không đổi static transform giữa lúc đang tích lũy cùng map.** Map hiện tại
  được tạo với sensor extrinsics yaw=0; scan mới theo yaw khác sẽ không tương
  thích với geometry/pose đã tích lũy. Cần phiên SLAM/map mới sau calibration,
  không chỉ restart publisher TF rồi tiếp tục map cũ.
- Không tự restart SLAM/EKF trong phiên này. Trước thay đổi phải để operator
  STOP, thông báo map RAM hiện tại không thể dùng tiếp như map final, và xác nhận
  kế hoạch khởi tạo mapping mới. Không xóa/ghi đè bất kỳ map trên đĩa.
- Map 09/10 được operator xóa có chủ đích; xác nhận đường dẫn không tồn tại,
  không phục hồi hoặc promote. Chưa lưu/chọn map final mới.
- Nếu nghi ngờ calibration được xác nhận, **cần lấy lại map với extrinsics đúng**.
  Không sửa origin/yaw YAML để giả chữa lỗi.

Rollback file nếu bản vá sau này được áp dụng (hiện tại không cần chạy):

```bash
cp -p /home/nhomtote/robot_ws/logs/diagnostics/rviz_forward_mapping_20261010/start_mapping_tmux.sh.before_laser_alignment_20261010_040820 /home/nhomtote/robot_ws/start_mapping_tmux.sh
```

Rollback source không tự thay TF runtime. Phải khởi tạo lại đúng phiên mapping
theo calibration đã duyệt, không trộn hai calibration trong cùng map.

## 7. Kiểm thử và file thay đổi

- Python syntax: `analyze_scan_motion.py`, `summarize_passive.py` PASS.
- Synthetic registration direction/sign/rotation test PASS (`scan_math_test.txt`).
- Offline multistart/repeat-pair scan analysis hoàn thành; không gọi robot API.
- Existing clean RViz YAML/defaults PASS.
- Proposed-only patch: `patch --dry-run --fuzz=0 -p1` PASS; source SHA256 sau
  dry-run vẫn bằng backup. Không chạy apply hoặc reload TF.
- Quan sát topics/TF và timestamp thụ động hoàn thành; không replay bag.
- Core/build/install, existing source/config/scripts/profile: **không sửa**.
- Chỉ tạo diagnostic analyzers, evidence, backup, proposed-only patch và báo cáo
  trong `logs/diagnostics/rviz_forward_mapping_20261010/`.
- Không test lại motor, encoder, PWM, teleop heartbeat hoặc calibration EKF.
- Không thực hiện source fix; chưa có test sau sửa sensor alignment.

## 8. Thao tác tiếp theo cần operator — KHÔNG chạy xe

1. Giữ robot stationary/STOP. Cho biết LiDAR có bị tháo/xoay từ bag 09/10 không.
2. Đặt vật chuẩn đứng dễ nhận biết cách tâm LiDAR 0,5–0,8 m, đúng **phía đầu xe**,
   tránh chạm LiDAR quay; báo `VẬT Ở TRƯỚC`. Codex sẽ ghi/so scan thay đổi với
   baseline để tìm góc vật chuẩn, không yêu cầu operator chạy lệnh ROS.
3. Sau khi ghi front, lần lượt xác nhận vật ở trái/phải nếu cần để loại trừ
   mirroring và xác định offset chính xác. Không quay bánh hoặc nhấc/xoay robot.
4. Chỉ khi đo này xác nhận quan hệ yaw, thống nhất bản vá và ảnh hưởng mapping,
   mới áp dụng/reinitialize SLAM có kiểm soát. Chưa khởi động Nav2 hoặc gửi goal.

## Kết luận trạng thái

PASS về chuyển động dọc body +X dưới đây kế thừa mẫu 09/10 đã xác nhận,
không phải tuyên bố dữ liệu LiDAR hoặc map hôm nay đã đúng với thế giới thật.
RVIZ_VIEW là profile Pi đã kiểm tra; WSL cần mở đúng profile như mục 5.
MAP_ODOM_CORRECTION chỉ STABLE trong stationary snapshot đã ghi.

```text
CMD_VEL_FORWARD: PASS
PHYSICAL_FORWARD: PASS
ODOM_FORWARD: PASS
EKF_FORWARD: PASS
MAP_FRAME_MOTION: UNVERIFIED
MAP_ODOM_CORRECTION: STABLE
LIDAR_ALIGNMENT: UNVERIFIED
RVIZ_VIEW: PASS
MAPPING_READY: NO
NAV2_READY: NO
```

ROBOT MOTION BY CODEX: NONE.
NONZERO CMD_VEL BY CODEX: NONE.
TF/SENSOR/SLAM/EKF RESTARTS: NONE.
CALIBRATION PATCH APPLIED: NO.

## 9. Static target phía trước — xác nhận operator và snapshot mới

Operator xác nhận vật chắn nằm trước đầu xe, robot STOP, LiDAR không bị tháo,
xoay/đụng chạm từ ngày 09/10. Điều này giải quyết câu hỏi mounting giữa hai ngày;
không suy lại calibration đã PASS.

Đã dùng nguyên tool `tools/heading_lidar_snapshot.py`, sau khi đọc cách dùng:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
python3 tools/heading_lidar_snapshot.py --duration 10 \
  --output logs/diagnostics/rviz_forward_mapping_20261010/front_target_snapshot_20261010_1
```

Snapshot UTC ns: 1791605608272423391…1791605618274519585 (10 s).
Ghi 101 scan gốc / 100 scan filtered; frame `laser`, 720 tia. Không có command
nonzero trong 201 mẫu /cmd_vel. Không khởi động driver/bridge/SLAM mới.
Static transform nhận được vẫn (0,0,0,15), quaternion (0,0,0,1).

Phân tích nhiều tia, không lấy một tia gần nhất: median theo thời gian mỗi góc,
sau đó median 40 tia trong sector ±10°. Scan gốc/filtered gần như trùng nhau:

| Góc laser | /scan median (m) | /scan_filtered median (m) | P10…P90 /scan (m) |
|---|---:|---:|---:|
| 0° | 0,991125 | 0,991438 | 0,82465…1,78341 |
| +90° | 0,922813 | 0,922750 | 0,87628…1,17758 |
| −90° | 1,958875 | 1,958875 | 1,10770…1,98995 |
| ±180° | **0,318875** | **0,318875** | **0,30998…0,35240** |

Near-object candidates, range 0,15…0,45 m, valid >80% số scan:

- Mảng 22 tia: bearing trung tâm +174,242°, span 10,515°, range median
  0,340125 m, temporal MAD 1,0 mm (filtered 1,06 mm).
- Mảng 43 tia: bearing trung tâm −169,485°, span 21,029°, range median
  0,318500 m, temporal MAD 0,75 mm (filtered 0,625 mm).
- Chúng nằm hai phía ranh giới ±180°; cùng hướng ROS phía sau nếu yaw laser=0,
  và gần hướng thân +X nếu yaw laser=π. Không diễn giải −180/+180 là hai hướng
  vật lý khác nhau. Test clustering wrap PASS.

**Cụm ứng viên vật chắn rõ nhất nằm gần ±180°, khoảng 0,32 m. Chưa gán chắc chắn
cụm đó là đúng vật operator vừa đặt.** Lý do: so với snapshot nền cũ chỉ 6,58%
của 699 tia finite chung giữ khoảng cách trong ±5 cm; cả cảnh khác đáng kể,
không chỉ một vật xuất hiện. Chênh lệch đó không tự chứng minh robot đã chạy;
có thể do người/vật trong cảnh hoặc tác động khác. Không dùng nền cũ như phép
đối chứng ổn định. Trong scan hiện tại cũng có return gần 0,83 m ở hướng 0°.

Theo yêu cầu một lần đối chứng nếu còn nhiễu, đã yêu cầu operator **chỉ nhấc vật
chắn ra, giữ nguyên robot/scene**, rồi báo `ĐÃ NHẤC VẬT`. Chưa có scan đối chứng
được operator xác nhận tại thời điểm cập nhật này.

File phân tích: `analyze_target_snapshot.py`, `front_target_analysis_1.json`.
Python syntax và circular-cluster self-test PASS. Script chỉ đọc JSONL offline;
mask near-object là điều kiện chọn bằng chứng, không phải filter ROS.

### Các chỗ khai báo TF liên quan đã xác định

| Nguồn | Khai báo hiện tại | Vai trò / phạm vi sửa nếu xác nhận |
|---|---|---|
| start_mapping_tmux.sh:383 | base_link→laser; yaw=0, z=0,15 | Nguồn đang chạy trong agv-map-ekf; bản vá tối thiểu bắt đầu ở đây |
| start_nav2_tmux.sh:189 | base_link→laser; yaw=0, z=0,15 | Navigation cần cùng extrinsics sau khi calibration được duyệt; chưa sửa/start |
| start_agv_tmux.sh:142 | base_link→laser; yaw=0, legacy z=0 | Startup legacy, không chạy trong mode này; không tự sửa ngoài phạm vi |
| src/pi_esp32_bridge/launch/robot.launch.py:101–103,142 | laser_yaw default=0; truyền vào static publisher | Launch tùy chọn cần truyền calibration đúng khi dùng; không chạy trong mode này |
| src/pi_esp32_bridge/urdf/tote_robot.urdf:8–11 | base_link→laser_link, identity | Frame khác với scan frame laser; không tự xoay URDF để chữa frame laser |

Preflight hiện kiểm tra tồn tại TF/z=0,15 và ownership, không kiểm chứng yaw
mounting bằng vật chuẩn. Do đó PASS cũ không loại trừ lỗi extrinsic này.
Không sửa preflight hoặc tạo static publisher thứ hai.

Backup mapping startup và proposed-only patch tại mục 6 vẫn giữ nguyên;
chưa sửa source hoặc áp dụng patch vào runtime. Không cần sửa encoder/PWM/
teleop/EKF/IMU/SLAM tuning/Control Center để làm bài đo này.

### Điều kiện áp dụng và kế hoạch runtime, chưa thực thi

1. Đo 10 s sau khi operator báo đã nhấc vật. So sánh trực tiếp với snapshot
   target mới ở trên (không dùng nền cũ): cụm ±180° phải mất/tăng range rõ,
   các vùng nền đủ ổn định. Nếu không, chưa xác nhận target và không đổi TF.
2. Nếu đủ bằng chứng: xác nhận physical front được biểu diễn gần laser ±180°;
   bản vá yaw=π chỉ là extrinsic, không đổi heading/quaternion odom hoặc marker.
3. Trước apply/restart, cần operator chấp thuận kết thúc map RAM cũ, giữ STOP
   và thoát teleop. Dừng SLAM cũ ở window 9 trước thay laser TF ở window 5.
   Xác định PID/publisher cũ đã thoát rồi mới start đúng một static publisher
   với yaw đúng. Không chồng publisher để đổi calibration.
4. Start SLAM mới với cấu hình tuning không đổi; map/pose graph mới, không
   deserialize hoặc tiếp tục map tạo bằng extrinsics cũ. Có thể giữ bridge,
   IMU, EKF và LiDAR đang khỏe, không cần reboot hoặc restart cả stack.
5. Kiểm chứng target hướng body +X sau đổi TF rồi preflight idle trước manual
   mapping. Chưa Nav2, chưa final-map selection, không tự phát motion command.

**Trạng thái hiện tại:**

```text
FRONT_TARGET_CANDIDATE_LASER_ANGLE: NEAR ±180 DEG
FRONT_TARGET_CANDIDATE_RANGE: 0.318875 m (sector median)
LIDAR_YAW_180_CONFIRMED: NO
REASON: awaiting one remove-target control to establish object identity
PATCH_PREPARED: YES / PROPOSED ONLY
PATCH_APPLIED: NO
READY_TO_APPLY_AND_REMAP: NO
TF_MODIFIED: NO
SLAM_RESTARTED: NO
ROBOT_MOVEMENT_BY_CODEX: NONE
```

## 10. Đối chứng hoàn tất, sửa laser TF và khởi tạo map sạch

Operator xác nhận `ĐÃ NHẤC VẬT`. Chạy đúng snapshot 10 s đã chuẩn bị:
`front_target_removed_20261010_1/`. Không phát command nonzero, không thay
vị trí robot, không replay bag. So trực tiếp với snapshot có thùng, không dùng
nền cũ khác cảnh để xác nhận target.

### Kết quả vật chắn trước xe

| Laser sector ±10° | Có thùng /scan (m) | Nhấc thùng /scan (m) | Thay đổi |
|---|---:|---:|---:|
| 0° | 0,991125 | 0,987250 | −0,003875 m |
| +90° | 0,922813 | 0,923500 | +0,000687 m |
| −90° | 1,958875 | 1,959312 | +0,000437 m |
| ±180° | **0,318875** | **1,216625** | **+0,897750 m** |

Scan filtered cùng kết quả (khác scan gốc <0,4 mm tại sector 0/+90).
**68/68 tia** near-object trong vùng ±25° quanh laser 180° tăng range >0,30 m.
93,43% trong 609 tia finite nền ngoài vùng đó giữ range trong ±5 cm.
Cụm có thùng temporal MAD khoảng 0,6…1,1 mm, không phải một tia nhiễu.

Do vật operator đặt **trước đầu xe** biến mất đúng vùng laser ±180°, combined
với registration độc lập 177,74° và mounting không thay đổi từ 09/10:
**LIDAR_YAW_180_CONFIRMED: YES** — xác nhận đảo front/back gần 180°.
Không coi 177,74° là fine-calibration hoặc khẳng định sai số lắp nhỏ bằng 0.
Không cần đảo range order/gyro/encoder/quaternion robot.

Evidence máy đọc: `target_removal_control.json`; analyzer hiện có trong thư mục
diagnostic được bổ sung `--removed` để tái lập phép đối chứng. Python syntax PASS.

### Patch đã áp dụng: chỉ 2 dòng yaw

- `start_mapping_tmux.sh:383`: static base_link→laser yaw 0→π.
- `start_nav2_tmux.sh:189`: cùng yaw 0→π, để Nav2 sau này không dùng extrinsics
  khác mapping trên cùng robot. Chỉ chuẩn bị startup; **không start Nav2**,
  không sửa Nav2/AMCL tuning hoặc selected map.

Giữ x/y=0, z=0,15 m, roll/pitch=0. `base_link` convention và toàn bộ dynamic TF
không đổi. Không đổi marker, footprint, encoder, PWM, motor, firmware, IMU,
EKF/SLAM config, driver LiDAR hoặc Control Center.

Backup:

- `start_mapping_tmux.sh.before_laser_alignment_20261010_040820`.
- `start_nav2_tmux.sh.before_laser_alignment_20261010`.

Diff chính xác: `APPLIED_mapping_laser_yaw.diff`, `APPLIED_nav_laser_yaw.diff`.
Mỗi startup thay đúng một dòng; `bash -n` cả hai PASS. Unit math π:
laser 180°→body 0°, laser +90°→body −90°, laser −90°→body +90° PASS.

`start_mapping_tmux.sh` là startup dùng chung: extrinsics đúng này được dùng
cho các mapping mode của script, không thay tuning riêng của profile.
Legacy `start_agv_tmux.sh` và `robot.launch.py` chưa chỉnh: không chạy trong
mode này. Nếu dùng launch legacy sau này phải truyền/calibrate cùng laser yaw;
không coi legacy startup đã được xác nhận đồng bộ. Không xoay `laser_link` URDF
khác scan frame `laser` chỉ để làm RViz đẹp.

### Runtime chuyển đổi an toàn, không restart cả stack

Đã thông báo map RAM cũ không tương thích với extrinsics mới trước chuyển đổi.
Kiểm tra PID/parent/pane hiện tại rồi gửi Ctrl-C đúng pane:

1. `tmux send-keys -t agv-map-ekf:10.0 C-c`: safe keyboard PID 5096 thoát,
   cleanup của teleop gửi STOP; xác nhận `/cmd_vel` publisher=0.
2. `tmux send-keys -t agv-map-ekf:9.0 C-c`: launch cũ và SLAM PID 4503 thoát sạch.
3. `tmux send-keys -t agv-map-ekf:5.0 C-c`: static PID 4273 thoát;
   xác nhận old PIDs không còn và `/tf_static` publisher=0 trước start mới.
4. Khởi động lại đúng static publisher tại pane 5.0:

```bash
source /home/nhomtote/robot_ws/agv_env.sh
cd /home/nhomtote/robot_ws
ros2 run tf2_ros static_transform_publisher \
  --x 0 --y 0 --z 0.15 --roll 0 --pitch 0 \
  --yaw 3.141592653589793 --frame-id base_link --child-frame-id laser
```

5. Sau khi xác nhận TF mới, start SLAM mới tại pane 9.0 bằng lệnh/config đã dùng:

```bash
source /home/nhomtote/robot_ws/agv_env.sh
cd /home/nhomtote/robot_ws
ros2 launch slam_toolbox online_async_launch.py use_sim_time:=false \
  slam_params_file:=/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/slam_tuned.yaml
```

Static mới PID 17428, SLAM mới PID 17611, lifecycle ACTIVE. Không load pose graph
hoặc map cũ. Map RAM mới **87×88**, 0,05 m/cell, origin (−1,756512,−2,258827);
map cũ 136×123 không dùng tiếp. Không save/delete/overwrite map đĩa.

**Giữ nguyên PID** bridge 3856, EKF 4025, LiDAR 4125; IMU relay, chassis, heading
không restart. Tmux session/window/pane layout giữ nguyên, teleop vẫn window 10.
Không restart web/OLED hoặc thay network. Không tạo duplicate publisher.

### Kiểm thử sau sửa

- `/tf_static` đúng 1 publisher, chỉ base_link→laser. Quaternion (0,0,1,≈0),
  yaw 180°, translation (0,0,0,15) xác nhận cả tf2_echo và raw message snapshot.
- Áp TF mới vào 68 điểm vật đã ghi: median body forward X **+0,323588 m**,
  body left Y +0,022967 m. Vật trước xe trở về phía body +X; đây là phép kiểm
  toán học với TF mới, không giả làm một lần đặt lại vật hoặc chạy xe mới.
- SLAM mới ACTIVE, map mới live. Nav2/AMCL/map_server OFF.
- `tools/mapping_preflight.sh` hoàn thành **FULL PASS**, gồm cả log-history
  checks không encoder-discontinuity/TF-old-data/odom-pose spam.
- Rate: odom 20,024 Hz; IMU 19,338 Hz; filtered odom 20,001 Hz;
  scan và scan_filtered 10,015 Hz; map 0,567 Hz; heading 5,004 Hz.
- Publisher: odom/filtered/map/heading mỗi topic=1; cmd_vel=0; tf_static=1.
  Dynamic owners chỉ EKF + SLAM; pairs map→odom, odom→base_link đúng.
- Idle RPM 0/0, safety watchdog STOP. `after_fix_snapshot_20261010_1` cũng
  ghi PWM 0/0 từ telemetry. Không gửi nonzero Twist.

Evidence: `after_fix_preflight.txt`, `after_fix_laser_tf.txt`,
`fresh_map_metadata.txt`, `fresh_slam_startup.txt`, `after_fix_snapshot_20261010_1/`,
`before_alignment_fix_processes.txt`, `after_alignment_fix_processes.txt`.

Covariance lớn đã nêu ở mục 4 vẫn tồn tại; không sửa/reset EKF để che cảnh báo.
PASS preflight chứng nhận các gate runtime hiện hành, không giải quyết uncertainty
hay chứng nhận Nav2 sẵn sàng. Navigation map chưa được lấy/duyệt/chọn.

### Chuyển động thực tế sau sửa: CHƯA CHẠY

Operator đã cấp quyền xung giới hạn, nhưng mới xác nhận nhấc thùng và STOP.
Chưa xác nhận **robot đang trên sàn bằng, khu vực đủ trống, người vận hành ở
cạnh sẵn sàng STOP**. Đã hỏi đúng điều kiện thực tế đó, không xin lại quyền từng
lệnh. Vì vậy không gửi xung motor và không tuyên bố RViz forward sau sửa đã
được operator quan sát. Khi đủ điều kiện, kiểm tra scan/publisher freshness rồi
mới thực hiện một xung ≤0,05 m/s, ≤1 s, STOP có giới hạn, giám sát hành trình
≤0,1 m thực (không giả định numeric cmd_vel bằng vận tốc vật lý).

MAPPING SOFTWARE / PASSIVE GATES: READY.
PHYSICAL POST-FIX MOTION TEST: WAITING_FOR_SAFE_SETUP_CONFIRMATION.

### Rollback source (chỉ khi cần, không thực thi)

```bash
cp -p /home/nhomtote/robot_ws/logs/diagnostics/rviz_forward_mapping_20261010/start_mapping_tmux.sh.before_laser_alignment_20261010_040820 /home/nhomtote/robot_ws/start_mapping_tmux.sh
cp -p /home/nhomtote/robot_ws/logs/diagnostics/rviz_forward_mapping_20261010/start_nav2_tmux.sh.before_laser_alignment_20261010 /home/nhomtote/robot_ws/start_nav2_tmux.sh
```

Rollback cần kết thúc map RAM mới và restart riêng TF/SLAM đúng calibration,
không trộn extrinsics trong một map. Không tự rollback về yaw=0 đã đo là sai
để tiếp tục mapping. Source và runtime đang dùng yaw=π đúng bản vá.

### Latest status — supersedes các trạng thái pending ở mục trước

```text
LIDAR_YAW_180_CONFIRMED: YES
LASER_TF_YAW: 180 DEG
LASER_TF_Z: 0.150 m
STATIC_TF_PUBLISHERS: 1
PATCH_APPLIED: YES
OLD_MAPPING_STOPPED: YES
CLEAN_SLAM_MAP_STARTED: YES
MAPPING_PREFLIGHT: PASS
CMD_VEL_PUBLISHERS: 0
CMD_VEL_FORWARD: PASS (accepted prior evidence)
PHYSICAL_FORWARD: PASS (operator prior evidence)
ODOM_FORWARD: PASS (accepted prior evidence; no retest)
EKF_FORWARD: PASS (accepted prior evidence; no retest)
MAP_FRAME_MOTION: UNVERIFIED (post-fix motion not run)
MAP_ODOM_CORRECTION: UNVERIFIED (post-fix moving state)
LIDAR_ALIGNMENT: PASS (front/back and corrected TF; not fine-angle calibration)
RVIZ_VIEW: PASS (existing Pi clean profile; WSL visual confirmation pending)
MAPPING_READY: YES (software/passive)
NAV2_READY: NO
POST_FIX_PHYSICAL_MOTION_TEST: NOT_RUN
ROBOT_MOVEMENT_BY_CODEX: NONE
NONZERO_CMD_VEL_BY_CODEX: NONE
```

Mapping stack giữ chạy với map mới. Chưa khởi động lại teleop sau khi đã dừng
để đảm bảo idle publisher gate; operator có thể mở lại bằng `agv-teleop` sau khi
hoàn tất kiểm chứng an toàn. Không yêu cầu chạy lại `agv-map-ekf` trên stack
đang chạy hoặc lấy lại các bài test baseline.
