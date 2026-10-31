from pathlib import Path
p=Path(__file__).parent
texts={
'ARCHITECTURE.md':'''# Kiến trúc staging — giữ Nav2 điều khiển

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
''',
'MISSION_DESIGN.md':'''# Mission queue và RETURN HOME

## Nguồn chân lý

Queue backend là duy nhất quyết định thứ tự. Web chỉ gửi danh sách, preview intent
và một start intent đã xác nhận; telemetry/callback JS không gửi Goal tiếp.
Tối đa30 waypoint; giữ thứ tự operator. Thêm/xóa/sửa/reorder làm mất preview local.
Không tự tối ưu thứ tự bằng khoảng cách thẳng: optimization chưa triển khai.

## Preview

Từ pose TF map→base_link mới, ComputePathToPose tính START→A, A→B,…, HOME nếu bật.
Staging `plan_rviz_path(end,start=...)` dùng `use_start=True`, `planner_id=GridBased`.
Không NavigateToPose/ARM trong preview. Cả footprint đích được kiểm tra bởi
runtime.validate_points hiện có. Planner lỗi một chặng thì preview không hợp lệ.
Kiểm tra binding trước/sau async; STOP/map/epoch/owner đổi làm kết quả trễ vô hiệu.
Budget toàn preview20s, từng planner hiện hữu tối đa10s; có thể kết thúc muộn tối đa
một call đang chờ, nhưng không dispatch motion. Preview hết hạn60s; không kéo dài quyền.

## Lúc bắt đầu

Cần operator PIN, WEB NAVIGATION, signed NAVIGATION_SUPERVISED, MUX SELECTED,
ARM và safety hợp lệ. Capture HOME tại **start**, không lúc mở Web/preview.
Nếu start lệch preview >0,05m hoặc5° thì yêu cầu preview mới; HOME target luôn cập nhật
đúng snapshot start ngay cả sai khác nhỏ. Đây là ngưỡng staging đề xuất, chưa đo thực tế.

HOME có x/y/yaw/timestamp, frame/source TF, covariance AMCL, map SHA/revision,
backend/boot/session/connection/command epoch và lease/generation.
Chỉ nhận TF tuổi0–0,5s, AMCL available/LOCALIZED và covariance hữu hạn, mỗi variance≤0,25.
Ngưỡng confidence là guard staging, không tuyên bố độ chính xác vật lý.
Không dùng /odom trực tiếp làm HOME.

## Hai chế độ quay về

- POSITION: giữ HOME X/Y, chọn yaw tiếp cận từ waypoint cuối tới HOME; không ép yaw0.
  NavigateToPose hiện hữu vẫn cần yaw nên đây KHÔNG phải goal checker bỏ qua yaw.
  Không đổi plugin/tolerance production; completion chỉ kiểm tra vị trí HOME.
- POSE: gửi HOME X/Y/yaw0, kiểm tra thêm sai số yaw ước lượng.

MissionConfig có home_position_m=0,20 và home_yaw_deg=15° (đề xuất, có giới hạn cấu hình).
Goal checker thật đang0,10m/0,70rad (~40,1°); có thể Nav2 SUCCEEDED nhưng POSE không đạt15°.
Khi đó ghi FAILED/HOME_TOLERANCE_NOT_MET và STOP, không giả SUCCEEDED, không tự quay sửa.
Sai số là TF ESTIMATE, không phải phép đo độc lập ngoài ROS.

## Dispatch mỗi chặng

Chỉ khi result SUCCEEDED có UUID/generation đúng chặng mới chuyển BETWEEN_WAYPOINTS.
Đợi noGoal/cancel false, outputZERO và RPM/PWM0 mới; kiểm tra lại quyền, map và vị trí.
Readiness dùng gate hiện hữu ngoài command lock; recheck permit/binding ngay trước send.
Mỗi chặng dùng preview nội bộ single-use từ mission đã được operator cho phép, sau đó
đi qua handler /nav/goal nguyên gốc. Đây không phải receipt/STOP proof giả; các gate gốc
vẫn quyết định. Bridge tiếp tục handshake ZERO/ACK mới theo baseline trước nonzero.

Chờ giữa chặng tối đa25s (ngân sách task mới, không đổi idle30s hay timeout an toàn);
maxleg900s nhưng receipt300s/heartbeat/lease có thể thu hồi sớm hơn. Không renew giả.
Idle policy giữ nguyên: NAVIGATING thật không idle; giữa chặng dùng idle30s hiện hữu.
Mission dài quá thời hạn bị dừng hợp lệ. Không hứa chạy vô hạn hoặc qua receipt hết hạn.

## Lỗi và khôi phục

FAILED/ABORTED/CANCELED dừng chuỗi; ghi mã và message Nav2 thật. Không skip/retry tự động.
STOP, lease/ARM/heartbeat mất, mode/map/epoch/InitialPose thay đổi → khóa queue và STOP
chính thức. Reconnect không resume; history chỉ đọc, không phục hồi timer/Goal từ disk.
Muốn chạy tiếp: operator kiểm tra pose/quyền, tạo/preview và xác nhận một mission mới.
InitialPose hợp lệ đã tăng epoch trong baseline. Nhấc xe mà không khai báo không có
cảm biến nhận biết tuyệt đối; snapshot không tự đoán được thao tác vật lý này.
Operator vẫn phải STOP/đặt lại pose qua workflow hiện hữu trước dùng tọa độ cũ.

## Persist

mobile_app/data/missions/<random_id>.json, tmp+fsync+os.replace, server chọn path.
Không PIN/token/receipt/key trên disk. History tối đa100 kết quả đọc; file cũ giữ nguyên.
Không có tự chạy sau reboot. Best-effort history không thay thế log Nav2 hoặc safety.
''',
'MISSION_STATE_MACHINE.md':'''# State machine mission

| Từ | Sự kiện/điều kiện | Tới | Hành động |
|---|---|---|---|
| IDLE/kết thúc | Operator soạn list | EDITING | Không motion |
| EDITING | Mọi chặng planner PASS, binding còn đúng | PREVIEWED | Lưu preview60s |
| PREVIEWED | Sửa list/map/epoch/owner đổi/hết hạn | EDITING hoặc PAUSED_NEEDS_OPERATOR | Hủy preview |
| PREVIEWED | Confirm đúng preview, idempotency ID, authority/ARM/pose hợp lệ | AUTHORIZED | Capture HOME, persist |
| AUTHORIZED | Gate hiện hữu PASS, permit còn đúng | RUNNING_WAYPOINT | Gọi một NavigateToPose |
| RUNNING_WAYPOINT | Accepted/HTTP202/feedback | RUNNING_WAYPOINT | Không advance |
| RUNNING_WAYPOINT | Result SUCCEEDED đúng UUID/generation | BETWEEN_WAYPOINTS | Ghi result/error/arrival estimate |
| BETWEEN_WAYPOINTS | ZERO/RPM/PWM mới, authority, readiness còn đúng | RUNNING_WAYPOINT/RETURNING_HOME | Một Goal kế tiếp |
| RETURNING_HOME | SUCCEEDED đúng ID + HOME tolerance đạt | SUCCEEDED | Báo error ước lượng, không gửi thêm |
| RUNNING_WAYPOINT | SUCCEEDED chặng cuối, không return | SUCCEEDED | Hoàn thành queue |
| đang chạy | ABORTED/FAILED | FAILED | STOP chính thức; không skip |
| đang chạy | CANCELED hoặc operator cancel | CANCELED | Dừng queue; không resume |
| active | STOP/authority/connection/ARM/epoch/map mất | PAUSED_NEEDS_OPERATOR | Invalidate version/permit, STOP |
| mọi trạng thái | Reboot/reconnect | IDLE khi process mới; history-only | Không auto ARM/Goal |

`AUTHORIZED` và EDITING có thể ngắn, nhưng vẫn là trạng thái thật trong engine.
Goal UUID đến từ action server; trước accepted chỉ giữ generation, không bịa UUID.
Kết quả cũ/duplicate không tăng index. Foreign generation chủ động dừng thay vì bỏ qua.
Cancel/STOP tăng version trước chờ tác vụ; late readiness PASS không gửi lại Goal.

Timer đề xuất: preview60s, whole-preview20s, between25s, leg900s; không thay bất kỳ
MUX deadman250ms, heartbeat, idle30s hoặc signed TTL300s nào. MissionPulse chỉ có
một future pending và không chặn worker safety. Không có vòng timer ký/renew riêng.
''',
'WEB_UI_DESIGN.md':'''# Web staging — NHIỆM VỤ AGV

Dùng nguyên Web Control Center, canvas, layers/global-local path, robot, Nav2 feedback,
PIN/review/evidence/ARM và STOP hiện hữu. Không tạo trang vận hành thứ hai.
Panel mới sau preview đơn; asset mission.js, CSS bổ sung responsive44px touch target.

Luồng operator sau deployment được cho phép riêng:
1. WEB NAVIGATION; đăng nhập và nhận NAV2/review như cũ, đợi SELECTED.
2. ARM phiên một lần qua nút hiện hữu; không ARM tự động từ mission.
3. TẠO NHIỆM VỤ → chọn mode THÊM ĐIỂM NHIỆM VỤ.
4. Click/kéo trên map để thêm điểm/hướng; sửa X/Y/yaw, ↑/↓ hoặc XÓA.
5. Return OFF/POSITION/POSE. Giữ thứ tự; không có tối ưu thứ tự giả.
6. XEM TRƯỚC TOÀN BỘ → marker số, path tím từng chặng và tổng chiều dài planner.
7. XÁC NHẬN VÀ BẮT ĐẦU một lần; native browser confirm là thao tác có chủ đích.
8. Panel đọc mission state từng giây; layer/feedback toàn cục hiện hữu tiếp tục hoạt động.
9. HỦY NHIỆM VỤ / STOP dùng route chính thức; không tự giữ ARM qua phiên mới.

Editor không tự advance Goal từ polling. request generation/revision chặn callbackpreview
cũ; edits xóa preview. Poll read-only không tính là operator activity. Trusted interaction
trên panel dùng cùng navigation/activity hiện có; không phát activity bằng timer.
Refresh lấy trạng thái backend/history, không tự start. Nếu draft local mất sau F5,
mission đang chạy vẫn thuộc queue backend; không tự gửi lại danh sách. Draft persistence
và import mission history để chỉnh lại chưa triển khai; history chỉ xem, không resume.

UI mock: staging/mobile_app/web_control/mission_mock.html, screenshot MOCK_UI_desktop.png
và MOCK_UI_mobile.png. Chạy Chromium file://, không HTTP server, chặn DNS, không mở
/control production hoặc tạo WebSocket/authority. Bản đồ minh họa tổng hợp, không phải
planner/map robot. DOM xác nhận3điểm/preview=true/start request0.

Kiểm tra giới hạn: module UI thực đã render desktop1280/mobile412. Toàn bộ app.js đã
syntax-check và source hooks review, chưa end-to-end trong trình duyệt với ROS/API thật.
Không lấy screenshot mock làm bằng chứng robot chạy multi-waypoint.
''',
'AI_COSTMAP_CONTRACT.md':'''# AI observer + costmap — SHADOW PREPARED, LIVE BLOCKED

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
''',
'TEST_RESULTS.md':'''# Kết quả kiểm thử offline

Xem TEST_OUTPUT.txt và test_manifest.json cho kết quả cuối. Suite chỉ ở staging/tests,
không chạy legacy mobile_app/tests có lịch sử tác động production khi isolation sai.
Không import global app/start_runtime; actual copied handlers/methods được trích AST và
thực thi với ROS/actions/authority mocks. ASGI TestClient không có lifespan hay TCPserver.

Các lớp kiểm tra:
- Mission1điểm,5điểm vàreturn; không advance trước SUCCEEDED đúng UUID/generation.
- HOME capture tại start, POSITION không ép yaw0, POSE báo lỗi vượt tolerance.
- Near Goal vẫn chờ result; invalidpoint/plannerfail/newobstacle không skip.
- STOP/cancel/lease/PIN/WebSocket/MUX/ARM/epoch/map/connection/generation thay đổi khóa chuỗi.
- Stale/duplicate callback/start không gửi lặp; history/reboot không auto resume.
- Slow readiness không chặn safety worker, một future pending; STOP giữa planning chặn send.
- Handler /nav/goal hiện hữu chạy thật trong mock, giữ deny ARM/receipt/STOP proof;
  một Goal đơn khi missionIDLE vẫn đi qua như trước. Không gọi robot.
- Planner method use_start=True/ GridBased, không NavigateToPose trong preview.
- AI85D encoder parity, NaN/Inf UNKNOWN, coverage/extrinsic/stale/frame, actionlimits,
  footprint/lethal/unknown/inflation, process inference timeout terminate/no-reuse.
- AST publisher/subscriber/actionclient giữa API trước/sau bằng nhau; RViz admission,
  authority/motion/ARM methods không thay AST. 18file protected SHA giữ nguyên.
- JS Draft add/edit/reorder/delete, invalidation, stale callback, active lock;
  Node syntax app.js/mission.js PASS. Chromium thực render module UI file:// MOCK.

RED logs có thực trước implementation/bugfix: RED_mission, RED_shadow, RED_repreview,
RED_home_budget, RED_pulse, RED_preview_context, RED_error_detail.
Lượt đầu integration fixture thiếu math trong namespace AST:4FAIL/3PASS; sửa fixture,
log giữ tại integration_initial_fixture_failure.txt. Không sửa safety để làm fixture xanh.
Node không nằm PATH; dùng binary Node đã có của VSCode, không cài package.
Một Starlette TestClient anyio deprecation warning; không lỗi test.

Reproduce:
```bash
cd /home/nhomtote/robot_ws
./logs/totet_hybrid_multiwaypoint_20261026/run_tests.sh
python3 logs/totet_hybrid_multiwaypoint_20261026/verify_staging.py
```
Không chạy toàn bộ project hoặc launch stack cho test này. Không benchmark/train nặng.
Physical mission/return-home, actual planner path wholemission, live shadow và goal motor:
NOT VERIFIED. Baseline Web/RViz physical success trước đây vẫn được công nhận.
''',
'DEPLOY_PLAN.md':'''# Kế hoạch triển khai — CHƯA ĐƯỢC THỰC HIỆN

**Trạng thái STAGED. Không apply patch, restart hoặc hot reload trong lượt này.**
Không có deploy script tự động và không autostart shadow.

## Cần operator cho phép riêng

1. Chốt scope chỉ mission API/Web7file trong changed_files.json; AI observer không deploy.
2. Khi được phép, xác minh qua trạng thái thật: không activeGoal/cancel, navIDLE hoặc
   terminal đã STOPack, commandIDLE/STOPPED, noowner/no requestedsource, DISARMED,
   outputZERO và PWM/RPM0 mới, STOP ACK hoàn tất, không hardwareFAULT. MUX unavailable
   KHÔNG là bằng chứngZERO. Không suy đoán nguồn động cơ vật lý từ telemetry.
3. SHA baseline phải khớp; nếu source đã đổi thì dừng, rebase staging, không force patch.
4. Xem kỹ phần homeconfidence, yaw return limitation, budget và receiptTTL300s.
   Chưa cho phép session vô hạn hoặc bypass gate giữa chặng.

## Thay đổi dự kiến

- API hiện hữu: planner startpose, action terminal ID/generation, mission workerhook,
  STOP/cancel invalidation, single-goal conflictguard và featureflag attach.
- Thêm mission_core.py/mission_api.py trong backend cũ, không node/actionclient mới.
- Web cũ: app.js/index.html/style.css và mission.js; dùng canvas/authority sẵn có.
- Không sửa launch, BT, MUX, Nav2config, map, RVizconfig hoặc AI checkpoint.
- Feature flag **AGV_ENABLE_STAGED_MISSIONS=1** phải được operator quyết định khi nạp API.
  Mặc định backend không đăng ký route mission. Không tự sửa unit/service env hiện tại.

## Khi được phép deploy

Backup/hash7file, dừng **riêng API** theo service hiện hữu trong cửa sổ an toàn,
apply patch -p1 với dry-run trước, đảm bảo filesha=change_sha.json, nạp flag rõ ràng,
khởi động lại đúng API hiện hữu. Không wholeROS/Nav2 restart, không processAPI thứ hai.
API cần nạp code/route mới nên hot CSS/JS riêng không đủ. Chưa thực hiện bước nào.
Giữ Bridge/MUX/EKF/LiDAR/AMCL/map/BT và toàn bộ tham số như trước.

Sau đó GET health/status và route mission; served assetSHA đúng, noautoPOST/ARM/Goal;
mapSHA/evidence6VALID giữ, sole /cmd_vel publisher và RViz gate không đổi.
Nếu có lỗi thì rollback7file, không thử vượt safety. Operator tự cấp quyền/ARM và
thử mission ngắn có giám sát khi đồng ý; Codex không gửi Goal/ARM thay operator.

## Blocker tích hợp trước thực nghiệm

- Runtime GET04:27UTC:API1274/mockfalse, ros_readyfalse/MUXUNAVAILABLE; không xác nhận
  Nav2đangREADY. Không khởi động lại vì scope cấm. Đây không phủ nhận baseline từng chạy.
- End-to-end mission với ROS/action thật chưa test; ASGI/AST là software test, khôngphysical.
- RETURN POSITION hiện là arrival-yaw, không yaw-free controller; POSE15° có thể fail vì
  native checker0,70rad. Không chỉnh plugin để làm kết quả đẹp.
- Mốc receipt/idle giữ nguyên; nhiệm vụ quá dài dừng hợp lệ, cần operator chủ động khôi phục.
- AI quality/data gates fail; chỉ bàn giao code, chưa đủ điều kiện bật observer live.

Không yêu cầu nghiệm thu lại STOP/LiDAR/encoder/odom/map. Thử nghiệm chức năng mission
mới chỉ diễn ra khi operator cho phép riêng, không được tự coi unit tests là nghiệm thu.
''',
'ROLLBACK.md':'''# Rollback tối thiểu — chưa cần vì chưa deploy

Hiện production18SHA khớp baseline; không có thay đổi để rollback. Không chạy rollback
trên robot chỉ để test. Baseline copy và SHA giữ tại baseline/ và baseline_sha.json.

Nếu sau này deploy7file được operator cho phép và cần rollback:
1. Robot khôngGoal/noowner/DISARMED/freshZERO/PWM0; STOP/ACK bằng workflow chính thức.
2. Dừng riêng API trong cửa sổ được duyệt; SHA7file phải khớp stagedsha, nếu không dừng
   để bảo toàn edit mới. Không ghi đè code khác hoặc restore toàn workspace.
3. Restore đúng4file cũ từ baseline: backend/agv_mobile_api.py; Webapp.js/index.html/style.css.
   Với mission_core.py/mission_api.py/mission.js, chỉ gỡ nếu byteSHA đúng bản đã deploy.
   Có thể giữ file vô hiệu nếu cần kiểm toán; tắt featureflag mission, không xóa history.
4. Nạp lại riêngAPI cũ bằng service hiện hữu. Không restartROS/Nav2/Bridge/MUX.
5. GET/assetSHA/RVizroute/map/evidence/solepublisher verification; operator tự thử nếu chọn.

Patch reverse dry-run đã test CHỈ trên temporary baseline copy, không production.
verify_staging.py kiểm applypatch byte-equal và reverse dry-run. staged.patch chỉ7file.
AIhybrid_ai/ giữ offline, không cài vào ROSworkspace/package hay ~/.bashrc.
Tất cả checkpoint PPO và model registry giữ nguyên. Không dùng rollback evidence/STOPpolicy
hay MUXZERO fix để giải quyết lỗi UI/mission.
'''
}
for name,text in texts.items():(p/name).write_text(text)
print('Wrote',len(texts),'requested design/testing/deployment documents')
