# TOTET Hybrid AI — benchmark Phase 2 trên Pi 5

Pi5 ModelB Rev1.1, 4cores, RAM7937MiB; Ubuntu24.04 ARM64 / Python3.12 / Jazzy.
Đo thực trên Pi ngày14/10/2026 trước reboot ngoài Codex. Source cuối đã qua116tests;
không dùng kết quả GPU tác giả. **Real pretrained model inference NOT_TESTED**.

## ONNX fixture CPU — SYNTHETIC_TEST_ONLY

ONNX constant graphs tạm thời, không trained, không chứng minh chất lượng DL/RL.
CPUExecutionProvider, 1thread/session, 24successfulsamples/model, tổng bounded
2.341s trong budget30s. Artifact tạm đã dọn; không xóa pretrained/history.
`logs/hybrid_ai_phase2_20261014/fixture_benchmark.json` lưu raw samples/resources.

| Model fixture | ORT p50/p95/p99 ms | IPC end-to-end p50/p95/p99 ms | Load+warmup ms | Worker sampled peak RSS MiB |
|---|---|---|---|---|
| DL TEST_ONLY | .131 / .166 / .222 | 1.287 / 1.363 / 1.468 | 295.787 | 68.293 |
| RL TEST_ONLY | .133 / .208 / .267 | 1.279 / 1.368 / 1.391 | 296.368 | 68.297 |

Startup metric gộp spawn/import/hash validation/ORTload/warmup, không tách ONNXload
thuần. Immutable validation trong worker tăng load/RAM; không bỏ guard để tối ưu.
Parent peak49.699MiB; CPU parent+reapedworkers2.284CPU-s /2.341wall-s≈97.59% một
core, gồm startup/crash/recovery. Đây không phải steady-state real model CPU.
Nhiệt62.25→63.35°C, available RAM cuối6609.43MiB; không thermal soak/peak certificate.

Max in-flight1/worker; request thứ hai bị từ chối. Crash và inference timeout đều
withhold output rồi recover bằng worker mới trong fixture test. 768MiB hard AS
limit/worker được regression kiểm riêng; virtual-limit không phải RSSpeak.

## ROS executor / queue pressure — domain181 cách ly

Actual DDS synthetic LaserScan8192beams50Hz, total5.001s, models0, heartbeat20ms.
Không fixture nào vào production domain7. Evidence `ros_responsiveness.json`,
`.log`, `bench_ros_isolated.py`. Full tick đo bao gồm diagnostics publication.

| Metric | Kết quả |
|---|---|
| Full tick p50 / p95 / p99 / max | 5.169 / 6.699 / 11.031 / 12.394 ms |
| Heartbeat interval p50 / p95 / p99 | 19.995 / 20.942 / 22.185 ms |
| Parent CPU / wall | 1.069CPU-s /5.001s ≈21.38% một core |
| Parent peak RSS | 60.520MiB |
| Latest input replacements | 296, không tích lũy mọi scan |
| Dashboard history | 25 ≤ cap300 |
| Transitions | INITIALIZING → MODEL_BLOCKED → WAITING_FOR_SENSORS |
| Observer publishers / control publishers | 8 diagnostic/marker / **0 control** |

Heartbeat p99 vượt nominal20ms, vì vậy **không tuyên bố hard real-time**.
Điều này là isolated executor responsiveness, không phải deadline Nav2 production
dưới AI load. Missing/stale transition đã quan sát, không giả sensor để đạt READY.

## Recorded preprocessing — OFFLINE_RECORDED

40rawscans từ bag thật đã lưu, đọc file không publish.720beams360°/.05..16m;
recorded TF yaw0. Preprocess+geometry p50/p95/p99 **.198/.231/.516ms**;
wall.759s, parentRSS39.105MiB, models0, ground_truth=false.
Evidence `recorded_sensor_compatibility.json`; [artifact report](HYBRID_AI_ARTIFACT_VERIFICATION.md)
ghi bag/SHA/schema. Đây không phải end-to-end learned inference hoặc chất lượng
tránh vật cản. Baseline geometric calculation không được gọi là Deep Learning.

## Coverage và giới hạn

PASS: unit/negative regression, actual isolated ROS integration, invalid/missing
sensor fallback, output withholding, model checksum/schema/load fail, crash/
timeout recovery, queue bound, no-command-publication, browser desktop/mobile,
Python syntax, colcon. Final suite116PASS/12.73s, build4.49s sau cải thiện regression; logs cũ
116PASS/12.20s/build3.47s vẫn giữ. Benchmark và UI implementation không đổi.

NOT_TESTED/BLOCKED: cold/warm inference một real pretrained artifact; real-model
sensor-to-result latency; long-run RSS leak/adversarial soak; sustained thermal
load; real model accuracy/recall/risk calibration; ≥3 independent sensor sessions
với physical ground truth; current mounting/intensity domain compatibility;
Nav2 jitter/deadline dưới AI load; physical robot navigation/avoidance.

Post-reboot kiểm readonly runtime/safety/checksums và tái kiểm suite/build sau
sửa fixture regression (không đổi module inference/supervisor/UI). Không lặp
benchmark/browser hoặc oldrobot tests khi implementation không đổi. Benchmark artifacts có provenance độc lập; không trộn fixture
metrics với pretrained performance. Production costmap/DWB/STOP/watchdog giữ nguyên.
