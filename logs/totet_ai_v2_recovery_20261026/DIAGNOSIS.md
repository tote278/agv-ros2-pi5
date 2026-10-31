# Chẩn đoán PPO Classroom V2 — 26/10/2026

## Lỗi đã chứng minh

Checkpoint V1 BEST 330k lưu `n_steps=8`, mặc dù cấu hình dự kiến là 128.
Trong `training/auto_curriculum.py:283–285`, trainer đổi `model.n_steps=chunk`
để khớp mốc checkpoint/evaluation; snapshot 330k lưu giá trị tạm 8.
`training/classroom_v2.py` tải nguyên mô hình bằng `PPO.load` và không khôi phục
kích thước rollout. Tất cả mốc V2 340–390k kế thừa 8 bước.

Hệ quả kiểm chứng từ CSV và ZIP:
- 1.250 rollout mỗi 10.000 bước môi trường, 4 epoch mỗi rollout.
- `batch_size=64` nhưng buffer chỉ có 8 mẫu. Một rollout dài 1,6 s mô phỏng,
  khác với độ dài episode; không được nhầm hai loại horizon.
- `_n_updates` tăng 5.000 mỗi 10k bước. Đây là bộ đếm epoch của SB3;
  số optimizer step còn phụ thuộc số minibatch.
- LR hằng 0,0003; không có `target_kl`.
- Approx KL p95: 0,08091 ở 340k và 0,16779 ở 370k. Max: 1,16795 ở 370k,
  1,15054 ở 380k. Clipping không ngăn mọi đợt KL tăng mạnh.
- Explained variance median qua 340–390k: −0,343; −1,076; −0,767;
  −3,011; −1,243; +0,608. Critic EV tốt hơn ở 390k không đồng nghĩa điều hướng tốt.
- Gaussian std median giảm khoảng 0,762 → 0,585; không phải entropy bằng 0.

Bảng gốc: `historical_checkpoints.csv/.json`; biểu đồ `historical_training.png`.
Tệp `390000_latest...` và `390000_final...` có SHA ZIP khác nhau nhưng cùng
`policy.pth`; kiểm tra tại `loaded_checkpoint_verification.json`.

Regression: `red.txt` tái hiện 8 khác 128; `green.txt` và tests mới xác minh sửa.
Nhánh recovery giữ rollout 128, batch 64, không thu nhỏ vì phần ngân sách còn dư.
Giữ nguyên trainer và checkpoint lịch sử để đối chiếu.

## Bằng chứng hành vi

Validation mới 13000–13039 dùng cùng 40 scenario cho từng policy:
- V2 BEST 340k: 33 thành công, 7 va chạm; V2 LATEST 390k: 0 thành công,
  10 va chạm, 30 timeout.
- LATEST vẫn di chuyển: quãng đường trung bình 37,36 m, lệch đường 0,331 m.
  Khoảng 61,2% bước yêu cầu tiến >0,05 m/s khi local target nằm phía sau
  (`abs(heading)>π/2`); BEST 340k khoảng 3,9%.
- Mean |ω| trong 25 bước đầu: khoảng 0,274 rad/s ở LATEST. Hành vi đi vòng và
  quay liên tục phù hợp với timeout, không đơn thuần đứng yên.
- Các va chạm ghi nhận là boundary cao, tĩnh, có thể quan sát bằng LiDAR mô phỏng.
  Không quy lỗi cho vật thấp ngoài mặt quét hay phần cứng thật.

V2 đã chuyển phân bố sang phòng học tĩnh và thêm reward căn hướng gần Goal;
optimizer từ V1 được giữ. Observation 85D và action/dynamics vẫn cùng hợp đồng.
Không có normalizer học đang trôi: observation dùng fixed scale, reward không
normalize; PPO vẫn normalize advantage theo thuật toán.

Sensitivity nhỏ, cùng 5 seed 13000–13004: BEST deterministic 4/5 thành công,
1 va chạm; stochastic 3/5, 2 va chạm. LATEST 0/5 thành công và 5 timeout ở cả hai.
Không dùng mẫu nhỏ này để chọn model hoặc chế độ inference.

## Can thiệp và giới hạn kết luận

Pilot A phục hồi rollout 128, LR 5e-5, target KL 0,01 và giữ optimizer BEST 340k.
KL median 0,00177; p95 0,01308; max 0,01831. SB3 dừng epoch sớm theo target KL,
không bảo đảm mọi update có KL dưới một hard bound.
[Tài liệu nguồn SB3 2.7](https://stable-baselines3.readthedocs.io/en/v2.7.0/_modules/stable_baselines3/ppo/ppo.html).

Navigation A: 33/40 → 34/40 → 33/40. Có giảm KL so với spike lịch sử,
nhưng chưa cải thiện điều hướng ổn định. Không thể tách riêng tác dụng rollout,
LR và KL từ gói ổn định hóa A này.

**UNKNOWN về nhân quả:** lỗi rollout có phải nguyên nhân duy nhất, optimizer cũ
có góp phần gây collapse hay không, ảnh hưởng reward/distribution shift, và giả
thuyết overfitting. B chỉ khác A ở reset optimizer một lần; C chỉ khác A ở một
reward term. B/C mới smoke kỹ thuật, chưa có pilot chất lượng để kết luận.
