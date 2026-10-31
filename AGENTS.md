# AGV project instructions

Đây là project robot AGV trên Raspberry Pi 5.

- Trước khi sửa phải khảo sát source hiện tại.
- Không phá các chức năng đang chạy.
- Ưu tiên thay đổi tối thiểu.
- Giữ tương thích với phần cứng và ROS 2 hiện tại.
- Khi sửa launch/config/topic phải kiểm tra các node phụ thuộc.
- Khi sửa Python phải kiểm tra syntax trước khi kết thúc.
- Khi sửa ROS 2 package, build lại package liên quan.
- Nếu cần build ROS 2, ưu tiên:
  colcon build --symlink-install

- Sau build kiểm tra source:
  source install/setup.bash

- Với lỗi robot:
  kiểm tra hardware -> driver -> ROS node -> topic -> TF -> controller -> application.

- Không tự ý xóa workspace, build/install/log hoặc cấu hình hệ thống nếu chưa thực sự cần.
- Không sudo hoặc cài package hệ thống một cách tùy tiện.

## Bắt buộc trước mỗi phiên TOTET (bổ sung 2026-10-11)

1. Đọc đầy đủ AGENTS.md và AGV_MASTER_PROGRESS_LATEST.md.
2. Đọc docs/AGV_DAILY_CONTEXT_AUDIT.md và chạy:
   `python3 tools/agv_context_audit.py check`.
3. Ngày làm việc tính theo UTC+7. Ngày mới: đọc lại đến EOF mọi Markdown
   thuộc dự án, kể cả lịch sử/backup/báo cáo; cùng ngày: đọc lại file thay đổi
   hoặc file mới. `inventory` liệt kê toàn bộ .md, hash, mtime và exclusions.
4. Dependency/build/cache không liên quan có thể bỏ nội dung nhưng phải ghi
   danh sách, số lượng và lý do trong daily audit. Không âm thầm bỏ tài liệu.
   Symlink directory không được follow để tránh vòng lặp; kiểm tra canonical
   target và ghi mọi alias chưa duyệt, không tự coi external target đã đọc.
5. Chỉ sau khi thực sự đọc hết file mới chạy `ack PATH --sha256 HASH --complete`
   bằng hash đã quan sát. Script kiểm kê không tự xác nhận đã đọc. Không tự
   ghi PASS dựa vào một đoạn đầu file hoặc tool output bị cắt.
6. Cập nhật daily audit với danh sách đã/chưa đọc, hash/mtime, mâu thuẫn và
   trạng thái hiện hành. Tài liệu cũ không ghi đè source/bằng chứng mới.
7. Đối chiếu source/runtime an toàn; không làm lại phần PASS. Tiếp đúng TODO/
   IN_PROGRESS; cập nhật checkpoint sau mỗi giai đoạn và trước khi kết thúc.
8. Đây là quy trình đầu phiên đang hoạt động, KHÔNG phải job tự chạy mỗi ngày.

## Phạm vi hiện hành: ultrasonic

- Operator đã xác nhận chassis/heading/Web/RViz đúng và ba ultrasonic được
  đấu dây/cấp nguồn, hoạt động vật lý. Không sửa chassis, footprint, TF,
  calibration, GPIO, dây hoặc firmware. Firmware trên disk không tự chứng minh
  firmware đang flash; raw -1 không tự chứng minh hardware hỏng.
- Giữ Inflation .15 m đã lưu, PIN/STOP/ARM, yaw/preview và UART recovery đã PASS.
- Truy telemetry TEL -> parser -> ROS -> Web/guard; invalid/stale không CLEAR.
- Không flash, reboot, tự chạy motion/Goal/initialpose/ARM hoặc khởi động stack
  chỉ để vượt blocker. Không mở serial song song Bridge; không tạo bridge trùng.

## Phạm vi mới được operator giao — TOTET AI V1 (2026-10-12)

- Tiếp theo checkpoint AI trong ai_research/; không mở lại ultrasonic/encoder/
  Web/Nav2/chassis/TF đã PASS. Các giới hạn an toàn production phía trên vẫn giữ.
- OPERATOR tự TRAIN model chính thức. Codex chỉ pipeline, Gym simulation,
  Training Dashboard và smoke kỹ thuật ngắn có nhãnTECHNICAL_SMOKE; không tự
  trainingdài, không ghi modelsmoke làmodel dooperatortrain.
- AIserver độc lập localhost8785, không thayrobotWeb8765/service. Không tự
  tạo ROSnode/shadowlive, publishercmd_vel/Goal/InitialPose/ARM hoặc bypassguard.
- Realbag vàSIM phải phânbiệt; split theo≥3phiên, weaklabels khônggroundtruth;
  không từsmokePASS kết luận tránhvật cản thật. Modeldeployment cần duyệt riêng.
- Cập nhật AI_TRAINING_PROGRESS.md/AI_MODEL_EVALUATION.md/README vàcheckpoint
  chung saugiaiđoạn. Chỉ chạytests liênquan khi sourceđổi, không lặp oldPASS.


## Quy tắc operator về nguồn động cơ — 2026-10-17

- Nguồn động cơ do totet trực tiếp quản lý; chỉ bật khi bắt đầu thử chuyển động
  thật hoặc lấy map mới. Trong các bước phần mềm, không hỏi lặp việc bật/tắt
  nguồn động cơ. Không suy luận vị trí công tắc vật lý từ ROS/telemetry.
- Quy tắc này không thay đổi STOP, watchdog, deadman, UART ACK, fault latch,
  source lease, commissioning profile, manual approval hoặc bất kỳ motion interlock.
- Codex không tự ARM/nonzero, không tự cấp physical approval; operator trực tiếp
  xác nhận các physical checks còn thiếu và quyết định thời điểm thử thực tế.
