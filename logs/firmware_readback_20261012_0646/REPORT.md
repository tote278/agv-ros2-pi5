# TOTET — controlled firmware readback, 2026-10-12

## KẾT QUẢ CUỐI — 2026-10-12 14:05 UTC+7

**RUNNING FIRMWARE IDENTIFIED. ULTRASONIC DISABLED IN RUNNING IMAGE.**
Nguyên nhân -1mm đã được xác định cho image này; không kết luận sensor/dây
hỏng và không đánh dấu ba phép đo thật PASS. Không sửa/flash firmware.

| Bằng chứng trên ESP32 thật | Kết quả / độ chắc chắn |
|---|---|
| Chip | ESP32-D0WD-V3 revision3.1, MAC20:50:0d:14:bd:bc, flash4MiB; HIGH |
| Dump1 / dump2 | Exit0,4194304bytes/file,384.2/384.1s, byte-for-byte identical; HIGH |
| Fullflash SHA-256 cả hai | 59200cb615defce3d152786d3b37dabed7e6165711b1d0c673e9f6eced198012 |
| Actual partition/OTA | MD5 valid, seq1/stateFFFFFFFF/CRC4743989a chọnapp0 0x10000; HIGH |
| Active application | 294368bytes, checksum/SHA validation valid, exact candidate match; HIGH |
| Active image SHA-256 | fa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4 |
| Embedded ELF SHA-256 | 13a5953bca2fa78990d5c6b9d1448e15f299a260d84ad6d7e2dceb35d42ccf80, khớp snapshot |
| Actual HELLO sau restore | 1frame checksumvalid esp32_robot/protocol2/flags110/PWM1000; HIGH |
| Actual TEL | 354frames/18s,3sonar chỉ-1mm,0invalidR1frames; HIGH |
| Matched ELF | HELLOUflag0, TEL3double args hằng-1.0; HIGH |

Đây là so sánh bytes từ active flash, không dựa vào tên/mtime/source disk.
Không có Git commit/version TOTET duy nhất; dùng SHA image làm định danh.
Protocol2 và descriptor arduino-lib-builder/version6671d0b/ESP-IDFv5.5.5
không được gọi là semantic version/Git commit ứng dụng TOTET.

### Nguyên nhân -1 / pinout

Matched ELF loop snprintf TEL tại400d2331, format tại3f400205. Các low32bits
stack24/32/40=0, high32bits stack28/36/44=BFF00000: ba IEEEdouble=-1.0.
Source tương ứng khởi tạo distanceMm=-1 và compile-out updateUltrasonic
khi enable0. ActualHELLO110 xác nhận MOTOR1/ENCODER1/ULTRASONIC0. Firmware
hiện tại không đọc sonar; đây không phải timeout đã được chứng minh của sensor.

| Kênh | Pinout tài liệu CONFIRMED TRIG/ECHO | Source/cache khai báo | Firmware thực thi |
|---|---|---|---|
| LEFT | 13/36 | -1/36 | US disabled; không initialize/read US GPIO |
| CENTER | 21/39 | 23/39 | US disabled; không initialize/read US GPIO |
| RIGHT | 22/23 | -1/-1 | US disabled; không initialize/read US GPIO |

Không gọi constants compile-out là active pinout. Hiện không có pinout
ultrasonic được thực thi. Không đổi GPIO/dây hoặc enable bằng suy đoán.

### Bất thường mới — giữ động cơ ngắt

Capture07:01:14–07:01:31UTC: PWM L/R0 và safetyStop=true toàn bộ;
command_age=FFFFFFFF (chưa nhận command). Operator xác nhận đứng yên/motor
powerOFF, nhưng LEFTraw0→-1478,111nonzero steps(-96..0), RPM−116.34..0,
58samplesRPMnonzero. RIGHTraw0/RPM0/nochange. FinalRPM L/R0.
Đây là NEW passive evidence, không phải chạy lại calibration. Nguyên nhân
tín hiệu trái UNRESOLVED; trạng thái nguồn encoder khi motorpowerOFF chưa
xác minh. Không kết luận connector, retune/filter/threshold hoặc chạy motor.
Giữ STOP/ARMfalse; không đủ motioncommissioning sau chỉ sửa ultrasonic.

### Runtime / tests / rollback

Đã reset thoát bootloader có phép, ứng dụng cũ chạy lại, HELLO/TEL/IMU có
dữ liệu. Capture chỉ đọc/serial_bytes_written0; esptool trước đó gửi ROM
read commands, không R1CMD/cmd_vel. Cổng đã đóng/free, chỉAPI/OLED; Bridge,
Nav2/LiDAR OFF như trước, GETIDLE/ARMfalse/arm_gatefalse/guard_freshfalse.
Guard instance chưa có telemetry: readiness BLOCKED, không bịa status mới.

PASS:09analyzerunittest, capturemock/no-write/owner/overwrite, syntax;
02realhashes/cmp/OTA/image-info/HELLO/TEL; source_identity core/Web/firmware/
Nav unchanged. Capturemock bytearrayFAIL ban đầu sửa bytes(line), rerunPASS
trước serial thật. NOT_TESTED realsonardistances/critical5cm/motion/Nav2.
No flash/erase/eFuseburn/corepatch/GPIO/wiring/ARM/Goal/initialpose/motion/Pi reboot.

Evidence: analysis.json, dump_sha256.txt, active_image_info.txt,
boot_summary.json, telemetry_evidence.json, boot_uart.jsonl, loop_disassembly.txt,
tel_format.txt, tests và source checks. Raw dumps0600/dir0700, không publicNVS.
Backup tài liệu *.before và diff; không có flash change cần rollback,
KHÔNG flash candidate để "rollback" readback.

NEXT: trình bản vá firmwareenableUS/pinout theo bảng đã xác nhận để operator
phê duyệt riêng. Sau đó commissioning tĩnh3kênh/freshness/invalid và giải
quyết stationary-left evidence trước ARM. Không dùng mock để cấp quyền thật.

```text
RUNNING_FIRMWARE_IDENTIFIED: YES (SHA256 + OTA + runtimeHELLO)
RUNNING_ULTRASONIC_ENABLE: DISABLED
MINUS_ONE_CAUSE: COMPILED_CONSTANT_SENTINELS / ULTRASONIC_DISABLED
ULTRASONIC_ACTIVE_GPIO: NONE (compiled out)
THREE_REAL_ULTRASONIC_MEASUREMENTS: NOT_RESTORED
NEW_LEFT_STATIONARY_RAW_CHANGES: OBSERVED / CAUSE_UNRESOLVED
ARM: FALSE
MOTION_READINESS: BLOCKED
FLASH/ERASE/CORE_MODIFICATIONS/ROBOT_COMMANDS: NONE
ESP32_RESET: YES (approved readback/restore)
FINAL_APPLICATION: RUNNING_ORIGINAL_IMAGE
FINAL_SERIAL: CLOSED / PORT_FREE
```

## Lịch sử IN_PROGRESS — 13:46 UTC+7

Operator xác nhận robot đứng yên, motor power riêng đã ngắt, ESP32 còn
nguồn; tiếp tục readback/reset theo phương án provenance. Không flash/erase,
đổi GPIO/firmware, ARM/Goal/initialpose hoặc gửi chuyển động.

Precheck: CP2102_0001→ttyUSB0 free/noBridge, API IDLE/ARMfalse/arm_gatefalse.
Evidence directory0700, output umask077; candidate bin/ELF snapshot trước
đọc. Raw flash có thể chứa NVS nhạy cảm, không công bố nội dung raw.

Flash-id: ESP32-D0WD-V3 revision3.1, MAC20:50:0d:14:bd:bc, manufacturer20,
device4016, actual flash4MB. Lần đầu crystal15.67/normalized26 warning;
security/readback lần sau40MHz. Không sửa clock/hardware từ cảnh báo này.

get-security-info ROM command0x14 unsupported/exit1. Đã dùng espefuse summary
chỉ đọc06 field, exit0: FLASH_CRYPT_CNT0, ABS_DONE_0/1false, disable-download
encrypt/decrypt/cachefalse. Không đọc key block, không ghi/burn eFuse.
Flasher stub chỉ nạp RAM cho thao tác đọc, không upload application flash.

Dump1 4MiB @115200baud, timeout600s/connect3, đang chạy. Dump2 chưa chạy.
Không kết luận image/pinout đang chạy trước khi dump/OTA validation đủ.

Offline analyzer syntax PASS, fixture assertions PASS: image/checksum/
SHA/partitionMD5/OTA selection/invalid dump/invalidOTA. Capture mock đầu FAIL
vì bytearray không được protocol decode; sửa bytes(line), rerun PASS trước
serial thật. Mock chứng minh không gọi serial.write, owner/overwrite refused,
reset lines released. Evidence capture_mock_tests_fixed.txt; original script
backup/restore_and_capture.before. Không sửa parser/core production.

NEXT: finish2dumps→comparehash→actualpartition/OTA/image→restore/captureHELLO
18s passive và verify ARMfalse/portfree. Không khởi động Nav2/LiDAR/Bridge.

References cho parser/restore:

- [Espressif bootloader CRC/OTA validation](https://raw.githubusercontent.com/espressif/esp-idf/v5.5.2/components/bootloader_support/src/bootloader_common_loader.c).
- [Espressif boot selection](https://raw.githubusercontent.com/espressif/esp-idf/v5.5.2/components/bootloader_support/src/bootloader_utility.c).
- [esptool HardReset](https://raw.githubusercontent.com/espressif/esptool/v5.3.1/esptool/reset.py).

Tại checkpoint này còn IN_PROGRESS, không phải kết quả nghiệm thu.

## Dump1 PASS / Dump2 IN_PROGRESS — 13:54 UTC+7

Dump1 exit0,4194304bytes,384.2s @115200baud, file0600.
SHA25659200cb615defce3d152786d3b37dabed7e6165711b1d0c673e9f6eced198012.
Phân tích PROVISIONAL: partitionMD5valid, otadata seq1/stateFFFFFFFF/CRC
4743989a valid; OTA chọnapp0 0x10000. App0 image294368bytes checksum/hash
valid, SHAfa72049735e89663bf30748c760c0f840645d1d1b20202d2ff8299208f08f7c4
khớp candidate; app1 invalidheader. Chưa coi một dump là repeatabilityPASS.
Dump2 bắt đầu bằng reset vàoROM và timeout600/baud115200, no-progress để
không spam terminal. Chưa đọc xong hoặc xác nhận runtimeHELLO.

Tests bổ sung lưu thành test_analyzer.py:09 unittest fixture PASS,0.356s,
bao gồm từ chối CRC/stateOTA-invalid; syntax tất cả scriptPASS. Đây là
tests công cụreadback, không phải kiểm thửcalibration/core/robotmovement.
