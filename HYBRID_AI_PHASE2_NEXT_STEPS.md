# TOTET Hybrid AI — bàn giao Phase 2 và bước tiếp

Ngày15/10/2026 UTC+7. **SOFTWARE_SHADOW_HARDENED**, independent audit có7findings
đã sửa, suite116PASS/build/browserPASS. **DL_MODEL_BLOCKED / RL_MODEL_BLOCKED**;
pretrained binary downloaded=0, accepted manifest=0, pretrained inference NOT_TESTED.

| Chặng | Trạng thái | Điều kiện còn thiếu |
|---|---|---|
| P1 independent audit + fixes | IMPLEMENTED / VERIFIED SOFTWARE | Long-run soak và parent-SIGKILL worker edge chưa nghiệm thu. |
| P2 model discovery | RESEARCH_COMPLETED_WITH_BLOCKERS | 15nhóm, không modelA; cần weight license/provenance và compatible contract. |
| P3 real artifact verification | BLOCKED | Chưa artifact đủ legal/sensor/task gate; không converter/pickle trên Pi. |
| P4 sensor compatibility | PARTIAL OFFLINE EVIDENCE |40recordedscans; current live publishers0; mounting/calibration/history chưa xác minh. |
| P5 benchmark | PASS FIXTURE / ISOLATED ROS | Real pretrained và production Nav2-load chưa thử. |
| P6 pretrained shadow registry | BLOCKED | Không model promotion; schemas cũ và manifest rỗng giữ nguyên. |

## Công việc có ích tiếp theo

1. Ưu tiên lấy bằng chứng cấp phép checkpoint/source LegNav và audit đầy đủ
   kinematics/action/history; hoặc lấy một agent chính thức ROSNavRL kèm trained
   config/license. Không dùng checkpoint chỉ vì cùng v,w hoặc số chiều.
2. Nếu phù hợp, converter trong WSL/sandbox nghiên cứu riêng theo
   [artifact gate](HYBRID_AI_ARTIFACT_VERIFICATION.md); numerical parity trước Pi.
3. Tạo schema model-specific version mới, giữ scan.v1/context.v1. Review frames,
   timestamps, intensity, invalid semantics, goal/heading normalization, dynamics
   và recorded inputs; không chế pedestrian data hoặc fake ground truth.
4. Benchmark ONNX thật trong worker bounded CPU/RAM, tách fixture report; kiểm
   crash/timeout/restart, output validators và sensor-to-result latency.
5. Chỉ sau đầy đủ gate mới registry manifest versioned/SHA/license/provenance,
   offline fixtures hợp lệ, telemetry/dashboard shadow. Vẫn không phát cmd_vel.

## Điều kiện trước live sensor validation

Operator duyệt riêng bước bật **sensor/production stack cần thiết**; Codex chưa
start Bridge/LiDAR/Nav2 và chưa đề nghị motion. Motor power vẫn OFF, ARM=false,
no active goal. Chỉ một Bridge, không mở serial song song; không restart services
để vượt blocker. Kiểm current topic publisher/type/QoS/freshness, scan geometry,
TF timestamp/frame/mounting, odometry và gyro heading; so với trained domain.
Đọc bằng observer, mọi fixture/replay domain181+localhost; LIVE/OFFLINE_RECORDED/
SYNTHETIC_TEST_ONLY phải rõ trên dashboard. Cần ≥3 independent sessions và ground
truth riêng để đánh giá learned risk/avoidance; weak labels không thay ground truth.

AI vào Nav2 còn cần accepted pretrained+calibration+parity, current sensor pipeline,
fresh stamped Nav2 proposal/subgoal, agreement đánh giá bằng dữ liệu thật và Nav2
deadline dưới AI load. **Shadow READY không cấp quyền điều khiển**. DWB/costmap
production không đổi; route RL/critic/controller là task khác cần operator duyệt.

## Build và vận hành observer đã có

```bash
cd /home/nhomtote/robot_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select totet_hybrid_ai
source install/setup.bash
source src/totet_hybrid_ai/scripts/env.sh
python3 -m totet_hybrid_ai.tools preflight
```

Wrapper shadow-only không bật sensors/Bridge/Nav2. Commands để operator dùng khi
cần quan sát bounded; **không được chạy lại trong chặng bàn giao này**:

```bash
source agv_env.sh
./src/totet_hybrid_ai/scripts/start_shadow.sh --duration 30 --log /tmp/totet-hybrid-shadow.log
python3 -m totet_hybrid_ai.tools health
./src/totet_hybrid_ai/scripts/stop_shadow.sh
```

Start/stop kiểm ownership, không kill bằng tên/chùmPID. Không autostart. Dashboard
endpoint `http://127.0.0.1:8787/` **hiện STOPPED, không phải URL đang phục vụ**.
SSH tunnel nếu operator tự chạy observer:
`ssh -L 8787:127.0.0.1:8787 nhomtote@tote-pi.local`.
Training Dashboard8785 và robotWeb8765 riêng; không sửa production Web.

Offline checks chỉ khi source đổi:

```bash
source src/totet_hybrid_ai/scripts/env.sh
export ROS_DOMAIN_ID=181 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
unset CYCLONEDDS_URI ROS_LOCALHOST_ONLY
python3 -m pytest -q src/totet_hybrid_ai/test
python3 -m totet_hybrid_ai.tools benchmark --output /tmp/hybrid-fixture.json
```

Browser script default ghi Phase1folder; để tái kiểm mà giữ evidence cũ, import
module và đặt `OUT` vào **folder mới** trước `main()`. Không chạy script default
đè screenshot lịch sử; Phase2 đã có images/report đúng folder.

## Safety và evidence bàn giao

Read-only post-reboot: API993/OLED985, sensor pubs0, ARMfalse/noGoal, hybrid và8787
stopped. MotorOFF operator-asserted, không đo điện. Boot ngoài Codex14/10 22:53:29UTC; API/OLED start22:55:57UTC; không do task.
14productionSHA giữ nguyên, no command/Goal/ARM/serial/
firmware/STOP/watchdog/DWB/service/autostart/training changes.

Evidence `logs/hybrid_ai_phase2_20261014/`: independent_review.txt, corrected fixture
RED/GREEN (tick_gate_corrected_fixture_*.log), suite_final.log/tests_final.xml
116PASS/12.73s, build_final.log4.49s; các suite/build logs trước vẫn giữ, dashboard_browser.json+PNGs, fixture và ROS
benchmark JSON, recorded_sensor_compatibility.json, runtime_final.json,
production_final.log, source_before.tar.gz và final SHA/diff ledger. Workspace
khôngGit; giữ source/evidence backups, không reset/clean/xóa historical models.

Xem [audit](HYBRID_AI_PHASE2_AUDIT.md), [research](HYBRID_AI_PRETRAINED_MODEL_RESEARCH.md),
[artifact](HYBRID_AI_ARTIFACT_VERIFICATION.md), [benchmark](HYBRID_AI_PHASE2_BENCHMARK.md).
