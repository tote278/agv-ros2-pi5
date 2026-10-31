# Native UI review

Designer đã bổ sung LOGIN, DASHBOARD, MANUAL, MAP/LIDAR, NAVIGATION, SETTINGS bằng Arrangements, Canvas, Button, Label, Web và Clock. Không WebView, icon hoặc dữ liệu DEMO. Navy/white/blue/teal; STOP đỏ. Các trang cuộn riêng, navigation hai hàng, nút 52 px, nội dung 16 px, khoảng cách native.

Manual giữ TIẾN/LÙI/TRÁI/PHẢI/DỪNG/TĂNG/GIẢM; hiển thị NOT AUTHORIZED. Canvas radar có thước đo, +X hướng phải/+Y hướng lên; không vẽ obstacle giả. Zoom/pan áp dụng radar, bản đồ occupancy fit giữ tỷ lệ; chưa có pan/zoom bản đồ occupancy. Pose chỉ vẽ khi live map revision/backend tương thích và pose hợp lệ.

UI_DONE = SOURCE_IMPLEMENTED; kiểm tra hiển thị Android 320/390/412 px: NOT_TESTED. Không có screenshot Android hoặc bằng chứng không cắt chữ trên thiết bị. Cần xem bằng Companion sau import; không dùng mô phỏng layout làm bằng chứng Android.
