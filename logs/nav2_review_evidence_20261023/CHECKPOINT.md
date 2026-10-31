# TOTET NAV2 — READY, evidence/authority handoff 23/10/2026

NAV2 READY: **PASS**. Không debug lại Nav2/Mapping/encoder; không restart ROS,
không ARM/Goal/manual/nonzero/STOP/authorize/kýreview production từ Codex.
Scope: đối chiếu evidence thật, read-only API/journal và costmap đứng yên.

## Runtime đã chốt

Intake08:52:51UTC: NAVIGATION/ros_ready=true/mock=false/navigation_ready=true,
nav2_active=true/AMCLLOCALIZED/TFVALID,8lifecycleactive; agv-core/agv-command/
agv-nav chạy. API6005/backend8bab3de1475fce934d1c85c5 không restart. IDLE,
noGoal/noowner/nolease/ARMfalse/outputZERO/epoch5. Nativegrant false, reason
MANUAL_APPROVAL_EXPIRED: đây là cachedmanual state, không phải validNAVgrant.

Map được totet duyệt: maps/final_navigation/totet_ekf_test_20261023_081441.yaml,
PGM tương ứng,464x259/.05m/origin[-13.67,-6.605,0]. CombinedYAML+image SHA
2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106.
Không dùng acceptance10/10 cho map này. Nav2Goal thật11/10 vẫn được công nhận;
không biến kết quảGoal cũ hoặc CPR10vòng thành phép đo quãngđường/STOP độc lập.
Footprint/CPR/LiDAR150mm/yawπ/inflation.15m giữ nguyên, không đo/audit lại.

## Evidence đã xác minh, path/hash chính xác để nhập Web

JSON ready-to-copy: `evidence_for_web.json`. Hash dưới là SHA256 của **file
evidence**, không phải combinedmapSHA ở trên. Không sao hash sang mục không
được nội dung file chứng minh. Không có receipt hoặc approval giả được tạo.

### map_environment_verified — VALID

Path:
`/home/nhomtote/robot_ws/logs/nav2_review_evidence_20261023/map_operator_acceptance.json`

SHA256:
`0a5d69a6750fbb1882fda3bc90a4d47ee804cb71d56e0a5d438b3cb5b085988e`

File ghi nguyên văn xác nhận map mới đã được operator duyệt trong usermessage,
metadata/hash map thật, pose/localization và hai initialpose events thực. Đây
là bản ghi nguồn đã có, không ký thayoperator và không tuyên bố đo accuracy pose.
Map/initialpose đã làm: **không lấy map/đặt pose lại chỉ để điền review**.

### physical_cutoff_verified — REUSABLE, đã xác nhận continuity hôm nay

Path:
`/home/nhomtote/robot_ws/logs/manual_policy_20261018/local_keyboard_113555Z/approved_operator_review/review.json`

SHA256:
`fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a`

Đã đọc: operator totet/approved=true/MANUAL_SUPERVISED/physical_cutoff=true,
hardwareSHAe2b1a6ab47e8fa54be0935a1aae29279186f426c9964eb9382b55f7296d403eb,
firmwareSHA01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe.
Đây là cutoff fact, không tái dùng receiptmanual/context18/10 choNAV2. Operator
hôm nay xác nhận nguyên vẹn/hoạt động/tầm tay; vì thế **không thử cutoff lại**.
Nguồn17/10 bổ trợ:
/home/nhomtote/robot_ws/logs/manual_policy_20261017/resume_20261017T110630Z/operator_cutoff_confirmation.json
SHAfa2957daf76aec9598292044f913f8754576d745fc4e68bac377d96db839c315.

### supervised_navigation_trial — VALID readiness, không cho phép Codex motion

Path:
`/home/nhomtote/robot_ws/logs/nav2_review_evidence_20261023/operator_readiness_confirmation.json`

SHA256:
`0718532c6ed0b88049ef02b85252785eafca25d8f51cde24116516e7d47b4e73`

Ghi nguyên văn reply: cutoff nguyên vẹn/hoạt động/tầm tay; totet sẵn sàng trực
tiếp giám sát Goalngắn trongphòng và STOP/ngắtnguồn. Explicitly chưa cho Codex
ARM/Goal/điều khiển. File unsigned, không receipt, không tuyên bố Goal đã PASS.

### Ba mục còn thiếu — MISSING / PENDING, không điền path/hash thay thế

| Review check | Bằng chứng hỗ trợ đã có | Vì sao chưa đủ |
|---|---|---|
| odometry_validated | GoalSUCCESS11/10, bag09, yawanalysis06/07, CPR đo tay10vòng | Không có đo quãngđường/góc thânxe bằng thước/mốc độc lập; gyro là inputEKF, góc360nominal không groundtruth |
| stop_under_load_verified | Chuyểnđộng/dừng17/19/20/23, UARTACK/PWMZERO | Không có thời gian/quãngdừng/vận tốc/tải đo ngoàiROS ởNAV.10m/s |
| costmap_obstacle_verified | LiDAR đặt–bỏ10/10, costmap20/10, baselinecostmap23 | Chưa có đối chứng vật thật/mark-clear/clearance hiện tại cùng STOP đã đo; dynamicavoidance chưa thử |

MEASUREMENTS.csv cũ vẫn4dòngPENDING. User vừa yêu cầu tiếp tục tìm, giữPENDING
nếu không có independent evidence, không tạo số liệu. Không thay false thànhtrue.

## Nguồn đã tái dùng và phạm vi tìm

- historical_hash_verification.json:11nguồn gốc trong nav2_acceptance/
  evidence_sources.json đều còn khớp SHA. Cutoff17/18 là fact hợp lệ; map10/10
  chỉ lịch sử. Scan10 có68/68rays biến mất sau bỏvật: hợp lệ choLiDAR, không
  thay costmap/stopping acceptance ởmap mới. costmap20 tự ghi underloadNOTVERIFIED.
- historical_goal_hashes.json:6savedROSlogs khớp SHA; rawBT11/10 có2GoalSUCCESS
  13:40:53/13:55:42UTC và pairedcontrollerReachedgoal. Đây là physicalhistory,
  không independent distance/yaw hoặc stopdistance/time.
- new_candidate_inventory.json: nguồn mới ngày23 không có file số đo độc lập;
  transition_stop/one_stop_result là STOPđứngyên, không STOPdưới tải.
- media_bag_inventory.json: workspace+Videos+Downloads hiện có30bag/mediafiles
  trongscope (15MCAP+15metadata), khôngvideoMP4/MOV/AVI/MKV/WEBM được tìm thấy.
  bag_topic_summary.json:15bagmetadata chỉ sensor/odom/cmd/TF/rosout, không camera,
  mocap/reference measurementtopic. Không đọc lại mọi MCAP hay auditencoder để
  suy ra groundtruth không có. User có thể cóvideo ngoàiPi; không tuyên bố chúng
  không tồn tại ngoài kho đã tìm.
- Yawanalysis06/07 ghi rõ MANUAL TURN NOMINAL REFERENCE — NOT GROUND TRUTH:
  EKF342.1611°, gyro342.2258°, wheel323.8542°, target360nominal. Không lấy nominal
  làm số đo thực hoặc yêu cầu hiệu chuẩnencoder. Bag09 wheel.284338/EKF.254816/
  SLAM.212090m cũng thiếu thước; không diễn giải chúng thành odometryFAIL.

## Kiểm tra vật cản không chuyển động — kết quả và giới hạn

passive_costmap_baseline.json:5s subscribe thật trong IDLE/noowner/ARMfalse,
không commands/Goal. Scan51mẫu~10.07Hz/720rays; local8mẫu~1.67Hz/frameodom/
40x40; global3mẫu~.67Hz/framemap/464x259; timestamps tăng, cóoccupiedcells.
Measuredrates là cửa sổ ngắn, không thay configuredrates và không debug stack.

ActualROSparams: localObstacleLayer enabled/scan/scan/markingtrue/clearingtrue,
update5Hz/publish2Hz; globalstatic+ObstacleLayer enabled/scan/mark+clear,
update1Hz/publish1Hz, obstacle2.5m/raytrace3m. DWBforward.10/10Hz, Navfn giữ.
BT totet_nav_direct.xml RateController1Hz quanh ComputePathToPose, FollowPath
trongPipelineSequence: replanning được cấu hình khi cóGoal. KhôngGoal nên
**chưa thử replanning đang chạy, dừng trước vật cản hay dynamicavoidance**.

Nav2 tự cập nhật vật cản từLiDAR/ObstacleLayer; **không nhập tọa độ vật cản mỗi
lần**. Tọa độ/mốc trong phép thử dưới chỉ là nhãn kiểm chứng. Vật thấp hơn mặt
quét150mm/ngoài tia/occluded không được tự coi đã phát hiện; optionalultrasonic
không biến thành safetygate mới. Giữ mọi currentpolicy và limit.

## Phép thử tối thiểu còn thiếu — chỉ chuẩn bị cho operator

Dùng DUY NHẤT logger/checklist/CSV đã có tại
logs/mit_web_authority_20261020/nav2_acceptance/. Không chuyểnmode/restartNav2;
LOCAL_KEYBOARD được phép khiNAVIGATION/IDLE/noowner, dùng receiptmanual riêng.
Không dùngNAVreceipt cho manual. Codex không chạy các command dưới.

1. **Đứng yên: đặt–bỏ một vật dễ thấy bằng LiDAR.** ARMfalse/noowner/outputZERO,
   khôngGoal; terminal logger `bash logs/mit_web_authority_20261020/nav2_acceptance/capture.sh obstacle`.
   ChờREADY. Operator đặt hộp/bìa cao≥200mm trong vùngtrống thấy rõ trước+X,
   khoảng0.6–0.8m đo bằngthước; ghi thời điểm/vịtrí, ảnhscan vàlocal/globalcostmap.
   Đợi vài chu kỳglobal, bỏhộp, quan sátmark→clear khiLaser thấy vùngtrống phía
   sau. Không đặtGoal để kiểm thửnày. Chưa đủ clearingray thì ghi đúng quan sát,
   không épPASS. Kết hợp clearance vàloadedSTOP ởbước2 để hoàn tất initialreview;
   không đòi autonomousGoal đã tránhvật trước khi được cấp grant.
2. **Một lượt thẳng gộp distance+speed+loadedSTOP.** Sauoperator quyết định đủ
   antoàn, cóvùngtrống/cutoff/tải sửdụng, terminal1 chạy
   `bash logs/mit_web_authority_20261020/nav2_acceptance/capture.sh straight`.
   Terminal2: `source ./agv_env.sh` rồi
   `bash tools/manual_teleop.sh --linear 0.10 --angular 0.05 --reverse 0.03`.
   Operator tự mởcapability/nhấnphím/ARM theo workflow; agent khôngthực thi.
   Thước+mốcsàn và cùngmột mốc trênthân, đứngyên3s đầu/cuối; đoạn~1m theo tiêu
   chí đã đềxuất trongchecklist, không coi 1m là số đo đã đạt. VideoFPSbiết trước
   thấy robot/mốc và thời điểmnhả/Space: đo distance thật, tốc độ bằng khoảng
   cáchgiữa2mốc/thời gian, thời gian/quãngdừng từ thao tác đến đứngyên, tải và
   freeclearance. So endpointodom/EKF bằngbagoffline; không chỉnhCPR/geometry.
   Nếu chưađo được tốcđộ gần.10 dưới tải, không đánhloadedSTOP.10PASS.
   Có thể điền cảstraight vàstop_load trongCSV, cùngbagreference; không bắt
   chạy lượtSTOP riêng nếu video/sốđo lượt gộp đã đủ.
3. **Một lượt quay đối chiếu góc thânxe.** Logger
   `bash logs/mit_web_authority_20261020/nav2_acceptance/capture.sh turn`, manualchậm
   `.03m/s/.05rad/s` nhưworkflowcũ, operator tự thao tác. Mốc+Xthân vàthướcvuông/
   thướcgóc ngoàiROS; quay khoảng90° rồi đo gócthật/sai sốdụngcụ vàso yawbag.
   Không thay gócthật bằng góc lệnh hoặc integratedgyro, không làm lại10vòngCPR.

Ghi số đo/thời điểm/phươngpháp/độkhôngđảmbảo/bagpath vào MEASUREMENTS.csv cũ;
Ctrl+C LOGGER chỉdừngghi, khôngSTOProbot. Luôn operator STOProbot trước kết thúc
log; Ctrl+Ckeyboard STOP/trảquyền. Chỉ phân tíchbagoffline bằng analyze_motion_test,
không replayROS. Chỉ sau có số thật mới cập nhật evidencefile/SHA vàoperator
đánhgiácheck. Quy trìnhđang là PLAN, không measurement hoặc permissionCodex.

## SOURCE_NOT_SELECTED và “mất phiên”

review_access.json: login20008:34:39 và08:36:00, một login42208:36:01; sourcePOST
40908:44:31.625599, rồi reviewGET20008:44:31.703726/08:44:49/08:44:50.
422 làvalidationrequest, không chứng minh PINexpired; không body để đoán vìsao.
Không reviewPOST/ký/WEBREADY/NAVSELECTED/revokeNAVlease trongwindow đãthu.

SOURCE_NOT_SELECTED là trạngthái trướcNAVreceipt/lease, không chứng minh Nav2
hỏng. Source409→mởreviewGET khớpUIbranchNAVIGATION_REVIEW_REQUIRED vànativegrant
saiscope/expired; journal không giữresponsebody nên không bịa exactcode của409.
existing_context_summary.json: context23/10 đúngmapSHA và4bindings hiện tại;
backend chỉ trảcutoff táidùng. Context20/10 khácmap/boot không dùng lại.

Không có NAVlease đãcấp để chứng minh “mất quyềnNAV2” trongtrial này. PINttl1800s,
WebSocketheartbeat3s, đúng1livePINconnection làpolicy. Refresh trang làm mấttoken
chỉlưu trongJS memory; WS4401 có thể làexpired/authrejected. Đó là sourcebehavior,
**không phải nguyênnhân thực tế đã được chứng minh** nếu thiếuclosecode/reason.
Không cóAPIrestart trongwindow này. Chưa đủclientclosecode để chốt lỗi mấtphiên;
không tăngtimeout/đổipolicy/đoánbug. Dùngmột tabforeground, loginPINmới saucác
bàimanual vàtrước kýreview, lấycontextmới; re-login không bắt đo lạievidence.
Lateevents có WSconnect09:06:04UTC, không POSTlogin mới từ09:00. Mốc này gần
30phút sau login20008:36:00.918, phù hợp policyPINttl1800s vàautoWSreconnect;
đây là suy luận theo thờiđiểm/source, chưa có clientclose4401 để xác nhận chắc.

## Thao tác Web sau khi ba mụcPENDING được nghiệmthu thật

1. Kết thúcLOCAL_KEYBOARD, chờNONE/disarmed/ZERO/IDLE. Không chạymanual+NAVowner
   song song. GiữNav2/AMCL/map hiện tại, không đặtinitialpose lại vìreview.
2. Web/control một tabforeground; loginPIN, đúngmộtWebSocket xác thực. Mởdrawer
   review, **LẤY CONTEXT NAV2**. Không lấycontext cũ trướcmanualtest để ký.
3. Cutoffpath/hash18/10 tựđiền khi cảhai ô trống; checkboxcònoperatorxácnhận.
   Mapold chỉautofill khi oldmapSHA: mapmới khôngautofill là đúng. Nhập3path/hash
   hợp lệ ởđầucheckpoint +bafile đo thật saukhi có. Không dùngCSVstillPENDING.
   ExistingUI cũnggiữgiátrịoperatorđãnhập, khôngghi đè ôkhôngtrống. Không cópatch
   autofill mới trongturn này, khôngdeploy/reloadUI.
4. Operator tự xác nhận6checks thật vàcheckboxkýreview; bấm **KÝ REVIEW & NHẬN
   QUYỀN NAV2**. Nút này tựrequestsource sauký: không bấmnhậnquyền lặp.
   Server STOP→ACKmới→authorize→freshproof→MUXNAV2SELECTED; ACKđúng nằm trong
   handshake trướcREADY/ARM, không lấyACKidle cũ. ChờscopeNAVIGATION_SUPERVISED,
   sourceNAV2/owned/ready, ARMfalse. Khôngcoi200 kýreview làMUXđãSELECTED.
5. Operator xác nhậnSTOP/khu vực, **MỞ KHÓA ĐIỀU KHIỂN**. ARMkhônggửiGoal.
   Chọnđíchngắn trongvùngtrống/preview, **XÁC NHẬN HÀNH TRÌNH**; xemreadiness.
   Nếu cầnSTOPproof mới, theo luồngpreparehiệnhữu rồi thao tácARM/confirm mới,
   không tựgửi lạiGoalcũ. Chỉoperator bấm **XÁC NHẬN THỰC HIỆN** để GO.
6. Giám sátfeedback/path/scan/costmap vàSTOP/cutoff. Cancel/STOP đúnghandler cũ.
   TTL120s mặcđịnh/≤300s tốiđa: hoàn tất form/evidence trướcký. Expiry/reconnect
   phải context/receipt/lease/ARM mới theopolicy, không tựresume. Evidence vật lý
   cònđúng khôngphải làm lạichỉvìreceipt hết hạn.

## Blocker đầu tiên và bàn giao

**odometry_validated còn PENDING: thiếu distance/yaw thânxe đo độc lập có file.**
Không phảiCPRcalibration hayNav2runtime. LoadedSTOP vàlabeledcostmap cũngthiếu;
ba phép thử tốithiểu ởtrên là phần cònlại, không lặpmap/cutoff/supervision/Goal11.

No productionpatch/deploy/restart/ARM/Goal/nonzero/STOP/authsign. Chỉ thêm report,
unsignedfactrecords cónguồn thật vàbaseline đứngyên. protected_sha/final so sánh
17code/config/mapfiles; không thayfirmware/encoder/geometry/inflation/deadman/
watchdog/sourcepolicy. Khôngchạy lại oldregressions vìsourcekhôngđổi. Rollback
runtime không cần; factrecords không tự cấpquyền. Master/daily/nhậtký23 cập nhật;
contextaudit scoped, không giả full-dayEOF hoặc lấyhash làmphysicalPASS.

FinalGET09:14:09UTC: navigation_ready=true/LOCALIZED/IDLE/epoch5/ARMfalse,
noowner/outputZERO,17protectedcode/config/mapSHA nguyên. Không có Goal mới.
