# AGV progress — 2026-09-25

## Trạng thái hiện tại

Hệ thống đã qua pre-mapping health gate. Robot chưa được điều khiển chuyển động và đang dừng. Chờ người dùng xác nhận chính xác `MAPPING READY` trước khi dùng teleop.

Tmux session `agv` được giữ nguyên, không tạo node trùng:

- `agv:0` codex
- `agv:1` odom / `cmd_vel_usb`
- `agv:2` LiDAR C1
- `agv:3` `slam_toolbox`
- `agv:4` monitor
- `agv:5` TF static
- `agv:6` teleop (không có publisher `/cmd_vel` đang hoạt động)

ROS runtime:

- ROS 2 Jazzy
- `ROS_DOMAIN_ID=7`
- `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`
- `use_sim_time=false`

## USB ownership đã xác nhận

- ESP32: `/dev/ttyUSB0`
  - Silicon Labs CP2102
  - `ID_SERIAL=Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001`
  - runtime owner: `cmd_vel_usb`
- SLLIDAR C1: `/dev/ttyUSB1`
  - Silicon Labs CP2102N
  - `ID_SERIAL_SHORT=c25e5748536eef11a030e5c2c169b110`
  - runtime owner: `sllidar_node`
  - LiDAR S/N: `A31FE18DC2E699D6C89792F459BC416E`
  - health OK, Standard mode, 5 kHz samples, 10 Hz scan

## ESP32 telemetry và UART

Đã dừng riêng bridge `agv:1`, không dừng LiDAR, rồi đọc raw `/dev/ttyUSB0` ở 115200 baud trong 7.012 giây:

- 9241 byte, 140 dòng LF hoàn chỉnh, không có CR
- khoảng 20 telemetry frame/giây
- frame dạng `$R1,TEL,...*HH\n`
- mỗi frame có encoder trái và phải, RPM, ultrasonic, safety, command age
- checksum suffix `*HH` hiện diện trên các dòng hoàn chỉnh
- encoder trái/phải và RPM đều bằng 0 trong lúc kiểm tra
- `safety_stop=true`; robot đứng yên
- đây là firmware R1 chính, không phải firmware diagnostic cũ

Protocol audit:

- R1 frame tối đa: 256 byte (`MAX_LINE_BYTES`)
- RX backlog tối đa của bridge: 4096 byte (`MAX_RX_BUFFER`)
- delimiter: LF; CRLF cũng được chấp nhận vì CR được loại sau khi tách LF
- checksum: XOR payload, hai hex digit sau `*`
- TEL parser yêu cầu đúng 10 field sau sequence
- partial frame được giữ lại giữa các lần poll
- reconnect xóa RX buffer; mở USB-UART có thể reset/re-synchronize ESP32 và để lại partial startup data

### Lỗi bridge đã sửa

Runtime cũ lặp `Discarding oversized unterminated UART input`, trong khi raw UART là nhiều dòng R1 sạch có LF. Nguyên nhân phần mềm: `poll_serial()` kiểm tra tổng backlog >4096 trước khi tách các dòng LF đã hoàn chỉnh, nên một lần executor/driver giao backlog lớn có thể bị xóa nhầm và báo là “unterminated”.

Sửa tối thiểu trong `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py`:

- xử lý toàn bộ dòng LF hoàn chỉnh trước
- bỏ riêng một dòng hoàn chỉnh quá lớn nếu có
- chỉ áp giới hạn 4096 cho phần dư thật sự chưa có LF
- không tăng giới hạn

Backup trước khi sửa:

- `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py.bak_20260925_093758`
- `src/pi_esp32_bridge/test/test_odometry_math.py.bak_20260925_093758`

Đã thêm regression test cho backlog >4096 gồm nhiều dòng LF hợp lệ. `colcon build --symlink-install --packages-select pi_esp32_bridge` thành công; 14/14 unit test pass.

Sau restart cuối của `agv:1`:

- `/odom`: 20.0 Hz
- không có warning oversized unterminated mới
- không có invalid R1 frame mới
- không có telemetry timeout mới
- chỉ có warning watchdog dự kiến: gửi `CMD,0.000,0.000`

Các giá trị sau không thay đổi:

- `CPR_LEFT=747.8`
- `CPR_RIGHT=749.2`
- `left_sign=+1`
- `right_sign=-1`
- `wheel_radius=0.034`
- `wheel_separation=0.218`
- motor/encoder pin mapping không thay đổi

## TF và SLAM

Timestamp `/scan`, `/odom`, `/tf` dùng cùng system clock và sát thời gian hiện tại. `/scan.header.frame_id=laser`.

`view_frames` xác nhận cây:

```text
map
 └── odom             slam_toolbox
     └── base_link    cmd_vel_usb
         └── laser    static_transform_publisher
```

Rates quan sát trong TF graph:

- `map -> odom`: khoảng 10.2 Hz
- `odom -> base_link`: khoảng 20.2 Hz
- `base_link -> laser`: static, translation `(0,0,0)`, rotation identity

Không tạo static `map -> odom` hoặc static `odom -> base_link`.

SLAM parameters đã xác nhận:

- `map_frame=map`
- `odom_frame=odom`
- `base_frame=base_link`
- `scan_topic=/scan`
- `transform_timeout=0.2`
- `tf_buffer_duration=30.0`
- `minimum_time_interval=0.5`
- `map_update_interval=5.0`

Nguyên nhân queue-full ban đầu là thiếu `odom -> base_link` tại timestamp scan do bridge không phát telemetry/odom; SLAM đã được khởi động trong trạng thái đó. Không có bằng chứng lỗi clock, extrapolation hay processing backlog.

SLAM đã được restart sạch sau khi odom/scan/TF ổn định. Sau restart ghi nhận 3 drop có giới hạn:

- 1 drop lúc lifecycle activation
- 2 drop trong khoảng bridge được dừng để nạp bản vá
- không có drop mới sau khi bridge trở lại
- không có `Failed to compute odom pose`
- không có extrapolation/timestamp error
- lifecycle state: active

## Pre-mapping health gate

- ESP32 port: `/dev/ttyUSB0`
- LiDAR port: `/dev/ttyUSB1`
- raw telemetry: sạch, newline/checksum suffix/2 encoder đầy đủ, khoảng 20 Hz
- UART oversized warning: hết, không tái diễn sau bản vá/restart
- `/odom`: khoảng 20.0 Hz
- `/scan`: khoảng 10.0 Hz
- `/map`: 0.200 Hz (5.000 giây/sample)
- TF: `map -> odom -> base_link -> laser`
- `slam_toolbox`: active, map publisher active
- queue-full: không liên tục; 0 lần mới sau khi bridge cuối cùng hoạt động ổn định
- `Failed to compute odom pose`: 0
- `/cmd_vel` publisher count: 0
- wheel RPM trái/phải: 0.0 / 0.0
- robot: STOP
- real mapping: an toàn để bắt đầu sau xác nhận của người dùng

## Bước tiếp theo

Chờ người dùng gửi `MAPPING READY`. Sau đó chỉ dùng teleop hiện có ở `agv:6`, giới hạn linear `<=0.10 m/s`, angular `<=0.30 rad/s`; chưa chạy Nav2.

## Real mapping session

Người dùng đã xác nhận `MAPPING READY`.

- Cài `ros-jazzy-teleop-twist-keyboard` phiên bản `2.4.1` vì package chưa có trên máy.
- Teleop đang chạy trong đúng pane `agv:6`.
- Tham số đã xác nhận: `speed=0.10`, `turn=0.30`.
- `/cmd_vel` có đúng 1 publisher (`teleop_twist_keyboard`) và 1 subscriber (`cmd_vel_usb`).
- Chưa gửi phím chuyển động khi khởi tạo; người dùng điều khiển trực tiếp.
- Không dùng các phím `q`, `w`, `e` vì chúng tăng giới hạn tốc độ.
- `agv:4.0` đang monitor rate `/odom` và `/scan`.
- `agv:4.1` đang monitor `/map` và transform `map -> base_link`.
- Nav2 chưa được chạy.

Khi hoàn thành coverage, người dùng gửi `MAPPING DONE` để lưu map mới thành `maps/totet_nav_map.yaml` và `maps/totet_nav_map.pgm`.

## Temporary 1 kHz mapping motor policy — prepared, not flashed

Real mapping was paused before any motion for a motor-path audit.

Audit findings:

- Production main firmware source has `ROBOT_ENABLE_MOTORS=1` and can drive motors.
- Current/latest main build and runtime use Arduino-ESP32 `analogWrite()`.
- PWM is configured per motor pin with `analogWriteFrequency()` and `analogWriteResolution()`.
- Current main configuration is already 1000 Hz and 8-bit; no 10 kHz path is active.
- Current source hard max is 140 and nonzero deadband is 110.
- Authoritative pins remain unchanged: left PWM/IN3/IN4 = 14/18/19, right PWM/IN1/IN2 = 25/26/27; encoders left A/B = 34/35, right A/B = 32/33.
- Both verified physical-forward directions are LOW/HIGH; firmware implements this with both motor signs set to `-1` because its normalized positive branch is HIGH/LOW before sign application.
- Existing `/cmd_vel` path used differential wheel velocity, PID and feed-forward, but had no adjustable mapping ceiling. At small commands the deadband could make two nonzero wheel outputs equal at 110 and weaken steering.
- PID/feed-forward did not assume 10 kHz; frequency is configured independently. Temporary mapping mode bypasses PID motor output while retaining encoder/RPM telemetry.
- The old `ROBOT_PARAMETERS.md` statement that motors remain disabled is stale and does not describe current production source.

Prepared changes (not yet uploaded to ESP32):

- `mapping_pwm` ROS parameter on `/cmd_vel_usb`, default 120, integer range 110..140.
- Invalid values, including <=100 and >140, are rejected with an unsuccessful parameter result.
- Changing `mapping_pwm` atomically sends a STOP; motion resumes only with a fresh teleop command.
- R1 CMD now carries `(linear, angular, mapping_pwm)` under the existing checksum.
- Firmware uses differential mixing `left=v-wL/2`, `right=v+wL/2`.
- Each wheel is independently scaled: exact stop is PWM 0; any nonzero wheel is 110..`mapping_pwm`; hard maximum is 140.
- PWM remains fixed at 1000 Hz, 8-bit, range 0..255.
- Extended TEL fields report signed left/right applied PWM, applied mapping limit and configured PWM frequency.
- ROS exposes `/motor_pwm_left`, `/motor_pwm_right`, `/mapping_pwm_applied`, and `/motor_pwm_frequency_hz`.
- Boot STOP, 500 ms firmware watchdog, bridge command watchdog, serial-loss STOP, parameter-change STOP and node-shutdown STOP remain in place.
- Teleop remains configured for 0.10 m/s and 0.30 rad/s; teleop speed keys do not affect PWM frequency.

Expected offline mix at `mapping_pwm=120`:

- forward 0.10 m/s: approximately `+118/+118`
- reverse 0.10 m/s: approximately `-118/-118`
- rotate left 0.30 rad/s: approximately `-112/+112`
- rotate right 0.30 rad/s: approximately `+112/-112`
- forward-left at full mapping command: approximately `+115/+120`

Backups use tag `20260925_101808`. Arduino compile succeeded for `esp32:esp32:esp32`. ROS package build succeeded and 16/16 unit tests passed. No firmware upload or motor test has occurred. Waiting for `LIFTED READY` before flashing or issuing any nonzero command.

### Lifted test preparation after `LIFTED READY`

- Uploaded the prepared `esp32_robot` firmware successfully to `/dev/ttyUSB0`; flash hash verification passed.
- LiDAR on `/dev/ttyUSB1` was not stopped.
- Restarted only `agv:1` with the new bridge.
- Firmware telemetry confirms PWM frequency 1000 Hz, applied limit 120 and stopped outputs `0/0`.
- `/esp32_safety=true` while stale/stopped.
- ROS parameter `mapping_pwm=120`.
- `mapping_pwm=100` and `mapping_pwm=141` were explicitly rejected as out of range.
- Setting `mapping_pwm=120` succeeded and atomically retained PWM `0/0`.

No nonzero motor command has been issued. Lifted motion sequence is paused because the left encoder count is failing while stopped: with both reported PWM outputs at zero, `/encoder_left_raw` drifted from about `-50389` to `-50788` in roughly two seconds, with intermittent large discontinuities; `/encoder_right_raw` remained zero. A physical check of left-wheel motion and left encoder power/ground/A/B connections is required before the lifted test can safely continue.

After the user reported `LEFT ENCODER CHECKED`, a second stationary main-firmware audit still showed an invalid left delta of +8395 in four seconds at PWM 0. An idle-only diagnostic firmware was therefore uploaded without sending any motor command. Its five-second result was clean: both counts, all four A/B edge totals, and both discontinuity totals had delta 0. The main mapping firmware was then restored and its next four-second stationary audit was also clean at encoder `0/0`, PWM `0/0`. This indicates the stationary burst was transient/reset-cleared, not a continuously floating line after the physical check.

The lifted sequence was started at `mapping_pwm=120`, 1000 Hz. The fail-fast controller completed only the first 0.5-second forward pulse and then stopped:

- precheck: encoder `0/0`, PWM `0/0`, frequency 1000 Hz, applied limit 120, safety asserted
- forward encoder delta: left `-35`, right `-593`
- expected raw signs for physical forward: left positive, right negative
- right encoder direction and activity passed
- left encoder direction failed and activity was far too small relative to right
- reverse, rotate-left and rotate-right were not run
- controller `finally` sent repeated zero commands; follow-up confirmed PWM `0/0`, RPM `0/0`, safety true

Lifted test status: **FAIL**. This is an actual count/odometry failure, not merely an A/B diagnostic mismatch. No floor test and no real mapping motion are authorized until the physical observation of left-wheel behavior is known and the left drivetrain/encoder path is corrected.

At the user's request, the same both-wheel physical-forward pulse was repeated once for 0.5 seconds while still lifted. The runtime reported actual PWM `+118/+118`, 1000 Hz, applied limit 120. This repeat produced the correct raw encoder signs and active counts: left `+397`, right `-643`. Explicit STOP succeeded; final PWM and RPM were `0/0`. The left instantaneous RPM stream remained noisy (`-84.25` to `381.12` RPM) while right was `-88.09` to `0.0` RPM, so physical observation is still required before treating the lifted sequence as passed or running the remaining reverse/rotation phases.

## Quick live health gate before real mapping (latest)

The operator supplied the current verified baseline that the drivetrain,
encoder/odom polarity, CPR and geometry have passed. Per instruction, no motor,
encoder, CPR, pin or one-metre calibration was repeated.

- ROS graph retains the intended nodes: `cmd_vel_usb`, `sllidar_node`,
  `slam_toolbox`, the static laser transform and `teleop_twist_keyboard`.
- `/odom`: `20.097 Hz` over the short live window.
- `/scan`: `10.015 Hz` over the short live window.
- `/map`: active `slam_toolbox` publisher, lifecycle state `active`; a
  transient-local QoS probe received maps at header-stamp intervals of
  `4.992`, `4.997` and `4.995 s`, approximately `0.200 Hz`.
- Current map message is valid: `100 x 101` cells at `0.05 m/cell`.
- TF is live as `map -> odom -> base_link -> laser`. The temporary
  `base_link -> laser` transform remains zero translation and identity
  rotation.
- No new continuous SLAM queue-full warning is present in the recent runtime;
  the visible entries are historical and end before the current stable bridge
  interval.
- Firmware telemetry reports PWM frequency `1000 Hz`.
- `/cmd_vel_usb.mapping_pwm` was confirmed and set to `120`; firmware telemetry
  reports applied mapping limit `120`.
- Stopped telemetry is left/right PWM `0/0`, left/right RPM `0.0/0.0`, and
  `/esp32_safety=true` (watchdog stop asserted).
- Teleop remains in `agv:6` with `speed=0.10 m/s`, `turn=0.30 rad/s`; it is the
  sole `/cmd_vel` publisher and no autonomous command was sent.
- Nav2 runtime is installed per the operator's verified state, but Nav2 is not
  running during SLAM mapping.

Current gate: ready for operator-driven real mapping after explicit
`MAPPING READY`. The robot is stopped.

### Operator-driven mapping started

The operator confirmed `MAPPING READY`. No autonomous motion command was sent.
All existing `agv` tmux windows remain intact. Both monitor panes are live and
currently report `/odom` about `20.00 Hz`, `/scan` about `10.006 Hz`, `/map`
`0.200 Hz`, and a continuously available map-to-base transform. Teleop remains
ready in `agv:6` at `0.10 m/s` linear and `0.30 rad/s` angular. Immediately
before handoff, firmware telemetry was `1000 Hz`, `mapping_pwm=120`, motor PWM
`0/0`, and safety-stop asserted. Mapping is now under manual operator control;
Nav2 remains stopped.

## Final map save and quality gate

After `MAPPING DONE`, teleop STOP was requested and live telemetry confirmed
motor PWM `0/0`, wheel RPM `0.0/0.0`, and safety-stop asserted. The existing
`totet_test_map.yaml/.pgm` files were not modified.

`nav2_map_server map_saver_cli` successfully saved:

- `maps/totet_nav_map.yaml`
- `maps/totet_nav_map.pgm`

Saved-map properties:

- size: `158 x 164` cells (`25,912` total)
- resolution: `0.05 m/cell`
- origin: `[-3.787, -3.691, 0]`
- occupied: `1,584` cells (`6.11%`)
- free: `7,102` cells (`27.41%`)
- unknown: `17,226` cells (`66.48%`)
- YAML SHA-256: `b5efc91e6e231409cd20bf571118887c525ec973ae062f9d409528d692e09330`
- PGM SHA-256: `316853f0f35b954994db53736c2d4f4ad194fa67d472c5b9ea9e98610a713292`

The image is structurally unusable for Nav2: the perimeter is not continuous,
there are many duplicated/rotated wall traces, long occupied streaks cross the
free region, and loop closure is incoherent. This is severe map tearing, so the
AMCL/Nav2 transition was intentionally blocked.

The mapping-session runtime audit identified a concrete command-path failure.
`teleop_twist_keyboard` received repeated speed-adjust inputs (`q/e`), growing
from the intended `0.10 m/s` and `0.30 rad/s` to approximately `2163.95 m/s`
and `9,082,643.93 rad/s` in its displayed settings. During the end of the
mapping interval, `cmd_vel_usb` repeatedly logged ESP32 `RANGE` rejections,
interspersed with command-watchdog STOPs. Values before reaching the firmware
hard rejection thresholds also exceeded the conservative mapping limits. This
invalidates the motion profile used to build the saved map and is a strong
direct contributor to the tearing.

Final state after the quality gate:

- robot stopped; PWM `0/0`; safety-stop asserted
- `teleop_twist_keyboard` exited; `/cmd_vel` publisher count `0`
- SLAM remains active so it still owns `map -> odom`
- AMCL and Nav2 were not started
- saved bad map retained as evidence; no autonomous navigation is authorized
