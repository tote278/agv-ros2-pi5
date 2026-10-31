# TOTET Web + RViz — DEPLOYED; nghiệm thu vận hành mới còn chờ operator

Ngày làm việc UTC+7:25/10/2026. Deployment cuối UTC24/10. Xem OPERATOR.md để thao
tác; changed_files.json / patch.diff / source_sha.json để review đúng7file.

## Baseline được công nhận và bảo vệ

Totet xác nhận RViz đã điều hướng thật qua nhiều tọa độ/hướng. Raw BT log còn ba
`Goal succeeded` tại19:07:40.562637,19:07:54.354828,19:08:42.558663UTC24Oct:
`/home/nhomtote/.ros/log/bt_navigator_73634_1792865439547.log`.
Bản chụp/hashes trong historical_*.log, historical_hashes.json. Không đổi fact
này thành mockPASS hoặc yêu cầu nghiệm thu lại. Các Goal SUCCESS11Oct cũng giữ.

Đóng băng trước sửa: baseline.json, ros_baseline.json, protected_sha.json và
backup/7file. Map10Oct, signed acceptance6VALID, MUX ZERO fix, thông số Nav2,
Bridge/EKF/LiDAR/AMCL/map, encoder/firmware không sửa. No agent PIN/sign/lease/ARM,
NavigateToPose/InitialPose hoặc nonzero tới production.

## Chẩn đoán FAULT sau thay vị trí

Chuỗi được log xác nhận:19:08:16.921465 BT abort → `_nav_status_callback` đặt
nav_stateFAILED → `CommandArbiter.sync` đặt FAULT.19:08:42.558663 vẫn có một
GoalSUCCESS thật sau đó. AMCL nhận InitialPose19:08:44.229138,19:09:38.914119,
19:09:58.370245; các Goal tiếp theo có abort/halt follow_path.19:10:00.974205
WEB_IDLE_TIMEOUT xảy ra riêng với idle30.0428s/TTL81.876s/hb.925s/ARMtrue,
MUX vẫn SELECTED trước release.19:12:02.156563 một idle khác sau review mới,
ARMfalse/TTL193.29s/hb.577s. Không gộp chúng thành lỗi encoder/hardware hoặc MUXZERO.
Không có mốc log độc lập ghi chính xác lúc operator nhấc xe; không bịa quan hệ
nhân quả vật lý từ các timestamp này. Lỗi phần cứng mới KHÔNG được chứng minh.

Operator đã tự POST STOP trong phiên này. operator_stop_verified.json có ACK
confirmed, commandSTOPPED, navFAILED lịch sử vẫn giữ, noowner/noGoal/DISARMED,
PWM0/0 mới. Đây là xác nhận latch lỗi cũ, không thử lại STOP dưới tải. Không tự
xóa hardware fault. Luồng mới dùng cùng STOP/release trước đổi pose/mode.

## Thay đổi đã triển khai

1. `mobile_app/backend/agv_mobile_api.py`:
   - Giữ routeAPI `/nav/goal`; mode WEB/RVIZ ràng buộc vào một grant NAV2 qua
     field navigation_client của `/control/source`, mặc định RVIZ. Đổi mode khi
     owner còn tồn tại bị từ chối; không cướp owner hoặc giữ ARM cũ.
   - Reuse subscriberAPI `/goal_pose`, chỉ forward sang `/navigation/rviz_goal_admitted`
     khi grantRVIZ/owner/PIN/TTL/idle/epoch/ARM/MUX/health hợp lệ và click mới sauARM.
     Native BT giữ xử lý Goal/preemption; API không phát một ActionGoal thứ hai.
   - WEB Goal bị chặn khi grantRVIZ. Raw RViz bị chặn trước BT khi grantWEB/noowner.
     Kiểm tra pub/sub graph fail-closed. No new cmd_vel publisher/MUX/controller.
   - Reuse publisherAMCL `/initialpose`; subscriber `/navigation/initialpose_request`
     cho RViz nhận pose chỉ sau STOP/noowner/DISARMED/fresh PWM+RPM0, không Goal.
     Web endpoint có cùng guard; xóa previews/queue, tăng epoch trước pose mới,
     chỉ nhận AMCL/TF mới để LOCALIZED; HTTP200 không coi là hội tụ.
   - Action response/feedback/result có generation; callback cũ không ghi đè Goal
     mới, GoalID chỉ lấy từ action server, reset ID cũ khi mới SENDING.
   - Web dùng BT mặc định của server giống RViz, không tự đổi sang BT recovery khác.
   - Phân biệt initialARM với continuation cùng ARM/lease/epoch/map/context. Chỉ
     khi mọi điều kiện còn hợp lệ, current idle telemetry mới, đúng historical
     matchedSTOP, mới cho tiếp tục mà không ARM lại. ACK lịch sử KHÔNG được gọi là
     ACK mới: Bridge hiện hữu vẫn gửi primerZERO và đòi ACK+executedZERO mới trước
     PWM/nonzero cho mỗi lần khởi động lại chuyển động. Không gia hạn deadline
     proof/signedTTL/MUX/heartbeat. Receipt/idle hết thật thì deny ngay tại endpoint,
     kể cả trước tick thu hồi background50ms; không hồi sinh grant đã hết hạn.
   - Bỏ fallback `_safe_stop_worker` gọi agv_stop.sh khi không có MUX. Thiếu MUX
     trả UNCONFIRMED, không tạo publisher ngoài soleowner, không giả STOP ACK.
2. `mobile_app/backend/rviz_goal_proposals.py`: `/control/preview` hiện có gọi
   ComputePathToPose thật, trả path/length, chưa NavigateToPose. Check owner/mode/
   epoch/connection/map trước và sau async planner; preview single-use/context-bound.
   Hiện planner preview live phục vụ một Goal; hidden engineering waypoints chưa
   được nghiệm thu trong lượt này (nhiều điểm trả lỗi rõ thay vì giả đường hợp lệ).
3. `mobile_app/backend/mit_sessions.py`: telemetry của grant có navigation_client;
   giữ nguyên handshake/receipt/heartbeat/idle30/TTL300/MUXZERO policy đãPASS.
4. `mobile_app/web_control/app.js` và `index.html`: reuse Web cũ, thêm selector
   WEB NAVIGATION/RVIZ NAVIGATION và nút ĐẶT LẠI VỊ TRÍ ROBOT. Chuyển mode/relocate
   gọi STOP chính thức, chờ ACK/noowner/zero rồi mới cho bước tiếp; không auto
   acquire/review/ARM. Preview vẽ đường planner màu tím; xác nhận gửi đúng1Goal.
   ARM phiên giữ qua Goal kế tiếp nếu backend xác nhận continuation; không lẫn
   InitialPose với Goal. Pan/zoom/input vẫn ghi trusted activity, không timer giả.
   Reconnect/old401/callback generation không tự ARM hoặc replay.
5. `src/pi_esp32_bridge/launch/nav2_conservative.launch.py`: chỉ remap input BT
   goal_pose→/navigation/rviz_goal_admitted. Đây là thay đổi tối thiểu bắt buộc để
   chặn RViz chen Goal Web; API-only selector không thể bảo vệ một BT subscriber
   còn nghe raw /goal_pose. Không đổi BT XML/DWB/Navfn/velocities/costmaps.
6. `config/agv_nav.rviz`: chỉ đổi Topic của 2D Pose Estimate thành
   /navigation/initialpose_request. 2D Goal Pose vẫn /goal_pose như cũ.

Giới hạn tin cậy: đây là gate cho RViz/Web được quản lý trong domain ROS tin cậy;
không tuyên bố chống một DDS client độc hại gửi thẳng Action/topic nội bộ. Một
RViz cũ vẫn publish thẳng /initialpose sẽ khiến grant bị chặn/thu hồi, không được
coi là input pose đã qua gate. Chỉ cần đổi ToolTopic/nạp config một lần trênWSL.

## Kiểm thử — không đánh đồng với xe thật

48 targeted Python tests PASS (targeted.txt), có RED trên source backup cho các
bug mới. Gồm actual HTTP handlers, official issuer/verifier với TEMP testkeys và
evidence có nhãn TEST ONLY, hai Goal Web cùng ARM, chặn thiếuARM/receipt/lease,
Web/RViz cùng mở, STOP/mất quyền/idle/epoch, planner callback, staleAction result,
InitialPose sau STOP, PWM stale/hardwarefault/FAULT deny, không auto replay.

Actual ROS executor/topic trong domain181 LOCALHOST kiểm tra `/goal_pose`→existing
API callback→BT input giả: WEBmode deny/RVIZmode once/duplicate deny/new click/
STOP/expiry/no replay. Không giả đây là Nav2 motor/trialPASS.

Actual Bridge NAV_SCOPE + fake R1 transport xác minh historicalACK không mở motor:
NONZERO đầu chỉ phát ZERO, phải có ACK+fresh executedZERO mới phát nonzero; Goal
sau có primer/sequence mới, ACK cũ không mở lại. Thêm6ca handshake cũ được reuse.

JS contract script + stale-auth/trusted-activity regressions PASS. Actual Chromium:
candidate end-to-end previewpath→modal→explicit confirm đúng1Goal, không reARM;
POST bị intercept hoàn toàn trong browser, productionPOST0. Live page sau deploy
ở412/1280px:6VALID, noautoattest, mode/relocate controls, noJSexception, POST0.
Python/JS syntax PASS; isolated pi_esp32_bridge symlinkbuild PASS7.39s, setup/prefix
checked. Không thay install/overlay production; launcher dùng canonical launch.

Full legacy `mobile_app/tests` KHÔNG được báo GREEN: baseline trước sửa có66FAIL/
227PASS. Candidate đầu có42 lỗi mới do property continuation truy cập MUX khi
runtime chưa sẵn sàng; đã sửa early fail-closed và retest toàn42 cùng37targeted:
79PASS (có overlap, không cộng với48). Raw outputs/manifest giữ đầy đủ. Full retest
sau đó dừng tại53FAIL/191PASS vì phát hiện test isolation issue bên dưới; chưa có
full-suite finalPASS. Không sửa policy để làm các fixture cũ xanh.

## Sự cố kiểm thử và khôi phục — ghi rõ

Bộ test legacy rộng gọi fallback agv_stop.sh qua worker; script cũ cố định domain7,
deactivate4Nav2nodes và publish ZERO ngoài MUX dù pytest env181. Đây là lỗi cô lập
kiểm thử trong phiên này, đã báo operator và ngừng bộ test đó. Không có ARM,
InitialPose/Goal hay nonzero thật được agent gửi. Không coi ZERO này là phép thử
STOP nghiệm thu. Legacy_test_effect_before/after.json và rawROSlog lưu evidence.

Đã khôi phục bốn node inactive bằng lifecycle activate hiện hữu trong trạng thái
STOP/noowner/disarmedZERO, giữ nguyên PID. Sau đó candidate bỏ fallback ngoàiMUX
và thêm test guard cấm shell điều khiển thật; ca regression RED/GREEN lưu riêng.
Final graph một MUX publisher /cmd_vel, không còn publisher test/legacy tồn tại.
Không tái chạy bộ test unsafe hoặc che sự cố bằng báo tất cả PASS.

## Deployment và runtime cuối

Deploy đầu tự rollback vì helper cũ thấy /procBT còn tồn tại sau10s, từ chối tạo
process trùng; file baseline chưa cài. BT73634→108061/API84016→108176 trong rollback.
Không khẳng định trạng thái process của lần đầu khi không có sample. Lần sau
maintenance shutdown phân biệt zombie/executable, bounded30s (không phải motion
safety timeout); ghi được BT108061 S→Z trong1.1s. Không SIGKILL hay duplicateBT.

Deploy thành công20:09UTC: BT108061→108689, API108176→108804. Group6navigation
lifecycle RESET/STARTUP để thay đúng một BT input remap, các serverPIDs giữ nguyên.
Cuối cùng nạp API-only idle-race fence, API111769 tại20:18:10UTC. Không wholeROS
restart, không restart Bridge/EKF/LiDAR/AMCL/map/MUX. PID giữ nguyên từ baseline:
MUX83923,adapter7612,Bridge9069,EKF9244,LiDAR9362,map10977,AMCL10978.

Final IDLE/noGoal/noowner/DISARMED/outputZERO/freshPWM0, READY/LOCALIZED/8ACTIVE.
Map10Oct combinedSHA023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec,
registry6VALID. ProtectedSHA bao gồm MUX core40d16e49... khớp. Các parameter đã
sample trước/sau ở ros_baseline.json/ros_after.json bằng nhau: DWB/Navfn,
footprint/inflation, maxvelocity, AMCLframes, BTdefault. Không sửa geometry/encoder.

Graph: /goal_pose subAPI, admittedGoal pubAPI→subBT; /cmd_vel soleMUX→Bridge;
smoother→/command/nav2_raw→adapter như baseline. /initialpose pubAPI và hiện còn
pubRViz cấu hình cũ. Vì vậy `admitted_route_available=true`,
`initialpose_route_safe=false`: nguồn quyền mới bị chặn đúng mã
RVIZ_INITIALPOSE_TOPIC_UNGUARDED. Đây là blocker vận hành đầu tiên hiện tại.

Operator: đổi Tools→2DPoseEstimate→Topic=/navigation/initialpose_request một lần,
hoặc đóng RViz cũ nếu chỉ dùng Web. Sau đó Web PIN→chọnmode→review/nhậnNAV2→
SELECTED→ARMmộtlần→click/kéođích→XEMTRƯỚC→XÁCNHẬNHÀNHTRÌNH→XÁCNHẬNTHỰCHIỆN.
Xem OPERATOR.md cho relocation/RViz và thời hạn. Không cần Terminal cho mỗiGoal.

## Trạng thái nghiệm thu và rollback

A: baselineRViz multiple realGoal OPERATOR_CONFIRMED + raw3SUCCESS.
B: Web realGoal sau deploy NOT VERIFIED.
C: STOP→di chuyển bằng tay→InitialPose→Goal thật sau deploy NOT VERIFIED.
D/E: software authority separation/STOP/ACK tests PASS, acceptance vật lý cũ giữ;
chưa claim full physical completion hoặc yêu cầu làm lại các phép nghiệm thu.

Rollback nhỏ: `source ./agv_env.sh` rồi
`python3 logs/web_rviz_dual_20261025/rollback.py`.
Script check noowner/noGoal/DISARMED/ZERO/PWM mới, refuse nếu7file đã có edit mới;
restore đúng backup7file và BT args trước sửa, giữ core/map/registry. Đây là hướng
dẫn khôi phục, chưa được agent thực thi. Script/syntax, before/after SHA và
patch.diff được lưu; không chạy rollback lên robot chỉ để test.

Daily audit vẫn PARTIAL; chỉ đọc tài liệu/source liên quan theo scope. Không ACK
EOF giả cho master dài/output bị cắt, không làm lại fulldependency/hardwareaudit.
