# P0 PATCH SAFETY REVIEW — trạng thái mới nhất

**STAGED — chưa deploy.** 103 Python cases +7 JS assertions PASS;5 nhóm ROS Action domain186
PASS;14 browser checks ×2viewport PASS. Báo cáo phân loại từng phát hiện:
[FINAL_PATCH_SAFETY_REVIEW.md](FINAL_PATCH_SAFETY_REVIEW.md).

Đã sửa blocking history I/O, exception path của safety pulse, scoped internal Goal admission,
auth GET và projection JSON. RLock production giữ nguyên. Race của global flag trên đường
HTTP được serialize: NOT REPRODUCED; conditional risk đã harden bằng request/context identity.
Patch SHA256 mới: `8a2b886b3c3ade152656e21b9868330c45b090ba7ec63db850560441069c484d`. Bản SHA `8798517eb03bb031ca5f4c179e52d1d183f5efdeef70032a29b0f759ccf7768e` giữ trong safety_review/.
18 source SHA và12 checkpoint SHA trước/sau giữ nguyên. Phần bên dưới là mốc review trước.

---

# Multi-Waypoint — final integration review

Trạng thái: **STAGED, sẵn sàng operator review; CHƯA DEPLOY/CHƯA NGHIỆM THU VẬT LÝ**.
Phạm vi giữ nguyên bảy file API/Web trong `changed_files.json`; PPO vẫn SHADOW PREPARED.

## 1. ROS2 Action contract

Đã chạy `rclpy` Jazzy ActionServer/ActionClient thật, ROS_DOMAIN_ID=186,
ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST, action namespace ngẫu nhiên
`/totet_offline_<uuid>/navigate_to_pose`. Chỉ source `/opt/ros/jazzy/setup.bash`;
không khởi động production stack, không dùng action `/navigate_to_pose` của robot.
Không có publisher/topic cmd_vel; graph chỉ rosout/parameter_events/action feedback/status.

Các method `RosBridge.send_goal/_goal_response/_goal_feedback/_goal_result/cancel`
được trích AST nguyên vẹn từ API staging và gắn với client rclpy thật. Không import global
app hoặc Runtime.start. UUID 16 byte do rclpy client tạo được server echo lại, lấy từ
accepted GoalHandle rồi đối chiếu byte-for-byte với server; không dùng waypoint ID thay UUID.

| Kiểm tra | Kết quả | Phạm vi |
|---|---|---|
| SUCCEEDED, status4 | PASS | DDS Action thật, UUID/generation khớp |
| ABORTED, status6 / error105 | PASS | API nav_state FAILED, action_phase ABORTED, giữ lỗi gốc |
| CANCELED, status5 | PASS | Cancel request/response và terminal result thật |
| Không implicit preemption khi có Goal | PASS | send_goal thứ hai bị từ chối, không tới fake server |
| Result/feedback cũ, accepted reply cũ | PASS | Inject callback trễ sau generation mới; accepted cũ bị cancel |
| Feedback cùng generation tới sau terminal | PASS | Giữ terminal, không đổi EXECUTING |
| Mission3 waypoint → RETURN POSE | PASS | 4 Action Goal/UUID riêng, đúng thứ tự, không GO từng điểm |

Tổng8 Goal gửi **chỉ fake server** gồm4 ca đơn và4 chặng mission. Authority, TF, planner,
stationary/PWM trong harness này vẫn là fixture, không chứng minh MUX/Bridge/motor.
Các cổng handler /nav/goal, auth, receipt, ACK, ARM được kiểm thử riêng bằng AST/ASGI mocks
trong suite77 ca. Chưa có một full-stack Nav2/MUX integration hoặc mission vật lý.
Kết quả: `ROS_ACTION_INTEGRATION.json`, stderr rỗng.

Lỗi thật tìm thấy: `_goal_feedback` chỉ fence generation nên feedback tới sau terminal
cùng generation làm action_phase quay về EXECUTING. RED lưu `RED_terminal_feedback.txt`;
staging thêm guard nav_state==NAVIGATING, regression GREEN. Không sửa file API live.
Generation/command epoch và mission version tiếp tục chặn callback cũ sau STOP/cancel.
Mission không preempt hoặc gửi chặng mới trước terminal SUCCEEDED đúng UUID/generation.
RViz native preemption và admission methods giữ nguyên AST so baseline.

## 2. RETURN HOME

HOME capture từ TF map→base_link tại lúc start, kèm timestamp/AMCL covariance và
map SHA/revision/boot/session/connection/epoch/lease/generation. Preview dùng pose mới;
start lệch>0,05m hoặc5° phải preview lại. Không dùng /odom thay TF map.

- RETURN POSITION: HOME X/Y; yaw tiếp cận từ waypoint cuối về HOME, không ép yaw lúc
  xuất phát. NavigateToPose vẫn kiểm tra arrival-yaw, không có yaw-free capability.
- RETURN POSE: HOME X/Y/yaw gốc. Sau terminal SUCCEEDED kiểm tra sai số TF ước lượng
  với tolerance đề xuất0,20m/15°. Native checker0,70rad (~40,1°) rộng hơn15°: nếu không
  đạt thì FAILED/HOME_TOLERANCE_NOT_MET và STOP, không giả thành công, không gửi Goal
  hiệu chỉnh hoặc tự quay. Chưa thể cam kết robot đạt15°.
- UI hiện HOME, kết quả từng waypoint và sai số TF thực nhận; giá trị zero trong fake
  server harness là fixture, không số đo robot. Full-stack TF/AMCL validation chưa thử.

## 3. Mission dài và authority

| Lớp | Chính sách hiện hữu | Hành vi mission |
|---|---|---|
| Evidence | Registry bền vững | Không yêu cầu nghiệm thu lại |
| PIN | config1800s hiện hữu | require_auth vẫn áp dụng; không login tự động |
| NAVIGATION_SUPERVISED/Web grant | Tối đa300s, TTL gốc | Không ký/renew receipt, expiry → STOP/pause |
| WebSocket | connection_live Web3s; HTTP_APP0,5s | Giữ binding thật; mất kết nối khóa, không replay |
| Idle |30s; NAVIGATING thật không idle | Giữa chặng đợi tối đa25s, không giả activity |
| Readiness/STOP proof |5s trước start; continuation baseline | Không bỏ ACK; recheck trước từng dispatch |
| MUX lease/ARM | SELECTED/healthy/cùng lease/epoch | Mất hợp lệ → STOP, không gửi chặng sau |

`authority_budget` chỉ thông tin: WEB grant còn bao lâu và cận dưới lý tưởng
length/0,10m/s (chưa quay/gia tốc/chướng ngại vật). Không thay signed receipt hay đảm bảo
chạy hết. Nếu cận dưới vượt thời gian còn lại thì hiện AUTHORITY_BUDGET_INSUFFICIENT.
Readiness chậm không chặn worker safety; permit/binding kiểm tra lại sau chờ, trước send.
STOP ACK quá5s chỉ được xử lý theo navigation_session_continuation hiện hữu khi cùng
ARM/lease/epoch/zero/fresh telemetry; Bridge vẫn thực hiện fresh ZERO/ACK trước nonzero.
Không tự gọi prepare, tái ARM hoặc cấp proof.

Nhiệm vụ chạy>300s có thể bị thu hồi giữa chặng; queue chuyển PAUSED_NEEDS_OPERATOR,
STOP qua handler chính thức, chặng chưa xong bị CANCELED, giữ lịch sử. Receipt hết hạn
được báo WEB_SESSION_EXPIRED rõ thay vì chỉ lỗi client mismatch. Reconnect/quyền mới không
resume. Operator khôi phục phiên hợp lệ, ARM chủ động, lấy các điểm còn lại để tạo/preview
và xác nhận **mission mới**. Chưa có nút resume/import history tự động; không giả khả năng này.
Muốn dài hơn300s liên tục cần một đề xuất policy riêng, chưa triển khai.

## 4. Web staging

Chromium thật chạy file://, DNS bị chặn, API in-memory, không socket/Pi/PIN/ROS.
Dùng đúng pointer handlers trích từ app.js staging và mission.js/CSS thật.14 kiểm tra ở
mỗi viewport412×1600 và1280×1450 đều PASS: click/kéo góc, nhiều điểm, edit/delete/reorder,
preview không start, chỉ một confirm/start, HOME/current waypoint/per-point result,
Cancel và official STOP route, không auth/ARM/source request, panel không tràn ngang.

Phát hiện polling đổi mission snapshot có thể replace ô input đang focus. Đã tái hiện
bằng JS cũ trong archive (`RED_BROWSER_REVIEW.html`) rồi sửa chỉ update status, giữ input
khi operator đang nhập. Khi mission active vẫn khóa edit. Cancel nay cập nhật bảng/status
ngay, không để JSON RUNNING cũ tồn tại bên cạnh trạng thái CANCELED.

Ảnh MOCK mới: `FINAL_REVIEW_MOBILE.png`, `FINAL_REVIEW_DESKTOP.png`.
Đã xem bố cục. Không phải toàn bộ Web app chạy với ROS/API thật, không thử Android thật.
Single Goal/RViz conflict, lease/ARM/STOP/reconnect còn được kiểm tra suite offline;
không claim đã chạy robot hoặc native RViz physical regression hôm nay.

## 5. Patch và quyết định

`staged.patch` SHA256:
`8798517eb03bb031ca5f4c179e52d1d183f5efdeef70032a29b0f759ccf7768e`

77 Python cases +7 Node assertions PASS;5 nhóm Action integration PASS;14 browserchecks
ở mỗi viewport PASS. Một deprecation warning Starlette/anyio, không failure.
18 protected source SHA và12 checkpoint SHA giữ nguyên. Patch apply/reverse CHỈ temp copy.

Mức sẵn sàng: **đủ hồ sơ để review và cân nhắc deploy API/Web trong cửa sổ an toàn**;
chưa đủ để tuyên bố mission/return-home robot đã thành công. Rủi ro chính: TTL300s,
yaw15° khác native0,70rad, estimate TF không phải thực đo, fixture thay hardware trong
integration, tối đa30 điểm/whole-preview20s, không phát hiện tuyệt đối bê xe không báo.
PPO vẫn không đạt quality gate, không live shadow, không điều khiển DWB/MUX/motor.
Chưa deploy; xem DEPLOY_PLAN.md và ROLLBACK.md.

## Tái hiện

```bash
cd /home/nhomtote/robot_ws
./logs/totet_hybrid_multiwaypoint_20261026/run_tests.sh
./logs/totet_hybrid_multiwaypoint_20261026/run_ros_action_isolated.sh
python3 logs/totet_hybrid_multiwaypoint_20261026/staging/tests/run_browser_review.py
python3 logs/totet_hybrid_multiwaypoint_20261026/verify_staging.py
```

Chỉ script thứ hai tạo hai node/action fake trên domain186, không production7.
Không có lệnh deploy hoặc hành động robot trong các lệnh này.
