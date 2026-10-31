# Web staging — NHIỆM VỤ AGV

Dùng nguyên Web Control Center, canvas, layers/global-local path, robot, Nav2 feedback,
PIN/review/evidence/ARM và STOP hiện hữu. Không tạo trang vận hành thứ hai.
Panel mới sau preview đơn; asset mission.js, CSS bổ sung responsive44px touch target.

Luồng operator sau deployment được cho phép riêng:
1. WEB NAVIGATION; đăng nhập và nhận NAV2/review như cũ, đợi SELECTED.
2. ARM phiên một lần qua nút hiện hữu; không ARM tự động từ mission.
3. TẠO NHIỆM VỤ → chọn mode THÊM ĐIỂM NHIỆM VỤ.
4. Click/kéo trên map để thêm điểm/hướng; sửa X/Y/yaw, ↑/↓ hoặc XÓA.
5. Return OFF/POSITION/POSE. Giữ thứ tự; không có tối ưu thứ tự giả.
6. XEM TRƯỚC TOÀN BỘ → marker số, path tím từng chặng và tổng chiều dài planner.
7. XÁC NHẬN VÀ BẮT ĐẦU một lần; native browser confirm là thao tác có chủ đích.
8. Panel đọc mission state từng giây; layer/feedback toàn cục hiện hữu tiếp tục hoạt động.
9. HỦY NHIỆM VỤ / STOP dùng route chính thức; không tự giữ ARM qua phiên mới.

Editor không tự advance Goal từ polling. request generation/revision chặn callbackpreview
cũ; edits xóa preview. Poll read-only không tính là operator activity. Trusted interaction
trên panel dùng cùng navigation/activity hiện có; không phát activity bằng timer.
Refresh lấy trạng thái backend/history, không tự start. Nếu draft local mất sau F5,
mission đang chạy vẫn thuộc queue backend; không tự gửi lại danh sách. Draft persistence
và import mission history để chỉnh lại chưa triển khai; history chỉ xem, không resume.

UI mock: staging/mobile_app/web_control/mission_mock.html, screenshot MOCK_UI_desktop.png
và MOCK_UI_mobile.png. Chạy Chromium file://, không HTTP server, chặn DNS, không mở
/control production hoặc tạo WebSocket/authority. Bản đồ minh họa tổng hợp, không phải
planner/map robot. DOM xác nhận3điểm/preview=true/start request0.

Kiểm tra giới hạn: module UI thực đã render desktop1280/mobile412. Toàn bộ app.js đã
syntax-check và source hooks review, chưa end-to-end trong trình duyệt với ROS/API thật.
Không lấy screenshot mock làm bằng chứng robot chạy multi-waypoint.


## Final review

14 browserchecks ở cả412px và1280px PASS bằng module/CSS và pointer handlers thực trích
nguyên từ staging app.js. Không production connection. Có thêm progress/HOME, kết quả
mỗi waypoint và error TF; cancel cập nhật ngay. Poll giữ focus khi đang sửa tọa độ.
Nguồn: BROWSER_REVIEW_RESULT.json, FINAL_REVIEW_MOBILE.png, FINAL_REVIEW_DESKTOP.png.
run_browser_review.py tái hiện file:// với mock; không phải end-to-end toàn bộ Control Center.
Cảnh báo TTL và Return Pose15° được hiện trong panel; không tự restore authority/start.
