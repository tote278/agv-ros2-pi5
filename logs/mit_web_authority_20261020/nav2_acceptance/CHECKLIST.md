# Checklist NAV2 duy nhất — phần còn thiếu, không thử lại phần đã đạt

**Đã tái dùng:** map10/10 khớp và pose đã đặt. Cutoff đã có xác nhận17/10 và review18/10; dùng lại nếu thiết bị không đổi, operator xác nhận hiệu lực trong review mới; không yêu cầu kiểm tra phần cứng/encoder lại. KEYBOARD19/10 và Web20/10 đã có chuyển động thật, nhưng chưa có sai số odometry/quãng dừng đo độc lập.

1. **Ghi log, không điều khiển từ logger.** Operator quản lý nguồn, vùng chạy và STOP/cutoff. Trong terminal Pi riêng:
   ```bash
   cd ~/robot_ws
   bash logs/mit_web_authority_20261020/nav2_acceptance/capture.sh straight
   ```
   Chờ dòng **READY**. Logger tự đóng sau180s hoặc Ctrl+C. Ctrl+C của LOGGER chỉ dừng ghi log, **không dừng robot**. Luôn STOP bằng bộ điều khiển trước rồi mới kết thúc logger. Không replay bag vào ROS.
2. **Đo quãng đường và góc bằng Pi/MIT hiện có**, từng lượt có log riêng (`straight`, `turn`). Đánh dấu vị trí/hướng đầu, đo bằng thước/mốc góc độc lập, đứng yên3s đầu/cuối; ghi số đo, sai số dụng cụ và thời điểm vào `MEASUREMENTS.csv`. Có thể khởi đầu bằng Pi `bash tools/manual_teleop.sh --linear 0.03 --angular 0.05`; operator tự cấp quyền/nhấn phím. Không cần sửa encoder. Mốc tham khảo đã đề xuất1m/5cm,90°/5° cần được operator chấp nhận theo vùng chạy; không tự coi góc lệnh là góc thật. Nếu odom sai thì giữ khóa NAV2, ghi kết quả thật; không chỉnh số liệu.
3. **STOP dưới tải** (`capture.sh stop_load`): chỉ sau lượt chậm đạt, operator đo tại giới hạn tiến NAV2_EXISTING_V1 hiện hữu0,10m/s và tải sử dụng. Dùng Pi/MIT hợp lệ; ghi vận tốc thực độc lập, thời gian từ nhả/STOP tới đứng yên, quãng dừng và khoảng trống dự phòng. Video có FPS biết trước/thước/mốc là một cách đo; ghi độ không đảm bảo, không dùng UART ACK hoặc PWM0 thay phép đo. Dừng thử ngay nếu STOP bất thường. Không nâng Nav2 lên.20 hoặc tự thay profile.
4. **Vật cản/costmap và giám sát** (`capture.sh obstacle`): robot đứng yên, đối chiếu vị trí vật thật với scan và local/global costmap, quan sát mark/clear, ghi khoảng trống và kết quả. Dùng phép STOP manual đã đo ở bước3; không gửi Goal tự hành để vượt gate. Chưa xác minh né vật cản Nav2 khi chạy thì ghi NOT_VERIFIED; việc đó thuộc Goal giám sát sau grant. Xác nhận sẵn sàng giám sát Goal ngắn/tiếp cận cutoff trong review hiện hữu, không khai Goal đã hoàn thành. Cutoff chỉ cần tái thử nếu thiết bị thay đổi hoặc bằng chứng cũ không còn hiệu lực.
5. **Đối chiếu và ký review thật.** Mỗi run in đường dẫn bag/status/context. Chỉ đọc bag offline:
   ```bash
   source ./agv_env.sh
   python3 tools/analyze_motion_test.py /DUONG_DAN_RUN/rosbag --test-name straight
   sha256sum logs/mit_web_authority_20261020/nav2_acceptance/MEASUREMENTS.csv
   ```
   Thay đường dẫn thực, dùng `--test-name turn` cho lượt quay. Công cụ chỉ báo odom/EKF/gyro; đối chiếu số đo vật lý trong CSV, **không tự đánh dấu PASS**. Không dùng kết quả STATIC_ONLY/STATIC_FINAL hoặc file có nhãn TEST_ONLY làm evidence vật lý. Thêm xác nhận operator/ngày/context/phương pháp vào file evidence; tính SHA sau lần sửa cuối. Lưu nguồn cutoff17/18 và map acceptance theo `evidence_sources.json` để tái sử dụng, không sửa receipt cũ.
6. **Web → NHẬN QUYỀN NAV2**, PIN riêng: checklist sẵn có → LẤY CONTEXT NAV2 → cung cấp file/SHA của các kết quả thật → operator tự xác nhận KÝ & NẠP REVIEW. Nếu thiếu/sai dữ liệu thì giữ PENDING, không tick để vượt khóa. Receipt NAVIGATION_SUPERVISED đúngboot/UART/map/session được issuer cũ ký; không dùng receipt manual. Nhận quyền lại: STOP/ACK mới → Bridge authorize → NAV2 SELECTED. Chỉ operator chủ động ARM, preview/xác nhận Goal ngắn; theo dõi path/feedback/ETA, Cancel/STOP. Hết quyền/reconnect/fault phải STOP, không tự tiếp tục Goal cũ. Chỉ ghi PHYSICAL_GOAL_PASS sau robot hoàn thành thật và STOP được quan sát.

Không cần thêm thao tác Web manual; manual dùng MIT hoặc Pi. Không thay runtime/source/policy để làm check xanh. Sau khi totet cung cấp kết quả/approval thật, có thể hoàn tất cấp quyền chính thức; hiện chưa ký receipt NAV2.
