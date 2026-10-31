# Costmap, LiDAR và nguồn đường Web

## Tham số LIVE

| Mục | Local | Global |
|---|---|---|
| Frame | odom | map |
| Kích thước thật từ grid |40×40,2×2m|464×259,23,2×12,95m|
| Resolution |0,05m|0,05m|
| Layer |Obstacle+Inflation|Static+Obstacle+Inflation|
| Rolling |true|false|
| Update/publish cấu hình |5/2Hz|1/1Hz|
| Nguồn |/scan LaserScan|/scan LaserScan|
| Mark/clear |true/true|true/true|
| Obstacle min/max |0,05/2,5m|0,05/2,5m|
| Raytrace min/max |0,05/3m|0,05/3m|
| Scan height min/max |0/0,5m|0/0,5m|
| Persistence / expected_update_rate |0/0|0/0|
| inf_is_valid |false|false|
| Inflation/scaling |0,15m/4|0,15m/4|
| track_unknown |false|true|
| Footprint |X±0,07,Y±0,13m|như Local|
| Padding |0,02m|0,02m|

Global width/height parameter mặc định5 không phải kích thước grid sau static map resize. Navfn GridBased thực chạy Dijkstra (use_astarfalse), tolerance0,10m, allow_unknowntrue. Cho đi qua unknown là chính sách planner hiện hữu; không tự đổi, cần đánh giá vùng thiếu dữ liệu offline.

## Snapshot thụ động

8s: scan80msg/~10,005Hz, odom~20,046Hz, EKF~19,998Hz; costmap nhận local~1,667Hz/global~0,667Hz, thấp hơn publish setting trong cửa sổ ngắn. Đây là tần suất nhận của subscriber audit, không đo vòng cập nhật nội bộ. Không kết luận costmap stalled từ8s.

Scan720beam:603finite hợp lệ,117Inf,0NaN, minfinite0,5915m. Global có3699cells100, local56cells100; inflation có các cost trung gian. Chi tiết `snapshot_analysis.json`; ảnhSVG từ chính grid đã thu, không vẽ quỹ đạo giả.

Ghép gần đúng scan với TF/grid mới nhất:117/117 endpoint trong local và255/255 trong global (range≤2,5m) nằm gần cell>=99 trong cửa sổ3×3. Không đồng bộ tuyệt đối; tính cả inflation, nên **không phải độ chính xác detection100%**. Chứng minh có dữ liệu không gian nhất quán tại thời điểm đứng yên, không chứng minh tránh va chạm động.

Goal cũ(2,32;0,36) và Goal mới(2,876;0,040) ở cellfree0 trong **snapshot hiện tại**. Điểm bắt đầu replanning lỗi(0,72;0,52) hiện cost89. Không dùng costmap hôm nay sau khi dừng để khẳng định cost tại12:44:55; chưa có bản ghi lúc lỗi.

## Rủi ro có căn cứ

- Padded footprint X±0,09,Y±0,15m: inscribed~0,09m, circumscribed~0,17493m. Inflation0,15m nhỏ hơn circumscribed; ngoài vùnginscribed vẫn có cost hữu hạn. BaseObstacle kiểm tra tâm, nên chưa đủ bảo đảm góc/biên rectangle không quẹt. Không kết luận tăng inflation đơn lẻ sẽ giải quyết.
- Gá nhô chéo~2cm là ước lượng operator cũ, hình bao thực UNKNOWN. Không thay footprint hay yêu cầu đo lại trong lượt này.
- inf_is_validfalse và117Inf: tia không có return hữu hạn không được xử lý như endpoint xa hợp lệ để clearing. Có rủi ro dấu vật cản lưu lại nếu không có tia hữu hạn khác quét qua; **chưa chứng minh ghost tồn tại**. Persistence0 không có nghĩa mọicell được xóa tự động mỗiframe.
- expected_update_rate0 không yêu cầu một cadence riêng trong observation buffer; vẫn có các safety sensor/TF checks khác. Không gọi đây là watchdog bị tắt.
- Local track_unknownfalse không chứng nhận không gian chưa quan sát an toàn. allow_unknownglobal cũng không chứng nhận có đường vật lý.
- LiDAR chỉ cắt tại0,15m. Không thấy phần vật thấp/nhô ngoài mặt quét thì costmap2D không thể tự suy ra hình3D. Cao max0,5m là filter của điểm, không biến scan thành camera3D.
- Ultrasonic là OPTIONAL_TELEMETRY trong runtime Bridge; costmap observation_sources chỉscan. Không có bằng chứng ultrasound tham gia costmap/mandatorySTOP.

## Điều chưa kiểm thử trong audit

NOT TESTED: đưa vật cản mới vào/rút ra, đo clearing latency, ghost persistence, false clearing, tránh chân bàn khi đang quay. Nghiệm thu LiDAR/costmap trước đây giữ nguyên; không chạy lại. Không có dữ liệu chuyển động đồng bộ27/10 để xác minh sự ổn định.

## Đường màu tím Web

`app.js:780` vẽ state.preview.path màu#d650e0 khivalid/mapKey khớp và<60s. `rviz_goal_proposals.py:144–190` gọi `bridge.plan_rviz_path`; `agv_mobile_api.py:1846–1880` dùng ComputePathToPose/GridBased và kiểm tra actionSUCCEEDED/errorcode/frame map/path khôngrỗng. **Đây là đường planner thật trong live nonmock**, khác đườngglobal màucyan/local màu vàng từ telemetry tạiapp.js:791. Demo có dữ liệu giả riêng nhưng runtime mockfalse. Không gọi ComputePath trong audit. Không có points của preview3,36m cũ để phân tích clearance dọc tuyến.
