# State machine mission

| Từ | Sự kiện/điều kiện | Tới | Hành động |
|---|---|---|---|
| IDLE/kết thúc | Operator soạn list | EDITING | Không motion |
| EDITING | Mọi chặng planner PASS, binding còn đúng | PREVIEWED | Lưu preview60s |
| PREVIEWED | Sửa list/map/epoch/owner đổi/hết hạn | EDITING hoặc PAUSED_NEEDS_OPERATOR | Hủy preview |
| PREVIEWED | Confirm đúng preview, idempotency ID, authority/ARM/pose hợp lệ | AUTHORIZED | Capture HOME, persist |
| AUTHORIZED | Gate hiện hữu PASS, permit còn đúng | RUNNING_WAYPOINT | Gọi một NavigateToPose |
| RUNNING_WAYPOINT | Accepted/HTTP202/feedback | RUNNING_WAYPOINT | Không advance |
| RUNNING_WAYPOINT | Result SUCCEEDED đúng UUID/generation | BETWEEN_WAYPOINTS | Ghi result/error/arrival estimate |
| BETWEEN_WAYPOINTS | ZERO/RPM/PWM mới, authority, readiness còn đúng | RUNNING_WAYPOINT/RETURNING_HOME | Một Goal kế tiếp |
| RETURNING_HOME | SUCCEEDED đúng ID + HOME tolerance đạt | SUCCEEDED | Báo error ước lượng, không gửi thêm |
| RUNNING_WAYPOINT | SUCCEEDED chặng cuối, không return | SUCCEEDED | Hoàn thành queue |
| đang chạy | ABORTED/FAILED | FAILED | STOP chính thức; không skip |
| đang chạy | CANCELED hoặc operator cancel | CANCELED | Dừng queue; không resume |
| active | STOP/authority/connection/ARM/epoch/map mất | PAUSED_NEEDS_OPERATOR | Invalidate version/permit, STOP |
| mọi trạng thái | Reboot/reconnect | IDLE khi process mới; history-only | Không auto ARM/Goal |

`AUTHORIZED` và EDITING có thể ngắn, nhưng vẫn là trạng thái thật trong engine.
Goal UUID đến từ action server; trước accepted chỉ giữ generation, không bịa UUID.
Kết quả cũ/duplicate không tăng index. Foreign generation chủ động dừng thay vì bỏ qua.
Cancel/STOP tăng version trước chờ tác vụ; late readiness PASS không gửi lại Goal.

Timer đề xuất: preview60s, whole-preview20s, between25s, leg900s; không thay bất kỳ
MUX deadman250ms, heartbeat, idle30s hoặc signed TTL300s nào. MissionPulse chỉ có
một future pending và không chặn worker safety. Không có vòng timer ký/renew riêng.
