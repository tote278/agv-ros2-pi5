# TOTET Hybrid AI — artifact verification Phase 2

Ngày15/10/2026 UTC+7. **BLOCKED_PRETRAINED_ARTIFACT_GATE**.
DL_MODEL_BLOCKED / RL_MODEL_BLOCKED giữ nguyên. Không download/deserialize một
checkpoint chưa qua legal/provenance/sensor/task gate để hoàn thành checklist.

## Đã làm và chưa làm

| Hạng mục | Kết quả |
|---|---|
| Original source / repository tree / artifact metadata | Đã lưu vào `logs/hybrid_ai_phase2_20261014/sources/`; URL và SHA của source trong indexes. |
| Pretrained binary tải về Pi | **0** |
| Local pretrained weights SHA256 | **0**; Git blob/HF declared hash là upstream metadata, không local verification. |
| Accepted versioned pretrained manifest | **0**; dl_manifest / rl_manifest vẫn rỗng. |
| Conversion / numerical parity / pretrained CPU inference | **NOT_TESTED** vì không có accepted artifact. |
| Registry/checksum/schema/external tensor/timeout/crash validators | PASS trên fixture TEST_ONLY và negative regressions. |
| Random weights / train / fine-tune / production model replacement | Không thực hiện. |

S3-Net và SemanticCNN có checkpoint files chính thức, nhưng applicability license
weights chưa xác minh riêng và input/task khác TOTET. LegNav có Flax checkpoint
chính thức, thiếu root license. DRL-VO có ZIP chính thức và GPL3 derivative mirror,
nhưng thiếu pedestrian pipeline và dynamics khác. Không model nào vượt toàn gate;
xem [research](HYBRID_AI_PRETRAINED_MODEL_RESEARCH.md) cho URLs/formats/license.

## Contracts TOTET không thay đổi

DL `totet.scan.v1`: float32[1,2,144] range + valid mask, output float32[1,12]
sector scores. Scores chỉ có ý nghĩa risk nếu model/task/calibration chứng minh.
RL `totet.context.v1`: float32[1,296], output SI[linear_m_s, angular_rad_s], limits
+0.10/-0.08m/s, ±0.30rad/s. Normalization/valid flags nằm trong observations.py.
Schema cùng số chiều không chứng minh beam geometry, frames, trained normalization
hoặc dynamics tương đương. Không reshape/rescale pretrained tùy ý để lọt gate.

Nếu legal gate LegNav được giải quyết, đề xuất **schema nghiên cứu riêng chưa
triển khai** `totet.legnav.history.v1`: 216rays×3 contiguousframes648 + goalXYhistory6
+ kinematics5 =659, source-specific output v,w. Giữ hai schemas hiện có. Cần review
thứ tự feature, normalization, action scaling từ pinned source/checkpoint trước
định nghĩa contract cuối. Adapter phải giữ timestamps/frame identity, không ghép
frames bị mất, không coi invalid là free; nếu mô hình không biểu đạt mask thì
withhold khi thiếu coverage, không sửa model để giả compatibility. Angular
resampling/FOV/range clipping và scan height phải có bằng chứng/calibration/parity.
Không đăng ký adapter hoặc manifest giả READY khi các điều kiện này chưa đạt.

## Recorded sensor evidence

Read-only bag40scans (không replay/publisher):
`logs/motion_tests/20261009_173059_forward_rviz_current/20261009_173059_forward_rviz_current_0.mcap`.
SHA256 `c85b37c4d9c37bd769d86fc074c622677fc9569072b4f1dbd677e4252d3c9e3c`.
720beams, FOV≈360°, increment.008738784rad, range.05..16m, frame laser.
First scan intensity720finite,642nonzero,0..57. Không suy Hokuyo calibration từ
có intensity array. Transform yaw0 lấy từ TF ghi cùng bag, không áp yaw hiện tại
π vào lịch sử. Provenance **OFFLINE_RECORDED**, ground_truth=false, models_used=0.
Chi tiết `recorded_sensor_compatibility.json`; mounting/calibration review chưa đạt.

Live domain7 hiện sensor publishers0. Không tự start sensor/Bridge/Nav2; không
giả pedestrian velocity/subgoal/ground truth. SYNTHETIC_TEST_ONLY, OFFLINE_RECORDED
và LIVE ROS phải luôn tách biệt.

## Kế hoạch sandbox converter khi có artifact đủ điều kiện

Chỉ là kế hoạch, **chưa thực thi**, không cài Torch/JAX mới hoặc deserialize pickle
trên Pi. Chạy WSL/máy nghiên cứu riêng, container non-root/pinned image, network
disabled sau tải verified inputs, read-only checkpoint/source, writable temp riêng,
CPU/RAM/pids/time limits, không ROS graph, serial, device, credentials hay host
workspace mounts. Kiểm ZIP entries/size/path traversal tĩnh trước mọi loader.
Restricted weights-only loader nếu format hỗ trợ; không import untrusted converter
trên production. Việc cài/export khác kiến trúc phải có provenance toolchain.

Sau review loader/network: export self-contained ONNX, kiểm external tensors và
operators, I/O names/types/shapes, finite output. Dùng valid recorded/specified
input schema kiểm source-vs-ONNX parity theo từng feature/output và temporal state,
document tolerances; deterministic actions, stochastic detector phải có protocol
riêng. Không dùng camera hoặc fake pedestrian states để đạt parity.

Chỉ chuyển verified ONNX + SHA256 + immutable license/provenance/review records về
Pi quarantine; kiểm lại SHA tại load, bounded size, model-specific input/output
validators. Benchmark cold/warm load, RSS/CPU, latency/IPC/timestamp age, crash,
timeout/recovery dưới 768MiB worker budget trước versioned registry. Fail gate thì
giữ BLOCKED; không route RL action hoặc modify DWB/costmap.
