# AGV Progress - 2026-09-26

## 1. Mapping

- ROS2 Jazzy trên Raspberry Pi 5.
- SLLIDAR C1 hoạt động.
- Odometry hoạt động.
- SLAM Toolbox mapping thành công.
- Map đã lưu:

  - maps/totet_nav_map.yaml
  - maps/totet_nav_map.pgm

- Map size:
  - 589 x 550
  - resolution 0.05 m/pixel

## 2. USB/runtime

Đã xác nhận:

- ESP32 dùng physical USB path: usb-0:1:1.0
- LiDAR C1 dùng physical USB path: usb-0:2:1.0

Không dùng Python serial probe lúc startup vì từng gây treo.

Motor runtime đang hoạt động với:

- PWM khoảng 120
- PWM frequency 1000 Hz

## 3. TF

TF đúng khi navigation:

map
 -> odom
   -> base_link
     -> laser

- map -> odom: AMCL
- odom -> base_link: odometry bridge
- base_link -> laser: static TF zero-offset tạm thời

Không được tạo static map -> odom.
Không được tạo static odom -> base_link.

## 4. AMCL

Map server và AMCL active.

Sau khi dùng RViz 2D Pose Estimate:

- map -> odom xuất hiện đúng
- AMCL localization hoạt động
- RViz Global Status OK

Ví dụ transform map -> odom đã quan sát được:

Translation approximately:
x = 6.019
y = 7.810

Yaw approximately:
136.936 deg

## 5. RViz

RViz chạy thành công qua MobaXterm X11 forwarding.

DISPLAY ví dụ:

localhost:10.0

Mở RViz:

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
source ~/sllidar_ws/install/setup.bash
source ~/robot_ws/install/setup.bash
rviz2

RViz:

- Fixed Frame = map
- Map topic = /map
- Map Durability = Transient Local
- LaserScan = /scan
- TF enabled

## 6. Nav2

Nav2 đã chạy và robot đã di chuyển bằng goal.

Các lifecycle node cần ACTIVE:

- controller_server
- planner_server
- bt_navigator
- behavior_server
- smoother_server
- velocity_smoother

Đã gặp trường hợp:
- controller_server active
- planner_server inactive
- bt_navigator inactive
- behavior_server inactive
- velocity_smoother inactive

Phải activate chúng trước khi gửi goal.

Commands:

ros2 lifecycle set /planner_server activate
ros2 lifecycle set /bt_navigator activate
ros2 lifecycle set /behavior_server activate
ros2 lifecycle set /velocity_smoother activate

Kiểm tra:

ros2 lifecycle get /controller_server
ros2 lifecycle get /planner_server
ros2 lifecycle get /bt_navigator
ros2 lifecycle get /behavior_server
ros2 lifecycle get /smoother_server
ros2 lifecycle get /velocity_smoother

Tất cả cần:

active [3]

## 7. Goal

RViz 2D Goal Pose hoạt động.

Robot pose AMCL đã đo ví dụ:

x = -0.08597
y = 0.05241

orientation:
z = 0.69360
w = 0.72036

yaw khoảng 87.8 độ.

Nav2 đã nhận goal và robot đã chạy thực tế.

## 8. Stop Nav2

Một lần publish cmd_vel = 0 không đủ vì các node Nav2 có thể tiếp tục publish.

Cách dừng đã thử và hoạt động:

ros2 lifecycle set /bt_navigator deactivate || true
ros2 lifecycle set /controller_server deactivate || true
ros2 lifecycle set /velocity_smoother deactivate || true
ros2 lifecycle set /behavior_server deactivate || true

timeout 2 ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist \
"{linear: {x: 0.0}, angular: {z: 0.0}}" || true

## 9. Network

WSL NAT gặp vấn đề kết nối Pi qua Windows Mobile Hotspot.

Pi hiện từng có IP:

192.168.137.149

Windows ping Pi được nhưng WSL không ping được.

Tạm thời dùng MobaXterm X11 để chạy RViz trực tiếp từ Pi.

## 10. Việc cần làm tiếp

1. Sửa start_nav2_tmux.sh để tự activate đầy đủ lifecycle node.
2. Tạo lệnh agv-stop.
3. Tạo lệnh agv-nav đơn giản sau reboot.
4. Không cần activate lifecycle thủ công mỗi lần.
5. Hiển thị global/local costmap và planned path trong RViz.
6. Test nhiều goal ngắn trước.
7. Sau đó mới tăng khoảng cách navigation.

## Final automation

Đã tạo các lệnh vận hành:

- `agv-nav`: dựng navigation stack sau reboot.
- `agv-stop`: dừng Nav2 và ép cmd_vel về 0.
- `agv-resume`: activate lại Nav2 lifecycle sau khi stop.
- `agv-rviz`: mở RViz qua MobaXterm X11.

Navigation startup tự dùng:

- ESP32 physical USB path usb-0:1:1.0
- SLLIDAR C1 physical USB path usb-0:2:1.0
- map maps/totet_nav_map.yaml

Không dùng Python serial probing.

Navigation session dùng tmux `agv-nav`:

0:shell
1:odom
2:lidar
3:nav2
4:monitor
5:tf
6:safety

Lifecycle activation tự động bao gồm:

map_server
amcl
planner_server
controller_server
smoother_server
behavior_server
velocity_smoother
bt_navigator

Stop routine đã được giữ theo phương pháp thực tế đã dừng robot thành công:
deactivate navigation/control nodes và publish zero Twist lặp lại.
