# Phương pháp và kết quả Inflation trial

## Nguồn thật và phạm vi

Tham số được đọc qua List/GetParameters của các node đang chạy. Map10 được sao lưu từ đúng YAML/PGM; không lấy map23 hoặc map giả. Phiên bản nav2_costmap_2d và dwb_critics cài trên Pi:1.3.13. Các phép tính Inflation, Navfn và DWB critic dùng thư viện đã cài, không gọi server ROS production.

Native probe chỉ khởi tạo Costmap2D/LayeredCostmap và lớp thử kế thừa InflationLayer để truyền đúng tham số live. Nó gọi native `matchSize/updateCosts` trên bản sao đầy đủ. Không tạo ROS node hay executor. Đây là so sánh steady full-map trong bộ nhớ, không replay callback/dynamic parameter/update bounds/observation history của production.

Map PGM được phân loại trinary theo YAML: occupied_thresh0,65; free_thresh0,196; negate0; resolution0,05m; giữ nguyên unknown. Costmap raw dùng254lethal,253inscribed,255unknown; khác thang OccupancyGrid0–100. Không nhầm cell100 của OccupancyGrid với nativecost100.

## Vì sao giảm10% chưa làm vùng cam hẹp hơn?

Ứng viên lấy từ baseline live: 0,15×0,90=**0,135m**. Hàm `Costmap2D::cellDistance` lượng tử khoảng cách bằngceil theo resolution; cả0,150/0,05 và0,135/0,05 cùng cho3ô. InflationLayer sử dụng bán kính theo ô để dựng kernel và enqueue. Khi scaling và inscribed radius không đổi, các cost trong kernel không đổi.

Kết quả thư viện thật: **0/10920ô khác nhau** trên map10. Cùng SHA rawcostmap:
`51b1b2b8ec9c8261f3772e6f6bb5ef389361bd2e80b3d40f5aead1921fad4640`.

Đây là kết quả full-map offline; không tuyên bố mọi chu kỳ cập nhật biên/incremental live đều được replay. Không giảm xuống một giá trị sâu hơn chỉ để vượt ngưỡng lưới vì sẽ không còn là thử nghiệm giảm10% được yêu cầu.

Nguồn giải thích thuật toán: [InflationLayer Jazzy](https://github.com/ros-navigation/navigation2/blob/jazzy/nav2_costmap_2d/plugins/inflation_layer.cpp), [Costmap2D Jazzy](https://github.com/ros-navigation/navigation2/blob/jazzy/nav2_costmap_2d/src/costmap_2d.cpp). Bản tham khảo được lưu trong thư mục; kết quả quyết định dựa trên binary cài trên Pi. Không giả định branch upstream là binary bit-for-bit.

## Hình bao và khoảng hở

- Footprint cấu hình: rộngY0,26m, dàiX0,14m.
- Có padding: X±0,09m/Y±0,15m; bán kính góc≈0,17493m, bán kính nội tiếp≈0,09m.
- Kiểm tra độc lập dùng SAT rectangle đã xoay với **diện tích đầy đủ** mỗi ô vuông lethal/unknown; tính cả mép tiếp xúc. Không chỉ kiểm tra tâm.
- Kiểm tra trên các mẫu đường và mẫu xoay rời rạc; chưa kiểm chứng swept-volume liên tục, trạng thái động hoặc toàn hình gá.
- 518/2304 pose xoay padded tại các tâm endpoint đã chọn chạm vùngunknown. Không có occupied intersection ở các endpoint này nhưng vẫn không chứng nhận an toàn vì unknown và hình bao thực chưa đầy đủ.
- Kịch bản tăng đều20mm thành X±0,11/Y±0,17m là **GIẢ ĐỊNH độ nhạy**, không phải giá trị đã đo hoặc được phép thay vào production.

## DWB: đã kiểm tra gì?

Dùng actual BaseObstacleCritic và ObstacleFootprintCritic chấm1440pose cố định gần biên. Tất cả kết quả trước/sau giống nhau. Native single-obstacle regression cũng chứng minh BaseObstacle có thể chấp nhận tâm trong khi footprint bị từ chối.

ObstacleFootprint chỉ được dùng trong probe để đối chiếu, **không bật vào production**. Native critic kiểm tra biên khác với independent filled-polygon SAT; cả hai không phải một chứng nhận tránh va chạm vật lý.

Không chạy DWBLocalPlanner vòng kín, không phát Twist, không replay cảm biến/odometry và không mô phỏng policy motion authority. Vì inputcostmap và các tham số khác không đổi, chưa có cơ sở kỳ vọng thay đổi hành vi DWB chỉ từ ứng viên này; không tuyên bố robot đã chạy giống hệt ngoài thực địa.

## Kết luận

Không có lợi ích quan sát được đối với thu hẹp inflation, đường Navfn hoặc đường vòng. Các nguy cơ hình bao/unknown của baseline vẫn tồn tại. **NOT ACCEPTED FOR DEPLOY**. Cần một đề xuất offline riêng nếu muốn thay đổi hình học cost field; không tự đổi thêmtham số trong trial này.
