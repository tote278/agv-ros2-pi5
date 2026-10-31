# TOTET Hybrid AI — báo cáo triển khai

Checkpoint 2026-10-14T23:03+07:00. SOFTWARE_SHADOW_IMPLEMENTED; DL/RL_MODEL_BLOCKED.
Không tuyên bố FULL learned navigation hoặc tránh vật cản thật đã hoàn thành.

## Chức năng đã chạy

- SensorStore/scan geometry: latest-only, source/header/monotonic age riêng,
  reordered/future/invalid/stale, publisher/type/QoS, unknown mask, TF tại stamp.
- Model adapters: manifest/SHA/code+weights license/schema/normalization,
  ONNX CPU thread1, worker process riêng, deadline, một in-flight/model,
  bounded recovery, kết quả hết hạn theo input cũ nhất. Không random/train.
- RL context296: scan+mask288, vx/wz, subgoalXY, sonar3, gyroZ; require đầy đủ,
  đồng bộ ≤.2s. Không clipping input sai; action SI -.08..+.10/±.30.
- Supervisor WAITING_FOR_SENSORS/WAITING_FOR_TF/MODEL_BLOCKED/DEGRADED/READY_SHADOW.
  Mỗi tick kiểm lại mọi sensor model yêu cầu; mất input → bỏ kết quả AI.
- ROS namespace /ai; tám publisher DiagnosticArray/MarkerArray, resolved remap
  guard. Không rosout/parameter events; không parameter write services.
  Chỉ Trigger read-only /ultrasonic/status; TF listener; không Action Client.
- Dashboard tiếng Việt localhost8787 GET-only, desktop/mobile, sensor/model/
  supervisor, resource CPU/RAM/temp, LiDAR và latency chart. Stale/disconnect
  → OFFLINE, xóa dữ liệu LIVE cũ. HTTP≤4clients/2s timeout/history300/events100.
- Tools preflight/health/benchmark/start/stop; PID/starttime/boot-id/token/pidfd
  ownership. Nhận diện cả module và console entrypoint, chặn duplicate.

## Kiểm chứng

106 tests PASS/10.43s; syntax PASS; colcon symlink ament_python PASS/2.94s,
ament index/import PASS. logs/hybrid_ai_20261014/full_suite.log,tests.xml,build.log.
ROS domain181: fixtures chỉ SYNTHETIC_TEST_ONLY, absent/stale/future/invalidodom,
TF roll invalid→yawπ valid, typed serialization, resolvedremap rejection và
không command publisher. QoS/type invalid có unit coverage; chưa fault-inject
QoS hardware thật. Không publish fixture/rosbag vào domain7.
Chromium desktop1440/mobile390/stale/disconnect PASS: dashboard_browser.json/PNG.
Bounded live domain7:10 snapshots WAITING_FOR_SENSORS,8 đúng publisher allowlist,
ARMfalse/noGoal trước-sau; observerPID24603 đã stop đúng owner, không orphan.
Bằng chứng live_observer_evidence.json/live_observer.log.

## File

Package src/totet_hybrid_ai: giữ core cũ; sửa models.py/supervisor.py,
thêm observations.py/interfaces.py/node.py/dashboard.py/tools.py/web,
package/setup/resource/config/launch/scripts/deploy và tests liên quan.
Danh sách đầy đủ/hash: logs/hybrid_ai_20261014/changed_files.json;
diff: source_changes.diff. Sáu báo cáo HYBRID_AI_* và checkpoint/audit/AI docs.
Backup core trước resume: backup/core_resume.tar.gz. Không Git; không reset/clean.
Production files trong baseline SHA giữ nguyên: production_after.log.

## Lỗi tìm thấy và xử lý

53PASS disk ban đầu;4 coreRED→59PASS (float32biên/inputexpiry/invalidNav).
ROS DiagnosticStatus.level là octet bytes; integer gây C assertion abort:
đã dùng typed constants và kiểm serialize thật. Venv thiếu ROSyaml: dùng
wheels AI hiện có +system ROSdeps qua env.sh, không cài hệ thống/pip.
Manifest email placeholder sai khiến colcon nhận genericPython; sửa valid
placeholder, build lại và kiểm ament index. Assertion testgenerator/topic
subscription được sửa đúng publisher evidence. Review4RED→105PASS cho optional
input expiry/RLscan sync/outputfloat32; provenancefixture và console discovery
RED→106PASS. Không giấu lỗi trước fix. Agent phụ bị usage-limit sau khi lưu
partial source; root tiếp tục hoàn thiện. Final review tự thực hiện do agent
không còn khả dụng; chưa có independent review.

## BLOCKED / công việc tiếp theo

Không có DL/RL pretrained manifest đủ điều kiện; learned inference live,
AI/Nav2 disagreement live, latency model thật và navigation improvement chưa
được nghiệm thu. Production Bridge/Nav2/LiDAROFF theo operator; không tự start.
Production cmd_vel_nav không được giả định có frame/timestamp nếu dùng Twist:
comparison chỉ chấp nhận TwistStamped base_link còn fresh.
Cần weights chính thức/license/schema/mounting review, benchmark artifact thật,
bag ≥3 sessions/groundtruth, quan sát khi operator bật stack và phê duyệt riêng
mọi bước tích hợp control. Không đổi DWB→MPPI, STOP/watchdog/firmware/hardware.

## Cập nhật Phase 2 — 15/10/2026 UTC+7

Số106tests và runtime/PID phía trên là snapshot Phase1. Package đã harden sau
independent audit7findings;116PASS/build/browserPASS,5modules+10regressions mới.
DL/RL pretrained vẫn BLOCKED,0acceptedartifact; production không đổi.
Xem [Phase2 audit](HYBRID_AI_PHASE2_AUDIT.md), [artifact gate](HYBRID_AI_ARTIFACT_VERIFICATION.md)
và [bàn giao/commands](HYBRID_AI_PHASE2_NEXT_STEPS.md). Dashboard8787 hiệnSTOPPED.
