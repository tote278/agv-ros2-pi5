# Kiến trúc staging — giữ Nav2 điều khiển

```mermaid
flowchart TD
  Web[Web hiện hữu: một Goal hoặc mission] --> Queue[Mission queue trong API hiện hữu]
  Queue --> Gates[PIN / receipt NAVIGATION_SUPERVISED / lease / STOP ACK / ARM]
  Gates --> Handler[Handler /api/v1/nav/goal hiện hữu]
  Handler --> Action[NavigateToPose hiện hữu]
  RViz[RViz /goal_pose] --> Mode[Gate RVIZ hiện hữu]
  Mode --> BT[BT Navigator]
  Action --> BT
  BT --> Navfn[Navfn GridBased + Costmap]
  Navfn --> DWB[DWB + smoother]
  DWB --> Adapter[Navigation adapter]
  Adapter --> MUX[MUX sole /cmd_vel publisher]
  MUX --> Bridge[Bridge R1 → ESP32 → motor]
  Navfn -. /plan .-> AI[PPO observer STAGED]
  Scan[LiDAR /scan + TF + odom] -.-> AI
  Costmap[Costmaps hiện hữu] -.-> AI
  DWB -. reference thụ động .-> AI
  AI --> Check[Kiểm tra quỹ đạo độc lập]
  Check --> Debug[Diagnostic: không điều khiển / không chọn AI]
```

Baseline thật do operator xác nhận: Web/RViz đã tới Goal và đặt lại pose thành công.
Checkpoint cũ có nhãn NOT VERIFIED phản ánh thời điểm cũ, không phủ nhận xác nhận mới.
Đợt này chỉ đọc source, hai GET health/status và /proc; không thử lại robot.

## Interface được xác minh từ source

| Interface | Nguồn / ý nghĩa |
|---|---|
| `/api/v1/control/preview` | Preview một Goal; production chặn nhiều điểm bằng PLANNER_PREVIEW_SINGLE_GOAL_ONLY |
| `/api/v1/nav/goal` | Handler signed authority + ARM + STOP proof + preview, gọi bridge.send_goal |
| `/api/v1/nav/cancel`, `/api/v1/stop` | Đường cancel/STOP chính thức; agent không gọi production |
| `/compute_path_to_pose` | ComputePathToPose, planner GridBased; staging bổ sung start/use_start |
| NavigateToPose | Action client hiện có; không thêm action client cho mission |
| `/goal_pose` → `/navigation/rviz_goal_admitted` | API nhận click RViz và gate theo mode/owner trước BT |
| `/navigation/initialpose_request` → `/initialpose` | Gate STOP/noowner/DISARMED trước AMCL |
| `/plan`, `/local_plan` | Global/local path đang được API subscribe |
| `/global_costmap/costmap`, `/local_costmap/costmap` | OccupancyGrid hiện hữu, không dùng sparse Web point cloud để chứng nhận collision |
| `/scan`, `/odometry/filtered` | Input observer; TF theo đúng timestamp |
| `/command/nav2_raw` | Smoother → navigation adapter; AI chỉ subscribe velocity reference |
| `/cmd_vel` | MUX xuất duy nhất tới Bridge; không thêm publisher |

Tham số source giữ nguyên: max v=0,10 m/s, |ω|=0,30 rad/s;
accel 0,25 m/s² và 0,50 rad/s²; decel 0,30 m/s² và 0,60 rad/s².
Footprint X±0,07/Y±0,13 m, padding0,02; inflation0,15. Map10/10 SHA trong baseline_sha.json.
BT hiện tại PipelineSequence, ComputePathToPose rate1Hz rồi FollowPath; không đổi BT.

## Lựa chọn implementation

Không dùng queue thử nghiệm dựa vào nav_state chung vì thiếu UUID/result binding.
Không chuyển sang FollowWaypoints/NavigateThroughPoses để tránh thêm client/runtime change.
Queue mới gọi lại handler một Goal sau mỗi result hợp lệ. Một task mission pending tối đa,
chờ readiness ngoài vòng safety50ms; STOP và heartbeat không đợi planner.
Không gia hạn receipt, không heartbeat giả, không ARM lại hoặc tự ký.

ComputePathToPose có start/use_start trong Jazzy:
[Nav2 API chính thức](https://api.nav2.org/actions/jazzy/computepathtopose.html).
Đã kiểm tra method staging bằng fake action future; chưa gọi planner production.
