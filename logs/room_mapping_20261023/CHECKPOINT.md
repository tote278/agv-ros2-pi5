# TOTET — keyboard lấy map cả phòng, 23/10/2026

Tiếp web_nav2_readiness_20261023/CHECKPOINT.md. MIT dừng. Không chuyển Nav2,
restart/dừng Mapping, tự acquire/prepare/ARM/STOP/motion, ký/nạp capability,
mở UART hoặc lưu/chọn map trong lượt kiểm tra này.

## Context đã chốt, không yêu cầu đo lại

- Nav2/Web đã LOCALIZED/READY và hoàn thành Goal thật11/10. Operator dẫn
  TOTET_AGV_NHAT_KY_2026-10-11.md (chưa thấy file tên này local, không giả đã đọc).
  Raw logs đã lưu trong nav2_final_recovery xác nhận GoalSUCCESS13:40:53 và
  13:55:42UTC ngày11/10. Không nói Nav2 chưa từng hoạt động.
- LiDAR cao150mm so đất; thân tiến+X/trái+Y; giữ laserTFyawπ, không suy hướng
  lắp cảm biến phải trùng hướng tiến. Không thay TF.
- CPRx2 trái~747.8/phải~749.2 đã đo tay10vòng; không đo/audit/calibrate lại.
- Footprint X±70/Y±130mm vàinflation0.15m giữ nguyên. Chỉ nêu sai khác hình bao
  khi có bằng chứng. Map cả phòng, không áp giả định hoặc yêu cầu đo hành lang.
- Map10/10 không khớp phòng hômnay theooperator; phải có map mới được duyệt.

## MAP READY TO CAPTURE?

**READY để operator mở workflow keyboard hiện hữu.** Admission/ARM/motion boot
này còn OPERATOR_PENDING vì chỉ kiểm tra read-only.

Intake07:49:19UTC: API6005 ros_ready=true/mock=false/MAPPING, MUX3005, Bridge4483,
EKF4651, SLAM5199 giữ nguyên. Không keyboard process/publisher, owner, Goal/cancel;
MUXSTOPPED/ARMfalse/outputZERO, epoch4. Không chiếm quyền Web/Pi khác.

| Kiểm tra tĩnh | Kết quả |
|---|---|
| /cmd_vel | SoleMUXpublisher/soleBridgesubscriber |
| /command/input/keyboard | Rảnh:0publishers/1MUXsubscriber |
| /command/status và/control | SoleMUXstatus/APIcontrol |
| authorize_motion/revoke_motion | Services hiện hữu; không gọi |
| LOCALoperator/MUX keyfiles | UID1000/mode0600/32bytes/no symlink; chỉ kiểm metadata |
| APIcommands/live lock | enabledtrue/live_lockedfalse |
| Core/STOP | fresh/R1/STOPconfirmed/PWMZERO/stationary; ACK cũ không là proof mới |
| Sensors/SLAM | scan~10Hz/EKF~20Hz/IMU~18–20Hz/map~0.5Hz; lifecycleactive, TF đủ |
| Nguồn quan sát | INA219 tổngpack~12.29V/get_throttled0x0; không chứng nhận dưới tải |

Bằng chứng: intake.json, graph.json, private_file_metadata.json,
slam_lifecycle.txt. Không encoder diagnostic hoặc lặp fullpreflight/calibration.

## BLOCKER / admission hợp lệ

Hiện chưa mở phiên LOCAL_KEYBOARD/sourceSELECTED/ARM. Đây là trạng thái chờ
operator, không phải bằng chứng thiếu reviewNav2 hay lỗi cấp quyền. Qua kiểm tra
tĩnh chưa phát hiện hard blocker để operator mở keyboard.

LocalKeyboardClient.open() xác thực key/foregroundTTY quaAPI; API WAIT_STOP→ACK
mới→officialissuer capabilityLOCAL_KEYBOARD đúngsession/boot/UART/context/TTL→
Bridgeauthorize→KEYBOARDSELECTED. Không cần PIN/Web/MIT hoặc NAVIGATIONreview
cho scope manual hiện có; open chưaARM. Phím lái thật dooperator mới yêu cầu
prepare/ACK/ARM, đợi xác nhận rồi nhận input mới, không replay phím cũ.

SessionTTL≤300s, localheartbeat300ms, MUXdeadman250ms vàwatchdog/epoch/lease giữ
nguyên. Nativeauthorizedfalse/reasonUART_ERR:BAD_FRAME hiện là cachedgrant cũ:
UARTdiag có1errorseq0/age~3824s tạiintake, corefresh/R1/noSTOPpending; không có
bằng chứng BAD_FRAME đang lặp. Không resetfault để làm xanh. Nếu handshake thật
báo AUTH_REJECTED/STOP_PROOF_NOT_READY/transportfault, ghi reason đầu vàdừng;
không mở lại/ARM lại mù khi fault chưa rõ. Không tự gia hạn receipt.

## EXACT OPERATOR COMMANDS

Chỉ một SSH terminal tương tác ở foreground:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.03 --angular 0.05
```

Lệnh sẵn có trong local_expiry_fix/operatorflow, Codex không chạy. Flags giới
hạn tiến/lùi0.03m/s, quay0.05rad/s, dưới profile MAPPING_020_V2 hiện hữu
(maxtiến.20/lùi.03/quay.15). Không nâng policy.

1. Chờ AUTHREADY/KEYBOARDSELECTED; chưaARM chưa được lái. Operator tự quản lý
   nguồn/vùng chạy/cutoff theo kiểm tra đã có, không hỏi lặp switch.
2. i=tiến, dấuphẩy=lùi, j=trái, l=phải. Phím lái đầu yêu cầuARM hợp lệ; tiếp
   tục input mới sau xác nhận, không dùng cache hoặc nguồn khác để vượt gate.
3. Nhả phím: ZERO khi keylease hết250ms. k/Space: prioritySTOP/pause. Ctrl+C:
   STOP/trảquyền/thoát riêngteleop; Mapping/SLAM vẫn chạy. TTY không có key-up
   trực tiếp: OSrepeat/SSHgap>250ms phải ZERO, không hứa chạy liên tục khi thiếu
   inputfresh. Không nới deadline.
4. Đi chậm toàn phòng, tạo vùng chồng scan/quay lại vùng đã đi để quan sát
   loopclosure. Không nhấc/đặt lại robot bằng tay giữa phiênSLAM. Tường chồng,
   scan lệch hoặc lỗi quyền/STOP: dừng, giữ reason đầu.
5. HếtTTL:STOP/thoát; chỉ operator chủ động mở phiên mới sau xác minh lý do,
   giữSLAM/map hiện tại. Không autoARM/retryfault/gia hạnTTL.

## MAP SAVE PLAN — chưa thực thi

Operator hoàn tất cả phòng, dừng và thoát riêngkeyboard; giữ Mapping. Helper gốc
tạo timestampUTC mới, kiểm1/mappublisher+mẫumap, từ chối overwrite; không tự
promote hoặc thay selection:

```bash
cd /home/nhomtote/robot_ws
bash ./save_ekf_map.sh
read -r -p "Dán đường dẫn YAML vừa lưu: " task_room_map_yaml
python3 tools/map_selection.py validate "$task_room_map_yaml"
python3 tools/map_quality_report.py "$task_room_map_yaml"
```

YAML/PGM mới: maps/final_navigation/totet_ekf_test_<UTC>.{yaml,pgm}. Script in
đường dẫn thật/lệnhANALYZE. Validate kiểmimage/resolution/origin; qualityreport
phân tíchoccupied/free/unknown/components/speckles, không tự ký mapacceptance.
Có thể dùng --debug-dir với thư mục mới để xuất ảnh đánh dấu chooperator duyệt.

Trình totet YAML+PGM/report/preview: đủ căn phòng, tường/cửa đúng thực tế, không
bóng/chồng tường rõ, vùng đi lại kết nối vàscan khớp khi quay lại điểm cũ. Không
tự biến ngưỡngảnh thành safetyPASS. Chỉ sau operator xác nhận mới bàn chọnmap/
chuyểnNav2. Không agv-set-map/load_map/initialpose/stopSLAM/agv-nav/Goal bâygiờ.

## Verification / giữ nguyên

Không sửa executable/config. protected_sha.json có12file trước handoff,
protected_final.json so sánh lại. bash-n manual_teleop.sh/save_ekf_map.sh PASS;
reuse keyboardcontinuity/localexpiry regressions đãPASS vìsource không đổi.
Không tự chạy teleop/ARM/motion/save để chứng minhPASS. Keyboardadmission/physical
mapping boot này OPERATOR_PENDING. Master/checkpoint/runbook đính chính để không
hỏi lại CPR/footprint/LiDAR/hành lang. Context scoped, không toànMarkdownaudit.
