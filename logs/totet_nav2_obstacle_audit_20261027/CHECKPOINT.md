# TOTET — Audit Nav2 và tránh vật cản ngày 27/10/2026

Trạng thái: **HOÀN TẤT AUDIT CHỈ ĐỌC; CHƯA XÁC MINH TRÁNH VẬT CẢN ỔN ĐỊNH**.

Snapshot cuối: **13:53:53 UTC+7 ngày 27/10/2026** (`2026-10-27T06:53:53Z`). Đây là thời điểm bằng chứng được thu, không phải cam kết trạng thái runtime sẽ giữ nguyên về sau.

## Kết luận

1. **CONFIRMED:** kiến trúc thực là Navfn/DWB → Velocity Smoother → Navigation Adapter → MUX → Bridge. MUX là publisher duy nhất của `/cmd_vel`.
2. **CONFIRMED:** lượt gần nhất bắt đầu 13:33:59 và kết thúc bởi `OPERATOR_STOP` lúc 13:34:24,940, sau đó `CANCELED`. Ngay trước STOP, MUX còn SELECTED/ARMED, TTL còn 222,48 giây và heartbeat mới 209 ms. Không có bằng chứng timeout đi trước STOP trong lượt này.
3. **CONFIRMED:** lượt trước, lúc 12:44:55,352786, Navfn không tìm được đường khi replan. Đây là lỗi đầu tiên; BT không có nhánh recovery nên kết thúc Goal và hủy FollowPath. Controller log của ba lượt đã đọc không có `Failed to make progress` hoặc `No valid trajectories`.
4. **UNKNOWN:** nguyên nhân chuyển động thiếu ổn định. Thiếu dữ liệu đồng bộ lúc chạy để đo dao động lệnh, heading, RPM/PWM và khoảng hở. Chưa đủ căn cứ kết luận DWB tuning, encoder, nguồn hay AMCL là nguyên nhân.
5. **CONFIRMED cấu hình; LIKELY rủi ro:** DWB dùng BaseObstacle kiểm tra tâm các pose quỹ đạo, chưa có ObstacleFootprint critic. Cần đánh giá hình bao chữ nhật và phần gá nhô trong môi trường offline trước khi đề xuất sửa.
6. Scan và costmap đang có dữ liệu trong snapshot đứng yên. Clearing động, vật cản ảo và tránh va chạm khi di chuyển vẫn **NOT TESTED trong audit này**. Kết quả nghiệm thu cũ được giữ nguyên.

## Trạng thái và bảo toàn production

- Map giữ nguyên: `/home/nhomtote/robot_ws/maps/final_navigation/totet_ekf_test_20261023_081441.yaml`, 464 × 259 ô, resolution 0,05 m.
- Fingerprint YAML + image theo catalog/API: `2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106`.
- Registry **6/6 VALID**; revision `28aa12a5d86f9378cc8f35a9286397203c079bfc8ee2c600ffd0ece1d65ef990`.
- Snapshot cuối: Nav2 READY, AMCL LOCALIZED, 8 lifecycle ACTIVE; nav_state CANCELED, command_state STOPPED; không Goal, không cancel pending, không owner, DISARMED. Vận tốc, RPM và PWM telemetry mới đều bằng 0.
- `production_before_sha.json` và `production_after_sha.json`: **29/29 file không đổi**. Bao gồm Web/API, mission, MUX source, map, registry, Nav2, EKF và cấu hình laser.
- 17 process ROS được ghi nhận vẫn giữ PID và argv (`process_after.json`). API tiếp tục phục vụ trong snapshot cuối.
- Không restart, deploy, sửa tham số/source hoặc gửi request điều khiển. Chỉ tạo file trong thư mục audit này. Nguồn động cơ tắt là thông tin operator; không suy đoán công tắc từ ROS.

## Hồ sơ bàn giao

| File | Nội dung |
|---|---|
| ROOT_CAUSE_ANALYSIS.md | Nguyên nhân có bằng chứng, giả thuyết và dữ liệu thiếu |
| NAV2_PARAMETERS.md | Tham số live của 8 node, gồm DWB và Costmap |
| COSTMAP_AUDIT.md | Scan, marking/clearing, footprint, inflation và nguồn đường Web |
| GOAL_TIMELINE.md | Ba lượt Goal, first failure, STOP và action terminal |
| SAFETY_RISK.md | Nguy cơ P0/P1/P2 và mức chứng cứ |
| RECOMMENDATIONS.md | Thứ tự đánh giá offline; điều kiện sửa và rollback sau này |

Bằng chứng kèm theo: API journal/events; ROS log gốc; `goal_windows.json` chứa cửa sổ ±30 giây; tham số, graph, TF, scan và costmap đã chụp; `final_readonly_status.json`; ảnh SVG từ costmap thật sau STOP. SVG không mô tả costmap tại thời điểm abort và không chứa quỹ đạo suy diễn.

`capture_readonly.py` chỉ dùng List/GetParameters và subscribers hữu hạn; `analyze_offline.py` chỉ phân tích file. Lệnh tái hiện phân tích offline:

```bash
python3 logs/totet_nav2_obstacle_audit_20261027/analyze_offline.py
```

Không cần chạy lại capture hoặc vận hành robot để đọc kết quả.

## Kiểm tra

**PASS:** đọc tham số 8 node; xác minh sole publisher `/cmd_vel`; thu topic hữu hạn; kiểm tra JSON, Python syntax; hash 29 file production và toàn bộ artifact trong `SHA256SUMS`.

Không chạy regression production vì không sửa source. Không chạy lại các nghiệm thu STOP, encoder, LiDAR hoặc map. Không có thử nghiệm chuyển động mới và không dùng software PASS làm bằng chứng tránh va chạm vật lý.

Kế thừa các checkpoint Web/RViz, ZERO/250 ms, FollowPath abort, odometry/evidence registry, Multi-Waypoint/pose hotfix và map provisioning liên quan. Không khai toàn bộ Markdown của workspace đã được đọc hoặc daily audit toàn dự án PASS.

## Giới hạn còn lại

Thiếu trace đồng bộ đúng lượt chạy, costmap/path/DWB scores lúc Navfn thất bại và timestamp ảnh Web. Chưa biết ô/vật cản nào làm mất đường. Chưa đủ bằng chứng xác nhận tránh vật cản ổn định; chưa đủ căn cứ thay tuning. **Không có patch hoặc deploy trong audit.**
