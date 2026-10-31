# Baseline regression và feature preservation

REGRESSION WEB CŨ: PASS trong source/isolated software scope.
MULTI-WAYPOINT FEATURE PRESERVATION: PASS; không bỏ tính năng để đạt baseline.
Physical/ROS production trial: NOT VERIFIED, không thực hiện.

- Full module API/imports/classes load, chỉ bỏ auto-global app và inject Runtime fixture.
  create_app thực dựng toàn bộ routes/middleware/static, start_runtime=False.
- OFF và ON: Single Goal202 một lần; cancel/STOP routes; Initial Pose sau release/zero;
  single planner preview không motion; thiếu token/ARM/receipt bị từ chối.
- RViz admission method thật: đúng quyền/client/ARM thì forward fixture; sai client/mất
  ARM chặn. RViz/InitialPose/authority/safety methods AST bằng baseline, không đổi BT.
- Map/assets/meta/image + scan/costmap WS packet fixtures, ping/pong và hai reconnect;
  không owner/ARM/Goal tự phát. Không gán dữ liệu fixture là telemetry robot thật.
- Web execute/preview/connect/consume/refreshMap/drawRobot/stopManual/controlHeartbeat
  source-parity8assertions. Các paths API cũ giữ client budget cũ.
- Bridge _goal_result chạy thật: xóa active_goal/goal_handle/cancel_pending khi terminal.
  Snapshot expressions lấy trực tiếp source; PWM chưa zero thì BETWEEN không dispatch;
  khi zero hợp lệ,8 tick đồng thời chỉ có đúng một chặng mới. UUID/generation/epoch
  vẫn được kiểm ở core/handler và Action integration domain riêng.
- 1,3,5 điểm giữ đúng operator order;3+HOME POSITION/POSE;30điểm và31reject;
  STOP ở2 không gửi3. ASGI mission flagON nhận một confirmation/start và hoàn thành3chặng.
- 103 regression trước +20 compatibility =123PythonPASS. 36JS assertionsPASS.
- Worker50ms body200iterations ở baseline/OFF/ON-busy đều<50ms; nguyên wait0,05s.
  Đây là budget thực thi software fixture, không độ trễ motor/hard real-time dưới ROS.

Files raw trong compatibility_review/. Các lỗi fixture ban đầu (thiếu constant/hashlib,
helper map_selection copy và stationary method) được giữ log; sửa harness, không giảm gate.
Không chạy unit/build/commissioning toàn workspace hoặc phép thử vật lý cũ.
