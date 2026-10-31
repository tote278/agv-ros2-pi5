# Nguy cơ và mức chứng cứ

| Ưu tiên | Phát hiện | Phân loại | Tác động / hành động đề xuất |
|---|---|---|---|
|P0|Chưa có chứng cứ tránh va chạm ổn định với hình bao thực|UNKNOWN/NOT TESTED|Không nâng trạng thái thành tự hành không giám sát; không bật PPO hay bỏ STOP|
|P1|BaseObstacle tâm quỹ đạo, chưa có ObstacleFootprint; rectangle/gá nhô|CONFIRMED cấu hình; LIKELY rủi ro cạnh/góc|So sánh kiểm tra polygon swept footprint trên bản sao offline; không tự triển khai|
|P1|Navfn replan fail12:44:55 và BT không có recovery|CONFIRMED|Truy costmap/TF đồng bộ trước khi đổi planner/tolerance; recovery chỉ đề xuất riêng vì có thể phát chuyển động|
|P1|AMCL covariance sigma~0,45/0,40m và17° ở mẫu belief đã lưu|CONFIRMED covariance; UNKNOWN sai số thật|Đối chiếu overlay scan/map và covariance trong log được phép; READY không phải độ chính xác thực|
|P1|Không có chuỗi cmd/PWM/odom/path lúc xe bị nhận xét thiếu ổn định|INSUFFICIENT_EVIDENCE|Chuẩn bị ghi thụ động cho lượt operator tự phê duyệt sau; không tự gửi Goal|
|P1|Inf scan không valid cho clearing; unknownglobal được plannercho phép|CONFIRMED setting; UNKNOWN ghost/đường vật lý|Kiểm tra replay/offline finite-return/Inf/cell persistence trước đề xuất điều chỉnh|
|P2|AMCL initialpose extrapolation và một số scan TFcache drops|CONFIRMED log; UNKNOWN ảnh hưởng lần lỗi|Đo tuổi dữ liệu/callback trên log, không đổi TFyaw hay clocks dựa trên giả thuyết|
|P2|Goal checker yaw0,70rad, khác mong đợi góc nhỏ hơn|CONFIRMED|Giữ nguyên production; không tuyên bố ReturnPose15° đạt chỉ nhờ nativeSUCCEEDED|
|P2|BT halt error text có thể che reasonplanner/cancel trong feedback|CONFIRMED|Báo cáo theo actionterminal+timeline; nếu cải thiện diagnostic phải patch riêng sau, không sửa lượt này|

Không có P0 mới đã chứng minh motor bypass MUX, không có nonzero do audit. P0 trên là giới hạn chứng cứ để mở rộng vận hành, không kết luận robot đang mất điều khiển.

Sau STOP gần nhất: noowner/DISARMED/STOPPED/noGoal; fresh telemetryPWM/RPM0. MUX last_output0 đã cũ: không dùng riêng last_output để xác nhận hiện trạng vật lý. Nguồn motor tắt là lời operator; không có phép đo công tắc từ phần mềm.
