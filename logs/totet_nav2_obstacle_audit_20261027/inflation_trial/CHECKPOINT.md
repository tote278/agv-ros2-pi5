# TOTET — Inflation trial trên map 10/10

**Trạng thái: OFFLINE COMPLETED / CANDIDATE NOT ACCEPTED / NOT DEPLOYED.**

Đọc live lúc `2026-10-27T14:59:56Z` (21:59:56 UTC+7). Runtime trong lượt này thực sự dùng `maps/totet_20261010_102243.yaml`, 104×105 ô. Đây là snapshot mới; báo cáo audit trước đó dùng map23 được giữ nguyên như lịch sử, không áp dụng kết luận map23 vào trial này.

| Tham số | Global live | Local live | Ứng viên offline |
|---|---|---|---|
| inflation_radius |0,150 m|0,150 m|0,135 m ở cả hai lớp (−10%)|
| cost_scaling_factor |4,0|4,0|Giữ 4,0|
| resolution |0,05 m|0,05 m|Giữ nguyên|
| footprint |X±0,07 m; Y±0,13 m|Như Global|Giữ nguyên|
| footprint_padding |0,02 m|0,02 m|Giữ nguyên|

## Kết quả

- **CONFIRMED:** thư viện InflationLayer cài trên Pi cho bán kính3 ô ở cả0,150m và0,135m. Trên bản sao map10, toàn bộ costmap trước/sau giống hệt byte: **0 ô thay đổi**, cùng815 ô soft-cost và2336 ô lethal/inscribed. Vùng cam chưa hẹp đi.
- **CONFIRMED phạm vi offline:** reinflate từ lethal cells của snapshot Local và Global hiện tại cũng cho0 ô thay đổi. Đây không phải replay lịch sử marking/clearing của ObstacleLayer.
- **Navfn:** 16 cặp điểm cố định, cả hai cấu hình cùng tìm được8 đường; các đường tìm được giống tọa độ và chiều dài. 8 cặp còn lại không có đường trong phép thử core, không dùng làm tỷ lệ thành công của Nav2 thật.
- **Đường vòng:** một vật chặn giả lập0,20×0,20m trên bản sao map làm đường số10 đổi từ1,9433m thành2,3896m; cả hai cấu hình cùng tìm được cùng đường vòng.
- **DWB critics:** 1440 pose gần biên, BaseObstacle và ObstacleFootprint của thư viện thật cho cùng kết quả trước/sau. Có656 pose mà kiểm tra tâm chấp nhận nhưng kiểm tra biên footprint từ chối, gồm trường hợp unknown/off-grid; không được gọi toàn bộ656 là va chạm vật lý.
- **Kiểm tra hình học:** filled rectangle tại các mẫu của8 đường không giao lethal/unknown trong bản đồ tĩnh; min center clearance lấy mẫu trên grid khoảng0,1904m. Kiểm tra thêm2304 pose xoay cho mỗi hình bao: không giao lethal tại các tâm đã chọn, nhưng footprint padded giao unknown ở518 mẫu. Unknown không được công nhận là khoảng hở an toàn.
- **Phần gá:** nhô chéo~20mm là ước lượng, chưa có hình bao thực. Kịch bản tăng đều20mm mọi phía chỉ là phân tích độ nhạy, không phải phép đo hoặc footprint mới. Không đủ chứng cứ chấp nhận an toàn toàn thân.
- **NOT VERIFIED:** lựa chọn quỹ đạo đầy đủ của DWB trong vòng kín, gia tốc khi quay, phản ứng với scan mới, sweep liên tục giữa các mẫu, hình bao gá thực, tránh vật cản trên robot.

## Quyết định

**Không chấp nhận ứng viên để thử thật:** chưa đạt mục tiêu thu hẹp vùng cam ở resolution hiện tại, đồng thời còn giới hạn hình bao và dữ liệu unknown. Không tự giảm sâu hơn hoặc đổi scaling để ép hình hiển thị nhỏ lại.

Ứng viên chỉ đổi đúng2 giá trịradius trong YAML staging; `candidate_review_only.diff` dùng để xem, **không phải patch được duyệt deploy**. Không tạo hướng dẫn thực thi thay đổi runtime cho ứng viên không đạt. Xem `ROLLBACK.md` để kiểm tra backup và nguyên tắc khôi phục nếu được giao thay đổi riêng sau này.

## Kiểm thử và bảo toàn

- **8/8 tests PASS:** hình học rectangle/cell, xoay, unknown, ngoài map; native quantization; tâm chấp nhận/footprint từ chối; bảo toàn đường; YAML chỉ đổi2radius.
- Python syntax PASS; native probe build bằngCMake `-j1`, nice19, timeout hữu hạn; không cài dependency hoặc sửa môi trường hệ thống.
- Probe native không gọi `rclcpp::init`, không node/DDS/publisher/action. Chỉ đọc/ghi bộ nhớ/file offline; không thể gửi Goal hay vận tốc.
- **29/29 SHA production không đổi**;4file backup byte-for-byte khớp nguồn. Không đổi map/footprint/robot_radius/encoder/velocity/MUX/STOP. Không restart, deploy, ARM hay Goal.
- Snapshot lúc capture: Nav2READY/LOCALIZED/8ACTIVE; navFAILED cũ, commandSTOPPED, không Goal, DISARMED, noowner, PWM0. Không xóa FAULT hoặc điều tra lỗi208 ngoài phạm vi trial.

## File chính

- `RESULTS.md`, `PATH_COMPARISON.md`: phương pháp và giới hạn.
- `inflation_before_after.png`: bản đồ cost offline và đường Navfn; không phải screenshot robot chạy.
- `results.json`, `snapshot_reinflation.json`, `detour_results.json`: số liệu và đường.
- `live_parameters.json`, `live_baseline.json`: tham số/routing live.
- `backup/`, `backup_verification.json`, `production_before_sha.json`, `production_after_sha.json`.
- `nav2_conservative.CANDIDATE_NOT_APPROVED.yaml`, `candidate_review_only.diff`.
- `native_probe/`, `compare_offline.py`, `geometry.py`, `test_offline.py`, `detour_offline.py`.
- `SHA256SUMS`: checksum các file bàn giao quan trọng.

Không có bằng chứng thử robot vật lý trong trial này; software PASS không phải xác nhận tránh va chạm.
