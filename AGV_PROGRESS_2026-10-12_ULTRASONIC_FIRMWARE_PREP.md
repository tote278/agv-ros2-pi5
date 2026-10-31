# TOTET — chuẩn bị firmware ultrasonic, kiểm tra encoder trái

## 2026-10-12 — IN_PROGRESS

Tiếp từ readback đã xác minh app0 SHA-256
fa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4.
Không dump lại, không flash/reset, không bật nguồn motor/ARM/Goal/initialpose.

- PASS: daily context check đầu phiên 64 Markdown / 54 project / 10 exclusions;
  tài liệu không đổi đã có receipt cùng ngày UTC+7; đọc lại báo cáo được yêu cầu.
- PASS: firmware đang chạy disable ultrasonic; -1 là hằng số, không dùng để kết luận lỗi dây.
- IN_PROGRESS: truy nguyên LEFT raw 0→-1478 trong capture UART có checksum.
- IN_PROGRESS: candidate riêng theo pinout đã CONFIRMED L13/36,C21/39,R22/23.
- TODO: build, mock ECHO/timeout/serializer/parser/guard/Web regression.
- BLOCKED: chưa có phép flash; sensor thật/encoder stationary chưa nghiệm thu.

Backup/evidence/candidate:
`logs/ultrasonic_firmware_prep_20261012_0725/`.
Source gốc `/home/nhomtote/esp32_robot/` và firmware ESP32 không được thay đổi.
Giữ toàn bộ calibration, TF, Web và Nav2 đã PASS. ARM=false, motor power OFF.

## Giai đoạn encoder / candidate — kết quả offline

Encoder analysis:354 TEL CRC-valid, uptime74→17724ms tăng liên tục,
seq0→353 mỗi bước1, PWM0/STOP/noCMD toàn bộ;111left steps tổng-1478,
right0. Source initvolatileint32=0; chỉ ISR CHANGE GPIO34 cập nhật ±1;
serializer `%ld` gửi absolute, parser signedint32, ROS tính delta riêng.
Không có bằng chứng reset/overflow/nhầm delta. Nguồn encoder khi motorOFF,
waveform GPIO34/35 và connector còn UNVERIFIED. Không retune/filter.

Candidate đã build Arduino CLI FQBNesp32:esp32:esp32/core3.3.12:
296259byteprogram/23328byteRAM; chưa upload. 15 native groups ASan/UBSan PASS,
289 Python regression PASS,1deprecatedAnyIO warning. Lỗi collection đầu do
PYTHONPATH ghi đè ROS paths đã sửa môi trường test, không sửa robot để ép PASS.
Candidate pinout theo tài liệu operator xác nhận, không thay GPIO của firmware
đang chạy. Nonblocking/stagger60ms sau mỗi phép đo, overallECHOtimeout25ms,
IRQcapture không bỏ qua pulse ngắn chỉ vì mainloop đang làm UART/BNO.
LegacyTEL mm giữ nguyên; optionalUST per-channelstate/age, invalid=-1,
measurementexpiry400ms. Bridge/Web optionaldecoder không fake sensor thật.
Hardwarecommissioningfalse và guardlatch giữ nguyên; noautoresume.

## Kết quả bàn giao — firmware candidate, CHƯA FLASH

### A. Encoder trái: BLOCKED, chưa có bằng chứng để sửa counter

Source đối chiếu ELF của image đã xác minh trong flash: encoderLeft tại
0x3ffc1f04 (aligned32bit), ISR tại0x400811b8 đọc GPIO34/35, cộng ±1 rồi store.
GPIO34 CHANGE, GPIO35 đọc hướng; hai chân INPUT, không yêu cầu pull-up nội.
Right tương tự32/33. ISR x2 theo cạnh A, không đổi CPR/sign hoặc chế độ cạnh.
Mainloop/TEL chụp counter bằng noInterrupts/interrupts trên Arduino loop core;
không có phép ghi lại counter trong motorStop/sonar/telemetry. Cả hai counter
initvolatileint32=0. `%ld` serializer/parseint32 không biến absolute thành delta.
Signed overflow là rủi ro lý thuyết sát INT32 limits, không giải thích capture
0..-1478; không sửa counter/overflow logic khi chưa có bằng chứng liên quan.

First change07:01:14.076193UTC, uptime324ms, seq5,0→-1;
lastchange07:01:31.199145UTC,uptime17424ms,seq347,-1474→-1478.
354TEL,111nonzeroLEFTsteps(-96..0),0RIGHTsteps. Cumulative delta=-1478,
uptime/sequence không reset/reorder; motorPWM0/safetySTOP/chưa CMD toàn bộ.
Không phải một lần chuyển biểu diễn/khởi tạo. Counter đã đổi trong UART
checksummed trước parser/ROS/Web. Mock ISR1478negative events tạo đúng-1478,
và mock loopkhôngIRQ giữ0: chứng minh cơ chế phần mềm, KHÔNG chứng minh dạng
sóng thật là nhiễu hoặc cảm biến hỏng. Không có softwarebug được xác định.

Ngưỡng ROS max_tick_jump100, maxstep96: cả111steps có thể lọt detector; không
warning không đồng nghĩa stationaryPASS. Không đổi threshold hoặc thêm filter.
Hệ quả minh họa nếu tích phân và giữ bánh phải0: leftwheelghostdistance
1478/747.8×2π×.034≈0.422m; KHÔNG phải quãng đường robot thật đã đi.

GPIO34/35 không có internalpullup trên classicESP32, theo
[Espressif GPIO documentation](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/gpio.html).
Điều này chỉ tạo giả thuyết floating khi encoder mất nguồn/highimpedance;
không chứng minh lỗi dây và không cho phép tự thêm pull-up/đổi GPIO.
NEXT physicalread-only: giữmotorOFF, đo encoderVCC/GND và waveformA/B tại
GPIO34/35, so với32/33; xác định motorpowerOFF có làm mất nguồn encoder không.
Không cấp nguồn motor/quay bánh/wiggle tự động. Chưa có phép đo mới này.

### B. Firmware ultrasonic candidate

Canonical gốc `/home/nhomtote/esp32_robot/` giữ nguyên; chỉ candidate ở
`logs/ultrasonic_firmware_prep_20261012_0725/candidate/esp32_robot/` được sửa.
Enable1 và pinout L13/36,C21/39,R22/23 theo operatorCONFIRMED, không thay dây
hoặc liveGPIO. Model/ECHO electricallevels không được suy ra từ commentHC-SR04.

- ECHO CHANGE interrupts chụp rise/fall bằng uint32microseconds, critical
  sections ISR/task; không pulseIn/delay/busywait.
- TriggerHIGH≥10us rồi LOW theo mainloop; chỉ một sensor được arm; gap60ms
  **sau kết thúc phép đo**, giảm crosstalk; budgetcycle3×(60+25)=255ms
  chưa gồm mainloopjitter, không phải upperboundhardrealtime hoặc số đo hardware. Triggerjitter/mainlooplatency
  vẫn cần kiểm bằng scope; không tuyên bố hard-realtime trigger10us.
- Tổng thời gian chờ ECHO giới hạn25ms kể từ TRIGLOW; thiếu rise/fall→TIMEOUT,
  stuckHIGH/noise/zeropulse→INVALID; width×.1715mm; source algorithm giữscale.
- Actual measurement timestamp tại fallingIRQ, không đổi thành poll-time.
  Age>400ms→STALE/-1; không dùng cachedpositive để nóiCLEAR.
- Không median/debounce trì hoãn mẫu nguy hiểm; mmserializefloor0.1mm để
  49.99mm không làm tròn thành50.0mm và mất trạng thái dưới5cm.
- TEL giữ14fields/mm/checksum như cũ. UST là **optional companion**, không
  thay TEL: `$R1,UST,seq,uptime_ms,mmL,stateL,ageL,mmC,stateC,ageC,mmR,stateR,ageR*XX`.
  State0UNAVAILABLE/1VALID/2INVALID/3TIMEOUT/4STALE; invaliddistance=-1,
  ageUINT32MAX khi chưa đo. USTseq độc lậpTEL. Frame<256bytes, XOR cũ.
  UST chỉ gửi khi TXbuffer còn room, không chờ để thêm latencywatchdog.

BuildArduinoCLI/core3.3.12/FQBNesp32:esp32:esp32 trênPi thật PASS:
296259bytesprogram (22%),23328bytesRAM (7%). Appbinary file-size có thể khác
programusage do imageheader/alignment; không nhầm hai số đo này.
Candidate applicationSHA-256:
`3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d`.
Artifact `artifacts/esp32_robot.ino.bin`; các hash khác ở CANDIDATE_SHA256.txt.
Không dùng merged.bin để ghi đè NVS hoặc làm rollback; không có upload command
đã chạy. Runningimage vẫnSHAfa720497...08f7c4/HELLO110/USdisabled.

### C. ROS/Web integration: PASS OFFLINE, chưa deploy lên pipeline thật

ExistingCmdVelUSB mở rộng nhậnoptionalUST, không node/cmd_velpublisher mới.
Parser reject checksum,range,state/agecontradiction, order/duplicate/reset;
HELLO khóa latch và xóa measurementepoch; không tựcommissioning/ack/ARM.
TEL tiếp tục parser/counter/odom giống cũ. Khi UST đã xuất hiện, TEL liên tục
không renewmeasurementage; thiếuUST→STALE→UARTzero gate.

Legacy `/ultrasonic_left|center|right` Float32mm giữ nguyên. SIadapters mới
trong **cùngBridge** `/ultrasonic/left|center|right/distance_m` Float32metres;
-1 là invalidsentinel, khôngCLEAR. `/ultrasonic/status` JSON có sampleduptime,
ESPuptime/seq, age, source_state và distance_m. Float32 không có ROSHeader;
consumer an toàn phải đọc status/freshness, không chỉ một số positive đã lưu.
Chưa có sensorTF/FOV đo thật: KHÔNG tạo Range pose/FOV giả hoặc sửa Nav2.

Web chỉ sửa adapter số đo/age: cm hiển thị từm; RPCcachedaging cộngmonotonic;
UST stale không bị TELfresh che. Không đổi HTML/CSS/JS, PIN/ARM/STOP, yaw,
Preview/InitialPose hay Action. Source API đã sửa, servicechưa reload vì chưa
có firmwareUST thật để commission. Productionread-only vẫn bản đang chạy.
Guardhardware_verified=false giữ nguyên, physicalmeasurementvalidationNOT_TESTED.
measurement_age_verified chỉ xác nhận packet có age, không chứng nhận wiring,
sensoraccuracy, UARTtransportlatency hoặc khoảng dừng thật.

### D. Bảo vệ dưới5cm / né vật cản thấp

Critical<.05m lập tức DANGER ở guard; STOPzero tại boundary UART hiện hữu,
không publishercmd_vel cạnh tranh, không steering/reverse/resume. Invalid,
timeout,stale khóa; hysteresisrelease≥.22m liên tục1s +ACK/ARM chủ động.
EarlySTOP.20m giữ nguyên, không retune hoặc tuyên bố khoảng hãm đã đạt.
Native+Pythonmocks test criticalmulti,noiseboundary,timeout,stale,sourceorder,
watchdog,STOP/ARM không tựresume; hardwarethực tế chưa bảo vệ nghiệm thu.

Khoảng dừng phải thỏa `D >= v×latency + v²/(2×deceleration) + error + bumper_offset`.
Ởv=.10m/s, chỉ sensorworstcycle255ms+TEL50ms đã tiêu tốn≈3.05cm, chưa có
UART/scheduler/actuator/braking. Nếu UARTmất, firmwarewatchdog500ms +control20ms
riêng đã tương đương≈5.2cm trước braking; **5cm không đủ làm ngưỡng tránh sớm**.
Không có số đo deceleration/error/mountoffset, nên .20m chỉ provisionalSTOP,
không chứng nhận an toàn. Inflation.15 và collisionchecking giữ nguyên.
RangeSensorLayer/CollisionMonitor đề xuất sau khi mountingpose/FOV/freshness
và stoppingmeasurements được xác minh; hiện directionalavoidanceBLOCKED.

### E. Files / tests / deployment

Source sửa: CmdVelUSB, ultrasonic_guard; thêm ultrasonic_measurements parser;
Web agv_mobile_api/web_ultrasonic chỉ dùngmeasurementage. Tests mới
test_ultrasonic_measurements, candidateintegrity; fixturediagnostics bổ sung
spySIpublishers, không sửa safetyassertions. Firmware **candidate** sửaino/config
và thêmultrasonic_driver.h; canonical3files hashunchanged.
Diff: FIRMWARE_CANDIDATE.diff, SOFTWARE_CHANGES.diff, NEW_FILES.diff.
Backup trước sửa trongevidence/backup/; không xóa backupcũ.

PASS mới: **293Python**,1AnyIOdeprecationwarning; **15nativegroups ASan/UBSan**;
firmwarebuild, syntax, colconsymlinkbuild/installedimport;5JSsuites; Chromium
InitialPose/ARM workflows tách biệt,5desktop/mobileviewports/DPR1.25 mỗi bộ.
Productionbrowser GET-only không motion; statusIDLE/ARMfalse.
Failuresđã xử lý: host-Werror phát hiện unusedPIDcũ, test gọiPIDzero đúngscope;
pytestcollection do PYTHONPATHghiđè ROSpaths, sửa testenvironment; browserfixture
PIN sai, restart đúngownedmockPID với fixture-only-pin. Không nới gateproduction.
Logsfailures được giữ riêng; các lỗi này không phải counter/hardwarebug.

NOT_TESTED: candidate trênESP32,3sensor thật, critical5cm hardware, encoder
stationary mới sau đo điện, braking, liveSI/UST/Webguard hoặc Nav2avoidance.
Không flash/erase/reset, không serialopen/Pireboot/motorpowerON/ARM/Goal/
initialpose/nonzero/robotmovement. ROS chỉAPI/OLED; Bridge/Nav/LiDAR OFF.

### F. Rollback và bước tiếp

Không có flashchange cần rollback. Candidate chỉ giữ làm evidence, không
copy vào firmwarecanonical hoặc upload khi chưa duyệt. Rollbacksoftware khi
BridgeOFF, APIIDLE/ARMfalse (chưa thực hiện):

```bash
cd /home/nhomtote/robot_ws
cp -p logs/ultrasonic_firmware_prep_20261012_0725/backup/cmd_vel_usb.py src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py
cp -p logs/ultrasonic_firmware_prep_20261012_0725/backup/ultrasonic_guard.py src/pi_esp32_bridge/pi_esp32_bridge/ultrasonic_guard.py
cp -p logs/ultrasonic_firmware_prep_20261012_0725/backup/web_ultrasonic.py mobile_app/backend/web_ultrasonic.py
cp -p logs/ultrasonic_firmware_prep_20261012_0725/backup/agv_mobile_api.py mobile_app/backend/agv_mobile_api.py
cp -p logs/ultrasonic_firmware_prep_20261012_0725/backup/test_ultrasonic_diagnostics.py src/pi_esp32_bridge/test/test_ultrasonic_diagnostics.py
source ./agv_env.sh
colcon build --symlink-install --packages-select pi_esp32_bridge
```

Giữ test/module mới làm evidence (phiênbảnrollback không chạy testcandidate
với oldadapter). Không rollbackguardphiên11 hoặc bỏhardwaregate. APIreload
chỉ khi đã kiểmtranoGoal/noARM và được thực hiện trong deployment riêng.

NEXT: operator duyệt **candidateapplicationhash ở trên**, phép flash riêng
có motorpowerOFF, một ownerserial, không erase; chưa chạy lệnhupload. Đồng thời
cần đo read-only encoderVCC/A/B để giải quyết leftghostcounts trước bất kỳ ARM.
Sau flashđượcduyệt mới commissioningtĩnh3sonar/timeout/freshness/5cm bằng vật
chuẩn (không chạy xe sátvật); BridgeUART-only theo startupcũ, không node trùng;
Webreloadriêng sau nghiệmthu và vẫnARMfalse. Không dùng mock để cấp quyền thật.
Nếu chưa đủ source/mounting/safety, giữ BLOCKED và tiếp việc offline độc lập.

```text
RUNNING_FIRMWARE: ORIGINAL / ULTRASONIC_DISABLED
ENCODER_LEFT: BLOCKED / CAUSE_UNRESOLVED
FIRMWARE_CANDIDATE_BUILD: PASS
UART_PARSER_ROS_WEB: PASS_OFFLINE / NOT_TESTED_ON_CANDIDATE_HARDWARE
CRITICAL_5CM_GUARD: PASS_OFFLINE / NOT_TESTED_PHYSICALLY
REAL_ULTRASONICS: NOT_RESTORED
ARM: FALSE
MOTION_READINESS: BLOCKED
FLASH_ERASE_RESET_ROBOT_COMMANDS: NONE
```
