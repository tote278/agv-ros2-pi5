# PRODUCTION COMPATIBILITY GATE — cập nhật mới nhất

**STAGED / READY FOR OPERATOR DEPLOY REVIEW (software scope). CHƯA DEPLOY.**
REGRESSION WEB CŨ: PASS. MULTI-WAYPOINT FEATURE PRESERVATION: PASS.
123 Python +36 JS assertions PASS; ROS Action cách ly và browser tests PASS.
Rollback apply/reverse thật trên temp:7slot khôi phục byte-for-byte.

Patch cuối SHA256: `dc7003d502ad071f0b14a28ad108f6a5e025ef52b38efd8e90c2836ac65554b6`.
FlagOFF không load/mount/poll/mode; flagON backend-confirmed mở đầy đủ tính năng.
mission_core.py/mission_api.py và Draft giữ nguyên từ input safety patch; không xóa feature.
Chi tiết: PRODUCTION_COMPATIBILITY_REVIEW.md, FEATURE_FLAG_OFF_TESTS.md,
BASELINE_REGRESSION.md, ROLLBACK_VERIFICATION.md. Physical trial NOT VERIFIED.
Mọi phần bên dưới là mốc review trước, không supersede kết quả ở đầu.

---

# P0 Final Patch Safety Review — 26/10/2026

**STAGED, CHƯA DEPLOY.** Input patch SHA đã xác minh `8798517eb03bb031ca5f4c179e52d1d183f5efdeef70032a29b0f759ccf7768e`.
Patch sau sửa: `8a2b886b3c3ade152656e21b9868330c45b090ba7ec63db850560441069c484d`. Bản trước giữ ở safety_review/before_staged.patch và
before_STAGED_SOURCE.tar.gz. Không apply vào live source, không restart API/ROS/Pi,
không ARM/review/lease/Goal/cancel/STOP vật lý. Không truy vấn runtime/service hoặc thực hiện request production trong vòng safety review này.

## Phát hiện và phân loại

| ID | Phân loại | Bằng chứng và nguyên nhân | Sửa/kiểm chứng staging |
|---|---|---|---|
| L1 | NOT REPRODUCED | Production Runtime.__init__ dòng2339 dùng threading.RLock(); nested cùng thread tái nhập hợp lệ | Giữ nguyên primitive. Test instantiate đúng expression từ AST production; nested start/view, tick/interrupt, cancel/stop, disk-error/halt có timeout0,3s |
| L2 | CONFIRMED BUG | _persist→json/fsync trong command_lock; fsync block làm STOP chờ quá0,2s | Copy/enqueue snapshot, daemon history writer riêng; không I/O/wait dưới command_lock; RED.txt→FULL_SUITE.txt |
| L3 | CONFIRMED BUG | MissionPulse.pulse xử lý future exception rồi interrupt/halt ngay trên thread gọi safety50ms | Exception/STOP xử lý trong task mission; pulse chỉ submit một future, không await/halt; test worker halt bị giữ nhưng pulse trả về |
| G1 | CONDITIONAL RISK | Cờ _mission_dispatching chung không mang identity request. Tuy nhiên serialized_command và RuntimePorts.dispatch cùng RLock nên hai HTTP hợp lệ không vượt nhau ở patch cũ | OLD_PATCH_SERIALIZED_CONCURRENCY.txt:2PASS. Bỏ flag, ContextVar gắn runtime + đúng object request + token + permit(version/index/binding). Clone/same-context request không được phép |
| G2 | NOT REPRODUCED | STOP lúc readiness chuyển chặng, cancel và result/feedback/accept cũ | Hai HTTP đồng thời cùng/khác operator token: chỉ1 Goal. Official STOP handler AST chặn chặng sau; result cũ không advance; không auto retry |
| A1 | CONFIRMED BUG | Middleware chỉ stamp initialpose + CORS, không global auth. GET mission/history trước trả200 dù thiếu/sai token | Cả hai route dùng require_auth hiện hữu; thiếu/sai token401, PIN hợp lệ200 kể cả receipt motion hết hạn |
| A2 | CONFIRMED BUG | view/preview/history và start/cancel response trả binding chứa lease/session/connection/epoch/generation | Positive response schema lọc ở tất cả route mission, gồm nested HOME/error/result/preview. Không trả token/receipt/lease/binding; giữ tọa độ, waypoint status, Goal UUID và mã lỗi cần thiết |

L1 không được diễn giải là bảo đảm mọi lock trên robot là real-time. Không inject vào
process production để introspect object. Nguồn production đã hash và expression RLock
được chạy thật trong test; các lock dependency/transport baseline không bị thay.
G1 fault injection globalTrue trên raw AST handler tái hiện bypass, nhưng raw fixture
bỏ decorator KHÔNG là bằng chứng race trên HTTP production. Đã chạy cùng test HTTP
với decorator thật trên code TRƯỚC và SAU sửa: cả hai đều chặn request ngoài mission.
Thay bằng scope nhằm loại bỏ phụ thuộc vào global flag khi gọi handler nội bộ.

## Lock graph và STOP

- Các đường start→view/idempotency, tick→interrupt, cancel→interrupt,
  interrupt→RuntimePorts.halt→official stop và dispatch→serialized nav_goal dùng cùng
  production RLock; không đổi sang Lock hoặc tạo lock motion thứ hai.
- Planner/readiness vẫn ngoài command_lock. Recheck permit và binding sau readiness,
  trước consume preview/send. Context scope reset trong finally, không tồn tại qua request.
- History writer chỉ giữ Condition riêng để lấy/enqueue snapshot; thả trước write/fsync
  và trước callback báo lỗi. Thứ tự không có cạnh Condition-held→command_lock.
- Một writer daemon; tối đa16 mission IDs pending, cùng ID coalesce snapshot mới nhất.
  Không tạo16 worker, không unbounded Future queue; file ghi atomic temp+fsync+replace.
- I/O lỗi → official STOP/pause; writer bị treo>2s được phát hiện ở mission tick/permit,
  không cấp Goal sau readiness nếu writer đã lỗi/quá budget. Đây là budget I/O của
  tính năng staging, KHÔNG đổi heartbeat/deadman/watchdog/TTL của robot.
- STOP đi trước enqueue history. STOP/shutdown không join writer/fsync. Explicit
  flush_history chỉ bounded cho offline/admin; gọi dưới CPython RLock sẽ fail-fast.
- History được lưu bất đồng bộ: recent snapshot có thể chưa durable nếu tiến trình bị
  tắt đột ngột. File cuối vẫn atomic, history chỉ để xem; không bao giờ auto-resume.
- MissionPulse một task đang chạy; lỗi được xử lý ở task đó. Worker safety không chờ
  persistence/readiness/halt. Callback Action cũ không lấy command_lock, generation
  vẫn fence cả trước/sau future.result.

## Authorization và response

Dùng đúng require_auth callback của API hiện hữu, không đổi PIN TTL/auth middleware.
GET đọc không yêu cầu ARM/lease NAV2 để operator còn xem lịch sử sau khi quyền motion
hết hạn; đọc không renew, sign, acquire hoặc ARM. Cần PIN/session hợp lệ.
Main Web api() hiện gắn X-AGV-Token cho cả GET và POST nên không cần sửa frontend.
Public JSON chỉ cho trường có danh sách rõ ràng và kiểu scalar phù hợp; path/waypoint
và error lồng nhau được chiếu riêng, không pass-through arbitrary binding dictionary.
Internal binding vẫn ở server để kiểm tra map/epoch/owner/lease; không giảm gate.
Không có PIN/token/key thật được dùng hoặc ghi trong test; chỉ fixture token giả.

## Kết quả kiểm thử

**103 Python cases PASS =77 baseline +26 safety cases**, **7 JS assertions PASS**.
Có1 deprecation warning Starlette/anyio, không failure. Giữ toàn bộ tên/args/decorator
các test cũ; hai fixture chỉ thêm auth header và đợi async history bounded.
5 nhóm ROS Action integration Jazzy thật PASS trên domain186/LOCALHOST:8 Goal chỉ fake
server, UUID/result/cancel/late callbacks,3waypoint+HOME. Authority/TF/PWM vẫn fixtures.
14 Chromium checks PASS ở mỗi viewport412px/1280px, file:// mock; frontend không đổi
trong vòng này. PPO không train/infer/live shadow.

RED gốc: safety_review/RED.txt (8FAIL/1PASS); bổ sung RED_flush_guard,
RED_nested_projection và RED_history_dispatch rồi GREEN toàn suite. RED đầu globalflag
là fault injection, không phải actual-serialized HTTP race. Không che lỗi fixture.
Độ trễ đo nằm ở safety_review/latencies.json, **chỉ thời gian software fixture**, không
phải thời gian dừng vật lý hoặc motor ACK. Mỗi ca STOP có timeout thực0,2s; pulse0,15s;
nested RLock0,3s. Không lấy số ms này làm nghiệm thu phanh hay hard real-time guarantee.

## File và bảo toàn baseline

Safety delta chỉ3 file backend staging: agv_mobile_api.py, mission_api.py, mission_core.py.
Patch đầy đủ vẫn đúng7file mission API/Web cũ; changed_files.json/change_sha.json cập nhật.
Featureflag AGV_ENABLE_STAGED_MISSIONS mặc định0. Không thêm action client/publisher.
AST gates RViz/authority/ARM và ROS interface giống baseline; Nav2/BT/MUX không sửa.
18 SHA production +12 checkpoint PPO so TRƯỚC/SAU đều bằng nhau: before/after_protected_sha.json.
Patch apply/reverse dry-run CHỈ temporary copy byte-equal; không apply production.

Giới hạn cũ giữ nguyên: receipt300s, idle30s, proof5s; Return Position vẫn arrival-yaw;
Return Pose15° có thể fail native0,70rad, không Goal hiệu chỉnh. Chưa thử mission vật lý.
Không có tuyên bố robot Multi-Waypoint/RETURN HOME đã đạt nghiệm thu.

## Tái hiện an toàn

```bash
cd /home/nhomtote/robot_ws
./logs/totet_hybrid_multiwaypoint_20261026/run_tests.sh
./logs/totet_hybrid_multiwaypoint_20261026/run_ros_action_isolated.sh
python3 logs/totet_hybrid_multiwaypoint_20261026/staging/tests/run_browser_review.py
python3 logs/totet_hybrid_multiwaypoint_20261026/verify_staging.py
```

ROS script chỉ domain186 với namespace ngẫu nhiên, không robot domain7; không cmd_vel.
Mọi triển khai tiếp theo cần chỉ thị riêng và đủ điều kiện noGoal/noowner/DISARMED/
freshZERO/PWM0/ACK. Xem DEPLOY_PLAN.md, ROLLBACK.md. Dừng tại STAGED.
