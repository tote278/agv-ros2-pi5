# TOTET AI V1 — offline research

Module độc lập, không thay production ROS/Nav2/firmware/Web. Không chạy shadow
node trên robot khi chưa được duyệt. Simulation không chứng minh an toàn thật.

## Khởi tạo

```bash
cd /home/nhomtote/robot_ws
python3 -m venv ai_research/.venv
ai_research/.venv/bin/pip install -r ai_research/requirements.txt
```

Huấn luyện chính thức do **totet** tự chọn và bắt đầu; Codex chỉ smoke kỹ thuật.
Không dùng model nghiên cứu thay Ultrasonic Guard hoặc Nav2. Không tự ARM/Goal.

## Training Dashboard

Từ thư mục chứa `ai_research/`, Python3.12:

```bash
ai_research/.venv/bin/python -m ai_research.dashboard
```

Mở **http://127.0.0.1:8785**. Dashboard độc lập, không phải Web robot8765.
Chỉ bind localhost, không tạo service/autostart; không tự train khi mở/refresh.
Chọn DL/RL → dataset → cấu hình → tick xác nhận → TRAIN → xác nhận lần nữa.
Một worker duy nhất. PAUSE lưu checkpoint rồi xác nhận PAUSED; RESUME tiếp tục;
STOP lưu checkpoint và kết thúc worker; Resume sau STOP tạo phiên mới liên kết
checkpoint cũ. Không báo STOPPED chỉ vì đã gửi yêu cầu. Đóng tab không tự hủy
training; Ctrl+C server yêu cầu worker STOP. Không đóng nguồn PC giữa lúc ghi.

Loss/accuracy/reward/progress lấy từ worker, không số liệu giả. Accuracy DL là
accuracy theo nhãn dataset, không phải khả năng bảo vệ robot; RL không có
accuracy. SceneRL luôn gắn SIMULATION ONLY. Model TECHNICAL_SMOKE không phải
phiên bạn train. Bảng phiên bản hiển thị source,author,purpose,datasetSHA,
precision/recall,PPO/baseline,latency; chỉ so sánh cùng data/protocol.

## Dùng trên PC/laptop

Sao chép thư mục `ai_research` vào thư mục làm việc trên PC, **không sao chép
`.venv` aarch64 sang PC**. Giữ source và dataset/model cần dùng, tạo venv mới.
Linux/WSL/macOS dùng lệnh cài đầu README; Windows:

Gói source bàn giao: `TOTET_AI_V1_SOURCE_20261012.tar.gz` (không chứavenv,
dataset/weights/logs). TrênPCLinux/WSL, lấy vàgiải nén:

```bash
scp nhomtote@tote-pi.local:/home/nhomtote/robot_ws/ai_research/TOTET_AI_V1_SOURCE_20261012.tar.gz .
tar -xzf TOTET_AI_V1_SOURCE_20261012.tar.gz
python3 -m venv ai_research/.venv
ai_research/.venv/bin/python -m pip install -r ai_research/requirements.txt
ai_research/.venv/bin/python -m ai_research.dashboard
```

Các lệnh này chạytrênPC đểTRAIN nằmtrênPC. Dataset thật có thểcopyNPZ riêng
rồi nạptừDashboard; datasethiệncó1session vẫnkhóa supervisedsplit.

WindowsPowerShell:

```powershell
py -3.12 -m venv ai_research\.venv
ai_research\.venv\Scripts\python.exe -m pip install -r ai_research\requirements.txt
ai_research\.venv\Scripts\python.exe -m ai_research.dashboard
```

V1 dùng CPU1thread trên PC/laptop; GPU training chưa triển khai/kiểm thử.
Trên x86 Linux/Windows có thể cài TorchCPU trước để tránh kéo CUDA không cần:
`python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu`.
requirements.lock.txt là môi trường Pi đã kiểm thử; không mặc định mọi wheel
lock này có trên mọi OS. Windows/macOSPC: NOT_TESTED thực tế.

Nếu chỉ muốn xem Dashboard đang mở trên Pi qua PC, không cần mở port LAN:

```bash
ssh -N -L 8785:127.0.0.1:8785 nhomtote@tote-pi.local
```

Sau đó mởlocalhost8785trênPC. TRAIN ở Dashboard này vẫn chạy trên Pi;
khuyến nghị dùng Dashboard trên PC cho training dài, không dùng tunnel để nhầm
là trainingPC. Không có kết nối tới ROS/robot trong workertraining.

## Dataset thật → chuẩn hóa → split

```bash
python -m ai_research.data --workspace /path/to/TOTET/bags \
  --output ai_research/runs/my_data_v1/dataset --max-scans 10000
```

Reader MCAP/DB3 cómetadata quaRosbags; MCAPstandalone quaMCAPreaderCRC+CDR.
Không mởserial, không ROSnode. Audit ghi SHA,timestamp,topic/count,frame,
extrinsic từTFstatic trong **bản ghi**, skew/coverage,scancontextodom/gyro.
Không ép laser yawπ hôm nay vào bag cũ yaw0. Legacy sonar thiếu measurementage
không được dùng làm nhãn hoặc dữ liệu fusion tin cậy. Ngày10/12 commissioning
không tự làm các bag sonar-1 trướcflash trở thành VALID.

NPZ chứa `x:[N,2,144]` (range/4m + validcoverage), `y:[N,12]` với0/1/-1,
`sessions:[N]` vàsource. Góc body[-π,π),12sector30°. NaN/inf/0/-1/timeout
không thành CLEAR; thiếucoverage thànhUNKNOWN. Nhãn tự sinh r<.35m là
**WEAK_GEOMETRIC_LABEL**, không groundtruth va chạm hoặc ngưỡng safetyproduction.
Split theo phiên, seedcố định; cần≥3phiên độc lập. Mộtbag không được chia frame
để giảtrain/validation/test. Dashboardkhóa datasetthiếuphiên; NPZ khôngpickle,
upload≤64MiB,giải nén≤512MiB, khôngghi đè/thoát đườngdẫn.

## Model, checkpoint và export

DL: CNN1Dnhẹ,maskUNKNOWN trongloss,validation chọnthresholdF2,test không tune.
RL: Gym/PPO differentialdrive .034/.218m,v[-.08,.10],w±.30; footprint.14×.26m,
collisionOBB/substeps,corridor/clutter/lowobstacle,rewardprogress/collision/spin/
smoothness. Sonarmount/FOV là giả định mô phỏng, không phải commissioning thật.
BenchmarkPPO vàreactivegoal/obstaclerepulsion cùngseeds; baseline **không phải Nav2**.

Mỗi phiên nằm `runs/TIMESTAMP_TOTET-DL-V1` hoặc`TOTET-RL-V1`: weights,metrics,
checkpoint,manifestversion/SHA/seed/source/purpose/config/sourcehash.
ModelCNN/actorPPO xuấtONNX17, parity vàCPUbenchmark; exportFAIL đượcghi thật.
Chọn BUNDLE để tải đủ model+manifest+metrics/checkpoints có checksum sang Pi.
Không tincheckpointTorch/pickle từnguồn lạ; chỉresumebản của bạn.

ResumeDL từcheckpoint khôi phục optimizer/model, bắtđầu lại epoch đang dở;
không bitwisebatchresume. PPO giữpolicy/optimizer/timestep,resetenv/partialrollout;
không bitwisecontinuation. Pause trong worker giữstateRAM đầy đủ. Giới hạn
thời gian là **cooperative tại batch/callback**, không hardrealtimekill/abortexport.
DashboardResume giữ mục tiêuepochs/timesteps ban đầu, không tự cộng lại toàn
budget; PPO có thể làm tròn tớirollout kế tiếp và báoactualtimesteps thật.
CLI`--epochs`/`--steps` khiresume làbudget bổ sung dooperator tựchọn.

CLI dooperator tự chạy nếu muốn:

```bash
python -m ai_research.dl --dataset PATH.npz --epochs 30 --seed 42
python -m ai_research.dl --dataset PATH.npz --epochs 10 --seed 42 --resume CHECKPOINT.pt
python -m ai_research.rl --steps 100000 --seed 42 --episodes 30
python -m ai_research.rl --steps 10000 --seed 42 --resume model.zip
```

CLI không tự chạy; Dashboard hỗ trợ control và cấu hình thời gian. Codex không
chạy các lệnh huấn luyện chính thức này trong lượt triển khai.

## Offline inference và shadow

```bash
python -m ai_research.inference --model-run MODEL_RUN \
  --dataset DATASET.npz --output NEW_REPLAY.json
```

Risk/sector/confidence từmodelthật; confidenceentropy **uncalibrated**, không
probabilityan toàn. Mấtframe/scan/cũ>.5s/coveragekhôngđủ →UNKNOWN/null. Replay
khôngROS vàkhônglệnhđiềukhiển. ROSshadow.py chỉ chuẩn bị, **chưa triển khai**;
chỉsubscribeScan/TF vàpublishString`/ai/totet/risk`. Cầnoperator cho phép riêng
vàflag`--operator-approved-shadow` để tạo node; khôngcmd_vel/Goal/ARM/service.
PPOactor chỉ đượcexport/nghiêncứu môphỏng, không nối vàođộngcơ.

## Kiểm thử / hiện trạng

```bash
python -m pytest ai_research/tests -q
python -m ai_research.run_smoke
```

Smoke cốđịnh36mẫuSIM/1epochDL, PPOstop/resume64steps/2episode×20steps, không
modelchínhthức. BrowsertestsCDP cầnChromium/websockets; trênPi dùng environment
test đã có, không thêm dependency đó vào trainingruntime. Xem checkpoint/evaluation
cho số liệu thật và phầnNOT_TESTED; không cần chạy lại testPASS khi khôngđổi source.

## Tham chiếu triển khai

[PyTorch2.8 CPU packages](https://pytorch.org/get-started/previous-versions/#v280),
[PyTorch2.8 ONNX](https://docs.pytorch.org/docs/2.8/onnx.html),
[Gymnasium customEnv](https://gymnasium.farama.org/introduction/create_custom_env/),
[Rosbags reader](https://ternaris.gitlab.io/rosbags/topics/highlevel.html).
Không thay ROSarchitecture,Nav2,firmware,Web8765,ultrasonicguard hoặcARM.

## Hybrid shadow checkpoint — 2026-10-14

Pipeline/train/model V1 giữ nguyên; operator vẫn tự TRAIN chính thức. Package
độc lập `../src/totet_hybrid_ai` có software adapters/ROS diagnostics/GET-only
dashboard8787/tools,106tests/build/browser PASS; không train/modelpromotion.
DL/RLmodelBLOCKED,constantONNXfixtures chỉ SYNTHETIC_TEST_ONLY;khôngquality hoặc
physicalavoidancePASS. ProductionWeb8765/TrainingDashboard8785 khôngđổi.
Chi tiết `../HYBRID_AI_IMPLEMENTATION_REPORT.md` và `../HYBRID_AI_OPERATOR_GUIDE.md`.

## Phase 2 — 15/10/2026 UTC+7

Hybrid package riêng đã qua independent audit và hardening:116testsPASS/build/browserPASS.
DL/RL pretrained vẫn BLOCKED;15nhóm nghiên cứu,0acceptedweights/manifest, không train
hoặc promote V2.2/V2.3 smoke. V1 training vẫn do operator, weaklabels không groundtruth.
Chi tiết mới: [Phase2 audit](/home/nhomtote/robot_ws/HYBRID_AI_PHASE2_AUDIT.md) và
[model research](/home/nhomtote/robot_ws/HYBRID_AI_PRETRAINED_MODEL_RESEARCH.md).
Production giữ nguyên; sensor publishers0/ARMfalse, live sensor gate chưa duyệt.


## Offline PPO evaluation review — 15/10/2026

`python3 -m ai_research.rl_offline --write-protocol /tmp/totet_protocol_new.json`
exports a proposed frozen700-pair plan; groups are not verified originalV2.3.
Analyze genuine records with `--input FILE --artifacts-root DIR --output NEW_FILE`.
No model loading/training/ROS/control. Need actualV2.3 source/manifest/splits first.
Current checkpoint: docs/TOTET_HYBRID_AI_PHASE3_PROGRESS.md (workspace root).

## 25/10 — separate NEW TOTET Navigation AI V1
User explicitly authorized from-scratch training in ../totet_ai_lab/totet_nav_ai_v1 (absolute /home/nhomtote/totet_ai_lab/totet_nav_ai_v1). Old V1/checkpoints unchanged and NOT reused as weights. New4096step boundedpilot,128resume,29tests;0/12success10/12collisionSIM, not robotready. See logs/totet_nav_ai_v1_20261025/CHECKPOINT.md in robot_ws. No production changes or live shadow.
