# Production Compatibility Gate

**READY FOR OPERATOR DEPLOY REVIEW — SOFTWARE ONLY. STAGED. ABSOLUTELY NO DEPLOY.**
Input SHA: `8a2b886b3c3ade152656e21b9868330c45b090ba7ec63db850560441069c484d`. Patch cuối: `dc7003d502ad071f0b14a28ad108f6a5e025ef52b38efd8e90c2836ac65554b6`.
Không apply production/restart/unit edit/ARM/review/lease/Goal/STOP thật. Không bật PPO.
Bản trước giữ trong compatibility_review/before_staged.patch và before_STAGED_SOURCE.tar.gz.

## REGRESSION WEB CŨ

| Nhóm | Trạng thái | Bằng chứng/phạm vi |
|---|---|---|
| Flag OFF trước/sau login | PASS | Không module load/panel/mode/polling mission; backend404 route mission đúng chủ đích, UI không gọi route đó |
| Flag ON hợp lệ | PASS | Health capability đúng backend_id/API version + GET mission xác thực; dynamic-load module thật, đầy đủ controls |
| ON lỗi API/auth/thiếu capability | PASS | Không mount hoặc teardown; không404 loop, stale reply không mount lại hoặc phá phiên UI mới |
| Single Goal Web | PASS | Route/factory API thật trên ASGI, flag0/1, Runtime/phần cứng fixture;1send sau confirm |
| RViz admission | PASS | Method production được thực thi, cho đúng client/ARM và chặn sai client/mất ARM; forward là fixture, không publish thật |
| Initial Pose | PASS | Route/middleware/guard hiện hữu không đổi; thử ASGI trong trạng thái release/stationary fixture |
| Single planner preview | PASS | Handler/delegate thực; planner fixture; không NavigateToPose trong preview |
| STOP/Cancel/lease/ARM | PASS | Toàn bộ safety regressions trước giữ lại; HTTP/callback/concurrency fixtures, không STOP motor |
| Map/assets/LiDAR/costmap | PASS trong phạm vi code | Assets/meta/image route + WS fixture; drawRobot/refreshMap/consume source parity; ROS interfaces và sensor methods không đổi |
| WebSocket/reconnect | PASS trong ASGI + source | Ping/pong,2 observer reconnect, không Goal/ARM; frontend connect/consume/heartbeat như baseline |
| Worker50ms | PASS trong budget phần mềm |200 iteration/variant, wait argument0,05s không đổi, body<50ms; hardware/clock scheduler fixture |
| Apply/reverse sạch | PASS |7 slot byte-identical sau rollback;4 factory/import/API/Web probes từ candidate copy |
| Robot/ROS live/end-to-end | NOT VERIFIED | Chủ động không thao tác production hoặc thử vật lý |

## MULTI-WAYPOINT FEATURE PRESERVATION

**PASS. Không xóa Multi-Waypoint để làm baseline xanh.** mission_core.py và mission_api.py
byte-for-byte giữ nguyên so patch safety đầu vào; class Draft không đổi.
1/3/5 waypoint theo thứ tự không đơn điệu,30điểm/max31reject,3điểm+POSITION/POSE,
STOP ở waypoint2 không gửi3 đều PASS. ASGI factory flagON nhận một start intent và
thực hiện3chặng bằng đúng route/handler thật, fixture transport. Browser module thật
thêm30điểm, giữ3→1→2, preview chưa chạy, một confirmation/start, HOME/progress/results.
SUCCEEDED UUID/generation/epoch fence, HOME lúc start, history, STOP/cancel giữ nguyên.
Không optimize, skip, auto ARM/review/resume hoặc thêm action client.

## Sửa thật trong staging

- Backend health thêm fields additive `backend_id` và
  `features.multi_waypoint={supported:<flag snapshot>, api_version:1}`.
  Cùng flag snapshot quyết định route registration; defaultOFF. Không cấp authority.
- index.html: mode mission nằm trong template inert, bỏ static mission.js script.
- app.js: chỉ sau session được server xác thực và telemetry fresh mới đọc capability;
  đúng backend_id/version rồi probe GET mission có token; sau đó mới load/mount/show mode.
- Logout/disconnect/auth/API/module lỗi → remove panel/mode và dừng polling, không phát
  STOP/cancel/Goal tự động. Safety/authority backend vẫn thực thi như trước.
- Scope generation/token/socket/backend chặn callback cũ; không localStorage capability.
  Sau lỗi, không retry-loop cùng context; F5/login/reconnect hợp lệ probe lại từ backend,
  không phải sửa source. Enabling tương lai chỉ bằng backend flag đã được operator duyệt.
- mission.js giữ toàn bộ editor/queue UI, thêm initial snapshot + destroy/onUnavailable.
- HTTP client budgets riêng mission preview35s/start25s khớp server budget hữu hạn
  (preview20s có thể đợi một planner10s; readiness≤20s). Đã RED ở5000ms, GREEN mới.
  NavGoal cũ5000ms/control preview25000ms giữ nguyên; không đổi STOP proof/TTL/watchdog.

## Kiểm thử và giới hạn

**123 Python cases PASS** (103 trước +20 compatibility/preservation), **36 JS assertions PASS**
(7 Draft +17 capability +8 baseline source parity +4 client budgets).1 deprecation warning
Starlette/anyio, không failure. ROS Action domain186:5nhóm/8Goal fake PASS.
Browser module/map handlers:14checks×2viewport PASS; capability lifecycle browser14checks PASS.
Nguồn raw: compatibility_review/FULL_SUITE.txt, ROS_ACTION_INTEGRATION.json,
CAPABILITY_BROWSER.json, SAFETY_WORKER_BUDGET.json, ROLLBACK_RESULT.json.

Import toàn bộ API module/imports/classes được kiểm tra nhưng bỏ riêng dòng tự tạo
`app=create_app()` và inject Runtime fixture trước create_app(start_runtime=False).
Không gọi real Runtime.__init__/start (keys/battery/ROS), không mở TCP service.
ASGI gọi route thật nhưng authority/TF/telemetry/planner/action transport là fixtures;
đây không là bằng chứng signed authorization hoặc bánh xe trên robot đã hoạt động.
Bridge transition test chạy _goal_result thật và đúng expressions từ snapshot source;
không chỉ tự gán nav_state trong mock, nhưng phần cảm biến vẫn fixture.

Worker budget là source body dưới hardware/wait fixtures, không chứng minh deadline50ms
trong production ROS load. Các giới hạn cũ còn nguyên: receipt300s rồi STOP/pause;
RETURN POSITION không yaw-free; POSE15° có thể không đạt native checker0,70rad và báo fail.
Không có known backward-compatibility/safety bug còn mở trong phạm vi software đã kiểm tra.
Mission/RETURN HOME vật lý, latency dưới ROS load và Android thật vẫn NOT VERIFIED.
Không ghi DEPLOYED hoặc PHYSICAL VERIFIED.

## Bàn giao

7file như changed_files.json; không thay Nav2/BT/MUX/Bridge/TF/map/PPO.
18 source SHA +12 model SHA giữ baseline. Patch/temp apply/reverse không production.
FEATURE_FLAG_OFF_TESTS.md, BASELINE_REGRESSION.md, ROLLBACK_VERIFICATION.md,
DEPLOY_PLAN.md và ROLLBACK.md ghi scope/lệnh tái hiện. Dừng tại STAGED.
