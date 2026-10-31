# Khuyến nghị — không áp dụng thay đổi

1. **Giữ baseline và map23.** Lượt cuối là operatorSTOP, không sửa watchdog/lease hoặc DWB để chữa nhầm. Không restart, không nhận quyền mới. Map provisioning6/6VALID giữ nguyên; không nghiệm thu lại.
2. **Ưu tiên offline kiểm tra hình bao:** dùng footprint đã cấu hình, đánh dấu gáUNKNOWN; so sánh BaseObstacle với kiểm tra swept polygon/ObstacleFootprint trên bản sao costmap. Chưa có dữ liệu đầy đủ để chọn inflation hoặc criticweight mới. Không đổi nhiều tham số cùng lúc.
3. **Planner failure:** hiện chỉ biết Navfn không tìm được đường ở replan. Cần global/localcostmap,scan,TF và path tại cùngthờiđiểm để phân biệt startcellblocked/routeblocked/localizationshift. Không tăng tolerance hoặc bật recovery chuyển động theo phỏng đoán.
4. **Đánh giá ổn định controller:** khi operator sau này tự cho phép một lượt vận hành phù hợp, chỉ ghi thụ động các topic thực `/cmd_vel_nav`, `/command/nav2_raw`, `/cmd_vel`, `/odom`, `/odometry/filtered`, `/scan`, `/tf`, `/tf_static`, `/amcl_pose`, `/plan`, `/local_plan`, `/local_costmap/costmap`, `/global_costmap/costmap`; xác minh graph tên DWB evaluation và RPM/PWM topic trước ghi. Gắn actionUUID,epoch,source và events. Audit này không khởi chạy bag hoặc lượt mới. Không yêu cầu đo lại STOP/encoder/LiDAR.
5. Từ trace đó tính angularsignchanges, tốcđộ/gia tốc thật, heading/patherror, minclearance và thứtự planner/costmap/mux/STOP; không quy đổi PWM thành lực hoặc suy luậnmotor đang chạy chỉ từcmd_vel.
6. Replay dữ liệu scanInf/finite và costmap để kiểm tra ghost/clearing. Chỉ khi có lỗi chứng minh mới đề xuất thay đổi tối thiểu trong staging. Kiểm chứng cấu hìnhscanfrequency/TFfreshness trước đổi persistence.
7. Chưa cho PPO điều khiển hay thay Navfn/DWB. Không có benchmark Nav2-vsAI mới trong audit.

## Đề xuất thay đổi sau này và rollback

Hiện **không có patch/deploy**. Nếu operator giao sửa: backup đúng YAML/BT/source và SHA; một thay đổi/lần trong staging; tests kiểm tra footprint và fault; kế hoạch triển khai riêng khi noGoal/DISARMED/ZERO/noowner. Phục hồi chỉ file được duyệt, không đổi map/geometry/encoder và không restart stack toàn bộ. Mọi recovery có Spin/BackUp cần đánh giá motionauthority riêng. Không dùng rollback để xóa bằng chứng.

## Dữ liệu còn thiếu

Bag đồng bộ các Goal27/10, preview path3,36m bản gốc, DWB trajectoryscores, rawactionresult của lượt12:44 và actualcostmap lúc planner fail. Không có ảnhWebtimestamp để gắn chính xác “HÀNH TRÌNH THẤT BẠI”. UNKNOWN các số đo lắc/quay/clearance động. Đây là giới hạn dữ liệu, không yêu cầu nghiệm thu lại vật lý đãPASS.
