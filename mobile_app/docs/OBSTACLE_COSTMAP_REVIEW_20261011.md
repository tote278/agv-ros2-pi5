# TOTET AGV — Costmap và tránh vật cản: audit read-only 2026-10-11

## Kết luận

Đã sửa phần Web gây hiểu nhầm kích thước vật cản và làm scan rõ hơn. Không
thay đổi thuật toán Nav2, params live hay YAML. Radius.18m/scaling4.0 giữ
nguyên; **7.0 chưa được kiểm chứng trên robot, không lưu vĩnh viễn**.
Không có Goal/nonzero cmdvel hay chuyển động Codex trong audit.

## Runtime thật 08:01:26 UTC

GetParameters qua ROS domain7, subscribe read-only, không publisher/action.
Chi tiết tại `../test_reports/initialpose_lidar_20261011/navigation_readonly.json`.

- Local plugins obstacle+inflation, frame odom,40×40,.05m. Global
  static+obstacle+inflation, frame map,104×105,.05m.
- Cả hai radius.18,scaling4.0; footprint X±.07/Y±.13,padding.02.
  Không có keepout plugin trong danh sách runtime. Inscribed≠occupied:
  đó là vùng ràng buộc collision tâm robot theo padded footprint.
- Scan source `/scan`, marking/clearing true, obstacle.05..2.5m,
  raytrace.05..3m, observation_persistence0, expected_update_rate0,
  inf_is_valid=false. Có cơ chế clearing, nhưng `persistence=0` không chứng
  minh mọi ô cũ sẽ tự hết hạn: cần tia clearing đi qua ô đó.
- Scan720 tia:634valid,86inf,0zero/NaN. No-return không được coi là free;
  inf_is_valid=false nghĩa không dùng các tia +inf làm raytrace clearing.
  Đây là giả thuyết cần đối chứng với vùng ghost, **không kết luận driver lỗi**,
  không đổi param/convert no-return thành vùng trống.

| Layer | Lethal100 | Inscribed99 | Inflation1..98 | Free | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Map tĩnh | 935 | 0 | 0 | 3648 | 6337 |
| Global obstacle riêng | 451 | 0 | 0 | 8334 | 2135 |
| Global tổng | 1320 | 2205 | 2592 | 3019 | 1784 |
| Local obstacle riêng | 165 | 0 | 0 | 1435 | 0 |
| Local tổng | 165 | 270 | 466 | 699 | 0 |

Lớp tổng có hơn nhiều ô màu so với lethal thực, là chi phí collision/inflation,
không phải tất cả đều là tường hay điểm scan. Counts không cùng sensor epoch
chính xác, không dùng phép trừ counts để kết luận vật cản di chuyển. Chưa làm
đối chứng operator nhấc vật, nên **dynamic clearing/ghost persistence NOT TESTED**.

## So sánh độc lập factor4→7, radius không đổi

Padded inscribed radius.09m; padded circumscribed≈.1749m. Theo
[source InflationLayer Jazzy](https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_costmap_2d/include/nav2_costmap_2d/inflation_layer.hpp),
ngoài inscribed: raw cost≈floor(252exp(−factor×(distance−.09))).

| Cách điểm lethal | Factor4 raw cost | Factor7 raw cost |
| --- | ---: | ---: |
| .10m | 242 | 234 |
| .12m | 223 | 204 |
| .15m | 198 | 165 |
| .18m | 175 | 134 |

Đây là raw Nav2 cost0..255, **khác** OccupancyGrid translation−1..100 trên
Web. Kernel quantize theo resolution.05m; không diễn giải radius liên tục
thành clearance vật lý tuyệt đối. Factor7 làm gradient giảm nhanh hơn, không
thu nhỏ footprint, vùng lethal hay inscribed. Không đảm bảo giảm quay hoặc
có đường đi trong hành lang hẹp. Không hạ safety distance/collision check.

## DWB và quay tại chỗ

Runtime FollowPath DWB,critics RotateToGoal/Oscillation/BaseObstacle/
GoalAlign/PathAlign/PathDist/GoalDist. PathAlign/PathDist24;GoalAlign/GoalDist18;
Oscillation1, reset_dist.05m/reset_angle.2rad. min_vel_x/min_speed_xy0,
max_vel_x.10,max_vel_theta.30,sim_time1.2,vx_samples12,vtheta_samples16.
Window tiến tối đa khoảng.12m trong rollout nên score alignment/path/obstacle
có thể ảnh hưởng mạnh trong không gian hẹp. Có mẫu v=0 cho quay tại chỗ;
đây là khả năng cấu hình, **không phải nguyên nhân đã chứng minh**. Không so
sánh weights đơn lẻ nếu chưa có raw critic scores và trajectory lựa chọn.

BT default runtime là `totet_nav_direct.xml`; XML không có Spin/BackUp recovery.
Web không override behavior_tree của Goal. DWB vẫn có thể tạo angular command
mà không gọi Spin action. Chưa có Goal thật trong audit nên chưa xác nhận
BT tree loaded của một hành trình hoặc nguyên nhân Failed to make progress.
Velocity Smoother runtime OPEN_LOOP/max[.10,0,.30] giữ nguyên.

## Web đã sửa, phần tiếp theo

Native cell.05m không bị phóng lên.10m khi decimation stride2. Cost100 đỏ,
99 cam,1..98 tím/amber; tắt Inflation không còn gộp99 thành vật cản cứng.
LiDAR cyan3.5px/.95 render sau costmaps và xóa stale, giữ TF/yawπ chính xác.
Robot footprint không thay đổi. Những thay đổi này chỉ visualization, không
chứng nhận chính sách tránh vật cản robot đã cải thiện.

Để kiểm chứng factor7 cần một phiên operator riêng: cùng map/pose/vật cản,
ghi plan, local/global costmap, selected trajectory/critic scores, cmdvel,
actual motion; thử riêng factor4 rồi7, không đổi DWB đồng thời. Chỉ persist7
khi PASS clearance, tiến triển, clearing và giảm rotation; nếu không rollback4.
**Không tự kích hoạt phiên thử này trong task Web.** DWB weights/Obstacle
Layer/BT sẽ giữ nguyên cho tới khi có bằng chứng motion/score đủ rõ.
