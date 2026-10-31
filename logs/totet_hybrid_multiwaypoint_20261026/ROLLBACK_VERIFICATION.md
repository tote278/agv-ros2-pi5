# Rollback trên bản sao sạch — PASS

Patch: `dc7003d502ad071f0b14a28ad108f6a5e025ef52b38efd8e90c2836ac65554b6`. TemporaryDirectory /tmp/totet-clean-rollback-*; không production.

1. Copy baseline/helper dependency read-only; ghi7slot ban đầu.
2. Syntax/whole-module safe import + API/Web baseline smoke.
3. Patch dry-run rồi apply THẬT vào temp;7file byte-equal staging.
4. Syntax/JS check + factory/API/Web probes OFF và ON.
5. Patch -R apply THẬT; không chỉ reverse dry-run.
6. Hash7slot sau rollback khớp toàn bộ trước; newfiles bị gỡ đúng.
7. Import/API/Web baseline smoke lại PASS sau rollback.

| File | Trước patch | Sau rollback | Kết quả |
|---|---|---|---|
| mobile_app/backend/agv_mobile_api.py | e97832c401f557c44b4c656738d4203520cf52c099fdc6c34c36c5f4fba03e3f | e97832c401f557c44b4c656738d4203520cf52c099fdc6c34c36c5f4fba03e3f | PASS |
| mobile_app/backend/mission_api.py | ABSENT | ABSENT | PASS |
| mobile_app/backend/mission_core.py | ABSENT | ABSENT | PASS |
| mobile_app/web_control/app.js | 46f0d8ac024718e87fe8798b17618f723ace03263487ad60b8084ce892e4cd71 | 46f0d8ac024718e87fe8798b17618f723ace03263487ad60b8084ce892e4cd71 | PASS |
| mobile_app/web_control/index.html | b2fe576dba4bc167a3aa0852c72c0a39573b3e565f3b049678ea3afc9c4e1a9a | b2fe576dba4bc167a3aa0852c72c0a39573b3e565f3b049678ea3afc9c4e1a9a | PASS |
| mobile_app/web_control/mission.js | ABSENT | ABSENT | PASS |
| mobile_app/web_control/style.css | 83b61f4d09e8867d6272be215a3ada317de15bfda034594062becb8a1852559b | 83b61f4d09e8867d6272be215a3ada317de15bfda034594062becb8a1852559b | PASS |

ABSENT nghĩa file chưa tồn tại ở baseline, không là SHA giả.4file cũ khôi phục đúng byte,
3file mới trở lại absent.4 factory probes đều PASS; singleGoal/cancel/STOP dùng fixtures.
Không gọi real Runtime init/start, ROS hoặc TCP service. Actual API imports/class definitions
được load; global app automatic creation bị bỏ để giữ isolation. Không mở production/control.
Raw ROLLBACK_RESULT.json có hash applied/before/after, paths và probe scope. Script:

```bash
cd /home/nhomtote/robot_ws
python3 logs/totet_hybrid_multiwaypoint_20261026/verify_clean_rollback.py
```

Đây là kiểm thử temp, không lệnh rollback robot. Triển khai thật vẫn cần chỉ thị riêng,
trạng thái an toàn và quy trình DEPLOY_PLAN.md/ROLLBACK.md. Không thay history/evidence/map.
