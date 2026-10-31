# Kết quả kiểm thử offline

**71 Python cases PASS + 7 JS assertions PASS**; xem TEST_OUTPUT.txt và test_manifest.json. Suite chỉ ở staging/tests,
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
RED_home_budget, RED_pulse, RED_preview_context, RED_error_detail, RED_planner_path, RED_persist_stop. Một số RED đầu là missing-interface trước khi code; không gọi đó là lỗi production đã tái hiện.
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

PPO worker smoke: một prediction từ SHA recovery BEST thật, input tổng hợp85D,
không ROS và không quality evaluation. real_inference_smoke.json giữ nguồn/latency;
không coi timing một mẫu này là percentile hoặc chứng minh fullpipeline đạt real-time.


## FINAL INTEGRATION REVIEW — kết quả thay thế tổng71 ở đầu tài liệu

**77 Python cases +7 JS assertions PASS**, log FINAL_REVIEW_TESTS.txt.
**5 nhóm ROS Action thật PASS**, 8 Goal chỉ tới fake ActionServer trên domain186.
3waypoint+HOME qua Mission và actual Bridge methods, terminal/UUID/cancel/latecallback.
Authority/TF/planner/hardware vẫn fixture; không full-stack Nav2 hoặc robot.
**14 Chromium checks ×2 viewports PASS**: BROWSER_REVIEW_RESULT.json, ảnh FINAL_REVIEW_*.png.
Thêm RED/GREEN late terminal feedback và focus bị polling thay DOM.
Chi tiết hợp đồng, TTL, returnyaw và lệnh tái hiện: FINAL_INTEGRATION_REVIEW.md.
Không dùng TEST_OUTPUT.txt71PASS hoặc ảnh mock cũ để thay kết quả cuối.


## P0 safety review — kết quả cuối thay thế các tổng trước

103 Python cases (77 baseline +26 safety) +7 JS assertions PASS.
Log safety_review/FULL_SUITE.txt; ROS safety_review/ROS_ACTION_INTEGRATION.json:5nhómPASS,
8Goal fake domain186, stderr rỗng. Browser14checks×2viewport vẫn PASS.
Các test bổ sung có timeout thực, phục hồi original decorator serialized_command trong
hai HTTP requests đồng thời, official stop AST, fsync block/error, latecallback, scoped
request identity, auth GET và nested response filtering. Original tests preserved metadata
trong safety_review/original_tests_preserved.json. Không bỏ test để tăng tổng PASS.
Mốc old-patch concurrency:2PASS với decorator thật; không gọi đó là race confirmed.
Xem FINAL_PATCH_SAFETY_REVIEW.md và safety_review/latencies.json cho giới hạn bằng chứng.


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
