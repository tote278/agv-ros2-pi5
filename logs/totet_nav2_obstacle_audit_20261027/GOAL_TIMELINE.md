# Timeline Goal ngày 27/10/2026

Giờ bảng là UTC+7; raw journal UTC và ROS timestamp UNIX cùng host. Không dùng ảnh Web không timestamp để gán cho một Goal cụ thể.

| Thời điểm UTC+7 | Sự kiện / bằng chứng | Phân loại |
|---|---|---|
| 12:41:47.402 | BT bắt đầu (-0,98; -0,34) → (2,32; 0,36); API POST goal 202 lúc .517 | CONFIRMED accepted/executing, chưa SUCCEEDED |
| 12:41:50.887–.925 | API STOP200; BT client cancel; controller cancellation successful | CONFIRMED CANCELED |
| 12:44:37.880 | BT bắt đầu (-0,65; -0,36) → (2,32; 0,36) | CONFIRMED executing |
| **12:44:55.352786** | **Planner:** `GridBased plugin failed to plan from (0.72, 0.52) to (2.32, 0.36): "Failed to create plan with tolerance of: 0.100000"` | **CONFIRMED first algorithm failure** |
| 12:44:55.353015 | compute_path_to_pose Aborting handle | CONFIRMED planner action aborted |
| 12:44:55.381352 | BT: `Failed to get result for follow_path in node halt!` | CONFIRMED lỗi lấy kết quả lúc halt, xuất hiện SAU planner fail |
| 12:44:55.382302 | BT Goal failed; controller cancel lúc .401830 | CONFIRMED NavigateToPose FAILED, không phải controller progress abort |
| 12:45:00.877 | API STOP200 sau planner failure ~5,5 giây | Không được đảo thứ tự thành STOP gây lỗi planner |
| 13:33:27.218 | ARM POST200 (thao tác operator lịch sử) | HTTP phản hồi; không dùng riêng nó chứng nhận toàn phiên |
| 13:33:59.387423 | API Goal requested (2,876; 0,040), yaw −173,3°; BT begin .387996 | CONFIRMED Goal mới |
| 13:33:59.589163 | NAVIGATING | CONFIRMED |
| **13:34:24.940717** | **WEB_RELEASE reason=OPERATOR_STOP**, sourceNAV2, phaseREADY, MUX SELECTED, armedtrue; TTL222,484s, heartbeat0,209s, idle0 | **CONFIRMED first revocation latest run** |
| 13:34:24.940725–.942107 | DISARM OPERATOR_STOP, Emergency STOP requested/acknowledged | CONFIRMED software events; không coi ACK API là thời gian phanh vật lý |
| 13:34:24.969138–.969700 | halt result error; client requested cancel; Goal canceled | CONFIRMED CANCELED |
| 13:34:25.009590 | controller cancellation successful | CONFIRMED |
| 13:34:27.225853 | WEB_RELEASED OPERATOR_STOP | CONFIRMED |

Phiên cuối: connection_id `47565abc35aa1429a20c92b1`, command_epoch62 trước STOP; sau STOP epoch65–68. Không có bằng chứng lease timeout đi trước STOP. Không xuất credential/signature.

Ba lượt không có `Failed to make progress` / `No valid trajectories` trong controller log đã thu. Có replan ~1–1,1s, khớp BT RateController1Hz. Không gọi đây là replanning bất thường.

Ảnh “HÀNH TRÌNH THẤT BẠI” có thể tương ứng lượt12:44, nhưng thiếu timestamp ảnh nên UNKNOWN. Web source app.js:643–647 phân biệt FAILED và CANCELED. Không sửa Web theo giả thuyết.

## Giới hạn
Không có bag chuyển động27/10 tìm thấy theo filename/index logs trong lần audit. Không có chuỗi cùng timestamp của cmd_vel_nav/raw/MUX/PWM/RPM/scan/costmap/path/DWB evaluations tại12:44 và13:33. INSUFFICIENT_EVIDENCE để xác định ô vật cản gây Navfn fail hoặc lượng dao động thực.

Nguồn: `bt_navigator_5957_1793075183928.log`, `planner_server_5954_1793075183178.log`, `controller_server_5951_1793075183179.log`, `api_journal.txt`, `events.json`, `goal_windows.json` (±30s quanh lỗi/hủy). Không suy rộng lỗi FAILED_TO_MAKE_PROGRESS ngày24/10 sang hôm nay.
