# TOTET 23/10/2026 — MIT acquire chốt BLOCKED; Web và Nav2 readiness

> **Đính chính theo operator 23/10:** tiếp tại
> `logs/room_mapping_20261023/CHECKPOINT.md`. Lấy map cả phòng bằng keyboard;
> không làm MIT hoặc chuyểnNav2. Nav2 đã LOCALIZED/READY và chạy Goal thật11/10;
> NOTVERIFIED bên dưới chỉ nói phiên kiểm tra hiện tại. FootprintX±70/Y±130mm,
> CPRx2~747.8/749.2 (đo tay10vòng), LiDAR150mm so đất đã có; giữ +Xtiến/+Ytrái,
> laserTFyawπ/inflation.15m. **Bỏ yêu cầu đo lại envelope/LiDAR/encoder và đo
> hành lang trong bảng4 cho đợt lấy map này.** Chỉ nêu sai khác hình bao khi có
> bằng chứng. ReviewNav2PENDING không chặn workflow LOCAL_KEYBOARD manual đã có.

UTC+7. Intake07:12:16UTC, kiểm tra chỉ đọc trên boot
add66ff5ee764084b2281d0b8c7fd2d8. Không chuyển chế độ, lưu/chọn map, đặt pose,
ký review, acquire/prepare/ARM/teleop/STOP/Goal production. Không nguồn động cơ,
encoder/firmware/geometry/TF/Nav2 config thay đổi. Đây không phải Nav2 acceptance.

## 1. MIT ACQUIRE — BLOCKED, dừng nhánh MIT theo yêu cầu

Một lượt frontend + API + MUX đã hoàn tất. Journal đầy đủ của service từ
06:40UTC, API PID6005 bắt đầu06:51:43. api_access.json giữ1756 access rows
(1755 từPID6005,1từPID985 cũ; thực tế06:47:27.977921–07:12:16.435860UTC),
không grep-tail35 để suy kết luận. Có7POST từ Android192.168.137.152:

- session20007:02:38.224726 và07:03:52.662666;
- logout20007:03:45.403936;
- STOP20007:02:55.130640,07:06:15.947687,07:06:16.647015,07:06:17.145236.

Không có POST /control/connection hay /control/web_authority trong cửa sổ đó.
11events gồm startup/WS/MAPPING và4STOP của operator; không WEB_READY/acquire
handshake. MUXSTOPPED/sourceNONE/armedfalse, epoch4. Không có bằng chứng API đã
chấp nhận acquire rồi MUX từ chối hoặc UI bỏ sót grant đã cấp.

AIA V345 SHA8a3329132236cadd484ec3ba9f025714c36988b061ee6f22f0521c30c4bb5f38;
app.js/control.js/index.html trong zip byte-equal source release. Native BKY có
38event handlers, WebLink/Clock, byte-equal V344; click acquire nối c.acquire().
Controller cần drive tab, fresh status<=1400ms/state<=900ms, PIN/session, caps,
integer epoch, không connection/acquiring/releasing/source pending/owner khác.
UI enable predicate thiếu một số điều kiện controller (tab/caps/epoch); có thể
im lặng returnfalse ở trạng thái không đồng nhất. **Chưa chứng minh đây là lỗi
Android hiện tại**: caps public manual_drive=true và server epoch4 hợp lệ.

Phân loại: A(no click intent) và B(intent nhưng không POST) chưa phân biệt được
do thiếu Android intent/Clock/WebViewer trace; C(POST401/403/409), D(APIaccept,
MUXreject), E(UIstale saugrant) không quan sát được trong cửa sổ đã thu.
GET200 không chứng minh session/authority; anonymous state.session_valid=false
không chứng minh PIN operator sai. Local AIA đúngV345 không xác nhận APK/assets
đang chạy trên điện thoại; không adb/device access. Lỗi deadman Oct22 là phiên
khác, không dùng thay nguyên nhân acquire hômnay.

Chi tiết: mit_acquire_verdict.json, mit_packaged_structure.json, api_access.json,
intake.json. Không sửa app/builder, không xuấtV346, không tiếp tục debugMIT.
V345 và các AIA rollback giữ nguyên.

## 2. WEB CONTROL — READY để giám sát; motion BLOCKED

IP hiện tại từ wlan0:192.168.137.248/24; Tailscale100.109.41.107 còn gán trênPi.
URL LAN: http://192.168.137.248:8765/control. Không dùng IP.189 cũ trong docs.
API/control cùng service. HTTP/control200/no-store, JS hash-versioned,
servedJS SHA702652f4974927ccd2790e0a4508a9d4b1924f73691f0f65b4e10e0bb62b20ec
khớp source. Browser anonymous WebSocket10Hz nhận ROS thật, mock=false.

Chromium live1366x768 và390x844: CONNECTED, mapSLAM live239x198/.05m, poseTFmap
thật, scan303points ở mẫu cuối,46telemetry packets; không JSexception, không
tràn ngang, STOP luôn trongviewport (54px desktop/50px phone). CDP chặn mọi
HTTP nonGET; actual blocked/requested nonGET=0. ARM disabled/PIN chưa mở là đúng.
Screenshots web_1366x768.png và web_390x844.png; browser_results.json/log/harness.
Đây là Chromium trênPi theo viewport, **không** nghiệm thu Chrome Android/laptop
qua mạng bên ngoài. Reachability Tailscale từ thiết bị khác NOT VERIFIED.

Web đã Nav2-only từ20/10: manual card/WASD bị ẩn/chặn có chủ đích; không phải
D-pad hỏng. Có code/backendWEB manual nhưng chưa có native signed grant phù hợp
để lái hômnay, không tự bật lại hay dùng NAVreceipt cho manual. Giữ Web cũ.
Login/nhậnNAVquyền/ARM/initialpose/Goal/Cancel/STOP không thử live trongturn này;
không suy từ capability=true rằng đã có motion authorization.

## 3. NAV2 READINESS — chưa được kích hoạt

| Nhóm | Kết quả | Bằng chứng/giới hạn |
|---|---|---|
| API/network/ROS thật | PASS | healthok/ros_readytrue/mockfalse, WebGET/WS thật |
| Mapping sensor pipeline hiện tại | PASS |6s: scan vàscan_filtered~10.05Hz, odom19.96Hz, EKF20.01Hz, IMU20.00Hz; timestamp tăng; không audit accuracy/encoder |
| MUX/Bridge ownership | PASS | sole arbiter /cmd_vel publisher, sole Bridge subscriber/UART process; /command/control soleAPI; frozen modules khớp root |
| Map mới đúng môi trường | FAIL | totet trả lời “Không, cần lấy và lưu map mới”; chỉ có5saved maps cũ; chưa có map mới được duyệt |
| AMCL/Nav localization | NOT VERIFIED | hiệnMAPPING; map→odom doSLAM, odom→base_link EKF; AMCL chưa chạy, chưainitialpose Nav |
| Lifecycle/actions/costmaps runtime | NOT VERIFIED |8Nav lifecycle unavailable vàNavigateToPose chưaready, đúng vì chưa chuyểnmode;12package cần thiết hiện có |
| Config/launch/command routing | PASS tĩnh | DWB/Navfn, explicitmap, lifecycle, adapterNAV2 hiện hữu; bash-nPASS, không launch để thử |
| Footprint/clearance thực | NOT VERIFIED | polygon được giữ nguyên; cần xác nhận bao đủ robot/tải và lối đi hômnay |
| SignedNAV2/owner/ARM/startproof | FAIL hiện tại | khôngNAVscope grant/owner/lease/ARM; cachedidleACK khôngfreshstartproof; không ký/cấp thayoperator |
| Goal/Cancel/STOP vật lý | NOT VERIFIED | codeadmission/STOP/cancel đã có và test lịch sử giữ; không gửi lệnh live |
| Pi power dưới tải/STOP distance/obstacle | NOT VERIFIED | voltagepack/throttled tĩnh không chứng nhận hành vi khi chạy |

Không đánh đồng MAPPINGpreflight PASS, poseTFmap trongSLAM, LOCALIZED_READY hoặc
agv-goal-ready với quyền Nav2 và nghiệm thu vật lý.

### Map

Newest saved YAML là maps/totet_20261010_102243.yaml: imagePGM tồn tại,
104x105pixel, resolution.05m, origin[-1.457,-3.192,0], footprintmap5.20x5.25m.
YAML+image SHA023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec;
selection vẫn trỏ file này. Đây là metadata valid, **environment acceptance hôm
nay đã bị operator phủ nhận**. Không xoá/sửa map/receipt cũ; không dùng lại bằng
chứng map20/10 cho địa điểm mới. Four other maps:07Oct EKFtest,29Sep demo,
26Sep navmap,24Sep test; folderfinal_navigation không tự làm map07Oct được duyệt.

LiveSLAM239x198/.05m là vùng11.95x9.90m; chưa phải saved/acceptedNAVmap. PNG
live_mapping.png và old_selected_map.png giữ bằng chứng, không tự suy chất lượng
môi trường. maps_inventory.json có từngimage/origin/mtime/hash. inspect_map()
gắn selected=True mặc định cho từng file được inspect; trạng thái selection
thực lấy config/final_map_path.txt và /api/v1/maps, không lấy cờ mặc định đó.

### TF / Nav2 parameters / policy

Runtime_ros.json: các cặp map→odom→base_link→laser liên tục; Bridge TF=false,
EKF TF=true; laser[0,0,.15]m/yawπ. Graph có2/TF endpoints từSLAM cùng1EKF;
không tự gọi là hai node tranh frame. Probe per-messageGID không thực hiện được:
JazzyMessageInfo làdict chỉ cótimestamp, khôngGID (ros_message_info.json).
Không tạo TFpublisher hay sửa offsets. Nav2 phải dừngSLAM trước khiAMCL sở hữu
map→odom; EKF giữ odom→base_link, staticlaser giữ nguyên.

Config nav2_conservative.yaml giữ: AMCL base_link/odom/map, scan/scan;
DWB10Hz, forward.10m/s, angular.30rad/s, linearaccel.25/decel-.30m/s²,
angularaccel.50/decel-.60rad/s². Smoother20Hz OPEN_LOOP, max[.10,0,.30],
min[-.08,0,-.30]. DWBmin_vel_x=0, vì vậy không tuyên bố planner đã thực hiện
lùi chỉ từ smoother min. Navfn tolerance.10, allow_unknown=true giữ nguyên.

Localcostmap odom/rolling2x2m/.05m, globalcostmap map/.05m; footprint cả hai
X±.07m/Y±.13m, padding.02m, inflation.15m/scaling4. ObstacleLayer /scan,
mark+clear, range.05–2.5m/raytrace.05–3m, height0–.5m; khôngvoxel layer hiện tại.
Inflation không phải phép bù quãng dừng/độ chính xác. Paddedpolygon.18x.30m
chỉ là kích thước cấu hình, không xác nhận hình bao/tải thật hay minimumaisle.
BT totet_nav_direct.xml dùng ComputePathToPose/FollowPath, không RecoveryNode;
behavior_server có spin/backup/drive_on_heading/wait plugins, không tuyên bố
đã có automaticrecovery hoặc né vật cản vật lý PASS.

Outputroute được launcher explicit: velocity_smoother→/command/nav2_raw→existing
Nav2Input→/command/input/nav2→soleMUX→/cmd_vel→BridgeUART. Adapter chỉ chấp nhận
solevelocity_smoother/freshsource timestamp/valid lease. Không launcherlegacy
trực tiếp /cmd_vel.12Nav packages present; lifecycle/Goal thực chờ chuyểnmode.

NAVreview hiện hữu yêu cầu6checks và evidencefileSHA: odometry độc lập, loaded
STOP, cutoff, obstacle/costmap, map environment, supervisedtrial. CSV cũ vẫn
PENDING. Map mới phải có evidence/hash mới. Cutoff17/18 có thể tái dùng nếu
thiết bị không đổi và operator tiếp nhận; không bắt auditencoder/CPR lại.
Signedreceipt phải đúng NAVIGATION_SUPERVISED/NAV2_EXISTING_V1, map/session/
client/boot/UART/epoch, TTL≤300s vàadmissionwindow hiện hữu; PIN/WS heartbeat,
STOP ACK mới, leaseSELECTED, explicitARM vàconfirmedGoal vẫn riêng. Native
grant lúc đọc authorized=false/reasonUART_ERR:BAD_FRAME; không tựreset/bypass.
Backend mit_sessions SHA5650ec10ff8af8d1e509a4ea944b4f89b8bd405a8b096e11fdf58eef58d153fd
khớp bảnnav020 admission trước; reuse regression cũ, không chạy lại toànsuite.

## 4. HARDWARE MEASUREMENTS

Đã hỏi totet số đo envelope vàlốiđi; chưa nhận số đo. Không điền giá trị giả.

| THÔNG SỐ | GIÁ TRỊ ĐÃ BIẾT | CẦN ĐO? | CÁCH ĐO | MỤC ĐÍCH | ƯU TIÊN |
|---|---|---|---|---|---|
| Dài/rộng toàn bộ | ModelX140mm/Y260mm, orientation từng được duyệt | Xác nhận bao hết bánh/tải; chưa có thì đo | Robot đứng yên, thước dây/thẳng: ngoài cùng trước→sau theo+X, ngoài cùng trái→phải theoY; ghi mm, gồm đầu công tác | Footprint bao thật, không xoay polygon theo tên “260x140” | P0 ngay, không chạy xe |
| base_link→4mép | Model trước/sau70mm, trái/phải130mm | Nếu lệch/nhô hoặc gốc không nằm giữa hình bao | Từ gốcbase_link tại tâm giữa trục2bánh đã định nghĩa, đo các khoảng theo+X/-X/+Y/-Y tới mép ngoài; ghi mm vàmép nào | Polygon bất đối xứng nếu thực sự cần; chưa tự sửa | P0 trướcNav |
| Lối đi/khoảng hở | Chưa có | Có | Thước dây ngang vuông góc lối đi, giữa hai mặt vật cản gần nhất kể cả chân/bệ; lấy vị trí hẹp nhất, mm | So hình bao, quay vàmargin với sai số/quãng dừng thật | P0 ngay |
| LiDAR X/Y/Z | TF[0,0,150]mm/yaw180° | Không đo lại nếu mounting không đổi; chỉ khi chưa xác minh/khácthực tế | Thước/vuông từ cùng gốcbase_link tới tâmquét, Xtrước/Ytrái/Ztheo mặt phẳng gốc; không lấy độ cao vỏ làm tâmquét | Giữ scan đúng thânrobot; không tự đổiTF | P1 có điều kiện |
| Từngcell18650/tiếp điểm | INA219 tổngpack~12.29V, không cóV1/V2/V3 | Có trong cửa sổ bảo trì an toàn, không tháo hômnay khiMapping đang chạy | SauPi shutdown dooperator chọn, tắtUPS, rútcharger vàtải; chỉcell tháo rời được theo hãng: đồng hồDCV20V, queCOM/đenthânâm vàV/đỏđầudương từngcell trên mặt cách điện; ghiV1/V2/V3+nhãncell; soi tiếp điểm lỏng/oxyhoá. Nếu packhàn kín/không tháo an toàn thì dừng, không mở/BMSprobe | Phân biệt mấtcân bằng/tiếp xúc với sụt5V; không suy từtổngpack | P1 trước nghiệmthu nguồn |
| Đường5V tớiPi | UPSrated5V5A; chưa đoMIN tạiPi | Có, trong đợt bảo trì được duyệt | Bộ đoUSBinline phù hợp5V5A lắp khi đã tắt; ghiVmin khiPi chạy tải phầnmềm hiện hữu, không thửđộngcơ. Không chọc que vào3Slive/không bypassBMS | Undervoltage trước đây không được giải thích bằngHTTPfix | P1 trước thửcó tải |
| Quãngđường/góc độc lập | Chưa có nghiệmthu; wheelr.034m/track.218m giữ nguyên | Cần evidence còn thiếu theo review, không auditencoder | Chỉ saumanualapproval: mốcđầu/cuối+thước(m/cm), hướngmốc+thướcgóc(°), đốichiếu bagoffline bằng workflowđã có | Odometry acceptance choNav2, khôngsửaCPR | P0 trướcNAVgrant, không chạy ngay |
| STOP dưới tải/clearance | Chưa có thời gian/quãngdừng thật | Có saumanualapproval | Dùng checklist cũ tạiNAV.10m/s, videoFPSbiết trước+mốc/thước; ghi thời gian từnhả/STOP tới đứng yên(s), quãngdừng(cm), tải vàkhoảngtrống; khônglấyACK/PWM0 thay | Commissioning STOP/obstacle margin | P0 trướcNAVgrant, cần duyệtthử |

Wheelr.034m, track.218m vàencoder không đo/audit/calibrate lại. Ultrasonic vẫn
OPTIONAL_TELEMETRY. Nguồn động cơ do totet quản lý; không hỏi lặp switch.

Power hiện tại: get_throttled0x0, INA219 tổngpack~12.29V. Kernel hômnay có
CP210xrequest0x12status-110 lúc06:45:31.589433 trướcBridgePID4483start06:45:34;
chưa thấy kernelUndervoltage hômnay. Oct22 có38Undervoltage ở2boot trước; đây là
lý do cầnđo nguồn, không chứng minh acquire đang hỏng do nguồn. Không quétI2C
hoặc mởUART/đo live3S. Spec tham chiếu chính hãng:
https://www.waveshare.com/wiki/UPS_Module_3S (3cell nối tiếp, regulated5V5A);
search truy cập được, trực tiếpwiki trả403; không bịa thêm thông sốcell.

## 5. NEXT COMMANDS — chỉ đọc

```bash
cd /home/nhomtote/robot_ws
hostname -I
tmux list-sessions
curl -fsS http://127.0.0.1:8765/api/v1/health
curl -fsS http://127.0.0.1:8765/api/v1/nav/status
curl -fsS http://127.0.0.1:8765/api/v1/localization/readiness
python3 tools/map_selection.py show
vcgencmd get_throttled
journalctl -u agv-mobile-api.service --since '10 minutes ago' --no-pager
```

Không cần rerun fullMappingpreflight/encoder checks. Không thực hiện lệnh có
PIN/token/POST. Browserlaptop/điệnthoại mởURLLAN trên, reload bình thường để lấy
hash-versionedJS; không yêu cầu setPIN hoặc restartAPI chỉ vì đang giám sát.

## 6. SAFE CHANGE PLAN — chưa thực thi

1. Totet hoàn thiện/duyệt map mới qua manual đã được cấp quyền riêng. Khi dừng
   vàtotet chọn lưu, dùng save_ekf_map.sh cósẵn (tênUTCmới/nooverwrite), validate
   YAML+PGM vàmap_quality_report. Không autosave/chọnmap trongturn này.
2. Thu hình bao/lối đi; nếu cần sửafootprint/TF, đề xuất diff vàđợi duyệt trước.
   Phầnphysicalreview giữ workflow cũ, không ký/tickthayoperator.
3. Saumapmới được duyệt vàtotetcho phép chuyểnruntime: dùng launcher
   --reuse-core /ABS/NEW_MAP.yaml. Nó kiểmidle→prioritySTOP/freshACK→dừngchỉSLAM
   window9→renameagv-map-ekf thànhagv-core; giữBridge/MUX/API/EKF/LiDAR/filter/
   relay/staticTF/chassis; tạoagv-nav với AMCL/mapserver/Navnodes+2lifecycles.
   Không tạo publishercmdvel/UARTowner trùng. Đây là bước cầncho phép theo
   mục5yêu cầu hiện hành củaoperator, chưa được thực thi.
4. Operator initialpose thật trênmapmới→AMCL/scan/TF/lifecycleready; sauđó mới
   post-localizationpreflight. Receipt/authority/ARM/confirmedGoal chỉsau6review
   checks thật; Cancel/STOP/thửGoalcógiámsát cần nghiệmthu riêng.

Runbook docs/NAV2_STARTUP_RUNBOOK.md sửa hướng dẫn cũ bậtBridgeTF/tắtEKF sai
kiếntrúc reuse-core, bổ sung mapmới vàbarrierchếđộ. Không sửa launcher/config.

## 7. Thay đổi / kiểm thử / rollback

Production executable/config15SHA trong protected_before.json giữ nguyên;
không deploy/restart/buildROS. Không AIA mới, V345SHA giữ nguyên.
FinalGET07:30:55UTC: cùngbackend8bab3de1475fce934d1c85c5/API6005, MUX3005,
Bridge4483; MAPPING/rosreadytrue/mockfalse, epoch4/ARMfalse/noowner/outputZERO.
15events gồm4WSconnect/disconnect doobserver bổ sung; không grant/ARM/Goal mới.

Thêm duy nhất harness/evidence/checkpoint trong foldernày; cập nhật master/daily
vàrunbook. Một sửa công cụ chẩn đoán có bằngchứng: tools/mit_control_trace.py
trước giả địnhMessageInfo.publisher_gid, liveJazzycallback thực làdictkhôngGID;
probe bịAttributeError. Thêm message_gid() hỗ trợdict/object/missing, ghiNone
khi không cóidentity; khôngsuypublisher từnguồn khác. Input/STOP observer không
crash vìtrườngthiếu nữa. KhôngsửaMITapp hoặc safety. Regression thêm vào
test_transport_boundary.py; chỉ3tracechecksPASS/12deselected, py_compilePASS.
Livecallbacks khôngđược kích bằngnonzero/STOP thật đểtest. browser_readonly.py
live46packets/twolayoutsPASS; syntaxstartNav/savehelperPASS. Dùnglạicác test
NAVscope/STOP/epoch trước vìproductioncodekhôngđổi, khôngchạylạifullsuite.

Rollback observer/test vàrunbook: copies trong rollback/; chỉ phục hồi đúng3file,
không cần reloadservice. Stopobserver để dừngtrace, không ảnhhưởngROSowners.
Mappingruntime khôngđổi nênkhôngcần chuyểntrảruntime. Nếu sauđây đã chuyểnNav2,
khôngkillngược tựđộng; idleSTOP/disarmed/noowner→thốngkêowners→xinphép dừngNav2
trước dựnglạiSLAM trêncore; không chạyMappingchồngAMCL.

SHA256SUMS.txt bao gồm evidence/sourcechẩnđoán/runbook; protected_final.json
so sánh15protectedfiles. Không dùnghash thaynghiệmthuAndroid/xe/nguồn thật.
AGV_ROS2_PI5_PROJECT_CONTEXT_v3.md không tìmthấy trongworkspace/homeinventory;
kiếntrúc dùng AGENTS/master, source/runtime vàràngbuộc operator hômnay. Nhật ký19
có logs/session_checkpoints/AGV_PROGRESS_2026-10-19.md;17/22/23 đốichiếu checkpoint
liênquan. Đọc theo phạmvi user, khôngaudit dependency/cache/toànMarkdown;
context_scope.json giữ trạngthái PARTIAL, khôngfake fullread/readyPASS.
