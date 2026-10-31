# Kết quả recovery — mô phỏng, không phải robot thật

## Cùng 40 validation seed 13000–13039

| Model | Thành công | Va chạm | Timeout | Lệch path TB (m) | Quãng đường TB (m) | Thời gian TB (s) |
|---|---:|---:|---:|---:|---:|---:|
| V1 BEST 330k | 36/40 (90%) | 4/40 (10%) | 0 | 0,1149 | 21,878 | 221,79 |
| V2 BEST 340k | 33/40 (82,5%) | 7/40 (17,5%) | 0 | 0,0628 | 21,150 | 213,79 |
| V2 LATEST 390k | 0 | 10/40 (25%) | 30/40 (75%) | 0,3310 | 37,356 | 377,04 |
| A* reference — KHÔNG PHẢI NAV2 | 40/40 | 0 | 0 | 0,0208 | 21,160 | 216,95 |
| Recovery A BEST 349984 | 34/40 (85%) | 6/40 (15%) | 0 | Xem validation JSON | Xem validation JSON | Xem validation JSON |
| Recovery A LATEST 359968 | 33/40 (82,5%) | 7/40 (17,5%) | 0 | Xem validation JSON | Xem validation JSON | Xem validation JSON |

PPO có kết quả cao nhất là V1 BEST 330k, nhưng collision 10% vẫn vượt ngưỡng 5%.
Trong riêng nhánh A, BEST 349984 tốt hơn LATEST; không chọn theo bước lớn nhất.
Không PPO nào đủ điều kiện final test hoặc ROS2 shadow/robot.

## Pilot A đã chạy thật

Run: `checkpoints/classroom_v2_recovery/A_20261026T032227_418875Z`.
Đã train thêm **19968 bước**, 340000 → 359968, khoảng 406,97 s.
CPU một thread/core, nice 19, RSS khoảng 366 MiB; giới hạn 2048 MiB.
Dừng `MAX_TOTAL_STEPS_FULL_ROLLOUT_BOUNDARY`; không còn trainer chạy.

| Bước | Số episode đầy đủ | Thành công | Va chạm | Đạt chuẩn? |
|---|---:|---:|---:|---|
| 340000 | 40 | 33 | 7 | Không |
| 349984 | 40 | 34 | 6 | Không |
| 359968 | 40 | 33 | 7 | Không |

KL median 0,00177; p95 0,01308; max 0,01831. Có giảm instability theo KL so với
spike cũ, nhưng **chưa có cải thiện điều hướng ổn định**. Chênh một episode
không đủ chứng minh cải thiện có ý nghĩa.
B/C chỉ TECHNICAL_SMOKE_ONLY, chưa có pilot chất lượng, không xếp hạng.

## Checkpoint được giữ

BEST A:
`349984_best_20261026T032644_957732Z/model.zip`

SHA256: `8da2565126bde1dffd8d31c42539b0342007cdf2b24360a0ceeca746f9414489`

LATEST A:
`359968_final_20261026T032913_080922Z/model.zip`

SHA256: `1a5e7a697406d3553e2caaeafb7c99afc1cfe4bcff984a792c31663e28e418d7`

Đường dẫn đầy đủ và SHA mọi model đối chiếu trong `checkpoint_table.csv/.json`.
Các checkpoint cũ không thay đổi; kiểm chứng tại `final_verification.json`.

## Kiểm thử và phần chưa thực hiện

- 9 targeted tests PASS; có RED/GREEN cho lỗi rollout.
- Đã thực sự lưu/tải lại optimizer và RNG, tiếp tục training; SIGTERM rồi resume PASS.
- Đã kiểm tra load BEST A với SHA/source/sidecar/optimizer contract.
- Final runner từ chối model hiện tại trước khi tạo marker vì chưa đạt 3 evaluation
  liên tiếp đủ chuẩn. **Final 29000–29049 NOT RUN**, không tiêu thụ held-out.
- Đánh giá stochastic 5 seed chỉ để chẩn đoán, không chọn model; chi tiết `DIAGNOSIS.md`.
- Không gọi Codex/OpenAI/dịch vụ trả phí trong vòng Python; không ROS shadow/motion.

Tiếp theo: operator có thể cho chạy B thêm tối đa 20k bước để đối chứng optimizer.
Không khẳng định B tốt hơn trước khi có validation. Không tự khởi chạy B/C dài.
