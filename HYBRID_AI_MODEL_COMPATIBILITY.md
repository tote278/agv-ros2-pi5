# TOTET Hybrid AI — kiểm định model

2026-10-14. DL_MODEL_BLOCKED / RL_MODEL_BLOCKED. Không có pretrained artifact
được chấp nhận vào registry live; không train/khởi tạo random weights.

## Nguồn chính thức đã kiểm tra

| Model | Nguồn / license code | Schema / task | Quyết định TOTET |
|---|---|---|---|
| DROW3 / DR-SPAAM | [RWTHVision repo](https://github.com/RWTHVision/2D_lidar_person_detection), GPL-3.0; README liên kết [model zoo chính thức](https://drive.google.com/drive/folders/1Wl2nC8lJ6s9NI1xtWwmxeAUnuxDiiM4W) | Scan N tia + FOV, trả tọa độ người M×2/scores/instance mask; LiDAR ankle/knee | Có thể nghiên cứu person detection; không phải risk12. Chưa weights checksum/license riêng, ONNXexport/ARM64/Pi latency hoặc xác nhận sensor/domain. Không tích hợp |
| DRL-VO | [TempleRAIL repo](https://github.com/TempleRAIL/drl_vo_nav), GPL-3.0 code | Lịch sử LiDAR + động học pedestrian + subgoal. Deploy README chỉ model drl_vo.zip, bounds .5m/s/.7rad/s | Input/runtime/action khác TOTET; chưa pedestrian evidence/schema/licenseweights/ONNXARM64/latency. Không coi tương thích |
| Historical PPO V2.2/V2.3 / AI V1 smoke | Local research/history | Chưa đủ review/evaluation | Loader từ chối historical policy/TECHNICAL_SMOKE/TEST_ONLY trên live |

Code license không chứng minh license của file weights. Chỉ duyệt nguồn/task
qua repository, không tải hoặc deserialize checkpoint PyTorch/PPO. Số FPS
GPU trong tài liệu DROW không đại diện Raspberry Pi 5 CPU. Không camera/YOLO/Hailo.

## Contract hiện hành

DL: float32[1,2,144], range/4m + mask0/1, missing range0; output float32[1,12]
sector scores[0,1], không calibrated collision probability. required scan.
RL: float32[1,296], scan/mask288 + vx/.10,wz/.30,goalXY/4m,sonar3/4m,gyroZ/.30;
output float32[1,2] SI linear/angular, -.08..+.10 m/s / ±.30 rad/s.
Input auxiliary phải finite/in-range, đầy đủ/fresh/synchronized cùng scan;
không clipping để giấu lệch schema. required scan/odom/imu/plan/sonar3.

Manifest version1,kind dl|rl,framework onnx,artifact basename .onnx≤32MiB,
SHA256,code license,weights license,name/version/source HTTPS,input/output names,
observation/output schemas,normalization,required_sensors,compatibility_reviewed,
provenance PRETRAINED_VERIFIED hoặc OPERATOR_REVIEWED_RESEARCH; RL còn phải có
sensor_mounting_verified. Equal shape không chứng minh physical compatibility.
External ONNX tensors bị từ chối; worker rehash trước load; CPUExecutionProvider,
1intra/1inter thread, startup/warmup/output schema kiểm tra và timeout hữu hạn.
TEST_ONLY được phép chỉ qua offline engine/benchmark, không qua ROSlive loader.

## Cần để mở model gate

1. Chốt nhiệm vụ và weights chính thức/version/hash/license riêng.
2. Kiểm input/output, preprocessing, LiDAR FOV/range/height/frame/invalid masks,
   gyro/odom/sonar geometry, subgoal normalization và action SI.
3. Artifact ONNX tự chứa, deterministic CPU ARM64; golden parity với nguồn,
   real load/latency/RAM/deadline/failure benchmark trên Pi.
4. Bag riêng ≥3 sessions/groundtruth độc lập; weaklabels không groundtruth.
5. Operator review deployment riêng. Shadow READY không cấp quyền motion.

## Cập nhật Phase 2 — 15/10/2026 UTC+7

Số106tests và runtime/PID phía trên là snapshot Phase1. Package đã harden sau
independent audit7findings;116PASS/build/browserPASS,5modules+10regressions mới.
DL/RL pretrained vẫn BLOCKED,0acceptedartifact; production không đổi.
Xem [Phase2 audit](HYBRID_AI_PHASE2_AUDIT.md), [artifact gate](HYBRID_AI_ARTIFACT_VERIFICATION.md)
và [bàn giao/commands](HYBRID_AI_PHASE2_NEXT_STEPS.md). Dashboard8787 hiệnSTOPPED.
