# Kế hoạch triển khai — CHƯA ĐƯỢC THỰC HIỆN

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
- Action transport rclpy thật/fake Nav2 trên domain186 PASS, gồm3waypoint+HOME.
  Full-stack Nav2/MUX/Bridge/TF/authority và mission vật lý vẫn NOT VERIFIED.
- RETURN POSITION hiện là arrival-yaw, không yaw-free controller; POSE15° có thể fail vì
  native checker0,70rad. Không chỉnh plugin để làm kết quả đẹp.
- Mốc receipt/idle giữ nguyên; nhiệm vụ quá dài dừng hợp lệ, cần operator chủ động khôi phục.
- AI quality/data gates fail; chỉ bàn giao code, chưa đủ điều kiện bật observer live.

Không yêu cầu nghiệm thu lại STOP/LiDAR/encoder/odom/map. Thử nghiệm chức năng mission
mới chỉ diễn ra khi operator cho phép riêng, không được tự coi unit tests là nghiệm thu.


## Chốt scope API-only sau final review — CHƯA THỰC HIỆN

Service đã xác minh read-only: **system** `agv-mobile-api.service`, không user service.
Không restart service trong review này. Chỉ7file trong changed_files.json, không AI.

Trình tự khi có chỉ thị deploy riêng:
1. Operator kết thúc/STOP/release phiên hiện hữu qua workflow chính thức. Kiểm tra live
   noGoal/cancel, MUX available/healthy, noowner/no requestedsource, DISARMED, output[0,0],
   telemetry PWM/RPM0 mới≤0,5s, STOP transaction ACK mới/hoàn tất, không hardwarefault.
   Thiếu trường/stale/MUX unavailable thì STAGED. Không giả FAULT sạch từ nav lifecycle.
2. Lưu status đã lọc bí mật và hash baseline/current7file. Nếu SHA production khác
   baseline_sha.json thì dừng rebase, không force patch. Chạy verify_staging.py trước.
3. Backup4file cũ và unit/env thực tế (bảo vệ secret, không in PIN/key ra log), ghi SHA.
   Admin dừng **riêng agv-mobile-api.service** trong cửa sổ đã duyệt; kiểm tra không còn
   processAPI cũ trước áp dụng. Không đổi Bridge/Nav2/MUX/BT hoặc mở API thứ hai.
4. Patch -p1 dry-run rồi apply từ root workspace; chỉ7file. So byteSHA với change_sha.json.
   Cấu hình flag AGV_ENABLE_STAGED_MISSIONS=1 cho chính unit này nếu được duyệt; không
   tự thay auth/velocity/timeout. Nạp riêng API bằng unit hiện hữu, không launch ROS.
5. GET /api/v1/health, /api/v1/status, /api/v1/nav/mission và served mission.js/app.js SHA;
   queue khởi động IDLE, không auto ARM/review/Goal, lịch sử history_only. Kiểm tra đúng
   map/evidence6VALID, nodePID/sole cmd_vel/routing/8lifecycle/AMCL như snapshot trước deploy.
6. Nếu lỗi health/import/asset/hook thì rollback ngay7file và flag/unit trong cùng cửa sổ,
   không thử vượt safety. Nếu tốt: operator tự cấp quyền/ARM, mission ngắn có giám sát
   là nghiệm thu chức năng mới; không yêu cầu đo lại STOP/encoder/LiDAR/map.

API cần nạp Python/routes nên chỉ refresh frontend không đủ. Lệnh quản trị stop/start
chỉ được thực hiện sau chỉ thị riêng, không được nhầm các bước trên là đang được phép chạy.
Rollback chi tiết ROLLBACK.md; patch reverse dry-run chỉ trên temp copy đã PASS.
Mission dài hơn300s liên tục không được cam kết; chưa có policy renewal mới.


## P0 safety review cập nhật — chưa triển khai

Patch hiện tại SHA256 `8a2b886b3c3ade152656e21b9868330c45b090ba7ec63db850560441069c484d`; input patch cũ giữ trong safety_review/before_staged.patch.
Vẫn7file, safety delta3 backend; không thêm daemon/service ROS hay actionclient.
Sau chỉ thị deploy riêng, dùng đúng change_sha.json hiện tại và verify_staging.py;
không dùng SHA bản cũ để áp dụng bản mới. Featureflag mặc địnhOFF.

Bổ sung kiểm tra sau nạp riêng API trong cửa sổ an toàn:
- GET mission/history không token hoặc token sai phải401 theo auth hiện hữu; session
  operator hợp lệ200 (hoặc fail-closed503 nếu policy software-lock chưa cho phép).
- Xác minh JSON GET/preview/start/cancel/history không chứa binding/token/receipt/lease.
  Dùng token từ thao tác operator hợp lệ, không tự đăng nhập hoặc cấp quyền để test.
- Không còn _mission_dispatching trong implementation. History ghi async atomic,
  chỉ một writer; STOP không flush/join. Không khởi động mission chỉ để thử storage.
- Chưa có chứng cứ STOP latency hay multi-waypoint vật lý từ test software này.
  Nếu runtime thiếu safety proof, giữ STAGED. Không restart ROS/Nav2.


## Production compatibility gate revision — chưa deploy

Patch SHA `dc7003d502ad071f0b14a28ad108f6a5e025ef52b38efd8e90c2836ac65554b6`;7file giữ nguyên.123Python +36JS assertions PASS;
flagOFF/ON, capability/auth failure và feature preservation đều PASS trong isolation.
Full safe module import + temp apply/reverse actual7slot rollback PASS. Không production.
Backend health capability additive/API version1; flag snapshot mặc địnhOFF. Frontend chỉ
load module/mode/panel sau capability + authenticated GET; không client authority cache.
Mission preview/start client wait budget35/25s; old Goal/control-preview budgets giữ nguyên,
không đổi watchdog/STOPproof/TTL. No auto retry/resume/ARM. Xem4review docs mới.
Core/API mission và logic Draft/queue/Return Home không bị thay; vẫn30waypoints và order.
Trước deploy tương lai phải kiểm SHA mới, noGoal/noowner/DISARMED/freshZERO/PWM0/ACK;
chỉ nạp riêng API khi có chỉ thị, không ROS restart. Chưa thực hiện bước triển khai nào.
