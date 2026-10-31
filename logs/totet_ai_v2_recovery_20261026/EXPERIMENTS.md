# Thiết kế thí nghiệm recovery

## Bảo toàn và hợp đồng

Dùng đúng symlink `robot_ws/totet_nav_ai_v1` trỏ tới
`/home/nhomtote/totet_ai_lab/totet_nav_ai_v1`; không tạo lại project/venv.
Đường dẫn nhật ký operator nêu `logs/totet_nav_ai_classroom_20261026` không tồn tại;
nguồn thực là `logs/totet_ai_classroom_20261026`.
Giữ nguyên toàn bộ checkpoint lịch sử, `COLCON_IGNORE` và production.

Sửa chung thuật toán: rollout 128 cố định, batch 64; không thay observation 85D,
physics, tốc độ 0,10 m/s, angular/acceleration/deceleration limits.

| Nhánh | Parent | Optimizer | Cấu hình PPO | Reward/dynamics |
|---|---|---|---|---|
| A | V2 BEST 340k | Giữ | LR 5e-5 hằng; target KL 0,01; rollout 128; batch 64; 4 epoch | V2 nguyên trạng |
| B | Cùng weights 340k | Reset Adam một lần lúc chuyển nhánh | Như A | Như A |
| C | Cùng 340k | Giữ | Như A | Thêm một reward term, MDP có version riêng |

Reward C: `−0,2*(v/vmax)*max(0,abs(local_heading)−π/2)*dt`, áp dụng khi còn
cách Goal ít nhất 1 m. Dùng heading trong observation hiện có; không lấy thêm
LiDAR, không thêm RNG hoặc cảm biến. Manifest ghi `changed_MDP=true`;
không gọi là resume tương đương V2.
A là gói ổn định hóa; không đủ để tách riêng nhân quả LR/KL/rollout.
So sánh B/A và C/A chỉ thay đúng một yếu tố trên nền A.

## Validation và final test

- Validation mới: 40 seed 13000–13039, cố định scenario SHA, full-state SHA,
  source SHA trước khi xem kết quả trong `validation_protocol.json`.
- Cùng map/seed/dynamics và reward V2 khi đánh giá mọi model; C chỉ đổi reward khi train.
- Validation 12000–12019 chỉ dùng chẩn đoán lịch sử, không phải final độc lập.
- Giữ nguyên kết quả benchmark 28000–28049; không chạy lại để tối ưu.
- Final 29000–29049: protocol dành riêng, chỉ chạy một lượt sau khi có model
  đạt chuẩn tại một evaluation và hai evaluation hoàn chỉnh tiếp theo.
  Runner tạo marker độc quyền; lượt chạy dở cũng tiêu thụ quyền chạy final.

Chọn BEST theo `success − collision − 0,1*timeout`, chỉ từ đủ 40 episode.
Đạt chuẩn riêng: success ≥80%, collision ≤5%, invalid action =0.
BEST có thể vẫn chưa đạt chuẩn. Không dùng train reward để chọn checkpoint.
Dừng khi có hai evaluation hoàn chỉnh suy giảm nghiêm trọng so baseline:
success giảm >15 điểm %, collision tăng >10 điểm %, hoặc quality giảm >0,20.
Dừng plateau sau 4 evaluation không cải thiện. Không tự đổi reward/hyperparameter.

## Tài nguyên và ngân sách

Pilot A: từ 340000 tới tối đa 360000 bước, wall 1200 s gồm validation.
Thực chạy thêm 19968 bước, dừng trước phần dư <128; không vượt cap.
B/C chỉ smoke kỹ thuật trong phiên này; operator quyết định pilot tiếp theo.
CPU một thread/core, nice 19, giới hạn address space/RSS 2048 MiB.
Chung lock với auto trainer, không chạy hai trainer đồng thời.
Trên Pi, nếu phát hiện Nav2 controller/BT đang chạy thì từ chối hoặc dừng trainer;
không dừng robot để nhường tài nguyên. Ưu tiên PC cho training dài.

Checkpoint độc lập, atomically commit, hash model/optimizer/config/normalization/
RNG/source; source drift, sai SHA hoặc NaN bị chặn. SIGINT/SIGTERM lưu trước thoát.
Resume thực khôi phục weights, optimizer và RNG; episode/partial rollout bắt đầu mới,
không phải bitwise trajectory replay. Không tự bật sau reboot.

Lệnh start/status/stop/resume/evaluate/TensorBoard:
`totet_nav_ai_v1/experiments/classroom_v2_recovery/README.md`.
