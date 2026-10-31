# Mission queue và RETURN HOME

## Nguồn chân lý

Queue backend là duy nhất quyết định thứ tự. Web chỉ gửi danh sách, preview intent
và một start intent đã xác nhận; telemetry/callback JS không gửi Goal tiếp.
Tối đa30 waypoint; giữ thứ tự operator. Thêm/xóa/sửa/reorder làm mất preview local.
Không tự tối ưu thứ tự bằng khoảng cách thẳng: optimization chưa triển khai.

## Preview

Từ pose TF map→base_link mới, ComputePathToPose tính START→A, A→B,…, HOME nếu bật.
Staging `plan_rviz_path(end,start=...)` dùng `use_start=True`, `planner_id=GridBased`.
Không NavigateToPose/ARM trong preview. Cả footprint đích được kiểm tra bởi
runtime.validate_points hiện có. Planner lỗi một chặng thì preview không hợp lệ.
Kiểm tra binding trước/sau async; STOP/map/epoch/owner đổi làm kết quả trễ vô hiệu.
Budget toàn preview20s, từng planner hiện hữu tối đa10s; có thể kết thúc muộn tối đa
một call đang chờ, nhưng không dispatch motion. Preview hết hạn60s; không kéo dài quyền.

## Lúc bắt đầu

Cần operator PIN, WEB NAVIGATION, signed NAVIGATION_SUPERVISED, MUX SELECTED,
ARM và safety hợp lệ. Capture HOME tại **start**, không lúc mở Web/preview.
Nếu start lệch preview >0,05m hoặc5° thì yêu cầu preview mới; HOME target luôn cập nhật
đúng snapshot start ngay cả sai khác nhỏ. Đây là ngưỡng staging đề xuất, chưa đo thực tế.

HOME có x/y/yaw/timestamp, frame/source TF, covariance AMCL, map SHA/revision,
backend/boot/session/connection/command epoch và lease/generation.
Chỉ nhận TF tuổi0–0,5s, AMCL available/LOCALIZED và covariance hữu hạn, mỗi variance≤0,25.
Ngưỡng confidence là guard staging, không tuyên bố độ chính xác vật lý.
Không dùng /odom trực tiếp làm HOME.

## Hai chế độ quay về

- POSITION: giữ HOME X/Y, chọn yaw tiếp cận từ waypoint cuối tới HOME; không ép yaw0.
  NavigateToPose hiện hữu vẫn cần yaw nên đây KHÔNG phải goal checker bỏ qua yaw.
  Không đổi plugin/tolerance production; completion chỉ kiểm tra vị trí HOME.
- POSE: gửi HOME X/Y/yaw0, kiểm tra thêm sai số yaw ước lượng.

MissionConfig có home_position_m=0,20 và home_yaw_deg=15° (đề xuất, có giới hạn cấu hình).
Goal checker thật đang0,10m/0,70rad (~40,1°); có thể Nav2 SUCCEEDED nhưng POSE không đạt15°.
Khi đó ghi FAILED/HOME_TOLERANCE_NOT_MET và STOP, không giả SUCCEEDED, không tự quay sửa.
Sai số là TF ESTIMATE, không phải phép đo độc lập ngoài ROS.

## Dispatch mỗi chặng

Chỉ khi result SUCCEEDED có UUID/generation đúng chặng mới chuyển BETWEEN_WAYPOINTS.
Đợi noGoal/cancel false, outputZERO và RPM/PWM0 mới; kiểm tra lại quyền, map và vị trí.
Readiness dùng gate hiện hữu ngoài command lock; recheck permit/binding ngay trước send.
Mỗi chặng dùng preview nội bộ single-use từ mission đã được operator cho phép, sau đó
đi qua handler /nav/goal nguyên gốc. Đây không phải receipt/STOP proof giả; các gate gốc
vẫn quyết định. Bridge tiếp tục handshake ZERO/ACK mới theo baseline trước nonzero.

Chờ giữa chặng tối đa25s (ngân sách task mới, không đổi idle30s hay timeout an toàn);
maxleg900s nhưng receipt300s/heartbeat/lease có thể thu hồi sớm hơn. Không renew giả.
Idle policy giữ nguyên: NAVIGATING thật không idle; giữa chặng dùng idle30s hiện hữu.
Mission dài quá thời hạn bị dừng hợp lệ. Không hứa chạy vô hạn hoặc qua receipt hết hạn.

## Lỗi và khôi phục

FAILED/ABORTED/CANCELED dừng chuỗi; ghi mã và message Nav2 thật. Không skip/retry tự động.
STOP, lease/ARM/heartbeat mất, mode/map/epoch/InitialPose thay đổi → khóa queue và STOP
chính thức. Reconnect không resume; history chỉ đọc, không phục hồi timer/Goal từ disk.
Muốn chạy tiếp: operator kiểm tra pose/quyền, tạo/preview và xác nhận một mission mới.
InitialPose hợp lệ đã tăng epoch trong baseline. Nhấc xe mà không khai báo không có
cảm biến nhận biết tuyệt đối; snapshot không tự đoán được thao tác vật lý này.
Operator vẫn phải STOP/đặt lại pose qua workflow hiện hữu trước dùng tọa độ cũ.

## Persist

mobile_app/data/missions/<random_id>.json, tmp+fsync+os.replace, server chọn path.
Không PIN/token/receipt/key trên disk. History tối đa100 kết quả đọc; file cũ giữ nguyên.
Không có tự chạy sau reboot. Best-effort history không thay thế log Nav2 hoặc safety.


## Final review: authority budget và hoàn tất HOME

Preview bổ sung thông tin WEB grant còn lại và cận dưới length/0,10; không phải receipt
renewal, không tính turn/accel/obstacle và không đảm bảo đủ thời gian. Hết300s đang chạy
hoặc giữa chặng: official STOP, PAUSED_NEEDS_OPERATOR, không auto-resume. Giữ history;
operator cấp quyền/ARM hợp lệ rồi preview/xác nhận mission mới từ phần còn lại.
3waypoint+HOME đã chạy Action transport rclpy thật với fake server/domain186; pose/authority
fixture nên chưa chứng minh TF/AMCL/HOME vật lý. Không sửa yaw checker0,70rad.


## Safety review: history và admission

History chuyển sang một daemon writer ngoài command_lock: copy/enqueue snapshot có giới
hạn16 IDs, coalesce cùng ID, atomic temp/fsync/replace. IO error hoặc writing>2s →
STOP/pause theo tick và permit; không đợi fsync trên STOP/safety worker. Explicit flush
bounded chỉ ngoài lock. Recent history có thể chưa durable khi crash; không auto-resume.
Internal admission dùng ContextVar đúng runtime/request object/token/permit, reset finally;
không global bypass flag. Mọi Goal vẫn qua handler/serialized_command cũ và safety gates.
GET mission/history yêu cầu PIN/session; public response không có binding/lease credentials.
