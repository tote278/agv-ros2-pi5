# TOTET Master Integration — checkpoint 15/10/2026

**OFFLINE_VERIFIED / COMMISSIONING_PENDING / MOTION_NO_GO**.
**DL_MODEL_BLOCKED / RL_MODEL_BLOCKED**. Encoder: **DEFERRED / NOT VERIFIED**
theo chỉ thị operator mới nhất; không tiếp tục audit, code, tests hoặc kết luận PASS
nhánh encoder. Không vô hiệu hóa bảo vệ hiện có. Evidence trước chỉ giữ lịch sử.

## Kiến trúc và phần đã có

Pi5/Ubuntu24.04 ARM64/Jazzy/CycloneDDS/domain7; một ESP32 Bridge R1 ttyUSB0,
SLLIDAR C1 ttyUSB1, odom/IMU/sonar. Mapping `agv-map-ekf`, `ekf_promoted`:
Bridge odom/TFfalse, EKF odom→base_link, SLAM map→odom từ scan_filtered.
Nav2 DWB giữ nguyên. AI package riêng shadow-only, không command/Goal/ARM/STOP/PWM.

UART receipt192PASS + stagedcolcon4,54s giữ nguyên, không rerun hay viết lại.
Hybrid Phase2 receipt116PASS + colcon4,49s; 34file SHA unchanged, không rerun.
Firmware/maps/calibration/TF/EKF/DWB/services/autostart không sửa. Production
editable install trỏ source: startup sau được duyệt có thể nạp patch UART hiện có;
không suy luận source edit đồng nghĩa nghiệm thu runtime.

Runtime gần nhất đã đọc06:38UTC sau externalboot06:24:03: mapping stack OFFLINE,
API984/OLED976, ARMfalse/IDLE/noGoal; đây là **snapshot**, không claim vẫn đúng mọi
thời điểm sau đó. Không kiểm runtime lại để tiết kiệm và không tự khởi động.
MotorOFF cần operator xác nhận, không được chứng minh bằng software.

## Source mới / lỗi offline đã chốt

- `tools/ultrasonic_commissioning_workflow.py`: version1 offline state machine,
  evidence checker thật, SHA hồ sơ và binding hostboot/ESPepoch/FW/HW/source,
  named review approval/digest/scope, fresh clear≥22cm≥1s, TTL1800s, audit64entry.
  HELLO/reconnect/UART/hardware/emergency/operator faults, bad order/age/clock
  đều revoke; hồi phục không tự resume. State REVIEW_APPROVED chỉ review;
  **mọi grants false, không nối activation vào Bridge**.
- `tools/tests/test_ultrasonic_commissioning_workflow.py`: 39cases; independent
  2reproducer bổ sung. Receipt cuối **41PASS/0,30s** cho source hiện hành, không
  chạy lại. Review bắt UART host–ESP backlog và huge clock OverflowError; đã RED→
  GREEN, thêm source-age tiếp tục tăng giữa RPC/review. Final independent closure
  cho toàn workflow sau sửa chưa thực hiện; hạn chế này được ghi rõ.
- `tools/uart_stationary_validation.py`: default offlineJSON; observer chuẩn bị
  chỉ subscribe/RPC status với operator approval/motorOFF/domain7, bounded2–15s;
  không serial/start/kill/publisher command/ACKguard. Kiểm singleowner, USBidentity,
  R1STOPconfirmation, fresh samples/UST/order/lag, TF theo frame+GID, STOP/PWM/RPM,
  guard giữ khóa và current log epoch do operator xác nhận.
- `tools/tests/test_uart_stationary_validation.py`: receipt19PASS trước resume.
  Resume tái hiện2FAIL: fullwindow bị tính tuổi sai tại cuối thay vì từng mẫu,
  và invalidsample fault bị bỏ qua. Đã sửa, **4new regressionPASS/19deselected**;
  không chạy lại19PASS. Đây không phải receipt toàn23cases trên SHA mới.
  Dữ liệu mẫu cuối vẫn phải mới; backlog/invalid/cmdfault không được CLEAR.
- `ai_research/rl_offline.py` + tests: paired evaluation/provenance/CI tool,
  19PASS, independent CLOSED; checkpoint V2.3 thật chưa có, không training.
- `logs/master_integration_20261015/hybrid_recorded_input_audit.py`: counterfactual
  preprocessing audit1489scan bag thật; không model inference/giảgroundtruth.

Không nối workflow offline vào bool hardware_verified; cấp commissioning thật
vẫn cần operator/currentbootproof và runtime integration review/test riêng.
Không đổi ngưỡng5/20/22cm hoặc quy tắc latch/STOP/watchdog/ack.

## Commissioning checklist ngắn, đứng yên

1. Giữ bằng chứng static critical/STALE/firmware deployment12/10 đã có dưới nhãn
   historical; không bắt làm lại mọi bài đã PASS. MotorOFF/ARMfalse, ghi robot/
   session/boot/operator. Không tự dùng firmware trên disk thay currentbinaryproof.
2. Bổ sung phần còn thiếu ở boot hiện tại: exactFW/HW/source identities, HELLO/UST
   qua một owner và quyền readback/reset nếu cần. NO_ECHO riêng không có trên UST;
   TIMEOUT/INVALID/STALE/UNAVAILABLE/-1 đều không CLEAR.
3. Operator review mounting/beam LEFT/CENTER/RIGHT; CENTER hơi ngửa cần đo yaw/
   pitch/height/coverage đối với vật thấp và gần. Không tự đổi dây/góc/TF. Ghi
   target/ruler/pose, unique sampled_uptime_ms, giữ timeout/null; số cũ21,6/11,4cm
   không đại diện hiện tại. Không giả FOV hoặc thêmpadding cho sensor.
4. Chỉ bổ sung fault/boot/geometry evidence còn thiếu hoặc điều kiện đã thay đổi;
   evidence checker/template + state machine giữ grantsfalse. Latch/release và
   acknowledge mới không tự mở ARM hay phát lại lệnh.
5. Encoder DEFERRED đồng nghĩa chưa đủ điều kiện xác minh chuyển động; lỗi phụ
   thuộc nhánh này là BLOCKED. Chuyển sang AI offline độc lập thay vì debug tiếp.

**RUNTIME_VALIDATED_STATIONARY: NOT_REACHED**. Observer mới chưa chạy trên graph
thật; STOPACK vật lý/PWM/braking/beam chưa được chứng minh sau patch.
**MOTION_NO_GO** cho tới commissioning, safety/runtime và approval motion riêng.

## AI / benchmark

Xem `docs/TOTET_HYBRID_AI_PHASE3_PROGRESS.md`: new DROW legacy/S3 provenance/
LegNav incompatibility, 1489scan OFFLINE_RECORDED audit1,431s, no weights accepted.
PPO V2.3 A10Beta300032/final700 artifact chưa tìm thấy; local totet_ai là V1 copy,
không actual WSL. Số V2.2/V2.3 do user cung cấp chưa có artifact để xác minh hoặc
CI. 700paired protocol là đề xuất, chưa chạy; reactive không phải Nav2 baseline.
Real pretrained CPU/RSS/thermal/parity và Nav2-under-load jitter NOT_TESTED.
Không gọi READY_SHADOW live hoặc AUTONOMOUS READY từ fixture/tests.

## Next exact commands và approval

Chuẩn bị offline template, không cần start ROS:

```bash
python3 tools/ultrasonic_commissioning_workflow.py --template > /tmp/totet_commissioning_new.json
python3 tools/ultrasonic_commissioning_check.py /ACTUAL/evidence.json --root /ACTUAL/evidence_dir
python3 tools/uart_stationary_validation.py /ACTUAL/recording.json
python3 -m ai_research.rl_offline --write-protocol /tmp/totet_rl_protocol_new.json
```

Không cần rerun các command test đã PASS. Hai ROS packages không đổi ở task này,
nên stagedbuild receipts còn dùng; tool mới syntax checked, không cài dependency.
WSL thật: theo `logs/master_integration_20261015/rl_wsl_next_commands.txt`; cần
actual checkpoint/manifest/evaluator/normalization/splits/records, không bịa runner.

**Chỉ sau operator duyệt riêng và xác nhận motorOFF**, kiểm lại owner/runtime rồi
mới start mapping hoặc dùng observer; các lệnh dưới đây chưa được thực thi:

```bash
bash start_mapping_tmux.sh ekf_promoted
ROS_DOMAIN_ID=7 python3 tools/uart_stationary_validation.py --observe --seconds 5 \
  --operator-motor-off-confirmed --operator-approval-id APPROVED_SESSION_ID \
  --bridge-log /ACTUAL/current_bridge.log --log-owner-pid ACTUAL_BRIDGE_PID
```

Không chạy startup nếu phiên hiện có; không mở Bridge thứ hai. Observer output là
STATIONARY_EVIDENCE_REVIEWABLE, cần xem logepoch/physicalproof, không cấp quyền.
Các approvals khác: serial/reset/readback/flash; mounting/wiring; commissioning;
ARM/motor/motion; AI control deployment; training dài. Full Access không thay
operator approval. Encoder nằm ngoài phạm vi hiện hành.

Sau motionapproval riêng, map mới dùng timestamp/tên chưa tồn tại; kiểm cả yaml/
pgm trước save. Không chạy map-saver trong task này, không đổi final map.
RViz TopDownOrtho config hiện có giữ nguyên; GUI live NOT_TESTED ở task mới.

## Rollback và checkpoint

Không Git repository; backup/SHA/diff ở `logs/master_integration_20261015/`.
UART before/after/delivery giữ trong `logs/ultrasonic_uart_mapping_20261015/`.
Task mới chỉ thêm offline tools/tests/reports; runtime không nối chúng nên rollback
không cần khởi động/dừng robot. Giữ file mới không gọi; nếu phục hồi file đã sửa
thì đối chiếu exactbackupSHA, không restore toànworkspace/build/install/map.
Không xóa model/checkpoint/bag/evidence. Các nhánh encoder cũ giữ nguyên lịch sử,
không chạy lại, không nghiệm thu và không đưa vào phần PASS bàn giao hiện tại.
Checkpoint cuối: `logs/master_integration_20261015/checkpoint_final.json`.

AI_MASTER_CHECKPOINT_LATEST.md: **MISSING** tại root và ai_research; không dựng kết quả.
AI README/training progress/model evaluation chỉ thêm checkpoint offline ngắn;
nhận định docs unchanged trong rl_audit là snapshot trước phần cập nhật handoff này.
