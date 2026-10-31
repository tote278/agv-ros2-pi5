# TOTET Hybrid AI — Phase 3 checkpoint — 15/10/2026

**OFFLINE_VERIFIED; DL_MODEL_BLOCKED; RL_MODEL_BLOCKED; MOTION_NO_GO.**
Không gọi hệ thống FULL AI/autonomous ready. Evidence: `logs/master_integration_20261015/`.
Encoder: **DEFERRED / NOT VERIFIED** theo chỉ thị mới; không tiếp tục nhánh đó.

## Nền tảng giữ nguyên

`src/totet_hybrid_ai`: 34 file khớp SHA Phase2, receipt **116 PASS/12,73s**, colcon
PASS/4,49s và dashboard/ROS181 đã có. Không dùng checkpoint106 cũ làm số mới;
không chạy lại suite/build/browser đã PASS. Independent review mới đọc 11 báo cáo
và source liên quan, không xác nhận thêm bug package. Bảy finding Phase2 đã sửa;
F4 remapping đã rút, không đếm lại. Các contract `totet.scan.v1` float32[1,2,144]
→12sector và `totet.context.v1` float32[1,296] →action SI giữ nguyên.
Nav2 DWB vẫn production; AI chỉ geometry/sensor/model/supervisor/dashboard shadow,
không command/Goal/ARM/STOP/PWM. Không đổi registry để ép model khác contract.

## DL/pretrained — bằng chứng mới

- [DROW nguyên bản](https://github.com/RWTHVision/DROW), commit8159e447…:
  MIT source, 10 asset URL release v2 thật (metadata lưu trong audit), detector
  person/wheelchair/walker. Domain SICK S300225°/450points/height37cm, history và
  odometry ở variant T5. Đây là detector đối tượng, không risk12 mọi vật cản.
  Phân loại **RESEARCH_ONLY** đến khi giải quyết domain/mount/input/output/export
  và quyền sử dụng weights cụ thể. Không tải/deserialize weights legacy.
- [S3-Net tác giả trên HF](https://huggingface.co/TempleRAIL/s3_net), pinned
  d9c53718c790a994bf09fa3524f8de4d89b3e56a: file model/s3_net_model.pth741507bytes;
  LFS SHA khai báo86ffcba0092e8e20d80fc02e5e01bb675c60d0c897d8830305ecc5b8b20b6dbb.
  MIT LICENSE hiện diện, card thiếu YAML license tag. Đây là metadata từ nguồn,
  **không phải checksum weights đã tải**. Phân loại **RESEARCH_ONLY**: modalities,
  1081ray/intensity/training domain, stochastic10class task và parity chưa phù hợp.
  Không suy luận “illegal” chỉ vì thiếu một license weights riêng.
- [LegNav deployment pinned](https://github.com/otr-ebla/LegNav-Sim/blob/b37fde6805c4718c9ebc241d8ca930085179c6f3/legnav/deployment/AAreal_tb4.py):
  default ppo_attn_final.msgpack2938805bytes; order goal6/kin5/lidar648; action
  v≤0,46/w±1 khác TOTET. Scan first ray giả định−90°, close<16cm/nonfinite đổi12m,
  history cập nhật timer100ms/repeat latest, kin dùng previous command. Phân loại
  **RESEARCH_ONLY**, không DIRECTLY_COMPATIBLE theo số chiều. Legal, semantics,
  mounting, dynamics và export gate vẫn chặn.

15 nhóm đã khảo sát Phase2, thêm variant DROW legacy và provenance S3 mới;
**0 accepted manifest, 0 binaryweights tải, 0 pretrained inference**. DROW3/
DR-SPAAM/DRL-VO gate cũ giữ nguyên. Không random/model smoke/YOLO/camera/Hailo.
Exact URL/license/SHA metadata: `hybrid_source_index.json`, `hybrid_independent_audit.json`.

## Offline recorded input evaluation

Script thật: `logs/master_integration_20261015/hybrid_recorded_input_audit.py`.
1489 raw scans từ bag09/10, SHA trước=sau c85b37c4d9c37bd769d86fc074c622677fc9569072b4f1dbd677e4252d3c9e3c.
Chạy1,431s, cap2000/30s, provenance **OFFLINE_RECORDED**, không ground truth/model.
961960valid returns/110120nonfinite; 1447/1489 scan thiếu ≥1 trong216bin;
42 scan mỗi bin có ít nhất1valid, 0scan mọi bin chỉ chứa valid. Không tùy tiện
interpolate/padding hoặc coi missing là free space. Bag không có valid<16cm,
nên **không** nói đã thấy vật cản gần bị upstream xóa trong bag này.

Header delta p50/p95/p99=.100337/.101309/.102138s, max.200975s, 1gap>150ms.
1485 window3scan-distinct theo ngưỡng audit150ms, không phải chứng minh trained
history contract. TF recorded laser yaw0,z.15m; upstream first-ray assumption
lệch≈π/2, không lấy TF09/10 làm geometry robot hiện tại. Bốn arithmetic checks
SYNTHETIC_TEST_ONLY PASS; không model-quality test. Log và JSON lưu riêng.

## PPO V2.3 — chưa có artifact thật

Hai local root đã kiểm tra có source V1; `/home/nhomtote/totet_ai/ai_research`
không chứng minh đã truy cập WSL thật. Không có checkpoint A10Beta300032, manifest
V2.3, final700 hoặc per-episode V2.2 trong vùng kiểm tra. V1 smoke không promote.
User-reported V2.2 success42,86%/collision~57% vs reactive60,43%, V2.3 rolling
success~1%/collision~36%/timeout~63% **chưa xác minh bằng artifact**, không tính CI
hoặc kết luận ablation từ các số này. Final V2.3 evaluation: **BLOCKED / NOT_RUN**.

Code mới `ai_research/rl_offline.py`, tests `ai_research/tests/test_rl_offline.py`:
19 targetedPASS/7,18s, independent review CLOSED; không rerun old AI suite.
Protocol700 pairs/1400rows, 7 nhóm×100 với paired reactive baseline; nhóm là
**PROPOSED_PROTOCOL_NOT_ORIGINAL_V23**, cần đối chiếu actual V2.3 evaluator.
SHA-bound checkpoint/source/env/protocol/adapter, splits độc lập, explicit terminal
success/collision/timeout/safe-stop, uncertainty flag, same seed **và scenarioSHA**.
Wilson95% rates, group-stratified paired bootstrap2000, exact McNemar; descriptive,
không adjusted multiple comparisons, không auto superiority/safety PASS.

Independent review bắt seed-only pairing và bootstrap không giữ quota nhóm;
đã sửa với RED→GREEN. Không loader/PPO mới/training/tuning TEST. Actual V2.3
observation normalization/reward/dynamics/hyperparameters: MISSING/NOT_VERIFIED.
Ablation observation aliasing/history, reward/credit assignment, unreachable
scenes, action distribution, dynamics và coverage là **HYPOTHESES_NOT_PROVEN**;
cần controlled runs sau khi có actual artifact, không tự đề xuất trainV2.4.

## Benchmark / trạng thái

Pi5 kết quả mới là thời gian audit1489scans1,431s và tests tooling; không latency
inference. Phase2 TEST_ONLY IPC p99DL1,468ms/RL1,391ms, workerRSS≈68,3MiB và
isolatedROS tickp9911,031ms/CPU≈21,38%mộtcore chỉ là receipt fixture cũ.
Heartbeatp9922,185ms vượt20ms; không real-time claim. Real pretrained latency,
thermal sustained load, dashboard overhead dưới Nav2 và controller jitter:
**NOT_TESTED**, không chạy stack để vượt blocker.

NEXT: actual WSL V2.3 export + manifest/evaluator/normalizer/splits → frozen
protocol/paired records → analyzer; DL physical/model contract và legal gates →
sandbox conversion/parity → real Pi CPU benchmark → shadow-only registry review.
`READY_SHADOW` là khả năng software có điều kiện dữ liệu/model, **không phải trạng
thái live hiện tại**. Runtime shadow/live validation chưa được duyệt.

Lệnh chuẩn bị/offline, output phải là tên mới để không ghi đè lịch sử:

```bash
python3 -m ai_research.rl_offline --write-protocol /tmp/totet_rl_protocol_new.json
python3 -m ai_research.rl_offline --input /ACTUAL/paired_episodes.json \
  --artifacts-root /ACTUAL/frozen_evidence --output /ACTUAL/new_analysis.json
```

Chi tiết WSL thực: `rl_wsl_next_commands.txt`. Không có actual runner nên không
bịa CLI evaluation V2.3. Weights cần nguồn đáng tin, hash, license và schema trước
sandbox; không deserialize untrusted checkpoint trên Pi.
