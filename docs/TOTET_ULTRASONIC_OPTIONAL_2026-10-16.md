# TOTET — ultrasonic OPTIONAL, 16/10/2026

**OFFLINE_VERIFIED / STAGED_NOT_DEPLOYED / MOTION_NO_GO**.
Quyết định mới của totet thay thế các TODO commissioning/đặt vật CENTER cũ:
ngừng sửa/commissioning sensor; ba cảm biến chỉ là telemetry/diagnostic tùy chọn.
Không encoder/power/AI/Web UI work, không thay mounting/firmware hoặc thresholds.

## Dependency đã sửa

- Reuse guard/parser/diagnostic hiện hữu, không thêm serial owner hay ROS Bridge.
  `optional_ultrasonic.py` chỉ adapter AUX, dữ liệu mất/lỗi là UNAVAILABLE/INVALID;
  không giả VALID hay CLEAR. Checksum và core TEL parser giữ nguyên.
- Bridge có readonly `ultrasonic_role`: `OPTIONAL_TELEMETRY` (default mới) hoặc
  `LEGACY_INTERLOCK` để rollback. Optional không load commissioning key hay cấp
  receipt; commission/motion-authorize/acknowledge routes bị từ chối, không đọc
  approval files. Invalid/reordered UST không đổi transport connection context.
- `/robot/safety_status` cung cấp UART/STOP ACK, stationary, command boundary và
  boot/source/connection context, không gọi optional sensor snapshot. Sonar
  status riêng giữ ba kênh; mất/exception optional không làm mất core status.
- MUX đọc endpoint robot trước, legacy endpoint chỉ compatibility. API poll
  transport riêng và dùng context đó cho lease chưa ARM. Web/source access và
  SLAM quan sát không yêu cầu sonar commissioning. Không sửa frontend.
- Profile optional hiện **luôn khóa nonzero ở Bridge**, MUX health=false cho
  motion, API ARM/worker deny với `INDEPENDENT_STOP_NOT_VALIDATED`. Diagnostic
  commissioning `NOT_REQUIRED`. Không dùng parameter boolean để mở motor;
  không tự cấp motion khi sensor trở thành optional.
- AUX TEL malformed/nonfinite/ngoài miền Float32 được đánh dấu sentinel -1,
  giữ safety/PWM/core telemetry. Chỉ sau checksum hợp lệ; core numeric/checksum
  lỗi vẫn reject. Không sửa parser/counter/CPR/calibration encoder.

Files: `src/pi_esp32_bridge/pi_esp32_bridge/{cmd_vel_usb.py,optional_ultrasonic.py}`;
launch `usb_serial_bridge.launch.py`; `src/totet_command_arbiter/.../node.py`;
`mobile_app/backend/{agv_mobile_api.py,web_ultrasonic.py}`; hai test files mới
`test_optional_ultrasonic_dependency.py`, `test_optional_sonar_transport.py`.
Guard, authorization implementation, protocol parser, Web UI và firmware không đổi.

## Interlock còn thật và điều kiện trước motion

Legacy host Bridge/MUX/API gắn motion với guard hardware_verified/release,
commissioned + motion_authorized; UST order fault từng revoke transport context.
Những dependency đó được tách trong profile mới. Legacy được giữ để rollback,
không tiếp tục commissioning hay khai thác các key/cert đó cho profile optional.

Candidate firmware source trên disk có sonar poll/TEL/UST, còn safetyStop được
điều khiển trong motor watchdog path. Đây không phải attestation binary đang
chạy; không flash/readback/reset hoặc sửa firmware trong nhiệm vụ này.

Không Nav2 trong manual mapping, nên LiDAR đưa vào SLAM không tự tạo protection.
Phải nghiệm thu lớp hazard/STOP độc lập Nav2 trước cấu hình cho phép motion:

1. Scan/TF timestamp + stale/invalid/missing handling và coverage phù hợp
   tiến/lùi/quay, vật thấp/near-field/blind zones. UNKNOWN phải chặn motion.
2. Đường dừng sole-MUX→strict Bridge→R1 STOP/ACK, fault latch/reconnect/reboot,
   watchdog và deadman; emergency cutoff thật giữ độc lập Web.
3. Đo phản ứng dừng và khoảng dừng thực trong phạm vi vận tốc hiện hành, dưới
   tải mapping, với motor/motion approval riêng. Không lấy pytest làm chứng cứ.
4. Motion authorization riêng theo boot/connection, không gắn sonar certificate;
   vẫn cần explicit ARM, source lease và STOP handshake. Chưa triển khai gate này.

Đây là blocker **INDEPENDENT_STOP_NOT_VALIDATED**, không phải yêu cầu tiếp tục
commissioning ultrasonic. Chưa có protector thay thế nên code không có nhánh
cấp motion trong profile optional, dù người dùng sửa flags của sensor.

## Verification và runtime

13 unique unit tests mới PASS: run12 trước và case biên Float32 cuối1PASS;
ROS domain181/loopback1PASS, fake serial và module optional unavailable, status
robot vẫn trả về, MUX đọc đúng endpoint, sole publisher và motion=false.
Không chạy lại UART192/commissioning41/arbiter50 hay suite cũ khác.
Build2packages PASS6.38s; sau sửa biên Float32 chỉ rebuild BridgePASS3.31s.
Python syntax/import kiểm tra; review độc lập đóng finding Float32 overflow.
Source bound theo setter Jazzy `3.402823466e38`, không dùng FLT_MAX rộng hơn.

Runtime production **chưa reload**: Bridge11931/MUX10248/API6630 giữ code RAM
legacy; EKF12334/LiDAR12560/SLAM13349 giữ owner. Motor OFF theo operator,
ARM=false, commands_enabled=false. Không gọi service commissioning, không ARM,
không mở thêm serial; isolated smoke dùng fake transport/domain181, không LIVE.
Không khẳng định robot runtime đã vận hành ở profile optional.

## Migration/rollback tối thiểu

Staging: `logs/ultrasonic_optional_20261016/install/setup.bash` (Bridge và MUX).
Trước migrate kiểm đúng owner/port, motor OFF/ARM=false, output zero/STOP ACK;
không chạy thêm launcher legacy cạnh MUX. Reload đúng Bridge+MUX+API bằng staged
code theo ownership, giữ EKF/SLAM/LiDAR/TF/map và sole publisher `/cmd_vel`.
Bridge args giữ USB0, `publish_odom_tf:=false`, `require_command_arbiter:=true`,
thêm `ultrasonic_role:=OPTIONAL_TELEMETRY`; profile này **locked**, không motion.
Kiểm general status mới trước source switching; không fallback sensor status
như bằng chứng motion. Không provisioning sonar key/certificate nữa.

Chuyển sang cấu hình thực sự motion-capable independent là bước khác, cần các
bằng chứng protector và approval trên; không được mở bằng một flag unchecked.
Rollback controlled: dùng `LEGACY_INTERLOCK` cùng correct overlay/owner hoặc
backup trước patch; giữ commissioning legacy fail-closed, thresholds và UART
unchanged, không restore quyền motion. Source SHA thay đổi không tái dùng grant
cũ. Không delete models/maps/evidence/key hoặc restart protected nodes vô cớ.

Evidence/backup/SHA/diff/ledger: `logs/ultrasonic_optional_20261016/`.


## Milestone offline tiếp nối — motion binding, 16/10/2026

Chỉ sửa `totet_command_arbiter/node.py` và thêm5cases trong
`test_node_health.py`. Equality cũ có thể chấp nhận binding hai phía cùng thiếu
ID (`None == None`), nonce rỗng hoặc sai kiểu. Nay4field host_boot_id/source_sha256/
epoch_nonce/connection_epoch_nonce phải là string không trắng trước khi so sánh.
Đây là kiểm tra presence/type, không là xác minh firmware/physical approval hoặc
motion authority mới. Không đổi topic, thresholds, STOP/ACK/watchdog/deadman,
source lease, ARM, Bridge/API/ultrasonic hoặc kiến trúc safety.

RED3→GREEN5; old test1deselected. Python syntaxPASS; build riêng MUX1packagePASS
4.54s và staged prefix kiểm tra. Không chạy lại13unit/1ROS hoặc suites cũ; SHA
checkpoint matched trước sửa. Synthetic health evaluation không tạo ROS node,
serial hoặc publisher. Runtime không kiểm thử/restart/deploy trong chặng này.

Hazard detector và hazard→independent STOP chưa có implementation; source chỉ
có STOP ưu tiên/watchdog/ACK hiện hữu và khóa optional motion. Authority nguồn
HMAC/lease/epoch đã có, authority motion độc lập chưa có. Missing/stale/invalid
ultrasonic vẫn telemetry optional; giữ hard motor deny đã PASS. Không tiếp tục
commissioning. Lớp dừng thực/coverage/braking và motion authority vẫn BLOCKED/
NOT_TESTED; cần thống nhất phạm vi implementation theo thiết kế đã ghi trước
trước tích hợp vào safety path. MOTOR OFF/ARM=false/MOTION_NO_GO giữ nguyên.

Evidence/backup/SHA/diff: `logs/motion_binding_20261016/`; không tạo báo cáo lặp.


## Scope operator mới — 17/10/2026: giữ kiến trúc hiện hữu

Dừng đề xuất/triển khai Detector hoặc Motion Authority mới; không quay lại
commissioning sonar. Teleop9Oct có proof thật nhưng admission lúc đó khác MUX:
Web direct cmd publisher được dừng, keyboard là nguồn manual. Core EKF/SLAM/TF
không cần viết lại. Hiện chỉ API988 IDLE/boot mới, Bridge/MUX vắng tại quan sát.
OPTIONAL hiện hard-deny tại Bridge.motor_interlock_clear, MUX.health và API ARM
checks; không có config-only motion enable. Weblivefalse đã có từ10Oct, không
được quy thành regression mới. Giữ buildR1/MUX và toàn bộ STOP/watchdog/deadman/
ACK/solepublisher; không dùng legacy CMD backup làm rollback firmwareR1.
Phương án ít thay đổi: xác minh runtime tĩnh bằng existing builds khi được thực
hiện; chỉ review policy mappingmanual của gates hiện hữu sau khi safety thay
thế/giới hạn thử supervised được operator xác minh và duyệt riêng. Quan sát
LiDAR/map hoặc chỉ có người giám sát không tự chứng minh bảo vệ chống va chạm.
Chưa sửa source/config, không restart/serial/tests/build/motion. Giữ MOTION_NO_GO.
Evidence: logs/motion_binding_20261016/existing_architecture_review_20261017.json.


## Runtime tĩnh phục hồi — 17/10/2026 (scope operator hiện hành)

Đã startup đúng `agv-command` + `agv-map-ekf ekf_promoted`, không launcher legacy.
Overlay Bridge OPTIONAL + MUX motion-binding mới, strict boundary=true,
Bridge TF=false. Bridge9625/USB0, MUX7543 sole `/cmd_vel`, API9947,
EKF9926, C1/USB1 10172, SLAM10930. Một SLAM owner có hai endpoint /tf;
không phải hai stack. TF map→odom→base_link→laser đúng owner.

API sau reboot HTTP còn nhưng ROS init thất bại: tailscale0 chưa sẵn sàng tại
boot. Restart riêng API theo standing static approval đã phục hồi ROS; không
sửa service/DDS/source hoặc PIN. Phiên đăng nhập cũ cần mở lại sau reload.
Bridge lần mở đầu nhận UART sai định dạng; runbook retry đúng một lần đã phục
hồi /odom+IMU. Retry startup có một host invalid-R1 frame-too-long; không kết
luận nguyên nhân vật lý/UART đã sửa. Không điều tra encoder hoặc reset firmware.

LIVE capture25s: odom20.00Hz, filtered20.01Hz, scan/filtered10.02Hz, map0.53Hz;
123 `/robot/safety_status` responses, STOP ACK10.07ms, stationary_verified=true,
strict owner_fault=false, MUX graph_errors=[]/output[0,0]/armedfalse.
General safety endpoint OPTIONAL fresh, motion_permitted=false. Browser thực
Chromium desktop1366×768/mobile390×844 PASS mapLIVE/laser/poseTF/safety, noPOST.
Nguồn WEB→KEYBOARD→MONITOR chưa có bằng chứng thao tác PIN operator trong chặng
này; transport/key/graph đã sẵn sàng và không yêu cầu ARM để chọn nguồn.
Deadman/lease implementation + receipts cũ giữ nguyên, không rerun; phản ứng
động cơ/deadman vật lý NOT_TESTED trong motor-OFF capture này.

Motor còn chặn bởi policy hard-deny Bridge.motor_interlock_clear, MUX.health
OPTIONAL luônfalse, API INDEPENDENT_STOP + MOTION_APPROVAL luônFAIL; thêm
live_commands_enabled=false, chưa source lease/ARM. Đây không phải sonar hỏng
hoặc AMCL blocker: NAV2_LOCALIZATION=NOT_REQUIRED_IN_MAPPING. Không commissioning
sonar nữa, không có config-only enable và không tự cấp approval của boot.

Đường ít thay đổi: giữ runtime/R1/MUX hiện hữu, trước motion cần operator review
cách bảo vệ hoặc giới hạn thử manual có giám sát: khu vực trống được kiểm soát,
người trực cutoff thật, kiểm chứng STOP/ACK/deadman/lease mất kết nối, tiến/lùi/
quay và khoảng dừng trong giới hạn hiện hành theo approval motor/motion riêng.
STOP ACK tĩnh không chứng minh braking hay vật cản; LiDAR đưa vào SLAM và người
quan sát không tự tạo/kiểm chứng automatic collision protection. Chưa có chứng
cứ bảo vệ thay thế được nghiệm thu nên giữ hard-deny. Sau khi phương án an toàn
được chấp thuận mới review thay đổi nhỏ policy gates hiện có; không Detector,
Authority/controller/framework mới, không UART CMD rollback. Không coi approval
startup tĩnh là motion approval. Chưa đủ điều kiện bắt đầu teleop lấy map.

Không đổi source/config/Web/firmware/map; không build hoặc chạy lại test đã PASS.
Chỉ thêm evidence launcher pin overlay, observer read-only/browser và checkpoint.
Evidence `logs/mapping_resume_20261017/` (startup, steady capture, browser, owners,
source SHA, launcher.diff, progress.json). MOTOR OFF / ARM=false / MOTION_NO_GO.
Rollback: scope tĩnh, owner-safe Bridge/MUX reload về build trước giữ motor khóa;
không dùng UART legacy CMD backup với firmware R1, không restart EKF/SLAM/C1.


## Focused manual policy review — 17/10/2026, chưa triển khai

Đã xác nhận3hard-deny và API ARM còn gọi ultrasonic_acknowledge; sửa chỉ boolean
ở MUX sẽ không khôi phục motion. Đề xuất scope manual-supervised dùng verifier
ký/binding/expiry có sẵn, không dùng sonar sequence/age/release/commissioning;
Bridge xuất authorization trên general safety, MUX/API dùng cùng proof. ARM
admission cần STOPACK+stationary; lúc đang chạy cần freshness/lease/deadman/
knownfault/transport+approval còn hiệu lực, không yêu cầu RPMzero liên tục.
OPTIONAL chỉ là telemetry, không quyết định permission; legacy/auto giữ nguyên.
Không controller/Detector/framework mới hoặc grant tự sinh. Chưa sửa source,
chưa test/build/reload; chờ duyệt policy cụ thể và evidence vật lý trước activate.
RuntimeMAPPING/armedfalse/outputzero. Một snapshot API ZERO_TELEMETRY FAIL với RPMleft≈5789, PWMleft/right0;
snapshot cuối RPMleft0/PASS. Chưa xác định transient, không audit encoder hoặc
bỏ protection; khi fault tái xuất hiện phải chặn. ENCODER DEFERRED.
STOP vật lý/cutoff và motor response/mấtlệnh/timeout/braking trên đường MUX mới
chưa được chứng minh bằng9Oct forwardteleop hay staticACK. Nghiệm thu ngắn nhất:
kiểm cutoff vật lý motorOFF; sau approval bench riêng, operator tự ARM/thử chậm
trên giá kê an toàn, nhả phím/k/space, mấtlease/kết nối và cutoff; không tựresume.
Chỉ sau đó trial sàn trống có người trực cutoff, đo khoảng dừng dưới mapping.
Không Codex nonzero/ARM/activation hoặc commissioning sonar trong chặng này.
Evidence logs/mapping_resume_20261017/manual_policy_review.json. MOTOR OFF/NO_GO.


## Reboot recovery + INITIAL_TRIAL offline — 2026-10-17T15:13:55.910254+00:00

Boot 17cd24b4-2774-4790-85f5-9ce162b90eda độc lập bootcũ. Key32byte0600/parent0700/MUXdistinct còn
hợp lệ; không tạo key mới.9SHA khớp baseline trước sửa mới. Globalcommands vẫntrue,
ARMfalse. Totet hiện tại xác nhận MOTOROFF/duyệtstartup tĩnh. Existingrunbook
MUXtrướcBridge, đúngstagingcũ/manual_policy, ekf_promoted. API984 đãROSinitialized
nên giữ, khôngreload/PINchange. Lần graphdiscovery đầu topic chưa thấy: thao tác
đầu dừng trước mapping; retryprobe sau xác nhận soleMUX, khôngstartupMUXtrùng.
Một boundedBridge retry hiệnhữu do odomgate; startup BAD_FRAMEseq0 giữhistory.
MappingLIVE/odom20.01Hz/scan10.01Hz/map/TF PASS, solecmd_vel, ownerfaultfalse;
STOPACK~10.44ms/stationarytrue/RPM+PWMzero. ERRcount1startup không claimfixed.
Capture tĩnh không là motorstop/brakingacceptance. Evidence logs/manual_policy_20261017/reboot_final_20261017T150153Z.

Đã xác nhận circular-admission nếu command_loss_stopphysical phảiPASStrướccấp
quyền lầnthử đầu: issuer MANUAL_CHECKS và verifier physical_checks alltrue;
legacyMOTION_TEST đòi sonarcommission, không là đườngtrialOPTIONAL. StaticACK/
faketests/09Octforward không tự là currentmotorcommandlossPASS. Không giảcờ.
Totet đã duyệt riêng “Duyệt sửa offline và targeted tests” cho INITIAL_TRIAL.

ĐÃ IMPLEMENT OFFLINE trong4file hiện hữu: issuer, AuthorizationGate, CmdVelUSB,
MUXnode; newtest tools/tests/test_initial_trial_manual.py. SameMANUAL_SUPERVISED
scope/key/binding/revoke. Signedacceptance_stageINITIAL_TRIAL giữ command_loss_stop
false, cutoff+supervisedtrue thật, KEYBOARDonly, TTL<=60s, fixedsignedlimits
linearabs<=.03/angularabs<=.05. Bridge/MUX harddeny vượtlimit→STOP/revoke;
không chỉ CLIlimits. Fullacceptance mặcđịnh giữ all3checksTrue, TTL300, oldlimits;
compatibilitynan→zero unchanged đã RED→GREEN regression. Khôngnewcontroller/
framework/sensorcommission; không độngencoder/firmware/Web/API/Nav2.

42 NEW testsPASS0.91s, nooldsuitesrerun. Full2packagebuildPASS6.49s; finalBridge
sourcefixbuildPASS3.66s; stagedimport+syntaxPASS. Diff/backup/before+afterSHA,
officialCLIinitialtemplate, runbook trong logs/manual_policy_20261017/initial_trial_20261017T150501Z. Secretkhônglog; synthetickeys/
receipts chỉ tempfiletest, không sản xuất receipt thật hoặc gọiactivation.
RuntimeBridge/MUX vẫn OLD_RAM policy/ctxsourceSHA99c4516c...; KHÔNGreload initial
policy, không ký/nạpapproval/ARM/nonzero. Approvaloffline không là runtimepolicy
deploymentapproval. Newreviewdraft allphysicalfalse/sourceSHAUNVERIFIEDpending
deploy; currentmotorOFF+ARMfalse flags theoactualreply/read đượcghi đúng.

Hardwareidentitydraft từ actualUSBudev/config, chưareviewphysical; oldimagefa720
readback kháccandidate3acf, cần existingflashreceipt/continuity thật; khôngmặcđịnh
ROMreadbackmới hoặc sonargeometrygate. supervised_trial là điều kiện thử hiện tại,
không completedtrialtrướcapproval. command_loss_stop được thử trong initialtrial
rồi fullacceptance sau, không giảđãPASS.
NEXT: duyệt controlledruntime migration CHỈ Bridge+MUX sang logs/manual_policy_20261017/initial_trial_20261017T150501Z/install, giữ
EKF/SLAM/C1/TF/API/PIN; currentcontext/sourceKEYBOARD phảilấy mới ngaytrướcký.
Sau deployment cần actualcurrentcutoff/supervisedconditions + reviewedFW/HWproof
rồi officialinitialreceipt; operatorARM/motion riêng. Noautomaticrenew/upgrade.
ENCODER_DEFERRED/OPTIONAL/MOTION_NO_GO; dailyfullMarkdownaudit vẫnINCOMPLETE
separate task, khôngPASSgiả.
