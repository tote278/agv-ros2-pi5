# TOTET Hybrid AI — nghiên cứu pretrained Phase 2

Ngày15/10/2026 UTC+7. Khảo sát **15 nhóm ứng viên**, dùng repositories, source,
paper và model metadata gốc. Kết quả: **0 DIRECTLY_COMPATIBLE; chưa có DL hoặc RL
pretrained được chấp nhận cho TOTET**. Không phải lỗi package, không train thay thế.

Nguồn và JSON đầy đủ: `logs/hybrid_ai_phase2_20261014/model_research_agent_report.json`,
`sources/agent_fetch_index*.json`, repository trees, READMEs và model cards.
Các index ghi URL/source SHA. Metadata và source được tải; checkpoint binaries
chưa tải hoặc deserialize. Git blob SHA1, tree commit và HF LFS hash chỉ là
metadata upstream; không gọi chúng là SHA256 weights đã kiểm trên disk.

## Gate và phân loại

A DIRECTLY_COMPATIBLE: đủ source, license weights, physical/task/schema/runtime
gate. B ADAPTER_REQUIRED_WITH_EVIDENCE: có bằng chứng cho adapter cụ thể nhưng
chưa bằng chứng deployment. C RESEARCH_ONLY: nghiên cứu, thiếu pipeline/tác vụ.
D INCOMPATIBLE: sensor/action/dynamics trái phạm vi. E LICENSE_OR_WEIGHTS_UNVERIFIED:
chưa chứng minh license hoặc artifact provenance. Khi legal gate còn mở, cột chính
là E; technical fit B/C chỉ có điều kiện, không coi là model đã được duyệt.

License source và applicability đối với checkpoint được xét riêng. Không tìm thấy
điều khoản weights riêng **không chứng minh weights bất hợp pháp hoặc không có
license**; ở đây chỉ ghi mức bằng chứng chưa đủ. Repository-wide MIT/GPL có thể áp
dụng, nhưng chưa xác minh phạm vi cấp phép checkpoint và dữ liệu huấn luyện.

## Kết quả

| Model / nguồn gốc | Nhóm | Code / weights license | Contract và blocker chính |
|---|---|---|---|
| [DROW3 / DR-SPAAM](https://github.com/RWTHVision/2D_lidar_person_detection) | E; technical C | GPL3 code; checkpoint terms/hash chưa xác minh | Cutout CNN / attention temporal; scan angles/FOV/stride → M×2 vị trí người, confidence/mask. Không phải 12 risk sectors. Sensor height/domain chưa xác minh. |
| [S3-Net](https://github.com/TempleRAIL/s3_net) | E; technical C | MIT repository; weights applicability chưa xác minh riêng | 1081 rays, 270°, Hokuyo range/intensity/incidence → 10 semantic classes/ray. Stochastic VAE, không deterministic risk head. |
| [SemanticCNN Navigation](https://github.com/TempleRAIL/semantic_cnn_nav) | E; technical B có điều kiện | MIT repository; checkpoint grant chưa xác minh riêng | 80×80 scan/semantic maps, 10-frame history, subgoal XY → v,w. Supervised velocity regression, **không phải RL**; phụ thuộc S3 và intensity calibration. |
| [DRL-VO chính thức](https://github.com/TempleRAIL/drl_vo_nav) | E; technical C | GPL3 source; original checkpoint applicability/hash chưa xác minh | PPO cần scan history, pedestrian positions/velocities, subgoal; thiếu pedestrian pipeline. Dynamics .5 m/s/.7 rad/s khác TOTET. |
| [ROSNavRL ros2](https://github.com/Arena-Rosnav/rosnav-rl/tree/ros2) | E; technical B cho agent cụ thể sau review | [LICENSE thực Apache2](https://github.com/Arena-Rosnav/rosnav-rl/blob/ros2/rosnav_rl/LICENSE.md), README nói MIT: mâu thuẫn | Framework SB3/configurable observations và v,w; không tìm được checkpoint cụ thể đủ gate. Example/random agent không là pretrained. |
| [NavRep ETHZ](https://github.com/ethz-asl/navrep) | D | MIT code; checkpoint terms chưa xác minh riêng | 1080 rays360° + robot-frame goal/velocity5 → **vx,vy**, rotation0. Holonomic, không phải v,w dù cùng output2. |
| [GenSafeNav](https://github.com/tasl-lab/GenSafeNav) / [ROS2](https://github.com/tasl-lab/GenSafeNav-ROS2) | D cho pretrained config đã xem | Training MIT, ROS2 GPL3; weights applicability chưa xác minh | SRNN/PPO-Lagrangian, GST/uncertainty; default20 humans,5 future steps, holonomic. Có lidar config không chứng minh policy scan-only. |
| [CrowdSurfer](https://github.com/Smart-Wheelchair-RRC/CrowdSurfer) | E; technical C | Root license không thấy; weights terms chưa xác minh | VQVAE/PixelCNN + sampling optimizer, output trajectory. JAX/CUDA dependencies, whole-planner CPU cost chưa biết. |
| [LegNav-Sim CALF](https://github.com/otr-ebla/LegNav-Sim) | E; technical B có điều kiện | Root LICENSE không thấy, GitHub license=None; nested JHSFM Apache2 không cấp phép parent | 216 rays360°/12m ×3frames + goal history6 + kinematics5 =659; JAX/Flax PPO/SAC/TQC → v,w. Có TB4 ROS2 source nhưng mounting/history/invalid semantics/dynamics chưa đạt gate. |
| [Sourav PPO-LiDAR](https://github.com/Sourav29-2/ppo-lidar-navigation-) | E; technical B cho simulation review | MIT badge trỏ LICENSE không có trong tree | MLP50→2:36 sectors+waypoint2+velocity2+path10. Trained bounds chưa xác minh; chỉ simulation evidence, không dùng tỷ lệ thành công tác giả làm kết quả TOTET. |
| [ETHZ Reinforced Imitation](https://github.com/ethz-asl/rl-navigation) | E; technical C | BSD3 source; historical checkpoint provenance/terms chưa xác minh | Legacy Python2.7/ROS Indigo-Kinetic/TensorFlow, pickle `.p`; exact input/action và export chưa review đủ. |
| [NTNU ARL rl_nav](https://github.com/ntnu-arl/rl_nav) | D | BSD3 source; weights terms chưa xác minh | 3D cloud inverse-depth16×20+state17=337, PPO/GRU→accelXYZ/yawrate4. UAV khác robot2D; không giả elevation từ C1. |
| [SRU deployment](https://github.com/leggedrobotics/sru-robot-deployment/tree/main/rl_nav_controller) | D | MIT source; weight-specific terms chưa xác minh | ONNX có sẵn nhưng cần depth-camera latent2560+state16, output3. Camera ngoài phạm vi. |
| [Arena NavRep mirror](https://huggingface.co/arena-rosnav/navrep) | E; technical C | Không model card/license mirror | NPZ derivative, source/checkpoint linkage chưa chứng minh; không suy contract từ tên. |
| [Arena SONIC mirror](https://huggingface.co/arena-rosnav/sonic) | E; technical C | Không model card/license | Policy/GST files, observation/dynamics và nguồn gốc chưa đủ. Không nhầm với project humanoid cùng tên. |

## Artifact URL và format đã xác minh bằng metadata

- DROW/DR-SPAAM: [official model zoo](https://drive.google.com/drive/folders/1Wl2nC8lJ6s9NI1xtWwmxeAUnuxDiiM4W), `.pth`; URL checkpoint cụ thể/hash/license chưa hoàn tất.
- S3-Net: [official checkpoint](https://github.com/TempleRAIL/s3_net/blob/main/model/s3_net_model.pth), 741507 bytes, PyTorch; Git blob `37b2748a03e941e8a301bb03f32f98f1d50b0315`.
- SemanticCNN: [official checkpoint](https://github.com/TempleRAIL/semantic_cnn_nav/blob/main/training/model/semantic_cnn_model.pth), 28985757 bytes, PyTorch; blob `ce626758fdd165906793ea183e5cd3e6b2271705`.
- DRL-VO: [official PPO archive](https://github.com/TempleRAIL/drl_vo_nav/blob/main/drl_vo/src/model/drl_vo.zip), 32136972 bytes, blob `4d932390a9d48cfa959de83d92303beeb3b4289d`. Framework/version và serialization trong ZIP cần audit trước converter.
- LegNav: official repo tree ghi `ppo_legs_best.msgpack`2929589 bytes, SAC5931962/TQC9345022, Flax serialization; tree `b37fde6805c4718c9ebc241d8ca930085179c6f3`. Checkpoint path đầy đủ nằm trong saved tree, không dự đoán URL.
- CrowdSurfer: [official Drive](https://drive.google.com/drive/folders/1HSRrbuwwNk9_C1WKN9qnStjemFLukO8s); mirror BIN chưa license/provenance parity.

Arena DRL-VO derivative có model card GPL3 tại pinned commit
`91448d725a4835776f5487ad90e65a0fd160b082` và
[download URL](https://huggingface.co/arena-rosnav-shared/drlvo/resolve/91448d725a4835776f5487ad90e65a0fd160b082/drl_vo.zip).
HF khai SHA256 `78a6bc9918b092e2bd26782664248d9ce06a5498e7cd086260dbfe6548f99645`;
**chưa tải và chưa tính hash local**. Đây là derivative, không thay bằng chứng
license/provenance original TempleRAIL, và vẫn thiếu pedestrian pipeline trên TOTET.

## Ba ứng viên cần hiểu rõ trước adapter

S3-Net dùng range mean/std4.518406/8.2914915, intensity3081.8167/1529.4413,
incidence.5959513/.4783924. Latent270; `rsample` còn hoạt động khi eval, demo32
samples majority vote. Không bỏ sampling rồi gọi numerical parity. TOTET bag có
intensity nhưng first scan0..57 không chứng minh tương đương Hokuyo calibration.
[Model](https://github.com/TempleRAIL/s3_net/blob/main/scripts/model.py) và
[preprocessing](https://github.com/TempleRAIL/s3_net/blob/main/scripts/decode_demo.py).

SemanticCNN ResNet bottleneck[2,1,1] dùng hai map scan/semantic80×80 và subgoal
normalization.30655652/.5378557. Training1081 crop[180:-180] khác deployment
POINTS1080→720; semantic_avg assignment cần review. Close-obstacle branch .7rad/s
vượt TOTET. Cắt/clamp output không tái tạo trained dynamics. [Deployment source](https://github.com/TempleRAIL/semantic_cnn_nav/blob/main/ros_deployment_ws/src/semantic_cnn_nav/semantic_cnn/src/semantic_cnn_nav_inference.py).

LegNav là ứng viên nghiên cứu scan2D/diffdrive đáng tiếp tục, nhưng không có legal
gate. Sensor ankle-height10–20cm, history3frames, goal/kinematics659 phải được
chứng minh đúng source; invalid/<.16m→12m của upstream **không được sao chép thành
missing-is-free**. Action bounds/scaling chưa audit đủ. ROS2 Turtlebot4 deployment
là bằng chứng của upstream, chưa là kết quả Pi/TOTET. [Source](https://github.com/otr-ebla/LegNav-Sim/blob/master/legnav/deployment/AAreal_tb4.py).

## ARM64, Python3.12 và inference

ORT CPU trên Pi đã chạy TEST_ONLY ONNX; điều đó không xác minh Torch/Flax legacy
checkpoint hoặc chuyển đổi network của các ứng viên. Không candidate nào có
numerical parity, full preprocessing parity, real-artifact latency/memory trên Pi
trong phiên này. GPU FPS tác giả không được dùng để ước lượng Pi CPU. Chưa đủ dữ
liệu để đưa con số latency real model; cần artifact hợp pháp và sandbox converter.

Không dùng weights ngẫu nhiên, V2.2/V2.3 tự train, camera, YOLO, Hailo hoặc train
PPO trên Pi. Các schemas cũ `totet.scan.v1` và `totet.context.v1` chưa có pretrained
matching; xem [artifact verification](HYBRID_AI_ARTIFACT_VERIFICATION.md).
