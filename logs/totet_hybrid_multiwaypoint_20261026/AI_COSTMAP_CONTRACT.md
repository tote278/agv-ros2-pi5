# AI observer + costmap — SHADOW PREPARED, LIVE BLOCKED

## Model và chất lượng

Không train, đổi trọng số hoặc sửa project AI symlink. Không chọn model theo demo UI.
V1 BEST330k:39/50 thành công,11va chạm trên historical classroom; recovery A349984:
34/40 thành công,6va chạm trên validation. Chưa đạt collision≤5%, chưa vượt Nav2 thật.
A* reference không phải Nav2. Không dùng AI ra quyết định vận tốc/Goal ở giai đoạn này.

## Source staging

hybrid_ai/core.py: 85D observation, scan contract, dynamics projection và collision check.
observation.py là bản sao byte-exact encoder đã train; model_config.json giữ giới hạn.
inference.py: worker process riêng, xác minh SHA, network85D→2, deterministic predict,
thread1; hard timeout100ms, terminate chỉ worker AI, không tự khởi động lại sau lỗi.
shadow_node.py: tên totet_nav_ai_shadow, Jazzy subscriptions, chỉ xuất String diagnostic
/totet_nav_ai_shadow/diagnostics. JSON chứa trajectory/risk/path metrics; không Twist,
ActionClient, Goal, ARM/cancel hay nguồn lệnh. Không được launch live trong lượt này.
SHADOW_GATES.json tất cả false, domain7 bị từ chối ngay trước ROS init.

## Inputs và semantics

- /scan LaserScan tại timestamp scan; lookup map→base_link và base_link→laser đúng thời điểm.
- /odometry/filtered, child base_link/frame odom; timestamp lệch scan≤0,2s.
- /plan frame map; odom/scan/pose tuổi≤0,5s, path≤2s; receipt-time freshness riêng.
- local/global OccupancyGrid đầy đủ: local≤1s/global≤2s, origin yaw/độ phân giải,
  không dùng Web sparse/downsample points thay cho grid.
- /command/nav2_raw chỉ quan sát velocity reference sau smoother. Không phải tập candidate
  nội bộ DWB. DWB comparison là projection reference, không tuyên bố đọc mọi trajectory.

Training36ray tại −π+k*2π/36 từ tâm base. Adapter chọn ray gần đúng góc, không sector-min.
NaN/Inf/ngoài range = UNKNOWN; coverage<90% từ chối. Không biến Inf thành khoảng trống.
Scan extrinsic yaw lấy TF, không đổi yawπ production. Dịch sensor>1mm bị chặn vì chưa
chứng minh equivalence giữa scan lệch tâm và simulated center ray. Cần xác minh riêng,
không sửa TF để vượt gate. Height0,15m được kiểm tra ở observer; chưa kiểm thực tế ở lượt này.

85D:36range +36valid +7target/velocity/previous action +6lookahead. Encode fixed-scale
byte-exact. Previous action ở shadow đang dùng Nav2 reference làm proxy, trong simulation
là previous action của policy: khác nghĩa counterfactual, chưa chứng minh tương đương.
Cổng timing/data còn đóng; không tự nhận full85D sim-to-real parity chỉ vì shape đúng.
Local target lấy global path/lookahead, không tự global-plan. Endpoint /plan cho hướng
waypoint hiện tại; mission ID/binding chưa truyền trực tiếp vào ROS observer, cần bổ sung
contract trước live. Không tuyên bố AI tối ưu corridor/global ordering.

## Kiểm tra độc lập

Project action clipping/finite validation +slew dynamics, dt0,05s/horizon1s, không vượt
v=0,10/ω0,30/accel0,25/0,50/decel0,30/0,60. Kiểm polygon X±0,07/Y±0,13 với padding0,02
và research uncertainty margin0,03m. Envelope phần gá đầy đủ vẫn UNKNOWN; margin không
phải số đo hoàn chỉnh và không thay production footprint.

Transform trajectory map→costmap frame/rotated origin. Polygon-vs-cell SAT, densify
translation/rotation ≤half-cell chống xuyên cell. Ngoài grid/unknown/lethal-inscribed
(99–100 trong OccupancyGrid)/inflation≥50 → REJECTED. Mức inflation50 là threshold
nghiên cứu, không đổi costmap thật. Báo max cost và conservative clearance lower bound;
không chứng nhận khoảng hở vật lý. Budget checker75ms; full observer>200ms từ chối output.

AI invalid/DWB reference checked → DWB_PREFERRED, chỉ ghi diagnostic. Cả hai không chắc
→ UNCERTAIN_NO_AI_SELECTION. AI hợp lệ vẫn không được chọn thay DWB. Không có đường
nào nối outputdebug vào /cmd_vel, controller hoặc authority.

## Blocker live

Quality chưa đạt; ray/extrinsic/previous-action semantics chưa verified; chưa replay
scan/TF/path/costmap bag đồng bộ thật; chưa benchmark latency toàn pipeline trên grid thật;
chưa so Navfn+DWB trong simulator. Process watchdog đã test fake worker bị treo;
không phải chứng minh runtime rclpy/PPO trên xe. Không ROS shadow process được tạo.

Một prediction thực trong worker offline đã kiểm tra load checkpoint SHA đúng và output2D,
không launch node. Chỉ là technical smoke, không benchmark latency hoặc sim-to-real proof.
Quaternion không hữu hạn/không đơn vị/roll-pitch ngoài planar contract bị từ chối.
