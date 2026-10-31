# AGV SLAM tuning and A/B framework — 2026-09-29

## 1. Baseline hiện tại

- Mapping-only runtime vẫn dùng `map -> odom` từ `slam_toolbox`, `odom -> base_link` từ bridge và static `base_link -> laser` tại z=0.150 m.
- Stationary acceptance: `/odom` 20.0 Hz, `/scan` khoảng 10.0 Hz, `/map` 0.500 Hz; không có Nav2/AMCL và không có publisher `/cmd_vel`.
- Trạng thái cuối là RAW với filter sidecar tắt; runtime `mapping_pwm` được khôi phục về 130 như trước restart, không sửa config hoặc firmware motor.
- Baseline map `maps/demo_home/home_demo_baseline.yaml/.pgm` là 195 x 186 cell, resolution 0.05 m/cell.
- Metric baseline: 16,713 known cell, 3,140 occupied cell, 570 occupied component; 440 component nhỏ (<=5 cell), gồm 882 cell. Đây là dấu hiệu định lượng của speckle/fragmentation, nhưng chưa đủ để quy toàn bộ nguyên nhân cho LiDAR hay odometry.
- Không thấy `Failed to compute odom pose`. Một vài queue-drop chỉ xuất hiện lúc lifecycle startup, không spam liên tục.

## 2. Odom audit

Tool: `tools/odom_quality_report.py`

Kết quả đứng yên trong 6 giây sau thay đổi:

- 121 sample; header và receive rate 20.000 Hz.
- header dt min/mean/max/std = 0.0398/0.0500/0.0603/0.0100 s.
- message age mean khoảng 1.12 ms; không zero stamp, future stamp, stale stamp hoặc non-positive dt.
- frame đúng: `odom`, child đúng: `base_link`.
- vx=0, wz=0, không pose jump/yaw discontinuity khi robot đứng yên.

Chạy lại:

```bash
cd ~/robot_ws
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI=file://$HOME/cyclonedds_wsl.xml
export ROS2CLI_NO_DAEMON=1
source ~/sllidar_ws/install/setup.bash
source ~/robot_ws/install/setup.bash
./tools/odom_quality_report.py --topic /odom --duration 10
```

## 3. Covariance

Covariance cũ có zero trên các trục z/roll/pitch và lateral rates không được encoder quan sát. Zero mang nghĩa độ tin cậy tuyệt đối nên không phù hợp cho consumer như `robot_localization`.

Bridge hiện đọc các diagonal từ parameter:

- pose `[x,y,z,roll,pitch,yaw] = [0.01, 0.04, 1e6, 1e6, 1e6, 0.08]`
- twist `[vx,vy,vz,vroll,vpitch,wz] = [0.02, 1e6, 1e6, 1e6, 1e6, 0.04]`

Lý do: giữ mức x/vx cũ; y ít đáng tin hơn x với differential drive; yaw tích phân từ chênh lệch encoder được giảm độ tin cậy; các trục không quan sát nhận variance rất lớn thay vì 0. Đây là parameter có thể A/B, không thay đổi công thức odometry, CPR, signs hay geometry.

## 4. Test quay 360 độ do người dùng điều khiển

Tool `tools/odom_rotation_test.py` chỉ subscribe `/odom`, không import/publish Twist và không điều khiển robot.

```bash
cd ~/robot_ws
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI=file://$HOME/cyclonedds_wsl.xml
source ~/robot_ws/install/setup.bash
./tools/odom_rotation_test.py
```

Nhấn Enter khi robot đứng yên, tự teleop gần đúng một vòng ở terminal khác, dừng hẳn rồi nhấn Enter lần hai. Tool báo yaw đầu/cuối, tổng góc tích lũy, closure error và error so với 360 độ. Test vật lý chưa chạy trong phiên này vì Codex không được phép điều khiển robot.

## 5. Laser filter

Giữ nguyên `config/laser_filter_mapping.yaml`: range filter 0.15–10.0 m và speckle filter nhẹ (window 2, max range 4.0 m, max difference 0.10 m). Không dùng median và không cắt vùng góc/tường.

Stationary synchronized comparison trên 30 scan cho kết quả 720 beams/scan và 0 beam thay đổi. Điều này đúng với filter bảo thủ: nó không sửa dữ liệu hợp lệ; hiệu quả đối với outlier phải được đánh giá khi chạy tuyến A/B thật.

- RAW: `/scan`
- FILTERED/TUNED: `/scan_filtered`

## 6. SLAM profiles

- `config/slam_baseline.yaml`: bản sao đúng của config mapping đang hoạt động, `/scan`.
- `config/slam_filtered.yaml`: chỉ đổi sang `/scan_filtered`.
- `config/slam_tuned.yaml`: dựa trên filtered và chỉ đổi bốn parameter:
  - `minimum_time_interval`: 0.5 -> 0.2 s, cho phép nhận scan tới 5 Hz khi quay.
  - `minimum_travel_heading`: 0.10 -> 0.05 rad, giảm bước góc giữa scan được thêm.
  - `scan_buffer_size`: 10 -> 20, giữ thêm lịch sử local matching.
  - `link_match_minimum_response_fine`: 0.10 -> 0.15, loại link local rất yếu sớm hơn.

Không đổi correlation search, loop-closure gates, solver hoặc transform timing. Cả ba profile đã được launch thử đứng yên: active, nhận đúng scan topic, publish `/map`, không có `Failed to compute odom pose` hoặc ERROR/FATAL.

## 7. Wheel-only EKF test

`config/ekf_wheel_test.yaml` dùng `/odom`, fuse duy nhất `vx` và `wz`; không fuse pose và twist cùng nguồn encoder. `world_frame=odom`, `two_d_mode=true`, `publish_tf=false`.

Stationary test:

- `/odometry/filtered`: 20.0 Hz, output scheduling std khoảng 0.000065 s.
- message age trung bình khoảng 44.6 ms so với raw khoảng 1.1 ms.
- vx/wz/yaw đều bằng 0 lúc đứng yên, nên chưa có bằng chứng dynamic smoothing tốt hơn.
- Khi dừng bridge, không nhận được bất kỳ `/tf` message nào từ EKF trong 3 giây: endpoint của node tồn tại nhưng `publish_tf=false` thực sự im lặng.

Status: **NOT PROMOTED**. Bridge vẫn là nguồn duy nhất của `odom -> base_link`; SLAM không dùng `/odometry/filtered`. Bridge chưa có parameter tắt TF sạch, nên không tạo mode EKF-own-TF và không hack architecture.

## 8. A/B mapping commands

Mỗi mode kiểm tra session xung đột và in rõ MODE, scan topic, odom source, SLAM config, Nav2 OFF và AMCL OFF. Teleop chỉ là shell hướng dẫn, không tự start.

```bash
# A — RAW scan + bridge wheel odom/TF
agv-map-raw
~/robot_ws/save_demo_map.sh home_demo_raw

# B — FILTERED scan + cùng bridge wheel odom/TF
agv-map-filtered
~/robot_ws/save_demo_map.sh home_demo_filtered

# Candidate tuning — FILTERED scan + conservative SLAM changes
agv-map-tuned
~/robot_ws/save_demo_map.sh home_demo_tuned

# Diagnostic only: filtered mapping + wheel-EKF sidecar, no EKF TF
agv-map-ekf-test
~/robot_ws/save_demo_map.sh home_demo_ekf_test
```

`home_demo_ekf_test` không phải bản đồ dùng pose EKF: SLAM vẫn đi theo bridge TF. Nó chỉ cho phép đo `/odom` và `/odometry/filtered` đồng thời. Không so sánh map C như một EKF improvement thật.

Để A/B công bằng, người dùng cần chạy cùng tuyến, cùng tốc độ quay thấp, cùng điểm đầu/cuối và cùng mức coverage. Dừng session mapping hiện tại sạch trước khi chuyển mode; script sẽ từ chối tạo stack trùng.

## 9. Map quality metrics

Tool không chỉnh map; YAML được dùng để resolve PGM và thresholds. Nó báo kích thước/resolution, known/unknown/occupied/free, occupied ratios, 8-connected components, isolated/small speckles và wall-like component statistics. PNG debug tô small components màu đỏ.

```bash
cd ~/robot_ws
./tools/map_quality_report.py \
  maps/demo_home/home_demo_raw.yaml \
  maps/demo_home/home_demo_filtered.yaml \
  maps/demo_home/home_demo_tuned.yaml \
  --labels RAW FILTERED TUNED \
  --debug-dir maps/demo_home/metrics
```

So sánh chính: small-speckle cells/components giảm, wall-like occupied share tăng, trong khi known coverage tương đương. Không kết luận từ occupied ratio đơn lẻ vì coverage khác nhau làm metric lệch.

## 10. IMU template và giới hạn còn lại

`config/ekf_wheel_imu_template.yaml` là template tương lai, không chạy hiện tại. Nó ưu tiên wheel `vx` + IMU `angular_velocity.z`, two-dimensional mode. Chỉ cân nhắc orientation yaw sau khi frame/mounting/calibration đáng tin; magnetometer BNO055 phải test nhiễu motor trước khi fuse.

Không có IMU thì EKF wheel-only không cung cấp quan sát yaw độc lập, do đó không thể sửa systematic yaw drift. TODO khi BNO055 đến: kiểm axis, timestamp, covariance, bias gyro khi đứng yên, nhiễu motor, sau đó mới tạo architecture một nguồn duy nhất cho `odom -> base_link`.

## 11. Files và backups

Files sửa/tạo:

- sửa `pi_esp32_bridge/cmd_vel_uart.py`, `config/robot.yaml`
- tạo ba SLAM profile, hai EKF config/template
- tạo ba tool trong `tools/`
- sửa `start_mapping_tmux.sh`, `save_demo_map.sh`, `~/.bashrc`
- tạo debug baseline `maps/demo_home/metrics/baseline_map_quality.png`

Backups giữ nguyên với suffix `.bak_slam_tuning_2026_09_29`:

- `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py`
- `src/pi_esp32_bridge/config/robot.yaml`
- `start_mapping_tmux.sh`
- `save_demo_map.sh`
- `~/.bashrc`
- `AGV_STARTUP_STATUS.txt`

Không sửa firmware, serial protocol, odometry math, encoder CPR/signs, wheel geometry, PWM/frequency, DDS/Tailscale, LiDAR transform, chassis orientation, Nav2 tuning hoặc map cũ. Build `colcon build --symlink-install` thành công.
