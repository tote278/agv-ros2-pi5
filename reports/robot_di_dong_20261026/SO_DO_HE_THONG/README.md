# Nguồn và giới hạn các hình

- 01_khung_ngang.png/.svg: sơ đồ hình học khung ngang, +X lên hình, +Y trái. Bánh tạiY±109mm theo s218mm; footprintX±70/Y±130mm. Bề rộng lốp minh họa; không phải bản vẽ kích thước khung. Không gán tọa độ module chưa biết.
- 02_khoi_phan_cung: Pi/ESP32/GA25/LiDAR/BNO/OLED/UPS, theo source S1–S4,S11,S12.
- 03_nguon: hai nhánh nguồn theo operator và cấu hình UPS. Không tự vẽ BMS/cầu chì/chuyển mức khi thiếu hồ sơ.
- 04_tin_hieu: pin theo firmware trên đĩa S3; OLED/UPS đi PiI²C. Siêu âm ghi xung đột, không dùng candidate làm sơ đồ dây thực.
- 05_ros_data_flow: luồng chức năng từ source và checkpoint, MUX duy nhất phát /cmd_vel.
- 06_tf_tree: TF và ownership, laser yawπ/z.15 theo launcher. Không khẳng định cao độ base_link đã đo.
- 07_ban_do_that: dựng trực tiếp hai PGM trong maps; không phải bản đồ giả hoặc mô phỏng.
- 08_video_stop_that.jpg: bản sao contact sheet từ logs/nav2_acceptance_20261024/space_stop/video_contact_sheet.jpg; video thật operator đã cung cấp. Không dùng làm ảnh đo kích thước/đồng bộ thời gian ROS.
- 09_web_historical.png: bản sao mobile_app/test_reports/initialpose_lidar_20261011/live_1366x768.png; ảnh Web lịch sử, không tuyên bố UI26/10 hoặc Goal mới.
- 10_ai_simulation.png: bản sao rates.png của benchmark classroom50scenario; không phải Nav2 thật.

PNG là ảnh nhúng Word; SVG là bản chỉnh sửa/vector cho bảy sơ đồ dựng bằng matplotlib. Không dùng ảnh AI để giả phần cứng hoặc kết quả.

Bản sửa sau phản hồi:
- 11_xe_thuc_te.png: cắt pixel [318,270,555,445] từ contact sheet08_video_stop_that.jpg
  (960×1800), khung khoảng3s. Không sinh ảnh AI, không thêm/xóa phần cứng.
  Đưa vào chương2 làm Hình2.2; không dùng để suy kích thước/wiring.
