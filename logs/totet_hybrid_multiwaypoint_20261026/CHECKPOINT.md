# HOME CONFIDENCE HOTFIX — cập nhật mới nhất

**STAGED, CHƯA DEPLOY/RESTART/GOAL.** Đã đối chiếu GET status thật: LOCALIZED/TF đúng;
amcl_pose stale làm covariance bị ẩn, trong khi amcl_diagnostics giữ mẫu đã CONFIRMED.
Hotfix một file RuntimePorts.pose: dùng confidence đã xác nhận có guard freshTF/lifecycle/
causal/neighborhood; không giả timestamp mới.24 new regression;147Python +36JS PASS.
Chi tiết pose_hotfix/CHECKPOINT.md, DIAGNOSIS.md và DEPLOY_ROLLBACK.md.

Hotfix patch SHA `37de25bc5bb0c0c5cd7dacfc74b0f5c9914c59af112848167d2aaf21eed9f724`.
Không dùng full7file patch để hotfix runtime hiện có. Freeze production hiện tại21file
trong pose_hotfix/production_before_sha.json; baseline lịch sử vẫn giữ nguyên. Chưa
xác minh live preview sau nạp vì Codex không deploy. Nội dung dưới là mốc trước.

---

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

# Cập nhật FINAL INTEGRATION REVIEW

**STAGED — chưa apply/deploy/restart/ARM/Goal robot.**
Kết quả cuối:77 Python +7 Node assertions PASS;5 nhóm ROS Action thật cách ly PASS;
14 browserchecks ở cả mobile và desktop PASS. Chi tiết và giới hạn tại
[FINAL_INTEGRATION_REVIEW.md](FINAL_INTEGRATION_REVIEW.md).

Sửa staging: chặn late feedback sau terminal; polling không mất focus tọa độ;
hiển thị HOME/kết quả từng điểm/sai số TF; cảnh báo budget quyền, expiry reason rõ.
RETURN POSITION không yaw-free; POSE15° vẫn có thể fail native0,70rad.
Receipt tối đa300s giữ nguyên: hết hạn STOP/pause, không auto-resume/ARM/renew.

Patch cuối SHA256: `8798517eb03bb031ca5f4c179e52d1d183f5efdeef70032a29b0f759ccf7768e`.
Service metadata read-only trong final review: system `agv-mobile-api.service`, PID1202;
không restart. Runtime PID1274/ros_readyfalse ghi phía dưới là snapshot trước đó, không
được coi là trạng thái hiện tại hoặc chứng cứ an toàn để deploy.

---

# TOTET Hybrid Navigation + Multi-Waypoint — 26/10/2026

## Trạng thái bàn giao

**STAGED — CHƯA DEPLOY.** Mission/return-home có code và kiểm thử offline.
AI: **SHADOW PREPARED / OFFLINE ONLY**, không live, không chọn thay DWB.
Không restart/hot-reload/API POST/ARM/Goal/cancel/InitialPose/motor/ROS build.
Không train hoặc benchmark nặng; giữ symlink/venv/COLCON_IGNORE/checkpoint AI.

## Đã thực hiện

- Đóng băng 18 SHA production, copy baseline và staging vì workspace không Git.
  Không git init, không ghi đè source live. 12 checkpoint PPO gốc/recovery giữ SHA.
- Đọc checkpoint/source Web-RViz, MUX ZERO fix, API/session/authority, Nav2 config/BT,
  observation85D và shadow cũ; xác định queue cũ/preview chỉ một Goal có giới hạn.
- Mission queue mới tối đa30 điểm, per-waypoint ID/sequence, generation và UUID thật.
  Gửi tuần tự qua handler /nav/goal hiện hữu; không action client/publisher motor mới.
- HOME lấy TF map→base_link đúng lúc start, map/boot/session/epoch/lease binding.
  POSITION/POSE riêng, tolerance tham số; báo sai số TF ước lượng, không giả số đo vật lý.
- Preview planner toàn tuyến dùng start/use_start thật trong copied bridge; không motion.
- STOP/abort/expiry/mode/map/pose/connection đổi khóa queue; không skip/retry/auto-resume.
  Một future readiness pending, không block vòng safety50ms. Không heartbeat/receipt giả.
- History server-owned, atomic; không token/PIN/receipt. Disk error không chặn STOP.
- Web panel cùng canvas: click/kéo hướng, marker số, edit/delete/reorder, return modes,
  total preview, once-confirm, history và cancel/STOP. Không đổi luồng single Goal.
- AI observer đọc interface thật từ source; copied encoder85D, process inference timeout,
  costmap polygon/unknown/lethal/inflation kiểm tra độc lập; diagnostic JSON only.
  Các cổng shadow còn false và domain7 bị chặn.

## File/code và patch

Staging: `logs/totet_hybrid_multiwaypoint_20261026/staging/`.
`staged.patch`: **7file**, danh sách trong changed_files.json, before/afterSHA trong change_sha.json:
1. mobile_app/backend/agv_mobile_api.py (copy): hooks/guard, terminal generation/UUID,
   planner start support; không sửa methods authority/RViz/MUX/ARM hiện hữu.
2. mobile_app/backend/mission_core.py (mới).
3. mobile_app/backend/mission_api.py (mới).
4. mobile_app/web_control/app.js (copy).
5. mobile_app/web_control/index.html (copy).
6. mobile_app/web_control/mission.js (mới).
7. mobile_app/web_control/style.css (copy).

hybrid_ai/ có core.py, inference.py, shadow_node.py, exact observation.py/config và
SHADOW_GATES.json; **không nằm trong patch deploy mission**. Source archive STAGED_SOURCE.tar.gz
và source_sha.json cho phép review/tái hiện riêng; không cài ROS package.
Featureflag AGV_ENABLE_STAGED_MISSIONS mặc định0, cần quyết định riêng khi nạp API.
Không có deploy/autostart script.

## Kiểm thử thực tế đã chạy

**77 Python cases PASS**, **7 JS assertions PASS**, Python/JS syntax PASS.
Có một Starlette/anyio deprecation warning, không test failure cuối.
Actual copied handler/method AST thực thi với mock external ROS/action/authority;
FINAL_REVIEW_TESTS.txt là log cuối (TEST_OUTPUT.txt71PASS là mốc trước final review).
ASGI routes thật từ mission_api, không global app/lifespan/Runtime.start hoặc TCPserver.
Action result exact UUID/generation, STOP proof denial, single Goal cũ, loss/reconnect,
map/InitialPose epoch, HOME tolerance, slowplanner/worker, diskfailure và AI costmap/watchdog.

Đã lưu RED trước code/bugfix và lỗi fixture ban đầu; xem TEST_RESULTS.md/TEST_OUTPUT.txt.
Action integration thật: SUCCEEDED/ABORTED/CANCELED,8 Goal chỉ fake server,3waypoint+HOME
đúng UUID/generation. UI14checks ×2viewport PASS, có pointerhandler app.js thật.
Patch apply trên temporary copy byte-equal7file; reverse dry-run PASS, không patch production.
18 SHA production và12checkpointSHA giữ nguyên.
Chromium file:// render desktop1280/mobile412, nhìn ảnh đã kiểm tra; toàn bộ là MOCK,
không mở Web Control production, không WebSocket/PIN/POST lên Pi. DOM:3điểm/previewtrue/start0.
Một lần PPO inference thật offline bằng worker tách biệt, SHA recovery BEST đã xác minh;
input tổng hợp85D, nhãn TECHNICAL_SMOKE_ONLY, không phải benchmark/sensor/live shadow.

## Runtime chỉ đọc — không sửa để vượt blocker

GET health/status lúc04:27:04UTC (11:27UTC+7): API1274 hoạt động/mockfalse,
ros_readyfalse, MUXUNAVAILABLE, armedfalse, không owner/Goal từ status. Không suy MUX
unavailable thành outputZERO/PWM0 hoặc Nav2READY. Không khởi động stack vì bị cấm.
Baseline Web/RViz physical success operator đã xác nhận trước đây được bảo vệ;
không gán kết quả mock hôm nay thành Goal vật lý thành công.
Chi tiết runtime_readonly.json; source declarations/routing trong ARCHITECTURE.md.

## Blocker và giới hạn còn lại

1. ROS Action thật cách ly domain186 đã PASS với fake server; chưa có full-stack
   Nav2/MUX hoặc mission/return-home trên robot. Cần operator cho phép deploy riêng và
   runtime đủ điều kiện. Xem FINAL_INTEGRATION_REVIEW.md cho phạm vi chính xác.
2. Native goal checker yaw0,70rad rộng hơn POSE15° đề xuất. Mission có thể báo HOME
   tolerance fail dù Nav2 SUCCEEDED; không tự quay sửa hoặc thay plugin/tolerance.
3. POSITION không ép yaw0 nhưng vẫn dùng arrival-yaw trong NavigateToPose; chưa yaw-free.
4. Chưa tối ưu thứ tự điểm; mặc định giữ operator order. Draft/history import-resume chưa làm,
   history chỉ đọc. Không auto-resume sau reboot/reconnect/STOP.
5. ReceiptTTL300s/idle30s/heartbeat/lease/watchdog giữ nguyên. Mission dài có thể dừng hợp lệ;
   không tự renew hay ARM lại. Không hứa quyền vô hạn cho multi-waypoint.
6. Không phát hiện chắc chắn hành vi bê robot nếu operator không STOP/đặt InitialPose;
   InitialPose/map đổi có epoch fence; phải giữ workflow relocation baseline.
7. PPO chưa đạt collision gate; ray/extrinsic/previous-action proxy/TFtiming chưa verified,
   chưa benchmark Navfn+DWB thật. AI không được quyết định chuyển động hoặc chạy live shadow.

## Tái hiện và bước tiếp theo

```bash
cd /home/nhomtote/robot_ws
./logs/totet_hybrid_multiwaypoint_20261026/run_tests.sh
python3 logs/totet_hybrid_multiwaypoint_20261026/verify_staging.py
```

Chỉ hai lệnh kiểm thử/verify offline; không phải lệnh deploy. Hướng dẫn triển khai và
rollback tương lai: DEPLOY_PLAN.md / ROLLBACK.md. Dừng tại STAGED, chờ chỉ thị riêng.
Sau khi được triển khai/cho phép, operator dùng Web cấp quyền/ARM như cũ → TẠO NHIỆM VỤ
→ click/kéo các điểm → chọn RETURN → XEM TRƯỚC TOÀN BỘ → XÁC NHẬN VÀ BẮT ĐẦU một lần.
Không yêu cầu làm lại nghiệm thu STOP/LiDAR/odom/map/encoder.

## Hồ sơ đầy đủ

ARCHITECTURE.md, MISSION_DESIGN.md, MISSION_STATE_MACHINE.md, WEB_UI_DESIGN.md,
AI_COSTMAP_CONTRACT.md, TEST_RESULTS.md, DEPLOY_PLAN.md, ROLLBACK.md,
CHECKPOINT.md; patch/code archive, hashes, raw tests và ảnh mock.
Daily context audit vẫn PARTIAL theo scope chỉ đọc liên quan; không ACKEOF giả từ master
hoặc output bị cắt, không audit lại dependency/robot đã PASS. Không sửa master/source live.
