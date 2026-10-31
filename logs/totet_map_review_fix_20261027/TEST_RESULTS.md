# Kiểm thử map review — chỉ offline/read-only

Lệnh đã chạy thành công:

```bash
cd /home/nhomtote/robot_ws
bash logs/totet_map_review_fix_20261027/run_tests.sh
```

Kết quả: **17 Python cases +10 JavaScript review cases PASS**; thêm8 baseline Web
source-parity assertions và7 mission UI assertions PASS. Python/JS syntax PASS.
Raw output: TEST_OUTPUT.txt. Không sửa code application nên không có RED→patch→GREEN;
ca đầu tiên tái hiện hành vi chặn hiện tại và xác nhận đó là contract có chủ đích.

| Yêu cầu | Test/evidence | Kết quả và phạm vi |
|---|---|---|
| Chưa xác nhận map thì không tiếp tục ký | JS VALID manifest nhưng mapcheck=false / globalconfirmation=false | PASS, dừng trước mock issuer |
| Hồ sơ hợp lệ + operator xác nhận | TEST_ONLY VALID manifest,6checks và xác nhận toàn bộ | PASS, chuẩn bị request đúngmap; stub cố ý dừng trước ký, không receipt |
| PARTIAL có chủ đích không bị bypass | Snapshot manifest thật,checkbox được tích, gọi đúng function ký | PASS, refresh bỏ tích và reject trước POST |
| Không lách bằng nhập path/hash khác | JS đổi field nhưng eligibility PARTIAL | PASS, chặn |
| Map fingerprint khác | Backend registry mismatch/missing record; JS context map khác | PASS, không dùng fallback map10/10 |
| Reload/session mới | VM mới defaultunchecked; session reconciliation mấtconnection clearsapproval | PASS; evidence path/hash vẫn có, không tự dùng chữ ký/xác nhận cũ |
| Callback cũ | Hai manifest response được hoàn tất ngược thứ tự | PASS, request generation guard giữ PARTIAL mới |
| SHA sai/file thiếu/ngoài workspace | Actual navigation_evidence.manifest với fileTEST_ONLY trong temporary directory | PASS, MISSING; không thay production registry |
| Single Goal/RViz/STOP |8JS source-parity assertions; Python AST authority/RViz parity, interface/publisher parity | PASS ở mức source; không gửi action/STOP thật |
| Multi-Waypoint/Return Home |3Python cases:1Goal;5Goal+POSE;POSITION không ép yaw0;7JS Draft assertions | PASS mock queue, source byte-equal runtime hiện tại |
| Không ảnh hưởng file cấm |25 production/protected SHA before=after | PASS, gồm map23 YAML/PGM, registry, mission_api/core và source motion liên quan |
| Không tự ARM/Goal | VM API whitelist chỉGET và mock chuẩn bịreview; không issuer/action/ROS init | PASS trong các ca mới; regression queue dùng stub dispatch nội bộ, không HTTP/TCP tới robot |

## Không đánh đồng phạm vi

- Không chạy browser có PIN/operator WebSocket, không nhìn DOM thực của operator.
  Kiểm tra JS bằng VM dùng chính function source đang phục vụ; served asset khớp disk.
- Không chạy lifecycle/Nav2 integration hoặc xe thật; không lặp acceptance đã PASS.
-6Python regression cũ dùng staging đã xác minh byte-for-byte khớp current production.
  Không import global API app hoặc Runtime.start; không chạy suite legacy có tác dụng ROS.
- Không gọi backend issue_navigation_review với credential/keys thật. Quyền sau ký,
  lease, SELECTED và ARM **NOT VERIFIED trong phiên này**, không phải PASS suy từ GET200.
- Không có hotfix/deploy/rollback application để thử: không có application delta.

## Source anchors

- `config/nav2_evidence_registry.json`: map23 key2a95…, ready=false.
- `mobile_app/backend/navigation_evidence.py::manifest`: status từ flag record,
  kiểm path/SHA/map; không endpoint ghi catalog.
- `mobile_app/web_control/app.js::loadNavigationEvidence`: bỏ tích khiPARTIAL,
  requestsequence fence; polling10s.
- `loadNavigationContext` / `issueNavigationReview`: refresh trước ký, đòiVALID,
  sáu checkbox, xác nhận toàn bộ và context map hiện tại.
- `reconcileNavigationSession`: mấtconnection/backend/owner clearapproval/context.
- `mobile_app/backend/mit_sessions.py::issue_navigation_review`: xử lý POST/idle,
  context, official issuer; không được gọi bởi bộ test mới.

Trạng thái cuối: **STAGED DIAGNOSTICS / NO SOURCE PATCH**. Hồ sơ map vẫn PARTIAL
đúng như ban đầu; cần xử lý quyết định catalog hợp lệ, không bấm ARM để vượt chặn.
