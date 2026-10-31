# Cập nhật runtime mới nhất — 16/10/2026: mapping/ultrasonic LIVE

Snapshot OFFLINE/boot cũ bên dưới là lịch sử. Đã startup tĩnh `agv-map-ekf`
ekf_promoted cùng sole MUX, new Bridge overlay/strict boundary;3kênh ultrasonic
LIVE/VALID, R1STOPACK/stationary hợp lệ. Giữ MOTOR OFF/ARM=false/MOTION_NO_GO;
startup1BAD_FRAMEseq0 không lặp trong cửa sổ20s+65s, không nói UART sạch tuyệt đối.
Commissioning/key/cert/motion chưa cấp. CENTER đã chỉnhxuống bởioperator;
low-object30cm coverage PENDING operator placement +height/handdistance.
Không production sourcechange/build/tests rerun/encoder audit. Chi tiết/PID/SHA:
`docs/TOTET_ULTRASONIC_LIVE_MAPPING_2026-10-16.md`, `logs/ultrasonic_live_20261016/`.

---

# Runtime mới nhất — tiếp tục sau reboot 16/10/2026: runtime tĩnh, nguồn lệnh độc lập ARM

Ưu tiên mục này hơn các snapshot trước. Boot hiện tại 06c209a1-3ec1-4cc3-8b3f-a2dcccdecd30.
Operator xác nhận motor OFF, quyền startup/restart tĩnh thường trực; không cần hỏi lại.
MOTION_NO_GO / COMMISSIONING_PENDING / ENCODER_DEFERRED_NOT_VERIFIED; không audit encoder/AI.

API PID1213 đã nạp bản sửa sau reboot; MUX4821 + adapter4822, Bridge6361 (USB0
sole owner), EKF6599, LiDAR6882 (USB1 sole owner), SLAM7674. Một keyboard-static
owner4408 chỉ phát private zero; phải dừng trước keyboard teleop thật.
Một publisher /cmd_vel: /totet_command_arbiter; API/keyboard/Nav2 adapter chỉ input riêng.
Startup helper retry riêng Bridge một lần khi cold UART thiếu odom; SLAM/EKF/TF/map
đã hoạt động, không thêm startup service. Existing mapping preflight PASS là graph/startup,
KHÔNG chứng minh encoder, commissioning hoặc motion.

Bản sửa đang nạp: lease chưa ARM theo được sensor approval epoch, vẫn ràng buộc
boot/source SHA/connection/generation; context đã ARM không được rebind. Web/API
chọn nguồn chỉ yêu cầu PIN + MUX/key/graph + một authenticated WebSocket mới;
không yêu cầu ARM, không cấp motion. Mất owner/heartbeat STOP; reconnect không auto-resume.
PIN giữ nguyên, live_commands_enabled=false, hardware_verified/commissioned/motion_authorized=false.

Receipt mới: ROS domain181 loopback zero-only 1PASS/5.83s; disconnect2PASS/.94s;
Chromium synthetic WEB→KEYBOARD→monitor trên desktop/mobile PASS, ARM disabled,
không /arm,/teleop,Goal. Giữ receipt cũ selection node6/API3 và buildselection1pkgPASS;
không chạy lại các test đã PASS, không full-suite claim. Syntax/import staged PASS.
Live browser hai layouts PASS: live map77x103, scan~10Hz, heading TF, safetySTOP.
Capture12s:120scan/5map/79guards, nonzero0; STOP ACK settled (~11.6ms), stationary=true.
UART vẫn có 1 TOO_LONG seq0 lúc cold start: chưa chứng minh chữa tận gốc; pendingSTOP=false.

Chuyển nguồn authenticated trên robot sau reboot CHƯA được nghiệm thu: trace chưa
nhận select. Totet cần mở PIN tại http://192.168.137.189:8765/control (IP đổi sau reboot),
thử WEB→đợi2–3s→KEYBOARD→đợi2–3s→CHỈ GIÁM SÁT; KHÔNG ARM/nút lái.
Commissioning vẫn thiếu current-boot firmware proof/CENTER pitch-low-beam-release
và approval hợp lệ. RIGHT có mẫu CAUTION/INVALID/-1, không coi safe hoặc hạ ngưỡng.
Tái dùng bằng chứng vật lý12–15Oct phù hợp; không lặp kiểm tra đã có proof.
Chi tiết/rollback: docs/TOTET_COMMAND_ARBITER_RUNTIME_2026-10-16.md.
Evidence: logs/command_arbiter_runtime_20261016/reboot_resume/; next=real source phases/STOP trace,
sau đó phần commissioning còn thiếu; không cấp motion tự động.

---

# TOTET — Command Arbiter runtime, 16/10/2026

Scope được totet duyệt: runtime migration + startup/reload phục vụ kiểm thử tĩnh,
motor OFF do operator xác nhận. Không ARM, nonzero, commissioning grant, flash,
encoder audit, AI hoặc autostart mới. **MOTION_NO_GO / COMMISSIONING_PENDING /
ENCODER_DEFERRED_NOT_VERIFIED** giữ nguyên.

## Đã triển khai và bằng chứng

- Ban đầu chỉ API PID988; không tmux/mapping/Bridge, USB0/USB1 không owner.
  Không điều tra việc stack không tồn tại. Baseline `/cmd_vel` publisher0.
- Backup/SHA cấu hình và startup; tạo key authority 32 byte ngoài workspace tại
  `/home/nhomtote/.config/totet/command_arbiter.key`, UID nhomtote, mode0600.
  Không ghi nội dung key vào logs, không dùng làm key commissioning.
- API reload đúng `agv-mobile-api.service`, PID4193. Auth/PIN giữ nguyên;
  `live_commands_enabled=false`, default monitor, không tự select/ARM.
- Startup mapping `ekf_promoted` bằng copy có pinned overlay + Bridge
  `require_command_arbiter=true`. Cold UART lỗi checksum/oversize và thiếu odom
  được startup helper retry Bridge một lần; sau retry odom/IMU/scan/TF/SLAM có dữ
  liệu. Không kết luận cold UART vĩnh viễn đã chữa. Preflight đầu startup FAIL
  vì MUX chưa được discover, không sửa thành PASS. Không sử dụng kết quả check
  encoder tự có trong helper để nghiệm thu encoder.
- Một MUX + passive Nav2 adapter trong `agv-command:mux`. Không Nav2 DWB/Goal
  được khởi động trong mapping. Một stationary KEYBOARD monitor trong
  `agv-command:keyboard-static` chỉ gửi private input zero, không đọc phím hoặc
  encoder. Đây là kiểm thử transport/lease tĩnh, **chưa là teleop keystroke/motion
  acceptance**. Dừng owner này trước khi chạy safe_keyboard_teleop thật.
- Runtime graph: sole `/totet_command_arbiter` publisher `/cmd_vel`; các input
  WEB/KEYBOARD/NAV2 lần lượt `/agv_mobile_api`, `/agv_safe_keyboard`,
  `/totet_nav2_command_input`; authority `/agv_mobile_api`. Bridge USB0 PID6359,
  LiDAR USB1 PID6747, EKF6607, SLAM7345. PID/startticks cả bốn giữ nguyên qua
  reload MUX: `protected_preserved.json`.
- Strict boundary true/owner_fault false. R1 error_count0 ở snapshot sau ổn định,
  STOP ACK settled, pending false; last ACK sau send khoảng19ms. Fresh stationary
  proof true. Host ARM=false, Bridge commissioned/motion_authorized/hardware_verified
  và arm_action_sent đều false; sensor guard/latch còn khóa.
- Live browser 1366×768 và390×844 PASS; map50×80 live, laser khoảng10Hz,
  pose/hướng từ TF map->base_link, safety available. Không POST command từ browser
  kiểm tra. Screenshot và JSON trong `browser_live/`. URL thực:
  `http://192.168.137.109:8765/control` hoặc `http://tote-pi.local:8765/control`.

## Hai lỗi runtime đã sửa

1. Manifest maintainer email `nhomtote@local` không hợp lệ khiến colcon nhận
   package là plain python, không thêm AMENT_PREFIX_PATH. Build/import cũ PASS
   không chứng minh `ros2 launch` discovery. Sửa placeholder email hợp lệ ở XML
   và setup.py; regression RED→GREEN, colcon nhận `(ros.ament_python)`, build và
   actual package-prefix/launch đã chạy được. Overlay hiện hành cho MUX là
   `logs/command_arbiter_runtime_20261016/install/`.
2. MUX zero20Hz liên tục gửi CMD(0,0), giữ firmware STOP watchdog ở false, làm
   stationary_verified false dù ACK/PWM zero. Probe pause riêng MUX (SIGSTOP/CONT
   đúng PID11983, không sensor/Bridge/SLAM/EKF): STOP/stationary true sau~1.2s,
   resume lại false. Sửa MUX: explicit STOP/select/revoke/shutdown luôn zero ngay;
   stable zero không phát lặp lại, để watchdog Bridge/ESP32 hiện hữu hoạt động.
   Status vẫn20Hz; nonzero nếu sau này được cho phép vẫn20Hz. Không đổi UART,
   firmware, STOP validator, commissioning, ARM, velocity bounds hoặc deadman.
   STOP handshake budget2s thay1s để bao phủ settle quan sát; đây là chờ khi
   disarmed/output zero, không kéo dài deadline dừng chuyển động. Lease0.30s và
   input deadman0.25s giữ nguyên. Snapshot last_output/output_age hỗ trợ giám sát
   khi idle không còn heartbeat zero.

Verification mới: manifest1PASS, cadence4PASS, ROS isolated domain181/loopback
1PASS chỉ zero (SYNTHETIC_TEST_ONLY), build1package PASS3.97s. Không rerun50tests cũ.
Old ROS fixture assertion đòi repeated zero sau STOP đã cập nhật theo contract
mới; không chạy fixture đó vì chứa nonzero test publications. Receipt50 cũ là
lịch sử, không tuyên bố full suite bản runtime hiện tại đã rerun. Reviewer scope
metadata/cadence/timeout PASS_NO_BLOCKING_FINDINGS (`review.json`).

Live capture sau fix12s:1zero output, nonzero0,120scan/7map messages,79guard samples,
stationary true. MUX graph luôn sole output; giữa các lần nạp có thể0publisher,
không có giai đoạn chủ động tạo2publisher. Không xem thiếu heartbeat Twist idle
là lỗi: authoritative status mới + Bridge STOP proof mới là dữ liệu giám sát.

## Chuyển nguồn — snapshot trước reboot, chưa nghiệm thu

Snapshot dưới đây là lịch sử; ưu tiên mục sau reboot ở đầu báo cáo. Request HTTP200
đã xuất hiện trước reboot, nhưng capture cũ không chứng minh SELECTED giữ được lease. Không bypass PIN/tạo session giả hoặc tự ARM.
Thao tác: CÀI ĐẶT → MỞ PHIÊN PIN; ĐIỀU KHIỂN → NGUỒN ĐIỀU KHIỂN;
WEB → chờ2–3s → KEYBOARD → chờ2–3s → CHỈ GIÁM SÁT.
Không bấm MỞ KHÓA ĐIỀU KHIỂN/ARM hoặc nút lái. Nếu guard/epoch/STOP không hợp lệ,
phải báo blocker thực, không relax. Kết quả phase/cmd/ACK cần bổ sung sau thao tác.

## Ultrasonic CENTER — chỉ phần thiếu

Tái sử dụng hồ sơ12–15Oct về đấu dây/cấp nguồn/response near/far hợp lệ; không
lặp nghiệm thu wiring/mounting robot/encoder. Các kênh đang có UST và measurement
age verified; mounting vẫn UNVERIFIED, hardware gate false. Có mẫu LEFT~.184m
trong vùng dừng sớm: không hạ ngưỡng để release.

Phần còn cần operator thực hiện tĩnh, motor OFF:
- Ghi chiều cao/độ ngửa CENTER, ảnh/quan sát hướng beam theo mặt sàn và vật cản
  thấp. Không tự thay mounting/wiring; nếu cần chỉnh phải có approval riêng.
- Chỉ xác minh beam còn thiếu bằng vật cản thấp ở hành lang giữa và rìa phủ beam,
  đặc biệt vùng gần dưới5cm và vùng early-stop/release theo cấu hình hiện hành.
  Ghi khoảng cách đo tay, UST source_state/age, boot/connection và mounting version.
- -1/TIMEOUT/NO_ECHO/INVALID/STALE không là khoảng cách an toàn. Không xác nhận
  CLEAR bằng mock hoặc bằng việc vật cản không nằm trong beam.
- Trước approval, ba kênh fresh/valid và khoảng cách release thực phải được ghi
  nhận tại thời điểm đó; bằng chứng hiện tại không thay chứng cứ firmware đang
  flash/current-boot và approval ký commissioning. Không tự cấp certificate/key
  commissioning, không tự gọi acknowledge/commission/authorize_motion.

Encoder vẫn DEFERRED/NOT_VERIFIED: quyết định vận hành riêng nếu là blocker;
không parser/rollover/CPR/calibration audit hoặc fault bypass. Web ARM gate
Nav2 READY cũ cũng còn nguyên; chưa thay gate manual mapping.

## Startup/rollback

Không thêm autostart. Cần manual MUX trước Bridge strict-boundary. Current tmux:
`agv-command` và `agv-map-ekf`. Không chạy lại startup nếu phiên/owner đã có.
Overlay thứ tự: agv_env.sh → offline staged Bridge overlay → runtime MUX overlay.
Mẫu MUX sau kiểm tra owner vắng:

```bash
source ./agv_env.sh
source logs/command_arbiter_20261016/staging/install/setup.bash
source logs/command_arbiter_runtime_20261016/install/setup.bash
ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
```

Mapping startup khi không có phiên: copy `logs/command_arbiter_runtime_20261016/start_mapping_migrated.sh`
đã thêm staged Bridge/strict flag; chạy với `AGV_NO_ATTACH=1 ... ekf_promoted` chỉ
trong scope static và sau kiểm owner. Không dùng wrapper legacy rồi bỏ preflight.
Không cần build/restart lại protected nodes để thay MUX.

Rollback hạn chế: motor OFF/ARM=false/STOP; dừng đúng MUX + stationary keyboard
owners trong agv-command, giữ protected mapping nodes nếu không cần thay. Bridge
strict boundary sẽ latch khi thiếu owner: NO_GO đúng thiết kế. Backup config và
metadata/code tại `backup/`, baseline SHA trong `before.json`; restore đúng file
nếu operator quyết rollback source. Giữ `live_commands_enabled=false`, không tự
khôi phục quyền motion từ config cũ true. Nếu cần quay legacy Bridge boundary,
restart riêng Bridge với flag/config cũ trong approval static, xác minh port owner
vắng trước. Không tạo legacy Web/keyboard `/cmd_vel` cạnh MUX; không động maps,
firmware, SLAM/EKF/LiDAR/TF hoặc xóa private key/evidence tự động.

## Capture kết thúc sau reboot

`reboot_resume/final_runtime.json`: 30s, 301scan/16map/199guard samples;
0Twist được phát khi idle (last_output zero), nonzero0, sole MUX publisher.
STOP ACK/stationary settled; UART error_count giữ1 từ snapshot đầu tới cuối,
TOO_LONG cold startup chưa có root cause verified. Bốn protected owner/startticks
không đổi: reboot_resume/protected_preserved.json. Trace không nhận select thật;
không ghi authenticated WEB/KEYBOARD PASS. Chỉ static/synthetic gate tests PASS.
