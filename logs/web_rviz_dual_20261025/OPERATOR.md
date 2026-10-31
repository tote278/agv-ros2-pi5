# TOTET Web + RViz — thao tác sau deploy

Web LAN hiện tại: http://192.168.137.208:8765/control
Tailscale: http://100.109.41.107:8765/control

## Cần cập nhật RViz một lần

RViz hiện đang mở cấu hình cũ, publish trực tiếp `/initialpose`; backend báo
`RVIZ_INITIALPOSE_TOPIC_UNGUARDED` và không cấp motion authority khi thấy đường này.
Đây là blocker cấu hình hiện tại, không phải map/Nav2/evidence hỏng.

Trong bảng **Tools** của RViz, mở **2D Pose Estimate** và đổi **Topic** thành:
`/navigation/initialpose_request`. Giữ **2D Goal Pose** ở `/goal_pose`.
Hoặc nạp bản `config/agv_nav.rviz` cập nhật vào RViz trên WSL rồi lưu config.
Đây là thiết lập một lần; không thêm thao tác cho từng Goal.
Nếu chỉ dùng Web, có thể đóng RViz cấu hình cũ. Web tự vận hành không cần RViz.

## WEB NAVIGATION

1. Mở Web, Ctrl+F5. Chọn **WEB NAVIGATION**. Thay chế độ gọi STOP/trả phiên cũ,
   chờ ACK/ZERO/noowner; không tự giữ ARM hoặc nhận quyền mới.
2. Đăng nhập PIN; lấy context nếu cần. Sáu evidence path/SHA vẫn tự điền.
   Operator xác nhận các attestation hiện hữu và bấm **KÝ REVIEW & NHẬN QUYỀN NAV2**.
   Không cần nhập lại path/SHA hay chạy lại phép thử vật lý.
3. Chờ NAV2 SELECTED; xác nhận STOP/cutoff sẵn sàng rồi **ARM PHIÊN NAV2** một lần.
4. Chọn ĐÍCH, click vị trí và kéo hướng trên map → **XEM TRƯỚC ĐÍCH**.
   Đường màu tím lấy từ ComputePathToPose, chưa gửi NavigateToPose.
5. **XÁC NHẬN HÀNH TRÌNH** → xem readiness → **XÁC NHẬN THỰC HIỆN**.
   Không bấm ARM lại nếu phiên vẫn hợp lệ; backend kiểm tra lại owner/lease/epoch,
   map, transport và yêu cầu Bridge handshake ACK mới trước PWM khác0.
6. Chờ kết quả thật. Sau SUCCEEDED có thể chọn Goal mới trong cùng phiên.
   Web từ chối Goal khác khi đang chạy: dùng **HỦY HÀNH TRÌNH**, chờ cancel/ZERO,
   rồi preview/xác nhận đích mới. Không tự retry sau lỗi hoặc reconnect.

Goal ID thật xuất hiện khi action server chấp nhận, cùng feedback/đường/vận tốc.
Receipt vẫn tối đa300s, idle30s từ lúc hoàn tất Goal; thao tác map/Goal thật mới
làm mới idle, không dùng heartbeat giả. Thời hạn thực sự hết thì operator nhận
quyền/ARM lại, evidence vẫn giữ. Không có phiên vô hạn.

## RVIZ NAVIGATION

1. Chọn **RVIZ NAVIGATION** trên cùng Web, chờ STOP/trả phiên cũ.
2. Nhận quyền và ARM một lần như trên, giữ trang kết nối. Không dùng Terminal.
3. RViz **2D Goal Pose**: click và kéo hướng để chạy. Click đích mới dùng preemption
   native của BT trong cùng phiên; không có modal/preview/GO Terminal cho từng điểm.
4. Khi WEB NAVIGATION đang giữ quyền, click RViz bị chặn trước BT. Khi RVIZ giữ
   quyền, API Web Goal bị chặn. Các cửa sổ khác có thể quan sát.

Đường nội bộ nay là `/goal_pose` → subscriber API hiện có (kiểm tra quyền/mode)
→ `/navigation/rviz_goal_admitted` → BT. Không thay planner/controller hay motor
path. Trong ROS domain tin cậy; không tuyên bố đây là cơ chế bảo mật chống client
DDS độc hại cố ý gửi thẳng Action hoặc topic nội bộ.

## Đặt lại robot bằng tay — không restart Nav2

1. Bấm **ĐẶT LẠI VỊ TRÍ ROBOT — STOP / TRẢ QUYỀN**.
2. Chờ thông báo đã STOP, DISARM, noowner và PWM/RPM0 mới. Chưa đủ thì không đặt xe.
3. Operator quản lý nguồn động cơ/cutoff và tự đặt robot ở vị trí mới.
4. Web: click vị trí thật và kéo hướng trong chế độ ĐẶT VỊ TRÍ ROBOT; preview
   X/Y/yaw rồi **XÁC NHẬN VỊ TRÍ ROBOT** và xác nhận trong modal.
   RViz: dùng **2D Pose Estimate** với topic đã cập nhật ở trên.
5. Đợi AMCL/TF LOCALIZED/READY thật; không coi HTTP200 là hội tụ. Preview/epoch cũ
   bị hủy; không có Goal cũ tự chạy lại. Chọn chế độ, nhận quyền/ARM mới rồi Goal.

Nếu FAULT do NavigateToPose ABORT, dùng STOP chính thức và chờ ACK trước khôi phục.
Không xóa hay vượt hardware fault. Lỗi controller/MUX/transport thật vẫn được báo.

## Ranh giới nghiệm thu

- Trước bản sửa này: operator xác nhận RViz đã chạy nhiều Goal thật; log gốc có
  ba SUCCESS ngày24Oct19:07–19:08UTC. Được công nhận, không yêu cầu nghiệm thu lại.
- Bản dual-mode sau deploy: Web Goal/relocation và RViz gated input mới đã kiểm
  thử phần mềm/ROS domain tách biệt. Goal vật lý sau bản sửa CHƯA được operator thử.
- Không tự ARM/Goal/InitialPose, không chạy lại STOP/LiDAR/encoder/map để chứng minh.
