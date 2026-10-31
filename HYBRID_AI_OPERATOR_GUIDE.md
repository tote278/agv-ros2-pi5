# TOTET Hybrid AI — operator guide

Pi 5/Jazzy. Đây là observer, không khởi động sensor/Nav2/Bridge, không điều khiển.
Software kiểm thử hoàn tất; modelDL/RL BLOCKED. MotorOFF/ARMfalse trong phép thử.

## Build và kiểm môi trường

```bash
cd /home/nhomtote/robot_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select totet_hybrid_ai
source install/setup.bash
source src/totet_hybrid_ai/scripts/env.sh
python3 -m totet_hybrid_ai.tools preflight
```

env.sh tái dùng NumPy2.5.4/ONNX1.19/ORT1.23.1 từ ai_research/.venv và installed
ROSdeps hệ thống; không cài dependency mới. Không dùng env này để train/model
production khác. software_ready khác ready_shadow; thiếu models vẫn chạy observer,
không có publisher→WAITING_FOR_SENSORS. ORT GPUdiscoverywarning không đổi CPUprovider.

## Start / stop chính xác owner

```bash
source agv_env.sh
./src/totet_hybrid_ai/scripts/start_shadow.sh --duration 30 --log /tmp/totet-hybrid-shadow.log
python3 -m totet_hybrid_ai.tools health
./src/totet_hybrid_ai/scripts/stop_shadow.sh
```

Duration1..300s, default30; tự dừng sau thời hạn. Owner record dưới
~/.cache/totet-hybrid-ai/owner.json; không đổi/xóa/tạo record giả. Stop không kill
process khác khi owner không khớp. Không chạy observer thứ hai. Chưa autostart;
service template .disabled không install/enable. Fullrobotstartup vẫn dooperator.

Dashboard thực đã chạy: http://127.0.0.1:8787/ và GET /api/status.
Hiện đã stop sau bounded validation; phải startobserver để xem. Remote máyPC:
`ssh -L 8787:127.0.0.1:8787 nhomtote@tote-pi.local`, rồi mởlocalhost8787 trênPC.
8785 là Training Dashboard riêng,8765robotWeb giữ nguyên; không bind0.0.0.0.
LIVE nghĩa nguồn ROS hiện hành, không nghĩa robot/modelREADY. SYNTHETIC_TEST_ONLY
là fixture; OFFLINE_RECORDED là replay cách ly; OFFLINE là mất/hết hạn snapshot.

Launch một node trên graph cách ly (đã test), không productionfixture:

```bash
source src/totet_hybrid_ai/scripts/env.sh
export ROS_DOMAIN_ID=181 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
unset CYCLONEDDS_URI ROS_LOCALHOST_ONLY
ros2 launch totet_hybrid_ai shadow.launch.py dashboard_port:=0 run_duration_sec:=1.0
```

Live launch chỉ dùng namespace /ai, không có node production khác. Consoleentry
phải dùng env.sh để có AI/ROSdeps. Directmanual run có thể dùng
`python3 -m totet_hybrid_ai.node --ros-args -p run_duration_sec:=30.0`;
Ctrl-C/SIGTERM dọn dashboard/worker. Wrapperstart/stop có ownership tốt hơnmanual.

## Offline tests / benchmark

```bash
source src/totet_hybrid_ai/scripts/env.sh
export ROS_DOMAIN_ID=181 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset CYCLONEDDS_URI ROS_LOCALHOST_ONLY
python3 -m pytest -q src/totet_hybrid_ai/test
python3 src/totet_hybrid_ai/test/browser_dashboard.py
python3 -m totet_hybrid_ai.tools benchmark --output /tmp/hybrid-benchmark.json
```

106tests chỉ package mới; không chạy lại oldPASS ultrasonics/calibration.
Browser dùng Chromeheadless ARM64 đã có; syntheticfixture only,khôngROS/training.
Benchmark constantfixtures tự xóa; khôngweightsngẫu nhiên/quality/navclaim.

## Model và tích hợp tiếp

Giữ dl_manifest/rl_manifest rỗng tới khi HYBRID_AI_MODEL_COMPATIBILITY.md đủgate.
Có artifact đãreview thì ROSparams nhận đường dẫn manifest; live loader không
cho TEST_ONLY. Không sửa provenance/reviewflags để épweightskhôngtươngthíchPASS.
READY_SHADOW chỉ giám sát; chưa route bất cứ output nào vào Nav2/Bridge.
Cần weights/license/schema +parity/realPi latency,bag≥3sessions/groundtruth,
validTF/mounting và fresh stampedNav2 proposal. Motion/deployment cầnduyệt riêng.
Rollbackshadow: stop exactowner; khôngxóa workspace/models/history hoặcrestore
production. Evidence/backup/diff/checkpoints trong logs/hybrid_ai_20261014/.

## Cập nhật Phase 2 — 15/10/2026 UTC+7

Số106tests và runtime/PID phía trên là snapshot Phase1. Package đã harden sau
independent audit7findings;116PASS/build/browserPASS,5modules+10regressions mới.
DL/RL pretrained vẫn BLOCKED,0acceptedartifact; production không đổi.
Xem [Phase2 audit](HYBRID_AI_PHASE2_AUDIT.md), [artifact gate](HYBRID_AI_ARTIFACT_VERIFICATION.md)
và [bàn giao/commands](HYBRID_AI_PHASE2_NEXT_STEPS.md). Dashboard8787 hiệnSTOPPED.
