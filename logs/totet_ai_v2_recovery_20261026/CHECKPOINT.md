# TOTET Classroom V2 Recovery — 26/10/2026

## Trạng thái

**Hoàn thành chẩn đoán, chương trình tự train và một pilot A hữu hạn. Chất lượng
policy CHƯA đạt yêu cầu; không triển khai AI lên robot.**

Dự án symlink/venv/COLCON_IGNORE và checkpoint lịch sử giữ nguyên.
Không sửa Web/RViz/Nav2/MUX/Bridge/ESP32/encoder/EKF/TF/LiDAR/map/STOP/watchdog/limits.
Không ARM, Goal, Twist, API write hoặc chạy shadow.
`final_verification.json`: 8 file production và 10 ZIP lịch sử giữ đúng SHA.

## Kết luận có bằng chứng

Lỗi hợp đồng thuật toán: V1 BEST 330k serialize `n_steps=8` thay vì 128 dự kiến;
V2 tải nguyên giá trị 8. Nguồn: `auto_curriculum.py:283–285` và luồng load trong
`classroom_v2.py`; có RED/GREEN. CSV xác nhận 1250 rollout/10k bước, LR 0,0003,
không target KL và spike KL tới khoảng 1,168.

Recovery giữ 128 bước/rollout, batch 64, LR 5e-5, target KL 0,01. Pilot A giữ
weights/optimizer BEST 340k. KL giảm nhưng success 33→34→33/40; chưa chứng minh
khắc phục navigation collapse. Overfitting, ảnh hưởng optimizer và reward shift
vẫn UNKNOWN về quan hệ nhân quả. Xem `DIAGNOSIS.md`.

## Validation mới và pilot

40 seed 13000–13039 được cố định trước kết quả, cùng scenario SHA/full-state SHA.

| Model | Thành công | Va chạm | Timeout |
|---|---:|---:|---:|
| V1 BEST 330k | 36/40 | 4/40 | 0 |
| V2 BEST 340k | 33/40 | 7/40 | 0 |
| V2 LATEST 390k | 0 | 10/40 | 30/40 |
| A* reference — KHÔNG PHẢI NAV2 | 40/40 | 0 | 0 |
| Recovery A BEST 349984 | 34/40 | 6/40 | 0 |
| Recovery A LATEST 359968 | 33/40 | 7/40 | 0 |

A thực train thêm **19968 bước**, dừng ở 359968 trước phần dư <128; khoảng 407 s,
RSS ~366 MiB. Hiện STOPPED, không có job dài chạy nền.
B/C chỉ smoke kỹ thuật, chưa có kết quả để chọn phương án tốt nhất.
V1 vẫn đứng đầu PPO trên validation này nhưng collision 10% >5%.

BEST mới riêng nhánh A:
`/home/nhomtote/totet_ai_lab/totet_nav_ai_v1/checkpoints/classroom_v2_recovery/A_20261026T032227_418875Z/349984_best_20261026T032644_957732Z/model.zip`

SHA256: `8da2565126bde1dffd8d31c42539b0342007cdf2b24360a0ceeca746f9414489`

LATEST A SHA256: `1a5e7a697406d3553e2caaeafb7c99afc1cfe4bcff984a792c31663e28e418d7`.
Không model nào đủ collision≤5% và ổn định qua các checkpoint. Final 29000–29049
**NOT RUN**; runner từ chối trước marker. Benchmark cũ 28000–28049 không chạy lại.

## Source và kiểm thử

Các file mới trong project AI:
- `training/v2_recovery.py`: A/B/C, fixed rollout, validation, checkpoint, resume,
  giới hạn thời gian/bước/RAM/CPU, lock, source/SHA/NaN guard và early stopping.
- `environments/recovery.py`: C thay một reward term; A/B giữ V2.
- `evaluation/v2_recovery.py`, `evaluation/recovery_analysis.py`.
- `experiments/run_v2_recovery.sh`, `experiments/classroom_v2_recovery/final_once.py`
  và README lệnh operator.
- `tests/test_v2_recovery.py`.
README gốc và `training/AUTO_TRAINING.md` có chỉ dẫn nhánh recovery.
Không sửa source trainer/môi trường lịch sử.

9 targeted tests PASS. Integration save/resume optimizer/RNG, SIGTERM save rồi
resume thật PASS; A/B cùng weights, B reset optimizer một lần. Có kiểm tra C chỉ
thay reward và không thêm RNG. Resume dùng episode mới, không bitwise replay.
Shell syntax PASS; checkpoint BEST load/optimizer/source SHA PASS.

Snapshot riêng và atomic; không ghi đè checkpoint cũ. Pi CPU một thread/core,
nice 19, RAM tối đa 2048 MiB. Nếu Nav2 chạy trên Pi, trainer từ chối hoặc dừng,
không dừng ROS. Không autostart/reboot service hay remote API trong vòng train.

## Lệnh operator tiếp theo

B là đối chứng optimizer, **chưa được chứng minh tốt hơn A**. Chạy khi Pi không
vận hành Nav2, hoặc dùng PC riêng. Chỉ cần một lệnh để Python tự quản lý pilot:

```bash
cd /home/nhomtote/robot_ws/totet_nav_ai_v1 && ./experiments/run_v2_recovery.sh --variant B --max-total-steps 360000 --max-wall-time 1200 --ram-mb 2048 --device cpu
```

Status và dừng:
```bash
./experiments/run_v2_recovery.sh status
./experiments/run_v2_recovery.sh stop
```

Resume B từ đúng run, giữ variant/seed 100/eval interval 9984/patience 4:
```bash
./experiments/run_v2_recovery.sh --variant B --resume checkpoints/classroom_v2_recovery/EXACT_B_RUN/latest.json --max-total-steps 380000 --max-wall-time 1200 --ram-mb 2048 --device cpu
```

Lệnh evaluate/TensorBoard/final có gate nằm trong
`totet_nav_ai_v1/experiments/classroom_v2_recovery/README.md`.
B/C không tự chạy tiếp trong phiên này; operator chủ động quyết định ngân sách.

## Hồ sơ bàn giao

`DIAGNOSIS.md`, `EXPERIMENTS.md`, `RESULTS.md`, bảng checkpoint/SHA, validation
protocol, biểu đồ training/validation, integration smoke, RED/GREEN/tests,
`final_verification.json`, `loaded_checkpoint_verification.json`, `SHA256SUMS`.
Path nhật ký classroom được đọc thực tế là `logs/totet_ai_classroom_20261026`;
không tạo alias cho đường dẫn thiếu `logs/totet_nav_ai_classroom_20261026`.

## Rollback

Không có production deploy để rollback. Có thể ngừng recovery bằng lệnh `stop`
và giữ nguyên V1/V2 lịch sử. Không xóa checkpoint hoặc chỉnh source để vượt SHA guard.
Không chạy trainer lịch sử để tiếp tục V2 vì lỗi rollout đã được ghi nhận;
chỉ dùng recovery hoặc sửa trong một nhánh được version mới sau này.
