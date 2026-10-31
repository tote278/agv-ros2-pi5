# TOTET — chỉ triển khai và nghiệm thu 3 ultrasonic

## STALE được duyệt: tìm ra lỗi tuổi UART backlog, sửa offline — 2026-10-12 19:44 UTC+7

Phạm vi vẫnchỉultrasonic. Operator "cho phep" chấp thuận pauseBridge<=3s và
khôi phục cùngtiến trình, motorpowerOFF/ARMfalse; không restart/flashESP32.
PrecheckIDLE/noGoal/ARMfalse/freshPWM0/STOP, commissioningfalse/BLOCKED.
fuserxác minh ownerduynhất51142 tạiCP2102→ttyUSB0, parentlaunch51137,
supervisor50488. Supervisor đãREADY chỉwaitlaunch, không autochạyBridgekhác.

### A. Thử mất dữ liệu thật và khôi phục

Probe mới `stale_pause_probe.py`: chỉHTTPGET vàSIGSTOP/CONT đúngPID bằngpidfd.
Independentguardian dùngabsolute deadline2.6s vàfinallyCONT: khôngPIDreuse,
khôngROS publisher/serialwrite/reset. Syntax/pidfdcapabilityPASS trướcchạy.

| Kết quả thật | Số liệu |
|---|---|
| SIGSTOP | 2026-10-12T12:37:20.573829UTC,PID51142 |
| GuardianSIGCONT | Delay2.599757561s, dưới3s; sameprocessidentity |
| Web3kênhSTALE/distance null | Quan sát sauSIGSTOP0.430992s |
| Webguard_freshfalse và3kênhSTALE | SauSIGSTOP0.536935s;20snapshotpaused thỏa |
| Control khi mất dữ liệu | ARMfalse/noGoal/BLOCKEDmọi snapshot; khôngACK/autoresume |
| Saukhôi phục | SameBridgePID51142/onlyserialowner, finalfreshtrue/PWM0/STOP |
| ESP32uptime | 2865774→2873274ms, khôngreboot |
| Transportwarning | 1frame-too-long ở12:37:23.218056UTC;1TELsequence-discontinuouspair |

**CONTROLLED_WEB_STALE_DURING_PAUSE: PASS_REAL.** TrongSIGSTOP, BridgeRPC
khôngchạy nênSTALE được kiểm ởWebadapter/cachedRPCexpiry, không giảphản hồi
ROSguard vẫnchạy. Khôngkết luậnUARTsequenceCLEAN khi đãcóframebịdiscard.
Khoảngthời giantrên đo bằngmonotonic trongprobe, chỉđộphân giảiHTTPpoll~.1s.
PWM/STOP được xác nhận bằng telemetryfresh trước vàsaupause; trongSIGSTOP,
cachedPWM0 khôngđược coi là phản hồiESP32live. Nguồnmotor vẫnngắt vật lý.

### B. Lỗi thực sự phát hiện ngay sau resume

Snapshot12:37:23.260980UTC: hostelapsed2.688028s kể từbefore, USTuptime
2865774→2866624ms chỉtiến.850s; chênh **1.838028s**. Tuyvậy Webguard_fresh
true, LEFTCAUTION/CENTERVALID/RIGHTCAUTION vớiagebáo~.038–.164s. Đây làkhung
đãtồnđọng trướcresume, khôngthểcoilàphépđomới. ARMfalse/commissionfalse/
BLOCKED vẫnđượcgiữ, chưacho phéprobotchạy dùlỗifreshness này xảyra.

Nguồngốc: `UltrasonicGuard.update_measurements()` đặt received=monotonicnow
cho mỗiUST cũ; snapshot cộngESPmeasurementage+thờigian từreceived, bỏ thời
gianUST nằmtrongUARTqueue. RPC mới chỉchứng minhvừanhận RPC, khôngsourcefresh.
`stale_pause_...jsonl` cóSUMMARY.passed=true theo scopepause/restore đãnêu
limitation; KHÔNG dùngnó đánhPASS end-to-endfreshness sauresume. Phân tích
riêng `stale_result_analysis.json` ghi **FAIL_REAL_BEFORE_FIX** choresumeage.

### C. Bản vá tối thiểu đã chuẩn bị, chưa restart Bridge

Filethayđổi:

- `src/pi_esp32_bridge/pi_esp32_bridge/ultrasonic_guard.py`: giữđộtrễtươngđối
  giữaelapsedhostmonotonic vàelapsedESPuptime của cácUST hợp lệliêntiếp:
  `lag = max(0, old_lag + host_dt - esp_dt)`. Age = nguồnmeasurementage +
  lag +elapsedkểtừreceive. Uptimewrap dùnglogicmod32 hiệncó; badorder không
  resetlag; HELLOtạoguardmới resetepoch theo cơchếsẵncó. Backlogcatchup chỉ
  giảm lagkhiESPuptime thực sựtiến. Thêmtransport_delay_sec đểdiagnostics.
- `src/pi_esp32_bridge/test/test_ultrasonic_measurements.py`:6regressions
  resume1.838s/backlogfakeUARTzero/catchupnoautoresume/ageaddition/rollover/
  WebfreshRPC vàhealthyjitter; mọiARM/CMD ởfixturefake, khôngrobotthật.

Không đổiprotocol/firmware/GPIO/USTfields/sourcevalues; khôngdiscard/filter
encoder hoặcUARTpoller; giữcritical.05m/early.20m/stale.5s/latch/commission,
PIN/ARM/STOP/WebUI/UARTrecovery/Nav2/TF/IMU/PWM. Không autoARM/resume.
Relativelag khôngabsoluteclocksync: first-everUST khôngtựchứng minhabsolute
transportage;positivehost/ESPclockdrift cóthểoverestimate vàchặnthậntrọng.
Phảigiám sát dài hơn saudeploy; khôngtựresetlag chỉđểẩn cảnhbáo.

| Kiểm thử mới | Kết quả |
|---|---|
| First collection | FAIL: thiếuPYTHONPATHtestdir chohelper; đãsửa command, giữlog |
| 6regressions trướcpatch | 6FAIL (đãtái hiện thực sự cảSTALE/backlog) |
| 6regressions saupatch | 6PASS |
| Sonarguard/measurements/diagnostics +Webultra/STOP/ARM/PIN | 108PASS,1warningdependencyanyio |
| Replay offline snapshotthật before→firstresume | PASS: lag1.838028s,3kênhSTALE/null/BLOCKED |
| Python syntax | PASS |
| colconbuild pi_esp32_bridge --symlink-install | PASS,3.10s; importsource/installPASS khôngROSnode |
| PatchtrênBridgeđangchạy | NOT_APPLIED: PID51142 vẫnimportclasscũ;GETthiếutransportfield |
| Afterpatchhardwarepause/recovery | NOT_TESTED, chưađượcrestartBridge |

Khôngrerun293Python/15native/firmwarebuild/browser vìkhôngsửaFW/HTML/JS.
Evidence cùngflashrun:stale_pause_20261012_1239.jsonl/stale_result_analysis.json,
backlog_tests_before.log(collectionfailure)/backlog_tests_before_cases.log,
backlog_tests_after.log/backlog_regression.log/backlog_build.log.
Backup/diff:backup/stale_pause/ultrasonic_guard.before/.diff và
test_ultrasonic_measurements.before/tests.diff;3docsbackup*.before/.diff.

Rollback source (chưa chạy; giữmotorOFF/ARMfalse; phiênbảncũcólỗibacklog):

```bash
cd /home/nhomtote/robot_ws
cp -p logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/backup/stale_pause/ultrasonic_guard.before src/pi_esp32_bridge/pi_esp32_bridge/ultrasonic_guard.py
cp -p logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/backup/stale_pause/test_ultrasonic_measurements.before src/pi_esp32_bridge/test/test_ultrasonic_measurements.py
source ./agv_env.sh
colcon build --packages-select pi_esp32_bridge --symlink-install
```

Khôngflash/restorefirmware; rollbacksource khôngbypasscommission hoặcautoARM.
Nguồn firmwareenabled đãđượcduyệt giữSHA3acf70a0...06f0d7d, khôngthayđổi.

### D. Bước kế tiếp và runtime cuối

Chờ phêduyệt **restartRIÊNGBRIDGE UART-only**, quađúngowner supervisor/session
hiệncó: dừngsạch50488/ownedlaunch51137→portfree→quytrìnhUART-onlycũ mộtBridge.
Không restartAPI/Pi/ESP32, khôngNav2/driverphụ, khôngflash/ACK/ARM/motion.
Khởi độngcũ cóthểtác độngDTR/RTS theoexistingbridgeopen; cầnkiểmactualHELLO/
uptime, khôngcam kết tuyệtđốinoESPresetnếuportreopentriggerboot củaboard.
Đượcduyệt mới kiểmtransportfield/freshnesssaupatch vàboundedSTALERETEST1lần;
khôngdùngofflinePASSđểcommission hoặc tuyênbốFULLSAFETYruntimePASS.
Nav2Range/vậtthấp vẫnBLOCKEDmountingXYZ/yaw/FOV; braking/névậtthậtNOT_TESTED.
RuntimeBridge51142/API52194 giữnguyên,observer71452 tựhết12:40:42UTC;portonly
owner51142,GETIDLE/ARMfalse/BLOCKED/freshtrue/PWM0/STOP. Khôngmotion/Goal/
initialpose/ACK; oldguardRAM vẫncóbug, controltiếp tụcLOCKED.

## Nhấc cả hai vật — multi-recovery PASS tĩnh (2026-10-12 19:32 UTC+7)

Operator ĐÃ NHẤC CẢ HAI VẬT. Đối chứng cùng observer71452/Bridge51142 hiện có,
không restart service/core, không mở serial hoặc phát bất kỳ lệnh chuyểnđộng.

| ROS12:30:45.188928–12:31:04.938563 UTC | Dữ liệu thật |
|---|---|
| LEFT + CENTER phép đo | 80/80 cặp sourceVALID, khôngDANGER/INVALID/STALE |
| LEFT | 11.02–11.13cm, median11.09cm; guardCAUTION80/80 |
| CENTER | 23.73–23.87cm, median23.82cm; guardVALID80/80 |
| RIGHT | 16.34–17.93cm, median16.65cm; guardCAUTION80/80 |
| MaxageLEFT/CENTER/RIGHT | 201.59 / 201.96 / 203.47ms; measurementageverified |
| Guard | BLOCKED/latched80/80, hardware_verified=false |
| WebGET12:31:25 UTC | Trạng thái tương ứng, ARMfalse/noGoal/PWM0/ESP32STOP |

**MULTI_STATIC_NONCRITICAL_RECOVERY: PASS_REAL_OBSERVED.** Hai kênh không
còn báo nguy hiểm<5cm sau nhấc vật. Phép đo hợp lệ không đồng nghĩa toànrobot
CLEAR: LEFT/RIGHT dưới earlySTOP20cm, commissioningchưađược cấp. Latch không
tựnhả, không ARM/ACK/autoresume. Không đo latencyremoval khi thiếutimestamp
thao tác chính xác. Không suy ra hiệu suất sensor ở tất cả khoảngcách/FOV.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/multi_recovery_20261012_1231.json`
lưu80guardrecords vàrawmm/SIm/WebGET/hashprefixlog. Analyzer có sẵn dùng
primaryleft nhưngconfirmation vàcặpguardrecords giữ cảhai. Assertions cả
LEFT/CENTER80sourceVALID/noncritical, correctCAUTION/VALID, ageverified/
allBlocked/latched/noARM/noGoal/PWM0 PASS dữliệuthật. Khôngsourcechanges hoặc
rerun293/15tests. Backup/diff3docs:backup/multi_recovery/ cùngflashrun.

### Bàn giao sau các vật thử tĩnh

| Hạng mục | Trạng thái và giới hạn |
|---|---|
| Candidate application/HELLO111/TEL+UST | PASS_REAL đã triển khai, khôngflash/rebuildlại |
| ROS/Web ba khoảng cách/age thực | PASS_REAL_RECEPTION/DISPLAY; khôngchứngnhậnaccuracy |
| CriticalriêngLEFT/CENTER/RIGHT | PASS_REAL_OBSERVED,80DANGER mỗi kênh |
| LEFT+CENTERcritical đồngthời | PASS_REAL_OBSERVED,80cặp cùngDANGER |
| Hồi phục tĩnh sau vật thử riêng/multi | OBSERVED/PASS trongcửa sổ;LEFTcó1TIMEOUTđãghi |
| TIMEOUTLEFT→INVALID/null/BLOCKED | OBSERVED_REAL,khôngchegiấu; chưađủfaultmatrix |
| ControlledSTALE/mấttelemetry/invalidmatrix | NOT_TESTED đầyđủtrênhardware |
| Commissioning/ARM | Khôngcấp; hardware_verified=false/armed=false |
| Nav2 nhận vật thấp quaRange/costmap | BLOCKED: chưa xácminh mountingXYZ/yaw/FOV |
| Khoảngdừng/phanh/névậtthậtkhichạy | NOT_TESTED; không được suy từphép thử tĩnh |

Không yêu cầu operator đặt lại các vật đãPASS. NEXT là chuẩn bị/testfreshness
có kiểmsoát vàxác minh hìnhhọc trước đề xuấtRange, không canthiệpđộngcơ.
Nếu cần tạmngừng nguồntelemetry bằng canthiệpBridge, phải kiểmowner/PID,
giới hạnthời gian/finallykhôi phục vàđánhgiárủirolọc backlogUART sauresume;
chưa thực hiệnpause/stopBridge, không thayGPIO/dây/firmware đểtạo lỗi.
Không bypasscommissioning từmock; khôngchứngnhậnNav2ready chỉ vì sensor đo.
Runtimecuối Bridge51142/API52194/observer71452 unchanged; loggerhết≈12:40:42
UTC. Giữ nguồnmotorOFF,ARMfalse,STOP,noGoal/noInitialPose/noMotion/noACK.

## Hai kênh đồng thời critical — PASS tĩnh (2026-10-12 19:29 UTC+7)

Operator xác nhận ĐÃ ĐẶT LEFT + CENTER <5CM. Logger71452 hiện có ghi cửa sổ
12:27:53.188831–12:28:12.938765 UTC; không thêm serial/Bridge/ROScontroller.

| Tiêu chí | Dữ liệu thật |
|---|---|
| LEFT vàCENTER trong cùng guard snapshot | 80/80cặp cùngDANGER, mỗi nguồnVALID80/80 |
| LEFT min / median / max | 1.92 / 2.31 / 3.25 cm |
| CENTER min / median / max | 1.66 / 2.31 / 2.65 cm |
| Tuổi phép đo tối đa LEFT / CENTER | 200.38 / 203.44ms, source measurement age verified |
| RIGHT | 80CAUTION/sourceVALID, median16.65cm, khôngDANGER |
| Guard | BLOCKED/latched80/80, hardware_verified=false |
| WebGET12:28:32 UTC | CảLEFT/CENTERDANGER; ARMfalse/noGoal/PWM0/ESPSTOP |

**MULTI_STATIC_CRITICAL_RESPONSE: PASS_REAL_OBSERVED.** Hai trạng thái nguy
hiểm được giữ đồng thời, không phải đánhPASS từhai phép thử ở thời điểm khác.
Không kết luận hết xuyênâm/khôngnhiễu từ20s, không độchínhxác theothước hoặc
physicalbrakingPASS. Guard đãBLOCKED trướcđặt bởicommissioning/early-stop,
không tự cấpARM, không thử motor hoặc UARTnonzero để chứng minhchặn đangchạy.
Không đo latencyphysicalplacement vì không cótimestamp chínhxác.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/multi_critical_20261012_1228.json`
giữ80guardrecords+6rawmm/SImtopicrecords+WebGET/hashprefixlog. Analyzerdùng
primarychannelleft nhưng operatorconfirmation ghi rõ cảLEFT+CENTER; thống
kêcả3kênh và assertions trên từngcặp chứng minh multi. Không sửa analyzer/
firmware/Bridge/Web/Nav2, không rerun293/15tests đãPASS. Backup/diff3docs
trong `backup/multi_critical/` cùngflashrun. Tests dữliệuthậtallpairsDANGER/
sourceVALID/ageverified/allBlocked/latched/noARM/noGoal/PWM0: PASS.

Criticalriêng3kênh vàcritical2kênhđồngthời đãOBSERVED; hồi phụcLEFT/CENTER/
RIGHT riêng đãghi (LEFT cóTIMEOUTgiữnguyên). Multi-recovery, controlledSTALE/
timeout/invalidmatrix cònTODO, khôngmockPASSthayphysicaltest. RangeNav2 cần
mountingXYZ/yaw/FOV chưa nghiệmthu nênBLOCKED; movingavoidance/brakingNOT_TESTED.
NEXT nhấc cả2vật khỏiLEFT/CENTER, tay ngoài mặt3sensor, báo ĐÃ NHẤC CẢ HAI VẬT.
MotorOFF/ARMfalse/noACK; observer71452 hết≈12:40:42 UTC, Bridge51142/API52194
khôngrestart. Không tựmotion/Goal/initialpose hoặc giảhình học sensor.

## RIGHT nhấc vật — hồi phục noncritical PASS tĩnh (2026-10-12 19:26 UTC+7)

Operator ĐÃ NHẤC VẬT RIGHT. Observer61860 đã tự hết hạn, xác minh khôngcòn
trước mở observerread-only71452/session15049/900s/outputstatic_sonar_ros_3.jsonl.
Không restart Bridge51142/API52194, không mởserial hoặc publisherđiềukhiển.
Filelog tạm chưa xuất hiện lúc processđangimportROS, kiểm lại thấy loggerđã
thu đúng; không spawnobserverthứhai để xử lý chậmimport.

| ROS12:25:42.439031–12:26:02.438916 UTC | Kết quả thật |
|---|---|
| RIGHT nguồn đo | 81/81source_stateVALID, khôngTIMEOUT/INVALID/STALE trongcửa sổ |
| RIGHT guard | 81/81CAUTION, khôngDANGER; vẫn dưới early-stop20cm |
| RIGHT min / median / max | 16.60 / 16.65 / 16.68 cm |
| Tuổi phép đo RIGHT tối đa | 213.70ms, measurement_age_verified=true |
| LEFT / CENTER | LEFT81CAUTION/11.09cm; CENTER81VALID/23.82cm |
| Guard | BLOCKED/latched81/81, hardware_verified=false |
| WebGET12:26:03 UTC | RIGHTCAUTION/sourceVALID, ARMfalse/noGoal/PWM0/ESP32STOP |

**RIGHT_STATIC_NONCRITICAL_RECOVERY: PASS_REAL_OBSERVED** trongcửa sổ20s.
Phân biệt sourceVALID (phépđohợp lệ) với guardCAUTION (khoảng cách<20cm).
Không báo CLEAR/tựresume/robotready. Chưa xác định physicalremovaltimestamp
và có đoạnloggergap nên khôngđo latency thao tác nhấc. Không chứng nhận độ
chínhxác tuyệtđối hay toànbộsensoravailability từcửa sổ ngắn.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/right_recovery_20261012_1226.json`
giữ81guardrecords/rawmmSI/WebGET, dùng analyzerđãcó khôngsửa. Assertions81
sourceVALID/CAUTION/noDANGER/freshage/allBlocked/allLatched/noARM/noGoal/PWM0
PASS dữ liệu thật. Chỉbackup/diff3docs trongbackup/right_recovery/; khôngsửa
firmware/Bridge/Web/Nav2 hoặc chạy lại293/15tests. Motor vẫnngắt;noACK/noCMD.

### Ma trận tĩnh đã quan sát

| Kênh | Critical dưới5cm | Sau nhấc vật |
|---|---|---|
| LEFT | PASS80/80DANGER, median4.23cm | NoncriticalOBSERVED;1TIMEOUT/79mẫuđãghi, không100%VALID |
| CENTER | PASS80/80DANGER, median2.64cm | PASS80/80VALID, median23.82cm |
| RIGHT | PASS80/80DANGER, median2.41cm | PASS81/81nguồnVALID/guardCAUTION, median16.65cm |

Đây làstaticclassification/ROS/Webreception, không phanh động hoặc Nav2né
vật thấp. Guardcommissioningfalse đãBLOCKED trước từngtest, không tựARM.
Multi-critical, controlledSTALE/timeout/invalid/recoveryfaultmatrix cònTODO;
TIMEOUTLEFTthật→INVALID/BLOCKED làOBSERVED, khôngnghiệmthu toànfaultmatrix.
NEXT đặt2vậtphẳngriêng LEFT vàCENTER 3–4cm từ mặt mỗi sensor, tránh chắnRIGHT,
báo ĐÃ ĐẶT LEFT + CENTER <5CM. Khôngdi chuyểnrobot hoặc thaydây/GPIO.
Observer71452 hết≈12:40:42 UTC; giữBridge/API hiện có, khôngBridge thứhai.
Nav2Range/costmap cần mountingXYZ/yaw/FOV đãđo; chưacó nênBLOCKED, khônggiả
hìnhhọc hoặc tuyênbốlowobstacleavoidance/brakingPASS.

## RIGHT critical tĩnh PASS — 2026-10-12 19:24 UTC+7

Operator ĐÃ ĐẶT RIGHT <5CM. Dữ liệu ROS12:23:20.132580–12:23:39.883676 UTC:

| Tiêu chí | Dữ liệu thật |
|---|---|
| RIGHT | 80/80 DANGER, source_state VALID |
| RIGHT min / median / max | 2.36 / 2.41 / 2.46 cm |
| Tuổi phép đo RIGHT lớn nhất | 213.96ms, measurement_age_verified=true |
| LEFT cùng cửa sổ | 80CAUTION, median11.09cm; khôngDANGER |
| CENTER cùng cửa sổ | 80VALID, median23.82cm; khôngDANGER |
| Guard | BLOCKED/latched80/80, hardware_verified=false |
| WebGET12:23:53 UTC | RIGHT DANGER, ARM=false/noGoal/PWM0/ESP32 STOP |

**RIGHT_STATIC_CRITICAL_RESPONSE: PASS_REAL_OBSERVED.** Ba kênh đã được
operator đặt vật riêng dưới5cm và hệ đo/guard phản ánh DANGER thật:
LEFTmedian4.23cm, CENTER2.64cm, RIGHT2.41cm, mỗi cửa sổ80/80DANGER.
Không đánh đồng với kiểm chứng khoảng dừng, phanh motor, Nav2 né vật thấp
hoặc chuẩn xác theo thước. Guard đãBLOCKED trước từngtest do commissioning
và early-stop20cm; không thử nonzeroCMD để chứng minhchặn khi đangchạy.
Không gán response latency khi thiếu timestampphysicalplacement chính xác.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/right_critical_20261012_1224.json`
lưu80guardrecords/6rawmmSIrecords cùng cửa sổ vàsnapshotWebGET/hashprefixlog.
Dùng lại analyze_sonar_stage.py không sửa; assertions80RIGHTDANGER/sourceVALID,
ageverified/allBlocked/allLatched/noARM/noGoal/PWM0 PASS trên dữ liệu thực.
Bridge51142/API52194/observer61860 khôngrestart; sourcefirmware/Bridge/Web/Nav2
khôngsửa, khôngrerun293/15tests đãPASS; backup/diff3docs ởbackup/right_critical/.

NEXT nhấc riêng vậtRIGHT, tay ngoài mặt cả3sensor, báo ĐÃ NHẤC VẬT RIGHT.
RIGHTrecovery chưanghiệmthu; multi-critical/controlledSTALE/timeout/INVALID
vàcác trường hợpphục hồi nhiều sensor vẫnTODO. TIMEOUTLEFT thực đãOBSERVED
→INVALID/BLOCKED; không coi mộtmẫu đó hoàn thành toàn bộfaultmatrix.
Nav2Rangegeometry/lowobstacleavoidance vàmovingbraking: BLOCKED/NOT_TESTED.
Observer61860 tựhết≈12:24:48 UTC, lần sau kiểmPID trướcobservermới/outputmới;
không mởserial/Bridge thứhai. GiữmotorOFF/ARMfalse/guardcommissionfalse/STOP.

## CENTER nhấc vật — phục hồi tĩnh PASS (2026-10-12 19:22 UTC+7)

Operator xác nhận ĐÃ NHẤC VẬT CENTER. Dùng observer61860 đang chạy, không
restart Bridge/API/firmware, không mở serial hoặc publisher điều khiển.

| Cửa sổ ROS 12:21:28.132519–12:21:47.882911 UTC | Kết quả thật |
|---|---|
| CENTER | 80/80 VALID, source_state VALID; không DANGER/INVALID/STALE |
| CENTER min / median / max | 23.71 / 23.82 / 24.74 cm |
| Tuổi phép đo CENTER tối đa | 222.76ms; ESP32 measurement age verified |
| LEFT | 80CAUTION, median11.11cm |
| RIGHT | 79CAUTION/1VALID, median16.66cm |
| Guard | BLOCKED/latched80/80; hardware_verified=false |
| WebGET12:22:03 UTC | CENTER VALID, ARM=false, noGoal, PWM L/R=0, ESP32 STOP |

**CENTER_STATIC_RECOVERY: PASS_REAL_OBSERVED** trong cửa sổ này. Khoảng cách
đã trở về noncritical sau vật thử2.64cm/DANGER; không khẳng định toàn robot
CLEAR hoặc tự cấp quyền chạy. LEFT/RIGHT vẫn trong early-stop20cm và chưa
commission, latch không tự nhả. Không đo latency từ physical removal vì
không có timestamp thao tác chính xác; không kết luận độ chính xác theo thước.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/center_recovery_20261012_1222.json`
lưu80guardrecords, rawmm/SIm cùng cửa sổ và Web GET. Dùng lại analyzer
`analyze_sonar_stage.py` không sửa; assertionsnoARM/noGoal/allBlocked/allLatched
và kiểm CENTER80VALID/ages/PWM PASS trên dữ liệu thật, không mock. Khôngrerun
293Python/15native hoặc tests source không đổi. Backup/diff3docs nằm ở
`backup/center_recovery/` cùngflashrun, firmware/Bridge/Web/Nav2 unchanged.

LEFTcriticalPASS/recoveryOBSERVED vớiTIMEOUT đãghi; CENTERcritical/recoveryPASS.
RIGHTcritical/recovery, multi-critical vàcontrolledSTALE/timeout còn chưa
nghiệmthu; không dùng các trạng thái này cấpcommissioning. Nav2 low-obstacle
và braking/movingavoidance vẫn BLOCKED/NOT_TESTED vì chưa đủhình học/thử thật.
NEXT motorOFF, vật phẳng RIGHT/US3 cách3–4cm từ mặt sensor, hạn chế chắn
LEFT/CENTER, báo ĐÃ ĐẶT RIGHT <5CM. Observer61860 hết≈12:24:48 UTC; nếu
hết cần kiểmPID rồi mởobserver mới/output mới, không Bridge/serial thứ hai.

## CENTER critical tĩnh — 2026-10-12 19:20 UTC+7

Operator ĐÃ ĐẶT CENTER <5CM. Đã dùng observer61860 hiện có, không restart
Bridge/API hoặc mở thêm serial. Kết quả ROS 12:18:40.132395–12:18:59.884925 UTC:

| Tiêu chí | Dữ liệu thật |
|---|---|
| CENTER | 80/80 DANGER, source_state VALID |
| CENTER min / median / max | 1.69 / 2.64 / 3.94 cm |
| Tuổi phép đo CENTER tối đa | 219.63ms; measurement_age_verified=true |
| LEFT cùng cửa sổ | 80CAUTION, median11.45cm, khôngDANGER |
| RIGHT cùng cửa sổ | 80CAUTION, median16.65cm, khôngDANGER |
| Guard | BLOCKED/latched80/80, hardware_verified=false |
| WebGET12:19:38 UTC | CENTER DANGER/VALID, ARMfalse/noGoal/PWM0/STOP |

**CENTER_STATIC_CRITICAL_RESPONSE: PASS_REAL_OBSERVED.** Đây là phép thử
tĩnh CENTER riêng theo xác nhận operator, không phải kết quả CENTER ngẫu
nhiên lúc đặtLEFT. Không tính response latency khi thiếu thời điểm đặt thực,
không chứng nhận độ chính xác so thước/khả năng phanh hay né vật thấp động.
Guard đãBLOCKED trước thử bởicommissioning/early-stop, không dùng trạng thái
BLOCKED này để khẳng định đã phanh một robot đang chạy. Không ACK/ARM/resume.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/center_critical_20261012_1219.json`
lưu80guardrecords, rawmm/SIm records cùng cửa sổ, GETWeb thật vàhashprefix
logđangghi. `analyze_sonar_stage.py` là analyzer dùng lại cho các bước tĩnh,
chỉ readlog+HTTPGET, assertionsallBlocked/allLatched/noARM/noGoal+syntaxPASS.
Không sourcefirmware/Bridge/Web/Nav2 thay đổi; khôngrerun293/15tests cũ.
Backup/diff chỉ tài liệu trong `backup/center_critical/` cùngflashrun.

LEFTcriticalPASS/LEFTnoncriticalrecoveryOBSERVED; CENTERcriticalPASS;
CENTERrecovery/RIGHTcritical/multiplecritical/STALE/controlledtimeout cònpending.
TIMEOUTLEFT thật đãOBSERVED vàINVALID/BLOCKED đúng từbước trước, không chelỗi.
NEXT nhấc riêng vậtCENTER, tay ngoài vùng nhận3sensor, báo ĐÃ NHẤC VẬT CENTER,
rồi xác minh recovery trướcRIGHT. MotorOFF/ARMfalse; observer61860 cònchạy
đến≈12:24:48 UTC, Bridge51142/API52194 unchanged. Khôngcommission/Nav2goal.

## Đối chứng nhấc vật LEFT — 2026-10-12 19:16 UTC+7

Operator đã báo ĐÃ NHẤC VẬT LEFT. Observer cũ hết hạn12:06:07 UTC, xác minh
không còn PID54639 trước khi mở observer duy nhất61860 (900s từ12:09:48).
Không restart Bridge/API, không mở serial, không tạo publisher điều khiển.

| Cửa sổ ROS thật 12:09:48.632553–12:10:08.132460 UTC | Kết quả |
|---|---|
| LEFT hợp lệ | 78/79 VALID; 36.23–65.58cm, median40.22cm |
| LEFT DANGER | 0/79; targetcritical cũ median4.23cm không còn |
| LEFT không phản hồi | 1 TIMEOUT → guard INVALID/distance null lúc12:09:50.132553 UTC |
| Tuổi phép đo LEFT tối đa | 211.28ms, source UST age verified |
| CENTER | 68VALID/11CAUTION; median21.02cm; không test riêng <5cm |
| RIGHT | 31VALID/48CAUTION; median14.98cm; không test riêng <5cm |
| BLOCKED / latched | 79/79; không tự resume hoặc cấp ARM |

**LEFT_NONCRITICAL_RECOVERY: OBSERVED.** Không khẳng định phục hồi100% đo
hợp lệ: giữ nguyên 1TIMEOUT trong thống kê; log đầy đủ còn thấy TIMEOUTLEFT
12:13:35.632178 UTC. Chưa xác định tác nhân timeout, không sửa dây/GPIO/firmware.
Khoảng cách sau nhấc khác baseline9.41cm trước đặt; có thể bối cảnh quan sát
thay đổi nhưng chưa đo hình học, không tự kết luận độ chính xác hoặc crosstalk.
Không tính latency từ lúc nhấc vì timestampphysical và đoạnloggergap chưa có.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/left_recovery_20261012_1210.json`
lưu79guardrecords vàsnapshotWebGET12:15:38; ARMfalse/IDLE/noGoal/PWM0/STOP.
`analyze_left_recovery.py` chỉ phân tích log/HTTPGET, assertions allBlocked/
allLatched/noARM/noGoal vàsyntax PASS. Không dùng fixtures/mock cho số đo này.
TIMEOUT→INVALID/null/BLOCKED là phản hồi thật OBSERVED, chưa đủ nghiệm thu
tất cả trường hợp controlledtimeout/STALE/multiplefailedsensors.

Backup/diff tài liệu: `backup/left_recovery/` cùng run; chỉ tài liệu/evidence
được thêm, source firmware/Bridge/Web/Nav2 không đổi; không rerun293/15tests.
NEXT đặt vật phẳng CENTER/US2 cách3–4cm từ mặt sensor, hạn chế vật/tay chắn
LEFT/RIGHT, báo ĐÃ ĐẶT CENTER <5CM. GiữmotorOFF/ARMfalse; observer61860 hết
≈12:24:48 UTC, sau hết phải kiểmPID trước thêmobserver. KhôngBridge thứhai.
Commissioning/Rangegeometry/Nav2 vật thấp và braking vẫn BLOCKED/NOT_TESTED.

## LEFT critical tĩnh — 2026-10-12 19:05 UTC+7

Sau operator báo ĐÃ ĐẶT LEFT <5CM, dữ liệu ROS thật đã đổi từ CAUTION sang
DANGER. First LEFT DANGER lúc 12:01:40.716529 UTC; không có timestamp chính
xác lúc vật được đặt nên KHÔNG suy ra latency phản ứng end-to-end.

| Dữ liệu thật | Kết quả |
|---|---|
| Baseline 11:56:07.466682–12:00:59.966919 UTC | 1171 LEFT CAUTION, median 9.41 cm |
| Cửa sổ 12:01:44.216739–12:02:03.966524 UTC | 80/80 LEFT DANGER, source VALID |
| LEFT min / median / max | 3.00 / 4.23 / 4.27 cm |
| Tuổi phép đo LEFT lớn nhất | 229.45 ms; measurement_age_verified=true |
| Guard cả cửa sổ | BLOCKED 80/80; hardware_verified=false, không ACK |
| Web GET 12:04:42 UTC | DANGER thật, ARM=false, active_goal=null, IDLE, PWM L/R=0, ESP32 STOP |
| CENTER cùng cửa sổ | 80 DANGER, median 2.64 cm; chưa phải phép thử riêng CENTER |
| RIGHT cùng cửa sổ | 76 VALID/2 DANGER/2 CAUTION; chưa xác minh tác nhân từng mẫu |

**LEFT_STATIC_CRITICAL_RESPONSE: PASS_REAL_OBSERVED.** Không khẳng định
guard đã chuyển từ CLEAR sang BLOCKED: trước test đã BLOCKED bởi commissioning
và early-stop 20 cm. Không chứng nhận phanh, khoảng dừng, độ chính xác tuyệt
đối, phân biệt vùng quan sát sensor hoặc né vật thấp bằng Nav2.
Phản hồi sensor lân cận cần đối chứng tĩnh: vật/ tay có thể cùng nằm trong vùng
nhận; chưa đủ bằng chứng kết luận xuyên âm, đảo kênh hoặc lỗi dây. Không sửa.

Evidence `logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/left_critical_20261012_1204.json`
lưu 80 guard records và GET Web; hash source_prefix chỉ đại diện phần log đọc
lúc phân tích, không phải hash cuối của logger đang chạy. Script phân tích
`analyze_left_static.py` kiểm tra 80 DANGER/allBlocked/noARM/noGoal; PASS,
không serial/ROS publish/API POST. Source firmware/Bridge/Web/Nav2 không sửa.
Backup tài liệu trước cập nhật: cùng thư mục `backup/left_critical/*.before`.
Rollback chỉ tài liệu bằng copy backup nếu cần, không rollback firmware đang
hoạt động. Diff lưu cùng backup. Các bộ test cũ không chạy lại vì source không đổi.

NEXT nhấc vật khỏi LEFT, tránh tay trước cả ba mặt sensor, báo ĐÃ NHẤC VẬT LEFT.
Ghi recovery thực tế rồi mới thử CENTER/RIGHT riêng. Giữ motor OFF/ARM=false;
không tự resume, không vô hiệu hóa commissioning, không gửi nonzero để thử.
Observer54639 tự hết hạn 12:06:07 UTC; phiên kế tiếp kiểm PID trước thay observer,
không mở serial hoặc Bridge/Nav2 khác. UART-only Bridge51142/API52194 giữ nguyên.
CENTER/RIGHT critical độc lập, timeout/INVALID/STALE/recovery: NOT_TESTED;
Nav2 low-obstacle nhận biết/né thật: BLOCKED/NOT_TESTED.

## TRẠNG THÁI HIỆN HÀNH — 2026-10-12 18:57 UTC+7

FLASH_APP0/HELLO111/TEL_UST_THẬT/ROS_WEB_3_KÊNH: PASS.
GUARD_EARLY20CM: CAUTION/BLOCKED thật, ARMfalse/motorOFF/watchdogSTOP.
CRITICAL5CM/ACCURACY/TIMEOUT_STALE_RECOVERY: chờ testvậtchuẩn tĩnh,
chưa ghi PASS. Observer54639 đangthu, UART-onlyBridge51142 giữcổng.
NEXToperatorđặtLEFT/US1 mục tiêu3–4cm vàbáoĐÃĐẶTLEFT<5CM; khôngchochạy.
Nguồnsourceactive làcandidateđãflashSHA3acf70a0...06f0d7d; các mụcchờflash
18:42 bên dưới là lịch sử trước duyệt, KHÔNG phải trạng thái hiện hành.

## Giai đoạn A PASS / chờ duyệt flash — 2026-10-12 18:42 UTC+7

Phạm vi phiên này CHỈ ultrasonic. Không điều tra hoặc sửa encoder, motor,
PWM/calibration/chassis/TF/LiDAR/AMCL/Webyaw/Inflation/Nav2. Giữ ARM=false,
STOP và mọi gate hiện có; không motion/Goal/initialpose. Không dump flash lại.

Daily audit cùng ngày ready=true,65Markdown/55project/10exclusions trước
thay đổi. Tái sử dụng receipt và báo cáo đã đọc đầy đủ trong cùng ngày;
không đọc lại toàn bộ lịch sử không đổi. Candidate/source/tests không thay
đổi: không build hoặc chạy lại293Python/15native/JS/Chromium đã PASS.

### Kiểm tra mới, read-only

| Kiểm tra | Kết quả |
|---|---|
| Candidate/source/artifacts SHA manifest | PASS,8/8 file khớp |
| Application candidate | 296400bytes, SHA3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d |
| Offline image-info | ESP32 chipID0, checksum và validationhash VALID |
| App0 từ readback đã xác minh trước đó | offset0x10000,size0x140000,end0x150000; OTAseq1 chọnapp0 |
| Candidate nằm trong app0 | PASS,writeendexclusive0x585d0,sectorendexclusive0x59000 |
| Backup application cũ | 294368bytes, SHAfa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4,hashkhớp |
| RuntimeGET | IDLE,ARMfalse,active_goalnull,3UNAVAILABLE,guardnull/freshfalse |
| ESP32 CP2102 by-id | resolve ttyUSB0,cổng không có owner lúc kiểm tra; không mở serial |

Candidate tại `logs/ultrasonic_firmware_prep_20261012_0725/candidate/esp32_robot/`.
Pinout được xác nhận giữ nguyên L13/36,C21/39,R22/23. Firmware đang chạy vẫn
bản cũ ultrasonicdisabled; runtime thật chưa có ba khoảng cách hợp lệ.
Image-info chỉ đọc file, không liên lạc ESP32/reset. Applicationdescriptor
arduino-lib-builder không phải semanticversionTOTET; định danh bằng SHA.
Evidence mới: `logs/ultrasonic_deployment_20261012_1142/`.

### Kế hoạch flash application-only — CHƯA ĐƯỢC DUYỆT / CHƯA CHẠY

Trước thực hiện: kiểm tra lại ARMfalse/noGoal/IDLE, nguồn motor giữ OFF,
đúng CP2102 by-id, chỉ một ownerserial. Nếu Bridge/owner xuất hiện thì xác
định PID/parent/launch và dừng sạch đúng owner trước, không killunknown.
Không khởi động Bridge trong lúc esptool/capture đang giữ serial.

Chỉ ghi file application có SHA nêu trên vào **app0 0x10000**. Write-flash
phải erase các sector đích để ghi, dự kiến [0x10000,0x59000), toàn bộ nằm
trongapp0. Không `erase-flash`, không `--erase-all`, không merged.bin,
bootloader/partition.bin, NVS0x9000, otadata0xE000, app1, SPIFFS hoặc coredump.
Không sửa flashmode/freq/size, OTAselection hoặc eFuse. Không rebootPi.

Lệnh dưới đây là KẾ HOẠCH sau operator duyệt, không phải lệnh đã chạy:

```bash
cd /home/nhomtote/robot_ws
/home/nhomtote/.arduino15/packages/esp32/tools/esptool_py/5.3.1/esptool \
  --chip esp32 \
  --port /dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0 \
  --baud 115200 --before default-reset --after no-reset \
  write-flash --flash-mode keep --flash-freq keep --flash-size keep \
  0x10000 logs/ultrasonic_firmware_prep_20261012_0725/artifacts/esp32_robot.ino.bin
```

Đây là thay firmware thật và cần reset ESP32 vào bootloader. Chờ exit0 và
hashverification của esptool; lỗi thì STOP, không tự ARM hoặc tiếp commissioning.
Sau đó đóng esptool, dùng capture/resetrestore đã kiểm thử để bắt HELLO mới
và để ứng dụng chạy; không để ESP32 ở bootloader sau khi kết thúc phiên.
Không cần dump4MiB lại. Nếu cần verify bổ sung chỉ `verify-flash 0x10000`
với chính applicationfile, không `read-flash` toàn chip hoặc erase thêm.

### Rollback application-only — cũng chỉ thực hiện khi được duyệt

Giữ motorOFF/ARMfalse, dừng đúng ownerserial, ghi ứng dụng backup vào cùng
0x10000 bằng esptool với các lựa chọnkeep như trên. Chỉ thay filename bằng:
`logs/firmware_readback_20261012_0646/active_application.bin` (hashfa720497...08f7c4).
Không restore fullflashdump hoặc merged.bin. Verifyhash, reset vào app và
đọc HELLO110/TEL; ultrasonic trở lại disabled/-1 và guard vẫn BLOCKED.
Không mất NVS/calibration do flash application-only. Không rollback ROSguard
hoặc PIN/STOP/ARM để mở điều khiển. Không có thao tác flash cần rollback hôm nay.

### Giai đoạn B/C sau duyệt: nghiệm thu tĩnh, không motion

1. Bắt HELLO protocol2/flags111, ghi actualTEL/UST/checksum/seq/uptime và tuổi
   từng phép đo. HELLO111 KHÔNG đủ đánh PASS sensor, phải có khoảng cách thật.
2. Sau capture đóngserial, khởi động một Bridge bằng UART-only của startup
   hiện có; không khởi động Nav2/LiDAR/EKF hoặc Bridge thứ hai. Giữ commissioning
   false và ARMfalse. Đối chiếu legacy mm, SI m, `/ultrasonic/status` và Webcm.
3. Nếu cần nạp adapterWeb đã sửa từ phiên trước, chỉ reload service hiện có
   khi IDLE/noGoal/ARMfalse; không thay WebUI/PIN/ARM/STOP hoặc startuprobot.
4. Operator đặt vật chuẩn bằng tay từng kênh: khoảng cách thông thường,
   LEFT/CENTER/RIGHT dưới5cm, nhiều kênh gần, mất phản hồi/timeout/INVALID,
   STALE có kiểm soát, phục hồi. Codex ghi dữ liệu, không chạy xe tới vật.
5. Xác minh DANGER/BLOCKED và policyUARTdeny qua status; không gửi nonzero
   để thử, không bypasscommissioning/ARM, không tựresume. StaticPASS không
   chứng nhận khoảng dừng/braking hay né vật cản khi robot đang chạy.

### Giai đoạn D: Nav2 vật cản thấp

Chỉ đề xuất tích hợp Range/costmap khi đo thật ba kênh và freshness đã PASS,
có mountingpose/hướng/FOV được xác minh. Hiện thiếu dữ liệu hình học nghiệm
thu; không tạo TF/Rangegeometry giả, không sửa Nav2 đã PASS. Giữ earlySTOP
.20m và critical<.05m; không steer/reverse/autoGoalresume/cmd_velpublisher mới.

| Hạng mục | Trạng thái hiện tại |
|---|---|
| Candidate/build/parser/guard/Web tests | PASS_OFFLINE từ phiên trước, không rerun |
| Application-only deployment preparation | PASS mới |
| Flash candidate | BLOCKED_PENDING_OPERATOR_APPROVAL |
| LEFT/CENTER/RIGHT khoảng cách thật | NOT_TESTED_ON_CANDIDATE |
| TEL/UST thật từ candidate | NOT_TESTED |
| ROS/Web hiển thị candidate thật | NOT_TESTED |
| Guard5cm static trên cả ba sensor | NOT_TESTED |
| Nav2 nhận vật cản thấp | BLOCKED_GEOMETRY_AND_COMMISSIONING |
| Robot né vật cản thật | NOT_TESTED,không thuộc phép chạy phiên này |

NEXT duy nhất: xin duyệt flash đúng SHA application nêu trên, app0only,
kèm ESP32bootloader/restore reset, nguồn motor vẫn OFF và ARMfalse.
Không chuyển sang nhiệm vụ ngoài ultrasonic khi chờ quyền.

## Giai đoạn B — operator duyệt, 2026-10-12 18:48 UTC+7

"cho phep" chấp thuận flash đúngcandidateapp0/resetESP theo kế hoạch.
PrechecknewGETIDLE/ARMfalse/noGoal/serialfree; nguồn motor giữ ngắt theo
xác nhận đã có, không test điện hay motion. APIstop_statusIDLE/unconfirmed
không phải bằng chứng softwareSTOP đã gửi; không giả STOPconfirmed.
Đang flashapplicationonly và sẽ restore/captureboot, chưa ghi PASS phần cứng.
Backup/evidence mới trong flash_20261012_1148/ dưới deploymentrun1142.

### Flash và boot capture PASS — 18:50 UTC+7

ActualESP32 MAC20:50:0d:14:bd:bc/D0WD-V3rev3.1; ghi296400bytes tại0x10000,
15.7s, esptool0/hashverified; actualerase0x10000..0x58fff (khôngpartitionskhác).
APPcandidateSHA3acf70a0...06f0d7d unchanged. Khôngflashmerged/boot/table/NVS.
ESPresetrestore có phép, capture18s/noSerial.write đóng sạch cổng.
ActualHELLOprotocol2/flags111/PWM1000;355TEL/355UST/355IMU. TEL đọc số dương
cả3kênh L93.8..95.5mm,C113.8..118.3mm,R148.8..150mm, initial-1 trước đo;
chưa dùng số này để chứng minh độ chính xác vật chuẩn hoặc critical5cm.
PWM0/watchdogSTOP/noCMD; chưastartROSBridge hoặc ARM. USTschema/freshnessstats
đang phân tích, chưa gọi fullintegrationPASS. Không mở taskngoàiultrasonic.

Source runningfirmware nay nằm ở candidate đã duyệt; canonicalesp32_robot
vẫn historicalUSdisabled để giữbackup. Không build/upload canonicalcũ.

### UART → ROS → Web PASS trên Pi thật — 18:57 UTC+7

`sonar_uart_analysis.json`:355UST checksum/schema VALID,seqcontinuous/uptime
increasing,0invalidR1, UST/TEL cùnguptime có cùngdistances. USTVALIDsamplecounts
L354/C353/R352;1/2/3UNAVAILABLEbanđầu trước lần đo đầu tiên, không sentinel
cũ còn lặp mãi. MedianL94.3mm/C114.5mm/R149.5mm; actualageVALIDmax188ms.
Đây là khoảng cách thật từECHO đã truyền thành công, độ chính xác/chỉ định
vật chuẩn và ngưỡng5cm chưa nghiệmthu. Không giảsource/state/pose.

Đãstart `AGV_NO_ATTACH=1 ./start_nav2_tmux.sh --uart-check` đúngquytrìnhcũ,
readinessattempt1PASS,0oversized/invalid/I/O tailmentions. Chỉ1cmd_vel_usb
Bridge51142, parentlaunch51137/supervisor50488 thuộcagv-uart-check: không
manualBridge/Nav2/LiDAR khác. LegacyFloat32mm vàSI/metrestopics mỗi cái1pub,
guardstatus cósource_stateVALID/measurementage/sampleduptime/USTseq tăng.
Read-onlyparameter ultrasonic_hardware_verified=false; khôngtựcommission/ACK.

WebservicePID1212→52194 reloadriêng sau GET IDLE/ARMfalse/noGoal. Khôngsửa
Websource/UI/Pin hoặc startupROS. Websố3kênh/measurementageverifiedtrue/
guardfreshtrue/blockedtrue khớpROS. ChromiumproductionGET-only thấy:
US1(left)9.4cmCAUTION;US2(center)11.8cmCAUTION;US3(right)14.9cmCAUTION,
noJSerrors/APIwrites/fakevalues. Evidenceweb_real_sonar/report.json+PNG.
Sốdaođộng nhẹ theo phép đo thật, không dùng giá trịdemo.

Liveguard CAUTION/BLOCKED làđúng vìdistance<.20m; khôngđồngnghĩa đãthấy
DANGER<5cm. FirmwarePWM0/safetySTOP trongbootcapture; sauBridge/API chỉ có
zeroSTOP của đường hiện có được phép, không lệnhnonzero/Goal/ARM bởiCodex.
MộtAPIpublishercmd_vel hiệncó,1Bridgesubscriber, khôngpubđiềukhiển thêm.

### Giai đoạn C — chờ operator đặt vật chuẩn, chưa đánh PASS

Observerread-only `/ultrasonic_static_observer` PID54639 subscribe6sonartopics
vàgọistatusTrigger4Hz, KHÔNG publisher/ACK/serial. Duration600s từ11:56UTC;
logstatic_sonar_ros.jsonl/statemonitor trongflashrun. Nếu tựhết hạn, kiểm PID
trước khởiđộngobserver khác, không tạoBridgeđểđọcUARTsong song.
Đã yêu cầu vậtphẳng3–4cm trướcLEFT/US1, nguồnmotorOFF/robotstationary, rồi
operatorbáoĐÃĐẶTLEFT<5CM. Chờ phản hồi vật chuẩn; không thao tác dây/GPIO.
Chưa thửcenter/right/multisensor/timeout/INVALID/STALE/recovery thực tế,
không dùng mockPASS để ghi physicalguard5cmPASS. KhôngtryNonzeroCMDđểtest.

Trạng thái hiện hành ưu tiên hơn bảngNOT_TESTEDtrướcflash:

| Hạng mục | Kết quả hiện hành |
|---|---|
| App0 application-only flash/boot | PASS_REAL |
| 3kênh khoảng cáchECHO/TEL/UST vàfreshness | PASS_REAL_RECEPTION / ACCURACY_NOT_TESTED |
| ROSlegacy/SI/status integration | PASS_REAL |
| Weblive3cmvalues/USTage | PASS_REAL_DISPLAY |
| Guardearly20cmCAUTION/BLOCKED | OBSERVED_REAL |
| LEFT/CENTER/RIGHTcritical5cm | NOT_TESTED_PENDING_OPERATOR_TARGET |
| Timeout/INVALID/STALE/recoverystatic | NOT_TESTED_ON_REAL_SENSORS |
| Nav2nhậnvậtcảnthấp | BLOCKED_GEOMETRY_COMMISSIONING |
| Robotnévậtcảnthật / khoảngdừng | NOT_TESTED / khôngchochạy |

GiữnguồnmotorOFF/ARMfalse. Runningfirmwaresonar đãenabled, không còn báo
"USdisabled hiện tại" theo sourcecanonicalcũ. SauC mới đề xuấtRangeintegration
nếu cómountingpose/FOV, khôngsửaNav2đãPASS. UART-only còn giữcổng trongđợt
commissioningtĩnh: không chạyagv-nav/song songserial; cleanup đúngowned
supervisor/processgroup khi kết thúc, giữlog/backup/map nguyên vẹn.
## Kết quả mới nhất — restart riêng Bridge một lần (2026-10-12 20:07 UTC+7)

Mục này là kết luận hiện hành, thay thế các trạng thái IN_PROGRESS/chưa áp dụng
freshness patch trong lịch sử trước mục này. Không làm lại các phép thử đã PASS.

### Quyền, precheck và restart tối thiểu

Operator duyệt đúng một restart Bridge và tối đa một STALE/backlog trial.
Precheck GET12:57UTC: ARM=false, IDLE, active_goal=null, fresh PWM=0/0,
ESP32 STOP=true/safety_available=true. Nguồn motor OFF theo xác nhận operator;
phần mềm không tự chứng minh trạng thái công tắc vật lý.

Bridge cũ51142 thuộc launch51137/supervisor50488, serial chỉ một owner.
12:58:16.470970UTC gửi SIGINT đúng supervisor đã xác minh; cleanup ownedgroup,
12:58:22.508282UTC nhóm cũ thoát/cổng free. Không broadkill/tmuxhistoryclear.
Khởi động bằng helper và USB launch của quy trình hiện có, trong
agv-uart-check:1/pane%7, --attempts1 --timeout18 để không dùng3retries mặc định.
Startup12:59:07.979426UTC → ready12:59:10.651128UTC, attempt1 duy nhất.
Readiness thực: /odom20.001Hz, /imu/data_raw20.194Hz; không bỏ healthgate.
Chuỗi mới86937(supervisor)→87027(launch)→87039(Bridge), ttyUSB0 chỉ owner87039.
API52194 giữ nguyên; không chạy Nav2/EKF/SLAM/LiDAR hay tạo bridge khác.

### Firmware/uptime/ultrasonic thật sau restart

HELLO mới không nhận được: NOT_OBSERVED_THIS_RESTART. Restart host Bridge
không reboot ESP32 nên không ép reset để lấy HELLO. HELLO111 đã thu lúc flash
trước đó vẫn là bằng chứng riêng, không được gọi là HELLO mới trong lần này.
Uptime thực4121524ms trước stop,4186324ms sau startup,4474574ms snapshot cuối;
không uptime_decrease. Bản vá được runtime dùng: status có transport_delay_sec
và age_source cộng ESP32 measurement/monotonicreceive/relativeUARTlag.

| Kênh | Snapshot cuối (cm) | Source | Guard |
|---|---:|---|---|
| LEFT | 11.07 | VALID | CAUTION |
| CENTER | 23.82 | VALID | VALID |
| RIGHT | 16.66 | VALID | CAUTION |

LEFT/RIGHT vẫn dưới early_stop20cm; hardware_verified=false. Không ACK/commission,
không coi dữ liệu hợp lệ là được phép ARM. UART giữ nguyên warnings:
24invalidR1(23checksum mismatch/1frame-too-long),1sequencegap,0I/Oerrors tại
snapshot cuối. Parser loại khung lỗi; không gọi USB/UART CLEAN tuyệt đối.

### Single controlled trial — kết quả thật và giới hạn

SIGSTOP87039 lúc13:00:21.239610UTC, guardianpidfdSIGCONT sau2.599559992s;
finallyCONT an toàn, cùng PID/starttime/cổng owner. Chỉ chạy trial này một lần.
21pausedGETsamples: cả3STALE/null vàguard_freshfalse. Quan sát gate này sau
0.429071429s từpause; dữ liệu mới hồi phục0.244990072s sauguardianresume.
Uptime4246274→4254024ms, không ESP32reset. Khôngfalse-fresh violation trong
mẫu quan sát. PWM/STOP fresh được xác minh trước và sau; giữa pause chỉ cached,
không tuyên bố vẫn có telemetry mới lúc Bridge không chạy.

CONTROLLED_STALE_RECOVERY: PASS_REAL_OBSERVED.
PATCH_RUNTIME_LOADED: PASS_REAL.
UART_BACKLOG_ON_FRESH_RPC: UNVERIFIED_NOT_CAPTURED_IN_SINGLE_TRIAL.
Logger không bắt một RPC mới chứa UST lag>0.5s như lỗi1.838s trước sửa.
Vì vậy không coi trial hiện tại là chứng minh hardware của đúng trường hợp đó.
Offline6regressions/108related/replaytrace/build PASS đã lưu từ bước trước,
không rerun. Clockdrift/firstUSTabsoluteanchor cần xác minh dài hơn; relative
lag không phải đồng bộ đồng hồ tuyệt đối. Không thử lặp để ép có kết quả.

### Evidence, thay đổi và rollback

Runfolder: logs/ultrasonic_deployment_20261012_1142/bridge_restart_20261012_1258/.
restart_receipt.jsonl ghi owner/precheck/stop/portfree/start; startup/ready.json,
recovery.jsonl,attempt_1.log; stale_retest.jsonl; sonar_ros.jsonl; final_runtime.json;
retest_analysis.json và analyzer read-only analyze_retest.py (syntax PASS).
Observer tự kết thúc13:04:07.838311UTC, không còn observerprocess; Bridge chạy tiếp.
Không sửa firmware/Web/ROSsource trong bước deploy này, không rerun tests cũ.
Docs trước thay đổi nằm backup/checkpoint.before,progress.before,daily.before;
diff và checksum evidence lưu cùngrunfolder, không xóa nhật ký cũ.

Source rollback đã được ghi ở mục patchoffline: backup
flash_20261012_1148/backup/stale_pause/ultrasonic_guard.before và testfile.before,
colcon rebuild rồi restart riêng Bridge có phép. KHÔNG thực hiện rollback ở đây:
nó sẽ đưa lại lỗi stale-fresh đã biết; ARMfalse/BLOCKED phải giữ nguyên.
Để chỉ khôi phục nội dung tài liệu trước lần này, dùng cp từ ba backup.before
đến đúng ba file gốc; việc đó không rollback Bridge/firmware đang chạy.

### Bàn giao

RESTART_COUNT: 1; STALE_TRIAL_COUNT: 1.
ARM: false; GUARD: BLOCKED; COMMISSIONING: false; PWM: 0/0; ESP32: STOP.
Motorpower giữ OFF, không motion/nonzeroCMD/Goal/initialpose/flash/Pireboot/ESPreset.
Không tự Nav2ready: mountXYZ/yaw/FOV vẫn chưa xác minh cho Range costmap;
phanh/né vật cản động NOT_TESTED. Ba cảm biến/ROS/Web đã nhận khoảng cách thật;
freshness lost-data/recovery được quan sát sau patch nhưng backlogRPC cụ thể
chưa nghiệmthu thực. NEXT giữ trạng thái này, không restart/retest thêm; chỉ
đề xuất quan sát backlog/clockage có kiểm soát ở lượt được duyệt riêng.

