# TOTET — Đối chiếu âm thanh và hình ảnh video STOP (24/10/2026)

**Nguồn:** video do operator cung cấp trong ChatGPT, tên file `1792830163805_1503815891378494771_7123248838973435703.mp4`.

**SHA-256 video:** `b887a965f1b559f7718bae2f1c734c470540434a425edbba6866c293471d46a8`.

**Thông số:** MP4, video H.264 480×854, khoảng 29,84 khung hình/giây, dài 6,233 s; âm thanh AAC 44.100 Hz, dài khoảng 6,199 s.

## Kết quả kiểm tra video

- File **có track âm thanh**, không phải video câm. Phân tích tín hiệu ghi nhận âm thanh nổi bật trong khoảng **5,3–5,8 s**, các cực đại biên độ khoảng **5,43 s** và **5,65 s**. Operator xác nhận có thể nghe tiếng thao tác **Space** ở thời điểm robot dừng. **Chưa xác minh độc lập bằng nhận dạng nội dung âm thanh** rằng đỉnh nào chính là thao tác nhấn Space; không gán giờ nhấn phím chính xác chỉ từ độ lớn âm thanh.
- Đối chiếu liên tiếp các khung hình: xe vẫn đang tiến ở khoảng **5,3–5,5 s**, chuyển động giảm mạnh khoảng **5,5–5,7 s**, và **gần như đứng yên khoảng 5,7–5,8 s**. Điểm ảnh có sai số do quay cầm tay, góc nhìn và trích xuất hình ảnh.
- Nhận xét có căn cứ: video **ủng hộ lời operator rằng Space làm xe dừng nhanh**. Không được tự điền `0 ms`, `0 cm` hoặc thời gian phanh vật lý chính xác. Có thể báo **ước lượng/giới hạn từ video** nếu reviewer cho phép và ghi rõ cách chọn mốc tiếng Space và khung hình cuối cùng còn chuyển động.
- Số đo operator: bánh trái **46 cm**, bánh phải **52 cm** từ điểm xuất phát đến kết thúc lượt chạy — **không phải quãng đường sau STOP**.
- Log tương ứng do Codex đã xác định: `20261024T082058_675954Z_straight`, ZERO → PWM0 ~73 ms; ZERO → odom0 ~313 ms. Hai con số trên là **telemetry**, không thay thế đo dừng vật lý.

## Dặn Codex

1. Xem/đọc **cả track âm thanh lẫn khung hình**, không còn ghi “video không có mốc STOP” theo nghĩa không có dấu âm thanh.
2. Dùng **lời xác nhận của operator** rằng tiếng Space nghe được là mốc thao tác, rồi kiểm tra chính xác trên video nếu đã nhận được bản MP4 này tại Pi; tránh suy diễn timestamp nhấn phím từ độ lớn âm thanh mà không kiểm chứng.
3. Ghi rõ phương pháp và bất định cho ước lượng audiovisual; đối chiếu bag theo đúng phiên, không giả định đồng bộ tuyệt đối thời gian điện thoại với clock ROS.
4. Quyết định bằng chứng có đủ tiêu chí hiện hành để operator tick `stop_under_load_verified` hay không; nếu còn thiếu, chỉ nêu đúng giá trị vật lý bắt buộc còn thiếu. Không thử lại LiDAR, quãng đường 58/65 cm, encoder hoặc tự ký review/ARM/Goal.
