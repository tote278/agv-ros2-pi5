# TOTET AGV V3 — 19/10/2026

## Đã hoàn thành
- Khôi phục UART ESP32 R1 sau reboot.
- Mapping, LiDAR C1, EKF, SLAM, TF hoạt động.
- Bridge/MUX V2 và LOCAL_KEYBOARD được giữ nguyên.
- Đã khôi phục ROS node Mobile API sau lỗi Tailscale.
- Người vận hành xác nhận điều khiển xe hoạt động.
- RViz trên WSL chạy 10 FPS.
- Lỗi không tương tác chuột RViz khắc phục bằng Windows + mũi tên trái.

## Việc chưa hoàn thành
- Bản đồ hiện tại bị chồng sau khi di chuyển vị trí xe.
- Chưa xác nhận reset SLAM thành công.
- Chưa lưu bản đồ mới được nghiệm thu.
- Chưa chuyển sang Nav2 với map mới.
- Cần tiếp tục đánh giá độ mượt của teleop.

## Giữ nguyên
- Không kiểm tra hoặc sửa encoder.
- Ba ultrasonic chỉ OPTIONAL_TELEMETRY.
- Không flash firmware.
- Không sửa các thành phần đã PASS.

## Phiên tiếp theo
1. Đọc AGENTS.md, master và checkpoint mới nhất.
2. Khởi động agv-map-ekf và agv-preflight theo kiến trúc V3.
3. Xác nhận Mobile API, MUX và ROS authority.
4. Chuẩn bị SLAM sạch sau khi robot được đặt vào vị trí xuất phát.
5. Mở RViz 10 FPS, lấy map mới và lưu YAML/PGM.
6. Chỉ sau khi map được chấp nhận mới tiếp tục Nav2.
