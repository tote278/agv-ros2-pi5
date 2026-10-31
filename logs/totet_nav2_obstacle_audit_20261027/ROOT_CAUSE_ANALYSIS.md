# Phân tích nguyên nhân — audit chỉ đọc

## Kết luận có bằng chứng

1. **CONFIRMED:** lượt gần nhất bị hủy chủ động bằng OPERATOR_STOP lúc13:34:24 UTC+7; authority còn TTL222,48s/heartbeat209ms và SELECTED/ARMED ngay trước STOP. Không phải WEB_IDLE_TIMEOUT hoặc deadman.
2. **CONFIRMED:** lượt12:44 thất bại đầu tiên ở Navfn lúc12:44:55.352786 khi replan từ(0,72;0,52) đến(2,32;0,36). BT PipelineSequence không có recovery nên planner fail kết thúc toàn Goal. Controller nhận cancel sau đó. Dòng halt-result-error không phải bằng chứng DWB không tìm được quỹ đạo.
3. **UNKNOWN:** vì sao Navfn không tìm được đường ở thời điểm đó: chưa lưu global costmap/TF/scan đồng bộ. Có thể ô bắt đầu/đường bị đánh occupied hoặc connectivity bị chặn; chưa chứng minh trường hợp nào. Không tự tăng tolerance.
4. **UNKNOWN:** nguyên nhân chuyển động thiếu ổn định. Không có trace vận tốc hai tầng, RPM/PWM, đường và pose của các lượt; không kết luận encoder, DWB, lease hay nguồn gây lỗi.
5. **CONFIRMED cấu hình, LIKELY rủi ro:** BaseObstacle dùng cost tại tâm các pose quỹ đạo; không có ObstacleFootprint critic. Footprint chữ nhật có padding, inflation không thay thế kiểm tra hình bao đầy đủ. Đây không phải chứng minh nguyên nhân va chạm cụ thể.

## DWB và chuyển động

Live10Hz, maxvx0,10m/s, maxomega0,30rad/s, sim_time1,2s,12×16 mẫu. Oscillation/RotateToGoal có bật. PathAlign/PathDist24, GoalAlign/GoalDist18, BaseObstacle0,02: các critic dùng thang điểm khác nhau, không so trực tiếp tỷ số trọng số để kết luận “bỏ qua vật cản”. BaseObstacle vẫn loại cost lethal/inscribed/unknown dù scale nhỏ.

Goal cuối yaw−173,3° có thể yêu cầu xoay lớn; không có heading lúc nhận Goal chính xác nên chưa lượng hóa góc quay hay chứng minh xoay lỗi. Không có trace angular command để đếm đổi dấu/oscillation hoặc thời gian quay tại chỗ. Replan~1Hz là BT hiện hữu, không tự coi “Passing new path” là lỗi.

## Localization/odometry

Snapshot hiện tại TF hợp lệ, laserz0,15m/yawπ giữ nguyên. AMCL covariance diag: x0,201875m²,y0,157443m²,yaw0,088890rad², tương đương sigma~0,449m/0,397m/17,08°. Đây là độ bất định nội bộ, không phải sai số đo thật; READY không chứng nhận độ chính xác. /amcl_pose không phát mới khi robot đứng yên là khả dĩ với update_min_d0,05m/update_min_a0,10rad; cached belief không được coi là mẫu cảm biến mới.

Wheelodom và EKF có pose tích phân khác nhau; EKF dùng vx wheel và gyro wz, không fuse wheel absolute pose. Không dùng chênh pose cuối để kết luận calibration sai. Thiếu trace khi chạy để định lượng heading error/path deviation. Không chỉnh encoder/EKF.

AMCL log có cảnh báo extrapolation khi initialpose được gửi trước dữ liệu TF vài chục ms; sau đó “Setting pose”, runtimeLOCALIZED. Có vài scan message bị drop do cũ hơn TF cache. CONFIRMED warnings, chưa chứng minh gây planner fail hoặc chuyển động loạn. Kernel journal cửa sổ04:15–06:50UTC không có dòng khớp undervoltage/USB reset/timeout đã lọc; không khẳng định nguồn hoàn hảo hoặc xóa bằng chứng lịch sử.

## Kiến trúc và trạng thái hiện tại

Graph live: controller/behavior → /cmd_vel_nav → velocity_smoother → /command/nav2_raw → totet_nav2_command_input → MUX → /cmd_vel → cmd_vel_usb. /cmd_vel chỉ một publisher totet_command_arbiter. Nhiều endpoint behavior trên /cmd_vel_nav là các plugin của cùngnode, không phải publisher motor thứhai. RViz goal qua API admission rồi /navigation/rviz_goal_admitted→BT. Web dùng ActionClient NavigateToPose sẵn có.

Hiện CANCELED, noGoal/noCancelPending, commandSTOPPED, DISARMED, noowner, MUX last_outputZERO (giá trị lưu đã cũ); RPM/PWM telemetry mới đều0 và odometry0. Không có message vận tốc mới trong sample đứng yên8s, không giả rằng đang publishZERO liên tục. Nguồn động cơ tắt là thông tin operator, không suy ra từ ROS.

`CommandArbiter.sync` agv_mobile_api.py:205–216 đặt FAULT từ navFAILED nếu chưa STOPPED; không đồng nghĩa ESP32 hardwareFAULT. Trạng thái hiện tại không còn FAULT.

Nguồn chuẩn đối chiếu critic: [Nav2 Jazzy BaseObstacle](https://github.com/ros-navigation/navigation2/blob/jazzy/nav2_dwb_controller/dwb_critics/src/base_obstacle.cpp). Source này kiểm tra tâm pose và loại cost không hợp lệ; chưa so disassembly binary cài đặt. Live plugin/critics đã đọc bằng GetParameters. Không sửa source.
