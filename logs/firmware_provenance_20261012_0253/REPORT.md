# TOTET — nguồn gốc firmware ESP32, 2026-10-12

## Kết quả mới ưu tiên — controlled readback14:05 UTC+7

RUNNING_FIRMWARE_IDENTIFIED:YES sau02dump4MiB identical, actualOTA/app0 và
runtimeHELLOchecksumvalid110. ActiveSHAfa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4
khớp candidate/ELF; TEL3hằng-1.0 xác nhận ultrasonicDISABLED trongimagehiện
chạy. Các kết luận UNKNOWN bên dưới là lịch sử TRƯỚC readback; không còn
áp dụng image này. HistoricaluploadliteralSHA vẫnNOT_RECORDED, không sửa
lịch sử thành hashverifiedlúcupload. Chưa restore3real distances hoặcflash.
Operator motorpowerOFFindependent/robotstationary/ESP32powered; resetreadback
có phép, noflash/erase/motion. Passivecapture thấyLEFTraw0→-1478/PWM0,
RIGHTstable; nguyên nhânmớiUNRESOLVED, giữARMfalse/STOP, không retuneencoder.
Appcũ đãthoátbootloader, cổngclosed/free, Bridge/Nav/LiDAR vẫnOFF.
Chi tiết: /home/nhomtote/robot_ws/logs/firmware_readback_20261012_0646/REPORT.md.

Thời điểm kiểm tra: 09:48–09:53 UTC+7. Chỉ đọc filesystem/logs và GET
Web; không mở serial, build, upload, reset, erase hoặc phát chuyển động.

## Kết luận

**RUNNING FIRMWARE UNKNOWN. Pinout firmware đang chạy NOT_YET_VERIFIED.
Nguyên nhân ba kênh -1mm vẫn UNRESOLVED.**

Đã tìm được bằng chứng uploader gốc, mạnh hơn báo cáo Markdown trước:
05 lần upload main sketch thành công ngày06/10. Lần cuối tìm thấy kết thúc
02:22:28 UTC =09:22:28 UTC+7. Upload ESP32-D0WD-V3 revision3.1,
MAC20:50:0d:14:bd:bc, CP2102 serial0001, /dev/ttyUSB0; uploader v5.3.1
ghi application tại0x10000 và báo `Hash of data verified`, exit_code0.
Nhưng log không in giá trị SHA256/MD5 cụ thể. Không chứng minh flash hôm
nay vẫn giữ image đó hoặc cache hiện tại chính là bytes đã upload lúc ấy.

## Bảng bằng chứng và độ chắc chắn

| Bằng chứng | Xác nhận được | Độ chắc chắn / giới hạn |
|---|---|---|
| Operator xác nhận L13/36,C21/39,R22/23 | Pinout tài liệu | CONFIRMED; không tự xác minh flashed image |
| Source /home/nhomtote/esp32_robot | enable0, L-1/36,C23/39,R-1/-1 | HIGH cho source disk; UNKNOWN cho flash |
| build.options.json + compile_commands.json | Arduino FQBN esp32:esp32:esp32, core3.3.12, source path esp32_robot | HIGH cho build metadata; không phải upload receipt |
| Cache sketch/robot_config.h | Cùng source config, chỉ thêm #line | HIGH cho snapshot config; không có ràng buộc mật mã tới image đang chạy |
| application .bin và .elf | Image ESP32 hợp lệ, hash/ELF liên kết phù hợp | HIGH cho binary hiện có; chưa xác minh runtime |
| _flashed.bin cùng bytes/hash .bin | Một bản candidate lưu trong cache | HIGH cho equality; tên/mtime không chứng minh nạp hiện tại |
| Uploader log06/10, 02:22:28 UTC | Main sketch path được ghi và verify thành công trên MAC nêu trên | HIGH cho sự kiện lịch sử; không có literal image hash |
| Compile-only record06/10, 02:28:06 UTC | Cache được build sau upload | HIGH; không dùng hash cache thay hash historical upload |
| Báo cáo AGV_PROGRESS_2026-10-06.md | Ghi nhận compile/upload PASS | MEDIUM, được uploader log củng cố; không xác định image hôm nay |
| Backup firmware09/23–10/05 | Các source/config lịch sử, hash đã lưu | HIGH cho nội dung backup; không tự suy ra đã flash |
| TEL checksummed ngày12, mỗi kênh2740 sentinel -1; HELLO null | Dữ liệu upstream thực invalid, ROS/Web truyền đúng | HIGH cho observation; không phân biệt disable/timeout |
| Readback flash hiện tại | Chưa thực hiện | NOT_TESTED; không có hash flash hoặc active image |

## SHA-256 và version

Cache main: `/home/nhomtote/.cache/arduino/sketches/42A91F7C8E9F0D55B5BEC18A705E7752/`.

| Artifact | SHA-256 hiện tại |
|---|---|
| esp32_robot.ino.bin và esp32_robot.ino_flashed.bin (294368bytes) | fa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4 |
| esp32_robot.ino.elf | 13a5953bca2fa78990d5c6b9d1448e15f299a260d84ad6d7e2dceb35d42ccf80 |
| esp32_robot.ino.partitions.bin và _flashed | 148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1 |
| esp32_robot.ino.bootloader.bin và _flashed | 47bbbfca119fe87190f63a67af9d85adff6433bcf3812ec92a9b9c9416a53ad1 |
| /home/nhomtote/esp32_robot/robot_config.h | a7c10cb1abc08b57dc41fb5d8709222d9bdbd7a7a91216d7f7d14345c7264760 |
| /home/nhomtote/esp32_robot/esp32_robot.ino | ba8e18ec36eef1f7e46e412c34439d6451fedaca20c87875ef9c7e1d91ed1fe2 |
| build.options.json | 3851c7a4dfea258938846999c7364d50c6dcafdfffb41d653b50569a31cd53a5 |

Mọi hash khác, backup, thời gian mtime/size: artifact_sha256.txt,
artifact_stat.txt và all_cached_upload_candidates_sha256.txt. Main .bin
mtime02:28:17 UTC, _flashed.bin02:22:12 UTC: chỉ là metadata, không receipt.

Offline `esptool image-info` PASS: checksum/validation hash hợp lệ;
embedded ELF SHA khớp file .elf. App descriptor ghi project
arduino-lib-builder, version6671d0b, compile Sep16/2026, ESP-IDF v5.5.5.
Đây KHÔNG được coi là version/commit ứng dụng TOTET; không có version TOTET
duy nhất hoặc pinout trong descriptor. HELLO source version2 là giao thức,
không phải checksum image. Chưa quan sát HELLO runtime trong phép đo trước.

## Lịch sử upload tìm thấy

Nguồn nguyên thủy:
/home/nhomtote/.codex/sessions/2026/09/26/rollout-2026-09-26T04-48-52-01a0dc0b-72cf-76f1-99df-c717fe10fcf5.jsonl.
Record custom_tool_call_output paired CommandExecution, không dùng lời
assistant nhắc lại như uploader receipt. Khi extract loại records ngày12
(chỉ là output của kiểm tra hôm nay), tránh tự tạo bằng chứng vòng lặp.

| Kết thúc UTC ngày06/10 | Call ID | Verify / exit |
|---|---|---|
| 02:11:58.519 | call_ee6410544c7f4953a826c6535a3e918f | verified /0 |
| 02:15:02.532 | call_d8a981610caa4e259ccb9951ce2ddb4f | verified /0 |
| 02:16:36.230 | call_846e520b17b94a5f82e3865e8492b738 | verified /0 |
| 02:17:54.568 | call_50b5cb7c08394afcb7daa676c42ac43a | verified /0 |
| 02:22:28.484 | call_db1b3ca736a945089fa755bf2caf4663 | verified /0 |

Lần cuối fast reflash các sector thay đổi và verify; không nhầm số bytes
sector đã ghi với toàn bộ kích thước image. Receipt không in hash literal.
Upload command dùng /home/nhomtote/esp32_robot, không phải sketch diagnostic.
Compile-only02:28 sau đó được giữ riêng trong post_upload_compile_record.txt.
Không tìm thấy upload mới hơn trong log lịch sử đã kiểm tra; không tuyên
bố đó là lần flash cuối tuyệt đối (có thể upload từ máy khác/không lưu log).

## Phạm vi tìm kiếm / Git / backups

- Kiểm tra logs workspace (.txt/.log/.json), firmware directory, Arduino
  cache, Arduino CLI config, lịch sử bash bằng mẫu compile/upload/esptool,
  các session Codex khớp uploader và báo cáo lịch sử đã đọc trong daily audit.
- Không tìm thấy raw upload log trong logs workspace bằng các mẫu uploader;
  lịch sử bash không có dòng Arduino compile/upload khớp. Không dump secrets
  hoặc toàn bộ lịch sử chat. Giữ riêng output/command liên quan upload.
- /home/nhomtote/esp32_robot và workspace không là Git repo: không có
  commit firmware để gắn. Không tạo Git repository mới.
- Không thấy .platformio hoặc platformio.ini ở các đường dẫn dự án khảo sát.
  Arduino cache có08 sketch metadata: main, esp32_test và06 diagnostic/test
  sketches. Bản _flashed của diagnostic chỉ là candidates, không tự chạy.
- 05 backup robot_config.h đều enable0. Hai bản sớm center23/22; các bản
  sau L-1/36,C23/39,R-1/-1. Không backup nào trong bộ này khớp pinout tài liệu.
  Không phục hồi chúng vì có calibration/motor mapping lịch sử khác.

## Pinout được xác minh đến mức nào?

| Kênh | Tài liệu CONFIRMED TRIG/ECHO | Source/cache hiện có | Firmware đang chạy |
|---|---|---|---|
| LEFT | 13/36 | -1/36 | UNKNOWN |
| CENTER | 21/39 | 23/39 | UNKNOWN |
| RIGHT | 22/23 | -1/-1 | UNKNOWN |

Giả thuyết -1 còn lại: image đang chạy disable đọc ultrasonic; image dùng
mapping/enable khác hoặc phép đo timeout/invalid; image khác lịch sử này.
TEL -1/thiếu HELLO không phân biệt chúng. Không kết luận lỗi phần cứng.

## Phương án readback có kiểm soát — CHƯA ĐƯỢC PHÊ DUYỆT / KHÔNG CHẠY

Read flash không erase/write flash, nhưng KHÔNG là quan sát không tác động:
esptool thường dùng DTR/RTS reset vào ROM bootloader, có thể nạp flasher stub
vào RAM; firmware/motor watchdog/UART telemetry tạm ngừng. Sau đó reset chạy
lại ứng dụng, uptime/encoder baselines mất liên tục. --before no-reset
không đảm bảo kết nối application đang chạy mà không ngắt nó.

Điều kiện cần operator phê duyệt riêng:

1. Robot đứng yên, operator ở cạnh, ngắt nguồn động cơ bằng công tắc vật lý
   độc lập (giữ ESP32 được cấp nguồn), xác nhận không active Goal/manual,
   ARMfalse/guardBLOCKED. Không đổi dây/GPIO hoặc nguồn cấu hình.
2. Ghi ownership serial/nodes trước; chỉ dừng đúng owner đã xác định nếu có,
   phối hợp API/startup để không tự reopen. Không broad kill, không hai owner.
3. Cho phép reset ESP32 và telemetry interruption; dùng serial by-id CP2102
   0001, không mặc định ttyUSB0. Ghi chip MAC/flash-id/security-info bằng
   tool đọc sau cấp phép; nếu chip/size/security khác kỳ vọng thì STOP.
4. Lưu nguyên artifacts ứng viên kèm SHA trước readback. Đọc02 lần toàn bộ
   flash theo size chip đã xác minh, timeout hữu hạn, hai file độc lập.
   File chứa NVS có thể nhạy cảm: quyền0600, không đưa raw dump lên Web/chat.
   Không write-flash/erase/ghi eFuse hoặc cố bypass flash encryption.
5. Hash hai dump phải khớp. Parse partition table/OTA data THỰC TỪ DUMP để
   xác định active application, không mặc định app0. Cache hiện có app0
   0x10000/app1 0x150000 nhưng layout này chưa verified trên chip hiện tại.
6. Trích đúng image/chiều dài, kiểm checksum/hash descriptor, so SHA với
   candidate; không so fullflash hash với app-only hash. Flash encryption
   hoặc thiếu active-slot evidence => UNKNOWN, không suy đoán plaintext.
7. Nếu match binary/ELF thì tăng độ chắc chắn image; xác minh pinout/enable
   cần liên kết code compiled đáng tin hoặc disassembly/debug evidence,
   không chỉ nhìn cached config. Không tự cập nhật firmware sau readback.
8. Chỉ reset thoát bootloader và khôi phục đúng runtime cũ theo phạm vi
   phê duyệt, giữ motors ngắt/ARMfalse; xem HELLO, TEL, watchdog. Không motion.
   Nếu lỗi: giữ STOP, không flash lại image để "khôi phục" khi chưa có phép.

Lệnh dự kiến, chỉ sau phê duyệt và xác minh flash thật là4MiB:

```bash
# KHÔNG CHẠY HIỆN TẠI: reset/UART interruption cần operator phê duyệt riêng.
ESPTOOL=/home/nhomtote/.arduino15/packages/esp32/tools/esptool_py/5.3.1/esptool
ESP_PORT=/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0
# Trước đây flash_args cache ghi4MB; phải xác minh chip bằng flash-id trước.
# Output phải là đường dẫn mới trong thư mục evidence có quyền0700.
timeout 600 "$ESPTOOL" --chip esp32 --port "$ESP_PORT" --baud 115200 \
  --connect-attempts 3 --before default-reset --after no-reset \
  read-flash 0 0x400000 flash_readback_1.bin
timeout 600 "$ESPTOOL" --chip esp32 --port "$ESP_PORT" --baud 115200 \
  --connect-attempts 3 --before default-reset --after no-reset \
  read-flash 0 0x400000 flash_readback_2.bin
# Hai lần vào bootloader; reset thoát/restore cũng cần nằm trong phép đã duyệt.
```

Nếu không cấp phép reset/readback, giữ RUNNING FIRMWARE UNKNOWN và chờ
receipt image hash đáng tin từ lần upload hoặc build manifest của operator.

## Kiểm tra / trạng thái / rollback

- PASS offline image-info (không dùng port), SHA .bin==_flashed, embedded
  ELF SHA==file ELF; JSON evidence parses,05 success receipts/05 exit0.
- PASS source_identity.txt: firmware/Web/Nav2 config không thay đổi.
- GET runtime: IDLE/ARMfalse, guard blocked=true/releasable=false,
  guard_fresh=false/lastINVALID/currentSTALE; HELLO null. Bridge OFF, port
  không owner khi kiểm tra. Không làm giả freshness/CLEAR.
- Firmware readback/active image/pinout/bảo vệ5cm thật: NOT_TESTED.
- Chỉ tạo evidence/report và cập nhật checkpoint/daily audit (backup/*.before,
  diff). Không sửa production source/core/Web/firmware, không reload/start.
  Rollback tài liệu bằng backup từng file nếu cần; không có core patch.

```text
HISTORICAL_MAIN_UPLOAD: VERIFIED_LOG (2026-10-06 02:22:28 UTC)
HISTORICAL_UPLOAD_LITERAL_SHA256: NOT_RECORDED
CURRENT_CACHED_APPLICATION_SHA256: fa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4
RUNNING FIRMWARE UNKNOWN
RUNNING_ULTRASONIC_PINOUT: NOT_YET_VERIFIED
MINUS_ONE_CAUSE: UNRESOLVED
ARM: FALSE
GUARD: BLOCKED
SERIAL_OPEN/RESET/FLASH/ERASE/MOTION_BY_CODEX: NONE
NEXT: OPERATOR_APPROVAL_FOR_CONTROLLED_READBACK
```

## Tiếp phiên — 2026-10-12 13:42 UTC+7

Operator yêu cầu tiếp tục sau phương án readback. Đã hỏi đúng điều kiện
thực địa còn thiếu: nguồn động cơ ngắt bằng công tắc độc lập, ESP32 còn
nguồn. Chưa có xác nhận này tại thời điểm lưu; KHÔNG mở serial/reset/readback.
Không xem ARMfalse hay cổng free là bằng chứng động cơ được cô lập vật lý.

### Bằng chứng binary mới — chỉ áp dụng candidate, không áp dụng runtime

Offline xtensa-esp32-elf-objdump của ELF SHA13a5953b...42ccf80:

- setup tại0x400d1d50; snprintf tại0x400d1e68.
- 0x400d1e39/0x400d1e3b: a15=1/a14=1, hai feature arguments motor/encoder.
- 0x400d1e60: a8=0; 0x400d1e63: store a8 tại stack[0], feature thứ ba.
- a12 trỏ0x3f40012d; dump rodata xác minh format
  `%s,HELLO,0,esp32_robot,2,%u%u%u,%lu,%u,%d,%d,%d`.
- Theo call arguments Xtensa, HELLO của build này mang M/E/U=1/1/0.
  Khớp config source enable0. Đây là bằng chứng trực tiếp feature flag
  của candidate executable, không chỉ đọc #define trên disk.
- Không dùng thiếu symbol ultrasonic làm bằng chứng độc lập: compiler có
  thể inline/constant-fold/loại bỏ symbol. Pin constants không được tự
  gán là pinout firmware thật từ source/debug cache.
- .bin SHAfa720497...08f7c4 và ELF SHA không đổi; embedded ELF SHA đã kiểm
  trước. RUNNING FIRMWARE UNKNOWN cho tới khi xác minh active flash image.

Evidence: offline_20261012_0642/setup_disassembly.txt và hello_format.txt.

### Runtime hiện tại — thay thế observation09:53, không sửa runtime

API active PID1212, ExecMainStartTimestamp06:38:14 UTC theo systemctl.
Không kết luận Codex đã restart hoặc nguyên nhân thay đổi service. GET:
IDLE/ARMfalse; ba sonar UNAVAILABLE, guard=null/guard_fresh=false;
ARM gate ready=false, nêu thiếu sonar/guard, safety, odom/scan, Nav2 và RPM/PWM.
Guard service không có telemetry mới: trạng thái readiness BLOCKED, không
gọi guard instance null là blocked=true hoặc INVALID fresh. Không tạo dữ
liệu giả để giữ label. Cổng CP2102_0001→ttyUSB0 free, không Bridge/esptool owner.

Chỉ tạo offline evidence/append3 tài liệu, backup trong offline_20261012_0642/
backup/*.before; source/core/Web/firmware/GPIO/power wiring unchanged.
Tests hash và offline format/assembly đối chiếu PASS; readback NOT_RUN.
NEXT duy nhất để mở readback: xác nhận motor power isolated/ESP32 powered.
Nếu chưa đạt, giữ STOP, không reset hoặc mở serial.
