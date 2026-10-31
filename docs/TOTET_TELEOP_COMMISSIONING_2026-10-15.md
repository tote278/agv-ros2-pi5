# TOTET — UART / ultrasonic commissioning: bàn giao offline 15/10/2026

Trạng thái: **OFFLINE_VERIFIED · COMMISSIONING_PENDING · MOTION_NO_GO**.
Encoder: **DEFERRED / NOT VERIFIED**, không audit, sửa hoặc test trong nhiệm vụ này.
Không triển khai DL/RL. Đây là checkpoint mới hơn báo cáo UART trước đó; các
snapshot cũ không phải trạng thái hiện tại.

## Kết quả mới và giới hạn

Đã tích hợp gate operator approval vào source Bridge hiện có, thêm issuer offline
và ba launch arguments tùy chọn. Không viết lại UART. Giữ clamp tốc độ, partial
write fail-closed, R1 checksum/sequence, STOP ACK, watchdog, latch và retry 0,5 s.
Không thay firmware, robot.yaml, guard thresholds, encoder, TF, EKF, SLAM, DWB,
start_mapping_tmux.sh hoặc bản đồ. Source editable install sẽ được nạp khi Bridge
restart được operator duyệt; tiến trình hiện tại chưa nạp gate mới.

| Bằng chứng | Kết quả |
|---|---|
| Tests mới, core/Bridge/launch/issuer và hai reproducer reviewer | 50 PASS / 1,30 s; `new_tests.log`, XML |
| Reviewer độc lập, hai reproducer và bốn kiểm tra issuer/core bổ sung | 6 PASS / 0,77 s; có overlap hai tests trên, không cộng thành 56 tests riêng biệt |
| Syntax Python | PASS trước build |
| Colcon symlink-install cách ly, pi_esp32_bridge | PASS; package 3,92 s / tổng 4,88 s |
| Staged import | PASS, không tạo Node hoặc mở serial |
| 192 tests UART / 41 workflow cũ | Giữ nguyên receipt và tests; không chạy lại suite |
| ROS constructor/service mới | Domain 181, FakeSerial `/TEST_ONLY/commissioning`; một fake owner, không cmd_vel hoặc TF publisher |
| Hardware commissioning / motion | CHƯA NGHIỆM THU; NO-GO |

Evidence: `logs/teleop_commissioning_20261015/`. Fake keys, proof files và signed
receipts chỉ tồn tại trong MOCK test directories; không tạo key/receipt thật.
Không suy ra hardware PASS từ unit tests.

## Runtime chỉ đọc

Snapshot process 13:52 UTC: tmux `agv-map-ekf` được khởi động bên ngoài Codex
lúc 12:59:53 UTC. Bridge PID 15598, launch PID 15595, pane `agv-map-ekf:1.0`,
UID 1000; `fuser /dev/ttyUSB0` chỉ có 15598. EKF 15741, LiDAR 15841, SLAM 16213.
Parent launch có `esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false`.
Các PID phải kiểm tra lại trước thao tác; không khởi động thêm phiên mapping.

Status `/ultrasonic/status` chỉ đọc trong `live_status_readonly.json`:
hardware_verified=false, blocked=true, latched=true; STOP confirmation pending=false.
Không có field commissioning mới, xác nhận patch activation chưa nạp vào Bridge.
LEFT 0,3644 m / age 0,252 s; CENTER 0,3123 m / 0,379 s; RIGHT 0,2054 m / 0,316 s;
ba source state VALID, mounting UNVERIFIED, relative transport lag khoảng 0,191 s.
RIGHT chưa đạt release 0,22 m. Các số này chỉ là snapshot, không dùng cho approval
sau đó và không chứng minh beam coverage. Motor power chưa đo: cần totet xác nhận OFF.

UART status R1, error_count=1, last BAD_FRAME seq=0 khoảng một giờ trước snapshot,
STOP đã ACK. Pane log cho thấy startup đầu nhận oversized unterminated non-ASCII
bytes, sau external reconnect có BAD_FRAME. Chưa có host TX / firmware RX trace
đồng thời để xác định nguyên nhân nhiễu hoặc BAD_FRAME; không quy kết baud, firmware
hay legacy watchdog chỉ từ prefix. TOO_LONG lịch sử vẫn chưa được tái nghiệm thu
trên hardware. Host encode/clamp/partial-write và STOP regression đã có evidence.
Log lọc chỉ UART, không đọc/điều tra nhánh encoder, không tuyên bố toàn log sạch.

Codex chỉ dùng process ownership, tmux capture và status client không command
publisher. Không mở serial, restart, ARM, ACK latch, cấp commissioning, gửi Goal
hoặc vận tốc. STOP hiện có là trạng thái do Bridge báo, không phải lệnh của Codex.

## Operator approval fail-closed

Mặc định ba file paths rỗng, key=None, mọi quyền false. Parameter
ultrasonic_hardware_verified vẫn read-only/false, initial true bị bỏ qua.
Key 32 bytes và receipt phải là regular file riêng của UID Bridge, không quyền
group/other, không symlink; receipt tối đa 8192 bytes. HMAC-SHA256 xác thực review
của operator local, không tự chứng minh cảm biến/firmware thật. Người có cùng UID
hoặc root nằm trong trust boundary; không coi đây là cơ chế chống operator giả mạo.

1. `ULTRASONIC_COMMISSIONING`: ghi nhận commissioned=true, motion=false. Legacy
   hardware_verified vẫn false, Web/ARM/ACK không mở. Receipt gắn host boot,
   source fingerprint, connection và approval nonces, UST anchor, FW/HW/review SHA.
2. `MOTION_TEST`: cần chấp thuận riêng và digest payload commissioning đang được
   chấp nhận. Chưa được cấp trong nhiệm vụ này. Legacy hardware_verified chỉ true
   khi cả hai quyền hợp lệ; vẫn latch, xóa cached velocity và chỉ phát STOP zero.
   Không tự ARM, acknowledge hoặc resume. Điều kiện motion độc lập, gồm blocker
   encoder DEFERRED, phải được operator giải quyết trước scope này.
3. Thu hồi khi invalid/stale/order failure, mất UART, HELLO/reconnect, hết TTL,
   hoặc explicit revoke. Mất phép đo phải tạo review mới, không auto recovery.
   TTL tối đa 300 s; thao tác nghiệm thu lâu hơn cần approval mới.
4. `connection_epoch_nonce` đổi khi mất tin cậy UART/reboot/order. Firmware và
   geometry proof phải thuộc connection hiện tại. `epoch_nonce` đổi khi revoke
   để chống replay. Fault cảm biến thông thường không buộc readback lại nếu
   connection/hardware vẫn được xác nhận, nhưng cần stationary record/review mới.
5. Grant yêu cầu ba VALID fresh channels, không backlog tích lũy, khoảng release
   >=0,22 m liên tục >=1 s; TEL STOP=true, PWM=0, RPM gần zero, age <=0,5 s và STOP ACK.
   Sau grant latch vẫn phải có fresh-clear window + explicit ACK trong quy trình
   motion được duyệt. Ngưỡng critical 0,05 / early-stop 0,20 / release 0,22 m giữ nguyên.
6. Key được cache trong process. Xóa key file không thu hồi quyền đang cache:
   dùng revoke service/TTL hoặc restart được duyệt. File IO chỉ startup hoặc
   explicit stationary approval; không đọc file trên mỗi cmd_vel callback.

Các services mới: `/ultrasonic/commission`, `/ultrasonic/authorize_motion`,
`/ultrasonic/revoke_commissioning`; status có flags/context/reason/audit bounded64.
Không gọi bất kỳ activation service nào trước approval. Refresh checks không
mở cổng serial khác hoặc tạo Bridge khác.

Review tìm hai lỗi thật và regression RED→GREEN: unsigned envelope replay làm
receipt được dùng lại; repeated ERR tạo urgent STOP vượt retry budget. Đã sửa
envelope schema chính xác + digest canonical signed payload và giữ chung budget
STOP khi đã revoked. Reviewer xác nhận FIXED_VERIFIED, chưa thấy lỗi mới.

## Kế thừa evidence vật lý, chỉ bổ sung phần thiếu

Evidence flash/static-critical/STALE recovery ngày 12/10 được giữ, không bắt chạy
lại nếu hash, channel identity, wiring/electronics và phạm vi kiểm thử còn phù hợp.
Operator kiểm tra scope từng artifact; báo cáo tổng quát không thay cho fault
matrix từng LEFT/CENTER/RIGHT. Baseline refs cho phép HISTORICAL_PHYSICAL; không
ép ngày mới hoặc coi mock là hardware. Current firmware image lịch sử:
`3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d`, candidate ở
`logs/ultrasonic_firmware_prep_20261012_0725/candidate/esp32_robot/`.
Không flash; `/home/nhomtote/esp32_robot` không chứng minh firmware đang chạy.

Còn thiếu current-connection firmware proof và geometry/low-obstacle coverage.
HELLO không phải binary checksum. Nếu readback ảnh hưởng serial owner/reset ESP,
cần approval riêng, owner release và ghi connection mới sau reconnect; không
mở serial song song Bridge. Readback phải thật và file riêng; checker chỉ có thể
kiểm SHA và inode khác image, không phát hiện bản sao giả do người dùng tạo.

CENTER ngửa lên: đo/ghi chiều cao, XYZ/yaw/pitch, ảnh có ruler, vật chuẩn và các
khoảng cách/độ cao/vị trí ngang thuộc hành lang robot. Với motor OFF, dùng bảng
phẳng theo trục cảm biến rồi vật thấp nằm trong đường đi; kiểm cả vùng gần và
hai mép hành lang. Giữ nguyên số TIMEOUT/-1 trong record, đếm unique measurement
uptime, không đếm snapshot lặp. Nếu trục nhìn vượt lên trên vật thấp thì NO-GO;
chuẩn bị đề xuất chỉnh mounting để operator duyệt riêng, không tự sửa TF/dây/góc.
Không đặt một FOV/góc ngửa giả định thay bằng đo thực. LEFT/RIGHT cần continuity
và coverage evidence phù hợp; chỉ kiểm lại phần thiếu/thay đổi.

UST: raw mm được đổi m; 0 UNAVAILABLE / 1 VALID / 2 INVALID / 3 TIMEOUT / 4 STALE.
-1 không phải khoảng cách an toàn. Firmware chưa tách NO_ECHO và too-near ambiguity;
không suy luận free-space từ TIMEOUT. Trong blind zone, mất echo phải BLOCK/latch,
không ép số đo hợp lệ hoặc thay threshold để READY.

## Commands chuẩn bị — chỉ thực thi sau approval phù hợp

Build offline đã thực hiện:

```bash
source /opt/ros/jazzy/setup.bash
colcon --log-base logs/teleop_commissioning_20261015/colcon_log build \
  --build-base logs/teleop_commissioning_20261015/staging/build \
  --install-base logs/teleop_commissioning_20261015/staging/install \
  --symlink-install --packages-select pi_esp32_bridge
```

Sau totet xác nhận motor OFF và duyệt Bridge-only restart: kiểm lại launch/PID,
pane, fuser và cmd_vel sources/deadman. Dừng đúng parent launch trong pane odom,
đợi child đóng và fuser không còn owner; tuyệt đối không kill cả tmux/session,
EKF, SLAM hoặc LiDAR. Nếu owner khác/không release thì dừng, không chạy thêm Bridge.
Lệnh launch trong chính pane odom, khi đã được duyệt và không còn owner:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source logs/teleop_commissioning_20261015/staging/install/setup.bash
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py \
  esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false \
  commissioning_key_path:=/home/nhomtote/.local/share/totet/commissioning/operator.key \
  commissioning_certificate_path:=/home/nhomtote/.local/share/totet/commissioning/hardware.json \
  motion_certificate_path:=/home/nhomtote/.local/share/totet/commissioning/motion.json
```

Các file có thể chưa tồn tại: startup phải khóa, không tự tạo/sign/grant. Sau đó
nghiệm thu UART stationary, R1/STOP ACK, freshness/age, error counters, current
context và one-owner; không nonzero, ARM hoặc fake telemetry. Đây là runtime
validation của patch, chưa phải commissioning hay motion acceptance.

Chuẩn bị review template (offline, không cấp quyền):

```bash
python3 tools/commissioning_operator_approval.py --template
```

Sau khi có proof thật và approval riêng, issuer hỗ trợ `--init-key`, offline
review mặc định và `--issue`; xem `--help`. Signing cần named approval phù hợp
scope, SHA của artifacts, context hiện tại; output mới private0600, không overwrite.
Không cấp scope MOTION_TEST khi motion_safety_conditions còn BLOCKED. Không
đính kèm lệnh ARM/teleop tự động vào signing hoặc service calls.

Rollback chỉ source của lần này: backups trong `backup/`, SHA trước/sau và diff
trong evidence. Khôi phục USB + launch từ `.before` sau kiểm tra SHA/backup mới,
build cách ly rồi restart đúng Bridge với approval. Không xóa auth/tests/history,
không rollback firmware/map/config; bản cũ vẫn hardware_verified=false/NO-GO.

## Điều kiện GO / NO-GO

GO_FOR_STATIONARY_REVIEW: operator motor OFF + startup approval, một owner,
patch load verified, R1/STOP ACK/error/freshness evidence đầy đủ. Chưa đạt hiện tại.
Commissioning cần FW current connection, beam/low-obstacle proof, phần baseline
thực phù hợp và named operator approval. Teleop cần approval motion riêng,
STOP/ARM/deadman/latch acceptance và mọi blocker vận hành được giải quyết.
**Encoder vẫn DEFERRED nên không chứng nhận điều kiện chuyển động.**
Sau nghiệm thu đủ gate mới xin phép teleop tốc độ thấp; map nhỏ lưu tên timestamp,
không ghi đè map cũ. Không start_mapping_tmux.sh khi agv-map-ekf còn chạy.

## PHÊ DUYỆT THƯỜNG TRỰC — operator totet, 15/10/2026

Mục này thay yêu cầu xin lại permission Bridge-only restart ở trên. Operator xác
nhận motor power OFF trong lập trình/kiểm thử tĩnh và cho phép Codex chủ động
restart RIÊNG ESP32 Bridge, kiểm tra UART R1/STOP/ultrasonic và sửa blocker trong
phạm vi safety hiện hữu. Quyền này có hiệu lực qua các phiên Codex, không hỏi lại
khi điều kiện motor OFF còn giữ và operator chưa thu hồi. Luôn kiểm tra đúng
owner/PID, teleop/cmd_vel/ARM state, tránh serial/Bridge trùng và giữ nguyên
EKF/SLAM/LiDAR/TF. Operator xác nhận power; không gọi đó là đo điện của Codex.

Không tự ARM, nonzero, flash firmware, bypass safety hoặc cấp commissioning khi
thiếu evidence/approval phù hợp. Quyền stationary startup không phải motion
approval hoặc hardware acceptance. Encoder DEFERRED không bị bỏ qua. Nếu phải
thay mounting/wiring hoặc thực hiện firmware readback gây reset/mất owner ngoài
restart Bridge, phải phân định phạm vi riêng trước thực hiện. Không DL/RL.

Approval receipt (không phải signed hardware/motion grant):
`logs/teleop_commissioning_20261015/stationary_runtime/operator_standing_approval.json`.

## RUNTIME STATIONARY — 15/10/2026, Bridge đã được restart có phép

Phê duyệt thường trực ở mục trên đã được thực hiện, không còn blocker permission
Bridge restart. Preflight motor OFF do totet xác nhận; Web ARM=false, không có
keyboard teleop process; subscriber cmd_vel 5s nhận0messages/no publisher.
USB by-id CP2102_0001 đúng ttyUSB0, source SHA khớp stagedbuild đã kiểm thử.

Dừng đúng parent launch15595 bằng SIGINT. Shutdown chưa reap child sau10s, nên
script dừng và không mở Bridge trùng; recheck sau đó old15595/15598 đã thoát,
fuser trống/pane bash. Không cần signal bổ sung. Launch mới trong paneodom
agv-map-ekf:1.0, Bridge **32968** dùng stagedinstall, port115200/TFfalse và ba
privatepaths như runbook. EKF15741/LiDAR15841/SLAM16213 startticks giữ nguyên.

Patch load PROVEN: commissioning status field xuất hiện, runtime source fingerprint
`1c8436cdd11febf890fdbfde54304ae010f3f55d33deee9f4e0607f3cc553fa2` khớp import/build.
Read-only parameters xác nhận publish_odom_tf=false/hardware_verified=false.
Một Bridge owner/odom publisher/IMU publisher; scan/scan_filtered vẫn có nguồn.
TF map->odom và odom->base_link vẫn nhận được. rclpy Jazzy MessageInfo không có
publisher_gid nên không claim kiểm chứng unique frame writer bằng collector;
không đổi TF, DDS list không có Bridge /tf publisher.

Hai cửa sổ thật15,002s và10,009s, tổng123 statusrecords: R1 errorcount0, STOP ACK
settled tất cả records; source chỉ settle ACK matching pending STOPseq và OK/
OUTPUT_DISABLED. Safety=true/PWMleft=PWMright=0, ARM GET trước/sau false, không
cmd_vel/nonzero. NewBridge UART log không BAD_FRAME/TOO_LONG/oversized/IOerror
trong khoảng capture14:26–14:31UTC. BAD_FRAME/nhiễu startup lịch sử chưa được
xác định rootcause, không claim đã chữa vĩnh viễn hoặc đổi baud/firmware.

Cửa sổ15s: mỗi channel74 unique measurement timestamps, tất cả VALID/>=release.22;
LEFT.3592–.3716m, CENTER.5302–.5951m, RIGHT.2275–.2922m; maxage.2321s.
Cửa sổ10s sau: LEFT49VALID/.2409–.3716m; CENTER43VALID+6CAUTION/.1615–.628m;
RIGHT49VALID/.2148–.2282m (có dưới release.22). Vì vậy KHÔNG coi clear ổn định
vĩnh viễn; tại CENTER<earlystop.20, approvalnonce đổi, connectionnonce giữ nguyên.
Tất cả grants/hardwareflag false và latch giữ. Không biết vị trí/vật groundtruth
của biến động nếu operator chưa báo; không gọi đó là nghiệm thu beam coverage.

Đã đối chiếu giữ historical physicalcritical/recovery LEFT/CENTER/RIGHT và stale
ngày12/10; manifestpath/SHA ở physical_baseline_reuse.json. CENTER critical lịch
sử80DANGER/.0169–.0394m và RIGHT80DANGER/.0236–.0246m, không cần bắt lặp nếu
hardware identity/geometry không đổi và operator xác nhận continuity. Disk app
SHA3acf70... vẫn là image lịch sử, KHÔNG attest runningbinary currentconnection.
Firmware readback chưa thực hiện; không reset ESP/flash/mở serial thứ hai.

**RUNTIME_VALIDATED_STATIONARY (UART/STOP mới); COMMISSIONING_PENDING; MOTION_NO_GO.**
Chưa tạo privatekey/approvalreceipts hoặc gọi commission/authorize_motion/ACK.
Missingkey log là fail-closed đúng thiết kế, không lỗi cần bypass. CENTERmounting/
lowobstacle geometry và currentconnection firmwareproof chưa đạt. Encoder vẫn
DEFERRED/NOT VERIFIED; không điều tra và không kết luận fault mới hiện tại.
Cần operator giải quyết riêng điều kiện motion bị deferred; không ép GO.

Observer evidence-only có2 lần lỗi metadata trước preflight thành công: callback
đòi attribute/key publisher_gid nhưng Jazzy chỉ cấp timestamps/sequences; sửa
collector ghi NOT_VERIFIED thay vì suy diễn GID. Không đổi productsource/tests.
Không rerun old unit tests/build; không DL/RL. TMUX pipe log đã đóng ở1521bytes,
Bridge vẫn chạy/locked; không restart protected processes hoặc autostart.

Evidence đầy đủ: logs/teleop_commissioning_20261015/stationary_runtime/, bao gồm
preflight_owners/preflight_ros, restart_action, post_restart_owners, loaded_parameters,
post_restart_ros/stability_ros, runtime_validation_summary, ARM GET, physicalbaseline
manifest và approvalreceipt. Next chỉ bổ sung physicalgeometry/currentfirmwareproof
và namedcommission approval; motion approval là bước khác, không tự cấp.

## TRẠNG THÁI CUỐI 14:35 UTC — toàn stack đã dừng ngoài thao tác Bridge

Trong khi chốt checkpoint, PID32968 không còn; tmux server/sessionagv-map-ekf
và EKF/LiDAR/SLAM cũng không còn, ttyUSB0 không owner. Hostbootid vẫn4b9976ae...
(same boot), API trả IDLE. Chưa xác định actor/nguyên nhân dừng; Codex chỉ SIGINT
oldBridgeparent và đóng pipe capture, không killtmux/SLAM/EKF/LiDAR/reboot.
Stationary receipts15s+10s phía trên là evidence trước khi stack dừng, KHÔNG phải
currentactive state. Không restartloop hoặc tự dựng fullstack ngoài scope.

**CURRENT STACK OFFLINE; MOTION_NO_GO; COMMISSIONING_PENDING.** Quyền restart
riêngBridge thường trực vẫn được lưu, không cần xin lại. Dựng lại cảagv-map-ekf
(EKF/SLAM/LiDAR) là scope khác, cần operator quyết định khi chưa rõ lý do session
đóng. Chưa có readbackFW/beamgroundtruth/commission approval; signedgrants0.
Evidence final_runtime_state.json/unexpected_owner_change.json/final_api_readonly.json.

## PHÊ DUYỆT THƯỜNG TRỰC BỔ SUNG — full mapping startup tĩnh

Operator totet xác nhận đã CHỦ ĐỘNG tắt agv-map-ekf trước checkpoint14:35;
không phải crash, không điều tra nguyên nhân. Operator tiếp tục xác nhận motor
power OFF và cho phép Codex chủ động khởi động toàn bộ agv-map-ekf chế độ
ekf_promoted khi cần kiểm thử tĩnh, sau khi kiểm tra không session/Bridge/serial
owner trùng. Quyền startup này áp dụng qua phiên sau, không hỏi lại trong scope
và điều kiện motorOFF còn giữ. Giữ ARMfalse/STOP/watchdog/latch; không motion,
flash/bypass/signedcommission khi thiếu acceptance. Không encoder audit/testsuite
rerun/AI. Đây thay blocker xin phép fullstartup trong các snapshot trước.

Approval/owner receipt: logs/teleop_commissioning_20261015/mapping_stationary/
startup_approval_and_owners.json. Lệnh startup: AGV_NO_ATTACH=1 bash
start_mapping_tmux.sh ekf_promoted. Existing production health gates được giữ;
preflight có thể chặn và không đồng nghĩa motion acceptance.

## Tiếp tục 16/10/2026 UTC+7 — mapping đang chạy, còn blocker thật

Quyền fullstartup tĩnh đã được operator cấp thường trực; không hỏi lại. Operator
xác nhận chủ động tắt phiên trước, không phải crash, không điều tra. Sau lần tiếp
tục lúc17:51UTC, owner/session trống nên khởi động lại đúng ekf_promoted. Hostboot
hiện ec7f1f88-e138-476c-b52e-fa500a5591f9; evidence boot4b9976ae trước chỉ là lịch sử.
Không suy diễn actor lần đổi boot hoặc reuse currentboot proof cũ.

Startup tự chạy health gate nguyên trạng: lần Bridge đầu nhận nonASCII oversized
UART/noodom; bounded retry sẵn có khởi động lại đúng Bridge một lần, odom/IMU/
LiDAR/SLAM/TF hồi phục. Có BAD_FRAMEseq0 khi reconnect, không lặp trong49status
10s sau đó; STOP ACK settled. Nguyên nhân corruption coldstart chưa verified.
Không đổi baud, buffer thresholds, firmware/parser hoặc encoder để che lỗi.

**Preflight FAIL đúng một nhóm: /cmd_vel publisher count1 expected0idle.**
Publisher là agv_mobile_api (PID1209, agv-mobile-api.service); API đang idle/ARMfalse
và không phát message trong observewindows. Node luôn tạo Twist publisher từ
RosBridge init. Keyboard teleop cũng yêu cầu solepublisher, nên không thể bỏ qua
gate count hoặc mở thêm teleop để thử. API Web là subsystem ngoài mapping stack;
chưa dừng/restart. Proposal: tạm dừng đúngunit khi dùng keyboard, không disable
autostart, sau thử khôi phục; WebSTOP tạm không khả dụng nên cần operator review.
STOP vật lý/firmware/Bridgeguard/watchdog giữ; motorOFF bắt buộc. Không tự nới
preflight, PIN/ARM/STOP hoặc sửa Web đã PASS.

Đã restart riêngBridge một lần nữa để nạp readonlykey/certificate/motionpaths từ
runbook: **Bridge8864**, EKF5197/LiDAR5342/SLAM5903 giữ startticks. One serialowner
mỗi USB, không mở Bridge trùng. Current8,003s/39status: R1error0, STOP ACKsettled
39/39, safetytrue/PWMzero, ARM GETfalse, hardware/commission/motionflagsfalse.
Ba channels đều39VALID và>=release.22: LEFT.3750–.3918m, CENTER.4421–.5592m,
RIGHT.2541–.3297m; maxage.2276s. Currentsourcefingerprint1c8436... khớp stagedbuild.
Không claim mấygiây clearrange chứng minh vùng quét vật thấp; targetgroundtruth/
CENTERpitch-height vẫn chưa operator cung cấp. Không gọi commission/ACK/ARM,
không tạo privatekey/tokens hoặc gửi ROScmd_vel/nonzero. Không model/AI/testsuite.

Readback plan cụ thể đã chuẩn bị, CHƯA thực hiện: đọc chỉ app0x10000/296400bytes
bằng esptool5.3.1 đã có trên Pi; không flashwrite, output mới/quarantine, SHA phải
khớp3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d.
Cần đóng đúngBridgeowner, vàoESP32ROMloader/reset, read-flash, resetapp rồi mở
lạiBridge; giữ EKF/SLAM/LiDAR. Quyền ROSstartup không tự cấp ESP32reset/readback
ngoài owner scope ban đầu; cần approval riêng. Mismatch giữNO_GO, không flash
hoặc copyimage để tạo proof. CLIhelp chỉ đọc toolmetadata, không mởserial.

**RUNNING_STATIC; UART_STOP_STATIONARY_VERIFIED; MAPPING_PREFLIGHT_BLOCKED;
COMMISSIONING_PENDING; MOTION_NO_GO; ENCODER_DEFERRED_NOT_VERIFIED.**
Next: operator quyết định quiesceAPI/WebSTOP tradeoff và readback/reset riêng;
cung cấp physicalCENTERlowobstaclegeometry, kiểm release fresh tại approvaltime;
commissioning namedapproval và motionacceptance/encoderdecision là bước sau.
Evidence current: mapping_stationary/final_current_state.json, startup_resume.log,
live_resume_ros.json/final_live_ros.json, resume_configure_bridge.json,
command_ownership_blocker.json/readback_reviewable_plan.json.
