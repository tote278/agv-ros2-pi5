# TOTET Hybrid AI — benchmark Pi 5

Actual Raspberry Pi 5 Model B Rev1.1,4CPU,7937MiB RAM,ARM64/Python3.12/Jazzy,
ORT CPU1.23.1. Provenance SYNTHETIC_TEST_ONLY; không pretrained chất lượng,
không navigation improvement hoặc chứng nhận real-time.

Lệnh: `source src/totet_hybrid_ai/scripts/env.sh`; `python3 -m totet_hybrid_ai.tools benchmark --output logs/hybrid_ai_20261014/benchmark_pi5_final.json`.
Hard wall cap30s; actual 1.778s. Run cuối sau các test đang chạy
đã kết thúc; run preliminary đồng thời suite giữ riêng benchmark_pi5.json.

| Workload | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|
| DL fixture runtime | 0.125 | 0.245 | 0.281 |
| DL end-to-end IPC | 1.275 | 1.484 | 1.554 |
| RL fixture runtime | 0.132 | 0.202 | 0.236 |
| RL end-to-end IPC | 1.279 | 1.362 | 1.370 |
| Geometry scalar | 1.712 | 1.733 | 1.741 |
| Geometry vectorized | 0.053 | 0.072 | 0.102 |

120geometry samples trên cùng1023points/1080beams,scalar/vectorized cùng kết
quả; speedup p50 32.08×. Timing geometry không gồm transform scan.
24 inference/model; temporary constant ONNX, không random/training. DL load+
warmup 203.2ms; RL 196.2ms.
Worker1intra/1inter thread; parent peakRSS 49.9MiB,
worker sampledRSS DL 52.5MiB/RL 52.5MiB.
CPU parent+reaped workers 1.700CPU-s,
95.6% của một core trung bình (startup/recovery nằm trong workload).
Pi nhiệt 64.45→63.90°C.

Backpressure: second submit bị reject, max1in-flight; crash được reap/withheld/
recover; reply chậm bị INFERENCE_TIMEOUT/withheld/recover; fixtures removed.
ROS health được đo riêng integration domain181 và10live snapshots domain7:
WAITING_FOR_SENSORS đúng; observerRSS cuối61.5MiB; hostCPU sample8.3% là toànhost,
không suy ra CPU của Nav2. Node callback latest-only, không wait model trongcallback.

## Giới hạn

p99 chỉ24 samples/constant graph, không extrapolate modelDL/RL thật; quá ít để
SLA. Resource RSS sampled/peak, thermal chỉ endpoints, không long-run stress.
Nav2 OFF trong phép đo; không có bằng chứng deadline/jitter của Nav2 dưới tảiAI.
Không pretrained load/accuracy/disagreement/collision avoidance PASS.
Cần benchmark artifact thật với rosbag thật cách ly và measured callback/Nav2
jitter khi operator bật stack, rồi mới quyết định budget/review deployment.
Raw samples/CPU/resources: benchmark_pi5_final.json; no-command: live_observer_evidence.json.
ORT có warning GPU device discovery card1/vendor; provider CPU xác minh, không
cài GPU/Hailo hoặc sửa driver để che warning.

## Cập nhật Phase 2 — 15/10/2026 UTC+7

Số106tests và runtime/PID phía trên là snapshot Phase1. Package đã harden sau
independent audit7findings;116PASS/build/browserPASS,5modules+10regressions mới.
DL/RL pretrained vẫn BLOCKED,0acceptedartifact; production không đổi.
Xem [Phase2 audit](HYBRID_AI_PHASE2_AUDIT.md), [artifact gate](HYBRID_AI_ARTIFACT_VERIFICATION.md)
và [bàn giao/commands](HYBRID_AI_PHASE2_NEXT_STEPS.md). Dashboard8787 hiệnSTOPPED.
