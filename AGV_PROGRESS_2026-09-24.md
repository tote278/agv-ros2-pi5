# AGV real floor test and first real SLAM map — 2026-09-24

## Current status

Right-encoder loaded reproduction is complete. No diagonal discontinuity was
reproduced in the three bounded PWM110 runs, but the first run stopped on
`RIGHT_A_STALL`; therefore the validation pass condition was not met. Isolation
tests were not run because their prerequisite (a reproduced discontinuity) did
not occur. Main firmware has been restored with motors disabled. Exactly one ROS
bridge is running; LiDAR, SLAM, and Nav2 remain stopped.

The active bridge log contains pre-existing diagnostic result frames for
PWM110, PWM120, and PWM130 (timestamped before the latest audit). These records are preserved below but are not treated as physically validated
because no matching operator observation is available in this progress file.

## Tmux layout

- `agv:0 codex`: active
- `agv:1 odom`: bridge running
- `agv:2 lidar`: idle
- `agv:3 slam`: idle
- `agv:4 monitor`: `/odom` rate monitor running, plus one idle shell pane
- `agv:5 misc`: idle and not used for this floor test

No duplicate ROS nodes were running during the audit. Exactly one
`cmd_vel_usb` process owns `/dev/ttyUSB0`; `/dev/ttyUSB1` is not used by this
test.

## Active odometry parameters

- Wheel radius: `0.034 m`
- Wheel separation: `0.218 m`
- Left CPR: `747.8`
- Right CPR: `749.2`
- Left ROS odometry sign: `+1`
- Right ROS odometry sign: `-1`

The stale values `193.5` and `1495` occur only in historical backups or
historical documentation, not in active odometry code/configuration.

## Lifted health test

Diagnostic firmware:
`src/pi_esp32_bridge/tools/active_odom_test/active_odom_test.ino`

Test conditions: robot reported lifted by user, commanded forward one wheel at
a time, PWM100, target approximately three revolutions, automatic timeout/stall
stop enabled.

### Left

- Raw count delta: `+6` (expected forward sign: positive)
- A/B edges: `6 / 5`
- Encoder discontinuities: `0`
- Duration: `593 ms`
- Revolutions: `0.0080`
- Calculated RPM: `0.81`
- Stop reason: `LEFT_B_MISSING_OR_STALLED`
- Result: **FAIL** — encoder sign and both channels observed, but motor motion
  stalled almost immediately.

### Right

- Raw count delta: `-96` (expected forward sign: negative)
- A/B edges: `104 / 100`
- Encoder discontinuities: `0`
- Duration: `2872 ms`
- Revolutions: `0.1281`
- Calculated RPM: `2.68`
- Stop reason: `RIGHT_B_MISSING_OR_STALLED`
- Result: **FAIL** — encoder sign and both channels observed, but motor motion
  stalled well below the previous 75–85 RPM range.

The diagnostic stopped both motors after each failed run. The main firmware was
then compiled and restored successfully. Its active configuration has
`ROBOT_ENABLE_ENCODERS=1`, `ROBOT_ENABLE_MOTORS=0`, a `500 ms` command timeout,
and runtime telemetry reported `safetyStop=1`.

### Retest after user power/mechanical check

The robot remained lifted. The same PWM100 diagnostic and automatic stop
conditions were used; PWM was not increased.

- Left: raw delta `+14`, A/B edges `14 / 14`, discontinuities `0`, duration
  `821 ms`, `0.0187` revolutions, `1.37 RPM`, stop reason
  `LEFT_B_MISSING_OR_STALLED`: **FAIL**.
- Right: raw delta `-14`, A/B edges `14 / 14`, discontinuities `0`, duration
  `932 ms`, `0.0187` revolutions, `1.20 RPM`, stop reason
  `RIGHT_A_MISSING_OR_STALLED`: **FAIL**.

The expected raw signs were reproduced and both quadrature channels produced
edges, but neither drivetrain sustained motion. Main firmware was restored
again after the retest with production motors disabled.

## Main firmware safety audit

- Watchdog/command timeout exists: `COMMAND_TIMEOUT_MS=500`.
- Missing/stale command calls `stopMotors()` and sets `safetyStop=true`.
- Zero target resets PID state and produces zero PWM.
- PWM is constrained by `PWM_MAX=255`.
- Production motors remain disabled.
- Open issue: the positive command motor direction in `setMotor()` does not
  match the forward direction used by the verified diagnostic, and right raw
  forward RPM is negative while the PID target is positive. The feedback sign
  must be made internally consistent before production motors can be enabled.

## Floor calibration

- 1 m trials: not started
- 360 degree trials: not started
- Proposed geometry: not calculated
- Approved geometry: unchanged (`0.034 m`, `0.218 m`)

## Floor motor test and teleop

- Controlled floor motor test: prepared, not yet started
- First command after physical confirmation: both wheels forward at PWM110
- Initial pulse limits: `0.8 s` or `0.30 m` encoder-derived center distance,
  whichever occurs first
- Allowed PWM values: `110`, `120`, `130`, `140`; stop at the first reliable
  value
- Teleop: not started

### 2026-09-24 floor-test audit and preparation

- `/dev/ttyUSB0`, 115200 baud, ESP32 R1 protocol verified with `PONG` and
  continuously decoded `$R1,TEL,...` frames.
- Main firmware source remains `ROBOT_ENABLE_MOTORS=0` and
  `ROBOT_ENABLE_ENCODERS=1`; it was compiled successfully before loading the
  temporary diagnostic image.
- Active and live ROS parameters verified: left/right CPR `747.8/749.2`, signs
  `+1/-1`, wheel radius `0.034 m`, wheel separation `0.218 m`.
- Exactly one `cmd_vel_usb` process owns `/dev/ttyUSB0`; no duplicate bridge was
  found.
- `/odom` measured at approximately `20.00 Hz` while stationary.
- Temporary source:
  `src/pi_esp32_bridge/tools/floor_motor_test/floor_motor_test.ino`.
- Temporary firmware protections: physical-forward polarity on both motors;
  PWM allow-list capped at 140; explicit zero STOP; 250 ms command watchdog;
  mode-specific hard timeouts; `0.30 m` pulse/straight cutoff; `0.50 m` optional
  distance cutoff; both-channel edge-stall detection; quadrature discontinuity
  and wrong-direction stops; motor zero before and after every run; 500 ms
  coast-settle interval; one-test latch requiring an explicit zero to re-arm.
- The unmodified ROS bridge consumes its standard 20 Hz telemetry. Test result
  metadata is emitted as a diagnostic R1 HELLO frame so it appears in the
  bridge INFO log.
- ROS-side one-shot command/odom recorder prepared at
  `src/pi_esp32_bridge/tools/floor_motor_test/run_floor_test.py`. Its current
  process is not running; the pre-existing result frames indicate that floor
  test commands were issued before the latest audit.

### Latest live audit (2026-09-24 06:20 UTC)

- Active ROS graph contains only `/cmd_vel_usb` for the drivetrain bridge;
  there is no LiDAR, SLAM, or Nav2 process.
- Active node parameters re-read live: CPR `747.8/749.2`, signs `+1/-1`, wheel
  radius `0.034 m`, wheel separation `0.218 m`.
- `/dev/ttyUSB0` has exactly one owner, PID `19552` (`cmd_vel_usb`), at 115200
  baud through the launch configuration.
- Standard telemetry still parses: `/esp32_safety=true`, left/right RPM
  `0.0/0.0`, and a complete `/odom` message was received.
- `/odom` monitor remains close to `20.00 Hz`.
- Protocol and odometry unit tests: `13 passed`.
- Both temporary floor-test firmware and main firmware compile successfully.
  Main source remains `ROBOT_ENABLE_MOTORS=0` and
  `ROBOT_ENABLE_ENCODERS=1`.
- Motor state at the gate is STOPPED. No motion command was issued by this
  audit.

Pre-existing result frames visible in the still-running bridge log:

| PWM | Stop reason | Left raw delta | Right raw delta | Left A/B | Right A/B | Discontinuities L/R | Motor-on |
|---:|---|---:|---:|---:|---:|---:|---:|
| 110 | `RIGHT_A_STALL` | +38 | -10 | 38/38 | 10/12 | 0/0 | 452 ms |
| 120 | `RIGHT_A_STALL` | +17 | -7 | 19/19 | 7/9 | 0/0 | 399 ms |
| 130 | `HARD_TIMEOUT` | +427 | -518 | 427/427 | 522/518 | 0/0 | 803 ms |

All recorded normalized deltas are positive (`left_raw`, `-right_raw`). PWM110
and PWM120 fail the encoder-continuity criterion. The PWM130 frame meets the
firmware-side continuity/sign/discontinuity criteria, but physical forward
motion and traction must still be confirmed by the operator before it can be
declared the first reliable floor PWM.

### Fresh controlled floor pulse after `FLOOR READY`

Test command: both wheels physical-forward, PWM110, `PULSE` mode.

- Firmware stop reason: `HARD_TIMEOUT`.
- Motor-on duration: `802 ms` (limit `800 ms`, 5 ms control scheduling
  granularity).
- Settled raw deltas: left `+290`, right `-226` counts.
- Settled normalized deltas: left `+290`, right `+226` counts.
- Encoder A/B edges: left `290/290`, right `228/226`.
- Encoder discontinuities: left `0`, right `0`.
- Wheel revolutions: left `0.3878`, right `0.3017`.
- Wheel distances: left `0.08284 m`, right `0.06444 m`; center `0.07364 m`.
- Encoder-derived average motor-on RPM: left `29.01`, right `22.57`.
- Odom delta: `x=+0.06630 m`, `y=+0.03203 m`, `yaw=-0.08442 rad`
  (`-4.84 deg`); odom path distance `0.07364 m`.
- Differential-drive expected yaw from settled wheel distances:
  `(0.06444 - 0.08284) / 0.218 = -0.08442 rad`, matching odometry.
- Final reported safety state: `true`; the runner sent repeated zero commands
  after cutoff.

Firmware-side reliable criteria pass: both normalized deltas are positive,
both A/B channels are active, discontinuities are zero, neither wheel stalls,
and no unexpected stop occurred. The operator confirmed that the robot moved
on the floor, although only a short distance as expected for the 0.8 s pulse.

### Explicit one-metre request and preparation

- The operator explicitly requested a `1.00 m` run after the PWM110 pulse.
- Added a separate `ONE_METER` mode; it does not modify the existing `0.50 m`
  mode or production firmware.
- Command remains both wheels physical-forward at PWM110.
- Stop conditions: encoder-derived center distance `1.00 m`, either A/B channel
  stall, discontinuity, wrong direction, serial watchdog, STOP command, or a
  `13 s` hard timeout, whichever occurs first.
- Expected duration from the PWM110 pulse is about `10.9 s` if speed remains
  similar.
- The PWM110 pulse mismatch predicts substantial open-loop curvature: about
  `-1.15 rad` (`-66 deg`) by 1 m if the same ratio persists. A wide clear area
  and immediate operator power-cut access are therefore required.
- Updated temporary firmware compiled and flashed successfully. Exactly one
  bridge was restarted in `agv:1`; telemetry is healthy at about `20 Hz`.
- Pre-run safe state verified: `/esp32_safety=true`, left/right RPM `0.0/0.0`.

### One-metre attempt result

The operator confirmed `1M READY`. The run started at PWM110 and the firmware
stopped both outputs automatically when one right-encoder discontinuity was
observed.

- Target center distance: `1.000 m`.
- Stop reason: `RIGHT_DISCONTINUITY`.
- Motor-on duration: `1.232 s`.
- Settled raw deltas: left `+618`, right `-495` counts.
- Settled normalized deltas: left `+618`, right `+495` counts.
- Encoder A/B edges: left `618/617`, right `507/490`.
- Discontinuities: left `0`, right `1`.
- Wheel revolutions: left `0.82642`, right `0.66070`.
- Wheel distances: left `0.17655 m`, right `0.14115 m`.
- Encoder-derived center distance: `0.15885 m`.
- Encoder-derived average motor-on RPM: left `40.25`, right `32.18`.
- Wheel-distance mismatch: `22.29%`, with the right wheel travelling less.
- Odom path distance: `0.15885 m`.
- Odom delta: `x=+0.15807 m`, `y=-0.01431 m`,
  `yaw=-0.16240 rad` (`-9.31 deg`).
- Differential-drive yaw calculation:
  `(0.14115 - 0.17655) / 0.218 = -0.16240 rad`, matching odometry.
- Final safety state from the test runner: `true`.

The target was not reached. This run is not suitable as a 1 m calibration
sample. Do not retry the long run until the intermittent right encoder
discontinuity/noise and the approximately 22--25% open-loop wheel-distance
mismatch have been investigated.

### Final restoration

- Temporary diagnostic firmware was removed from the ESP32.
- Main firmware was uploaded successfully from `~/esp32_robot`.
- Source and active policy: `ROBOT_ENABLE_MOTORS=0`,
  `ROBOT_ENABLE_ENCODERS=1`.
- Direct serial verification received repeated checksummed
  `$R1,TEL,...,0,0,0.00,0.00,...,1,...` frames containing both encoder count
  fields and `safetyStop=1`.
- ROS bridge restarted once in `agv:1`; exactly one `cmd_vel_usb` owns
  `/dev/ttyUSB0`.
- ROS verification: `/esp32_safety=true`, wheel RPM `0.0/0.0`, `/odom` near
  `20 Hz`.
- LiDAR, SLAM, and Nav2 were not started.

## Right encoder discontinuity diagnosis

### Phase 1 audit

- Main firmware ISR: only encoder A pins have `CHANGE` interrupts. Each A-edge
  samples A and B and changes the count; B is not interrupt-counted and the main
  firmware has no discontinuity detector.
- Temporary diagnostic ISR: A and B for both wheels use `CHANGE`; A-edge changes
  the encoder count and B-edge is counted without changing it.
- A discontinuity increments when `(previousAB ^ currentAB) == 0x03`, meaning
  both sampled bits changed. The exact invalid diagonal transitions are
  `00 <-> 11` and `01 <-> 10`.
- `portENTER_CRITICAL_ISR` protects previous state, counts, A/B edge totals, and
  discontinuity totals. Loop snapshots use the matching task-context critical
  section. There is no print, delay, allocation, or other blocking work in the
  ISR.
- The current Arduino ESP32 board build has `CONFIG_ARDUINO_ISR_IRAM` unset.
  Although the user callbacks carry `IRAM_ATTR`, the GPIO dispatcher and
  `digitalRead()` path are not a fully IRAM-resident interrupt chain. Delayed or
  coalesced edge service remains a plausible software/timing contributor; it is
  not yet proven to be the cause.
- Motor PWM uses GPIO14 and GPIO25 through LEDC. Encoder GPIO32/33 have no pin or
  PWM peripheral conflict.
- All encoder inputs use plain `INPUT`. GPIO32/33 can support internal pull-ups,
  while GPIO34/35 cannot; whether external pull-ups are required depends on the
  encoder output type. Pull configuration was not changed.

### Phase 2 instrumentation

Temporary files updated:

- `src/pi_esp32_bridge/tools/floor_motor_test/floor_motor_test.ino`
- `src/pi_esp32_bridge/tools/floor_motor_test/run_floor_test.py`

Instrumentation behavior:

- PWM is accepted only at exactly 110.
- Test modes have hard limits of `0.5 s`, `1.0 s`, and `1.5 s`.
- Both wheels retain physical-forward polarity.
- Every 100 ms active sample records timestamp, cumulative left/right counts,
  A/B edge totals, and discontinuity totals.
- On every diagonal transition the ISR atomically stores timestamp, test
  elapsed time, wheel/count, triggering channel, previous/current AB, A/B edge
  totals, discontinuity total, and elapsed time since the preceding A and B
  edges. Printing occurs only from `loop()`.
- First discontinuity retains the existing automatic safety stop; the 5 ms
  control cycle bounds software stop response. Watchdog, stall, wrong-direction,
  distance, explicit STOP, coast settling, and one-test latch protections remain.
- Diagnostic and host runner compile successfully. Temporary firmware uploaded;
  pre-run state verified as safety `true`, RPM `0.0/0.0`, one serial owner.

### Phase 3 loaded reproduction results

The operator confirmed `ENCODER TEST READY`. All tests used both wheels in the
physical-forward direction and exactly PWM110.

| Run | Limit | Actual motor-on | Stop reason | Left delta | Right delta | Left A/B | Right A/B | Disc L/R |
|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 1 | 0.5 s | 467 ms | `RIGHT_A_STALL` | +23 | -21 | 25/24 | 25/28 | 0/0 |
| 2 | 1.0 s | 1003 ms | `HARD_TIMEOUT` | +496 | -567 | 496/495 | 569/566 | 0/0 |
| 3 | 1.5 s | 1503 ms | `HARD_TIMEOUT` | +656 | -744 | 656/656 | 744/742 | 0/0 |

- Run 1 showed right A activity stopping while B accumulated three more edges;
  the existing channel-stall protection stopped the motors. It is not a valid
  continuous-counting run.
- Runs 2 and 3 had continuous, closely matched A/B edge totals and zero
  discontinuities.
- Odom path distances were approximately `0.00714 m`, `0.15169 m`, and
  `0.19977 m`; total loaded travel was about `0.35859 m`, below the preferred
  `>1 m` validation total.
- No `encoder_event` frame was produced, so the exact diagonal AB transition
  from the earlier 1 m attempt could not be captured in this session.
- Since the discontinuity did not reproduce, controlled right-only/left-only/
  both-motor isolation was not authorized by the Phase 4 condition and was not
  performed. The fault therefore cannot yet be assigned to right motor EMI,
  shared power/GND, right encoder/harness, or software latency.

### Diagnosis status and recommended next action

- Evidence remains intermittent and right-side-specific: the earlier loaded run
  had one right diagonal transition, and the new first run had a right A stall.
  Two subsequent loaded runs were clean. This raises suspicion around the right
  encoder channel/harness/signal integrity but does not prove a hardware cause;
  the non-IRAM interrupt path and edge-service latency remain plausible.
- Before further powered testing, physically inspect/reseat the right encoder
  connector, GPIO32 wire, GPIO33 wire, encoder VCC, common GND, and all
  Dupont/terminal contacts.
- Check that encoder wiring is separated from motor leads and is not routed in
  parallel with them. Check motor-load supply sag and ground movement with a
  meter/scope if available.
- Determine whether the encoder output is push-pull or open-collector. If it is
  open-collector, verify suitable external pull-ups to 3.3 V; do not blindly
  enable internal pull-ups, and note that GPIO34/35 have no internal pull-up.
- Preferred electrical diagnosis: scope right A/B at GPIO32/33 together with
  encoder VCC/GND during PWM110 load. Then, only with the robot secured/lifted,
  perform right-only, left-only, and both-motor isolation.
- If electrical waveforms are clean, revise the diagnostic to use a fully
  IRAM-safe direct-GPIO decoder or ESP32 PCNT/glitch filtering while retaining
  invalid-transition detection; do not suppress or ignore diagonal events.

### Validation and final restoration

- Required three consecutive zero-discontinuity *and continuous-counting* runs:
  **FAIL** because run 1 ended on `RIGHT_A_STALL`.
- Preferred loaded validation travel `>1 m`: **FAIL** (`~0.35859 m`).
- Safe to resume 1 m calibration: **NO**.
- Temporary firmware removed and main firmware restored from `~/esp32_robot`.
- Main policy verified: `ROBOT_ENABLE_MOTORS=0`,
  `ROBOT_ENABLE_ENCODERS=1`.
- Direct `$R1,TEL` frames contain both encoder count fields and `safetyStop=1`.
- Live ROS verification: `/esp32_safety=true`, RPM left/right `0.0/0.0`, exactly
  one `cmd_vel_usb` owner on `/dev/ttyUSB0`.

## ROS, SLAM, network, and mapping

- Odom rate: approximately `20.00 Hz`
- Scan rate: not measured in this session
- Map rate: not measured in this session
- TF tree: not validated in this session
- SLAM: not started
- `Failed to compute odom pose`: not measured in this session
- Network interfaces/IP: not inspected yet
- Ubuntu RViz: not tested
- First mapping run: not started
- Saved map path: none

## Remaining issues and next milestone

1. Investigate the intermittent right quadrature discontinuity under load
   (wiring, connector, grounding, shielding, pull-up/signal quality) before
   repeating a long distance run.
2. Investigate the repeatable approximately `22--25%` open-loop wheel-distance
   mismatch. Do not change CPR, signs, or geometry based on these short runs.
3. Resolve and re-audit production motor direction and PID feedback sign before
   enabling production motor control.
4. Repeat the 1 m calibration only after encoder integrity is restored; then
   perform the 360-degree calibration.
5. Start SLAM mapping only after drivetrain control, encoder integrity, and
   geometry calibration are validated.

## Lifted original-logic baseline audit and retest

### Source audit and authoritative mapping

The current source, all retained diagnostics, main-firmware backups, and the
VS Code history copy were compared before flashing. The implementation that
produced the verified approximately three-revolution results is
`tools/active_odom_test/active_odom_test.ino`; the still older and simpler
implementation is `tools/encoder_auto_test/encoder_auto_test.ino`.

| Item | LEFT | RIGHT |
|---|---|---|
| Motor PWM | GPIO14 | GPIO25 |
| Motor direction pins | GPIO18/GPIO19 | GPIO26/GPIO27 |
| Physical-forward direction state | LOW/HIGH | LOW/HIGH |
| Encoder A/B | GPIO34/GPIO35 | GPIO32/GPIO33 |
| Physical-forward raw sign | positive | negative |

GPIO36 and GPIO39 are ultrasonic echo pins in the current configuration. They
appear as right-encoder pins only in stale backups from before the corrected
mapping and were not used by any test in this section.

All working diagnostics use Arduino `analogWrite()`. The installed
Arduino-ESP32 core implements it with LEDC. No direct LEDC configuration or
GPIO32/33 PWM conflict was found.

Main firmware has the correct current pin mapping, but positive `setMotor()`
output selects `IN1=HIGH, IN2=LOW`, which is opposite to the verified
physical-forward diagnostic polarity. Main motors remain compile-time
disabled; production direction/PID behavior was not changed.

Encoder implementation comparison:

- Main firmware attaches `CHANGE` only to encoder A. A reads B and changes the
  cumulative count. It has no B-edge total or discontinuity detector.
- `encoder_auto_test` attaches both A and B on `CHANGE`; only A changes the
  cumulative count. Its 800 ms check only detects a channel that has produced
  zero total edges; it cannot report a channel that starts and later pauses.
- `active_odom_test` adds diagonal-transition detection plus initial/ongoing
  channel timeouts of 700/500 ms.
- `floor_motor_test` retains the same counting method but tightens the
  initial/ongoing channel timeouts to 300/250 ms and evaluates them on a 5 ms
  control schedule. Its discontinuity definition is an observed direct
  `00 <-> 11` or `01 <-> 10` transition.

Historical verified `active_odom_test` results were left `+2243`, A/B
`2293/2261`, 73.31 RPM and right `-2248`, A/B `2252/2247`, 79.07 RPM. Its
two-wheel run also completed with settled deltas `+1924/-2112` and zero
reported discontinuities.

### Separate simple baseline diagnostic

New temporary source:

- `tools/both_wheels_baseline_test/both_wheels_baseline_test.ino`
- `tools/both_wheels_baseline_test/run_baseline.py`

The diagnostic is fixed at PWM110 and uses the verified mapping/polarity. Both
encoder channels interrupt on `CHANGE`, while only A changes the cumulative
count. It has explicit STOP, zero output while idle, two/three-second bounded
runs, an absolute three-second hard timeout, 100 ms samples, A/B totals and
diagonal-transition totals. It deliberately has no per-channel stall cutoff.
Diagonal transitions remain visible and fail validation, but do not truncate
the bounded observation pulse.

An initial safety version stopped the first LEFT attempt after 32 ms on one
diagonal transition: delta `+7`, A/B `9/5`, discontinuities `1`, calculated
17.55 RPM. No other motor was started in that attempt. The diagnostic-only
copy was then adjusted to retain and report discontinuities without using them
as a cutoff, so the requested bounded baseline could be observed. Neither
production firmware nor `floor_motor_test` was changed.

### Baseline results

LEFT only, official two-second observation:

| PWM | Duration | Delta | A | B | A/B mismatch | Disc | RPM | Stop |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 110 | 2000 ms | -1 | 11 | 2 | 81.82% | 0 | 0.04 | `HARD_TIMEOUT` |

LEFT produced only brief edge activity and stopped changing at approximately
0.5 s. Its final sign/count is not a valid forward measurement. Corrupt serial
bytes were also observed at the beginning of this LEFT run. The timeout still
zeroed both PWM outputs.

RIGHT only:

| PWM | Duration | Delta | A | B | A/B mismatch | Disc | RPM | Stop |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 110 | 2000 ms | -2041 | 2043 | 2041 | 0.098% | 0 | 81.73 | `HARD_TIMEOUT` |

RIGHT A and B increased continuously in every 100 ms sample. LEFT remained
exactly zero while unpowered. No serial corruption was recorded during this
run.

BOTH run 1:

| PWM | Duration | L delta | R delta | L A/B | R A/B | L/R mismatch | Disc L/R | RPM L/R | Stop |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 110 | 3000 ms | +2625 | -3115 | 8859/2532 | 3117/3115 | 71.42% / 0.064% | 1908/0 | 70.21/83.16 | `HARD_TIMEOUT` |

RIGHT remained continuous and closely matched for the full BOTH run. LEFT raw
count had the expected overall sign, but its A-edge total was abnormally high,
its A/B totals diverged, and 1908 sampled diagonal transitions accumulated.
This is a hard baseline failure. BOTH runs 2 and 3 were therefore not run.

### Stall-detector verdict

- `RIGHT_A_STALL` reproduced by simple baseline: **NO**.
- Actual right encoder signal stop in the captured RIGHT-only and BOTH runs:
  **NO**. Total clean observed powered time was five seconds.
- Right polarity/mapping: confirmed again (`-2041` and `-3115` raw).
- The floor detector can stop on any 250 ms interval without a newly observed
  A edge, whereas the original simple diagnostic cannot. Its edge timestamp is
  refreshed from atomic snapshots before the timeout check, so no deterministic
  timestamp-ordering bug was found. ISR/edge-service latency or a real transient
  pause can both present as a stale A edge.
- Classification of the earlier `RIGHT_A_STALL`: **UNRESOLVED**. The present
  test disproves a persistent right-side failure and shows that the aggressive
  stop did not reproduce, but one clean RIGHT-only and one clean BOTH run do
  not prove that the previous intermittent event was a diagnostic false
  positive.

Overall baseline pass condition: **FAIL**. LEFT signal behavior failed, BOTH
was not clean, and the required 3/3 BOTH runs were not completed. This result
is recorded without assigning the new LEFT behavior to hardware or software.
A useful next controlled comparison is the exact old direct-ISR
`encoder_auto_test` logic on LEFT, followed by external signal capture or ESP32
PCNT comparison if the imbalance remains. Do not change CPR, signs, geometry,
or production firmware based on this run.

### Final restoration after baseline

- Main firmware rebuilt and restored from `~/esp32_robot`.
- `ROBOT_ENABLE_MOTORS=0`; `ROBOT_ENABLE_ENCODERS=1`.
- Five direct `$R1,TEL,...` frames contained both encoder fields `0,0`, RPM
  `0.00/0.00`, and safety stop `1` while stationary.
- One ROS bridge was restarted in `agv:1`; it is the only owner of
  `/dev/ttyUSB0`.
- `/esp32_safety=true`; `/wheel_rpm_left=0.0` and
  `/wheel_rpm_right=0.0`; `/odom` approximately 20.00 Hz.
- LiDAR, SLAM and Nav2 were not started.
- Safe to return to floor calibration: **NO**.

## Full wiring / decoder audit and lifted PWM-frequency baseline

User physically confirmed `WIRING OK LIFTED READY` before this test. The robot
remained lifted for every active run. No floor, LiDAR, SLAM, Nav2, 1 m, or 360
degree test was performed. Every active command was strictly greater than 100;
the only duties used were 110, 120, 130, and 140.

### Pin-map audit

The authoritative and physically confirmed drive wiring is:

| Function | RIGHT | LEFT |
|---|---|---|
| L298N enable/PWM | ENA = GPIO25 | ENB = GPIO14 |
| L298N direction | IN1/IN2 = GPIO26/GPIO27 | IN3/IN4 = GPIO18/GPIO19 |
| L298N motor output | OUT1/OUT2 | OUT3/OUT4 |
| Encoder A/B | GPIO32/GPIO33 | GPIO34/GPIO35 |
| Physical-forward raw sign | negative | positive |
| Verified forward command state | IN1=LOW, IN2=HIGH | IN3=LOW, IN4=HIGH |

`esp32_robot`, `active_odom_test`, `encoder_auto_test`, `floor_motor_test`, and
the new `wiring_baseline_test` all use this motor/encoder pin map. GPIO36 and
GPIO39 are not used as right encoder pins by any of these active files.

Stale/wrong maps that must not be flashed:

- `~/esp32_test/robot_config.h`
- `~/esp32_robot/robot_config.h.bak_20260923_023211`
- `~/esp32_robot/robot_config.h.bak_20260923_035840`

Those files assign the right encoder to GPIO36/GPIO39 and also contain the old
swapped/overlapping motor assignment. Backup
`robot_config.h.bak_20260923_113200` has the corrected motor/encoder map.

The current main file's motor/encoder map is correct, but its disabled
ultrasonic map is not a complete match for the newly supplied authoritative
map. `robot_config.h` currently has left trigger disabled, center trigger on
GPIO23, and the right sensor disabled. The authoritative ultrasonic reference
is left 13/36, center 21/39, right 22/23, with UART2 on 16/17. Ultrasonic is
compile-time disabled and was not changed in this motor/encoder task.

The old `MOTOR_*_INVERT` flags alone do not prove GPIO levels because the
corresponding `demo_XE` motor-drive function is not present locally. The
LOW/HIGH levels above are instead established by the retained working
diagnostics and the previously verified physical-forward runs. Main firmware's
positive `setMotor()` path is still HIGH/LOW, opposite to this diagnostic
forward convention, but main motors are compile-time disabled and production
logic was not modified.

### Decoder convention audit

| Implementation | A interrupt | B interrupt | A changes cumulative count | B changes cumulative count | Mode | Matching CPR |
|---|---|---|---|---|---|---|
| old documented `demo_XE` | CHANGE | CHANGE | yes | yes | x4, one count per valid AB state transition | about 1495.0 / 1494.6 |
| current main ESP32 | CHANGE | no | yes | no | x2 | 747.8 / 749.2 |
| `encoder_auto_test` | CHANGE | CHANGE | yes | no, health total only | x2 | 747.8 / 749.2 |
| `active_odom_test` | CHANGE | CHANGE | yes | no, health total only | x2 | 747.8 / 749.2 |
| `floor_motor_test` | CHANGE | CHANGE | yes | no, health total only | x2 | 747.8 / 749.2 |
| `wiring_baseline_test` | CHANGE | CHANGE | yes | no, health total only | x2 | 747.8 / 749.2 |
| ROS bridge | no GPIO decoder; consumes the two `$R1,TEL` cumulative fields | - | - | - | source-dependent | current x2: 747.8 / 749.2 |

Therefore both CPR pairs are internally valid but for different counters. The
x4 decoder counts all four valid quadrature state transitions per electrical
cycle, approximately twice the x2 counter that increments only on both A
edges. Using about 1495 with the current x2 cumulative telemetry, or about 748
with a true x4 stream, would introduce an approximately twofold scale error.
No CPR, sign, radius, or separation value was changed.

### Temporary diagnostic

Created:

- `tools/wiring_baseline_test/wiring_baseline_test.ino`
- `tools/wiring_baseline_test/run_one.py`

It uses the confirmed pins, LOW/HIGH forward levels, x2 A-only cumulative
counter, A/B health totals, diagonal-transition counter, 100 ms samples,
explicit STOP, zero PWM while idle and before/after every run, two-second
single-wheel timeout, and three-second BOTH timeout. It deliberately has no
per-channel 250 ms stall cutoff. The source is left at the requested historical
10 kHz/8-bit setting; a controlled 1 kHz comparison was temporarily compiled,
tested, and then reverted in source.

### 10 kHz / 8-bit results

At 10 kHz, PWM110 was not equivalent to the previously successful diagnostics,
which use Arduino-ESP32's 1 kHz `analogWrite()` default.

| Mode | PWM | Duration | L delta; A/B; disc; RPM | R delta; A/B; disc; RPM | Result |
|---|---:|---:|---|---|---|
| LEFT | 110 | 2000 ms | 0; 0/0; 0; 0.00 | 0; 0/0; 0; 0.00 | no start; initial host serial corruption recorded |
| LEFT | 120 | 2000 ms | 0; 0/0; 0; 0.00 | 0; 0/0; 0; 0.00 | no start |
| LEFT | 130 | 2000 ms | 0; 0/0; 0; 0.00 | -2; 2/2; 0; 0.08 | no left start; two unwanted right edges at cutoff |
| LEFT | 140 | 2000 ms | +136; 1216/121; 0; 5.46 | 0; 0/0; 0; 0.00 | weak/abnormal start; edges stopped near 0.9 s |
| RIGHT | 110 | 2000 ms | 0; 0/0; 0; 0.00 | 0; 0/0; 0; 0.00 | no start |
| RIGHT | 120 | 2000 ms | 0; 0/0; 0; 0.00 | 0; 0/0; 0; 0.00 | no start |
| RIGHT | 130 | 2000 ms | 0; 0/0; 0; 0.00 | 0; 0/0; 0; 0.00 | no start |
| RIGHT | 140 | 2000 ms | 0; 0/0; 0; 0.00 | 0; 0/0; 0; 0.00 | no start |
| BOTH #1 | 140 | 3000 ms | 0; 0/0; 0; 0.00 | 0; 0/0; 0; 0.00 | neither started; no repeats |

LEFT140 A/B mismatch was 90.05%. All hard timeouts zeroed both outputs. No PWM
above 140 was used. The Arduino-ESP32 3.3.12 source confirms the frequency and
resolution API was called correctly; no API argument/order error was found.

### Controlled 1 kHz comparison and usable baseline

Changing only PWM frequency to the 1 kHz default used by the earlier successful
diagnostics, with the same pins, direction levels, decoder and PWM110, produced
immediate continuous RIGHT motion:

| Mode | PWM | Duration | Delta | A | B | A/B mismatch | Disc | RPM | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| RIGHT | 110 | 2000 ms | -2023 | 2025 | 2023 | 0.099% | 0 | 81.01 | hard timeout / stopped |
| LEFT | 110 | 2000 ms | +1684 | 8774 | 1686 | 80.78% | 1428 | 67.56 | hard timeout / stopped |

RIGHT-only was continuous, clean, and left remained exactly zero. LEFT motor
also ran continuously with the expected positive cumulative sign, but LEFT A
produced far more interrupts than B and 1428 diagonal transitions were
observed. This is a real captured edge-stream abnormality and is not generated
by the omitted per-channel stall detector.

BOTH run #1 at 1 kHz/PWM110:

| Run | PWM | Duration | L delta | R delta | L A/B | R A/B | mismatch L/R | disc L/R | RPM L/R | Stop |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 110 | 3000 ms | +2301 | -3090 | 13733/2664 | 3090/3090 | 80.60%/0.00% | 2162/1 | 61.54/82.49 | hard timeout / stopped |
| 2 | - | - | - | - | - | - | - | - | - | not run: run 1 failed |
| 3 | - | - | - | - | - | - | - | - | - | not run: run 1 failed |

Both cumulative counters and all four A/B totals changed continuously. The raw
signs were correct. However, LEFT remained severely abnormal and RIGHT recorded
one direct diagonal transition near 2.6 s, so the required 3/3 clean BOTH pass
condition was not met.

### Stall-detector assessment after this test

`floor_motor_test` updates its task-context last-edge timestamp whenever an
atomic A/B edge-total snapshot changes, before evaluating the timeout. Its
initial and ongoing thresholds are 300 ms and 250 ms, and the check runs every
5 ms. Serial printing does not disable interrupts, and no deterministic
snapshot-order or timestamp bug was found. `digitalRead()` and ISR dispatch can
affect which AB state is sampled during closely spaced/noisy edges, but normal
loop or serial latency cannot plausibly make a continuously serviced channel
look stale for 250 ms.

- `RIGHT_A_STALL` reproduced with the simple baseline: **NO**.
- Actual RIGHT edge stop at 1 kHz in RIGHT-only or BOTH: **NO**.
- Actual LEFT edge stop at 1 kHz: **NO**; instead LEFT A generated excessive
  edges and diagonal transitions.
- At 10 kHz the motor/encoder edges really did stop or never start at the
  permitted duties; a timeout there would be correct behavior.
- Verdict on the earlier intermittent RIGHT event: **UNRESOLVED, detector logic
  likely correct as an observed-edge timeout**. The data do not justify calling
  it a diagnostic false positive, nor do they prove a permanent right hardware
  fault.

The demonstrated difference from earlier working diagnostics is PWM carrier
frequency (explicit 10 kHz versus their 1 kHz Arduino default), plus the newer
floor test's 300/250 ms per-channel timeout and heavier ISR instrumentation.
The counter convention and active pin map are the same x2 convention.

### Final state after full audit

- Main `~/esp32_robot` firmware rebuilt and restored.
- `ROBOT_ENABLE_MOTORS=0`; `ROBOT_ENABLE_ENCODERS=1`.
- Five direct live `$R1,TEL,...` frames had encoder fields `0,0`, RPM
  `0.00/0.00`, and safety stop `1` while stationary.
- `/dev/ttyUSB0` was released; no ROS bridge owns it.
- LiDAR, SLAM and Nav2 remained stopped.
- Overall baseline/pass criterion: **FAIL**.
- Suitable for another floor test now: **NO**. First verify motor supply/L298N
  state and resolve the repeatable LEFT A-channel edge burst/diagonal
  transitions; then require three clean lifted BOTH runs before returning to
  the floor.

## Final-session lifted gate before floor / SLAM (blocked)

The user confirmed `LIFTED READY`. A single requested precheck was run with
both wheels physical-forward, raw PWM110, 1 kHz, 8-bit, and a two-second hard
timeout. Both motor outputs were zeroed automatically at cutoff.

| PWM | Duration | L delta | R delta | L A/B | R A/B | A/B mismatch L/R | Disc L/R | RPM L/R | Stop |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 110 | 2000 ms | +1275 | -1987 | 8489/1668 | 1989/1985 | 80.35%/0.20% | 1262/0 | 51.15/79.56 | hard timeout; both stopped |

Both cumulative counts were continuous and had the expected raw signs. RIGHT
remained clean and closely matched. LEFT repeated the previously observed
massive A-edge burst and diagonal-transition failure. The host also discarded
4075 non-ASCII startup bytes before the valid sample stream; all reported
samples after synchronization were parseable.

Per the explicit gate, the overall lifted precheck is **FAIL**. No floor motion
was attempted, so there is no reliable floor PWM or loaded odometry result.
The odom bridge, SLLIDAR C1, temporary laser TF, slam_toolbox, map saving, and
Nav2 preparation/start were intentionally not performed. It is not safe to
attempt mapping or a Nav2 goal until the LEFT encoder edge stream is clean and
a new lifted precheck passes.

Final restoration:

- Main `~/esp32_robot` firmware rebuilt and flashed.
- `ROBOT_ENABLE_MOTORS=0`; `ROBOT_ENABLE_ENCODERS=1`.
- Five live `$R1,TEL,...` frames showed both encoder fields `0,0`, RPM
  `0.00/0.00`, and safety stop `1` while stationary.
- `/dev/ttyUSB0` released; no bridge, LiDAR, SLAM, or Nav2 process running.
- The temporary `wiring_baseline_test` source remains configured for the
  requested 1 kHz carrier and two-second BOTH limit; it is not the flashed
  firmware.

## ROS runtime, real drivetrain validation, and SLAM bring-up

Strategy was explicitly changed: diagnostic A/B mismatch and the custom
diagonal-transition counter are observations, not standalone blockers. The
runtime gate now uses cumulative-count continuity, plausible odometry, serial
health, TF health, direction, and reliable STOP behavior.

### ROS-compatible motor runtime

Before editing, the original main firmware was copied to:

`~/esp32_robot_backup_before_nav_runtime_20260924`

The active `~/esp32_robot` runtime now has:

- authoritative motor/encoder pin mapping;
- x2 A-CHANGE cumulative counters and unchanged raw telemetry polarity;
- checksummed `$R1,TEL` / `$R1,CMD` protocol;
- 1 kHz, 8-bit PWM;
- PWM capped at 140 with minimum nonzero output 110;
- physical-forward motor signs `-1/-1`, selecting LOW/HIGH on both bridges;
- local PID feedback normalization LEFT `+1`, RIGHT `-1`, while ROS telemetry
  remains raw and the ROS odometry signs remain `+1/-1`;
- zero motor output at boot, fresh-command requirement, explicit zero command,
  and independent 500 ms firmware watchdog.

`ROBOT_ENABLE_MOTORS=1` means the checksummed runtime may drive after a fresh
command; it does not move at boot. Passive boot telemetry verified encoder
`0,0`, RPM `0.00/0.00`, safety stop `1`. Arduino compile passed and all 13 ROS
protocol/odometry tests passed.

The ROS bridge was also backed up at
`~/robot_ws_backup_before_raw_encoder_topics_20260924`, then augmented with
read-only `/encoder_left_raw` and `/encoder_right_raw` Int32 topics. This does
not alter motor control or odometry. The package rebuilt successfully and the
full 13-test suite remained green.

### Basic real-floor drivetrain validation

After the user confirmed `FLOOR READY`, four fail-fast commands were sent via
the real ROS `/cmd_vel` path. Each active pulse lasted 0.35 s; forward/reverse
used 0.06 m/s and rotations used 0.30 rad/s. Zero commands were sent repeatedly
after each pulse and the firmware watchdog remained active.

| Step | Raw delta L/R | Normalized L/R | Wheel distance L/R (m) | Odom dx/dy (m) | Odom yaw delta | Stop |
|---|---|---|---|---|---|---|
| Forward | +93 / -63 | +93 / +63 | +0.026568 / +0.017964 | +0.022255 / -0.000632 | -2.261 deg | PASS, settled 0/0 ticks |
| Reverse | -81 / +95 | -81 / -95 | -0.023140 / -0.027088 | -0.025081 / +0.001280 | -1.038 deg | PASS, settled 0/0 ticks |
| Rotate left | -37 / -50 | -37 / +50 | -0.010570 / +0.014257 | +0.001843 / -0.000040 | +6.525 deg | PASS, settled 0/0 ticks |
| Rotate right | +57 / +50 | +57 / -50 | +0.016284 / -0.014257 | +0.001011 / -0.000064 | -8.027 deg | PASS, settled 0/0 ticks |

All required directions were correct, cumulative counts remained continuous,
no sample exceeded the impossible-jump threshold, no pose jump occurred, and
STOP was reliable. Open-loop forward yaw drift was accepted under the revised
strategy. Measured `/odom` rate during the complete test was 20.001 Hz.
Dynamic `odom -> base_link` remained valid. No new parser error, ESP32 reset,
or encoder-baseline reset was observed.

### LiDAR, temporary TF, and SLAM

- SLLIDAR C1 is running in `agv:2` on `/dev/ttyUSB1`.
- Device health is OK; Standard mode reports 5 kHz sampling, 16 m maximum
  distance, and 10 Hz scan frequency.
- Measured `/scan`: 10.023 Hz; scan frame is `laser`.
- Experimental zero-offset static `base_link -> laser` is running in `agv:5`.
  This transform is temporary and must be replaced with a measured mounting
  transform later.
- `slam_toolbox` online async mapping is active in `agv:3`.
- No recurring or startup `Failed to compute odom pose` message was observed.
- TF tree: `map -> odom -> base_link -> laser`.
- Measured `/odom`: 20.000 Hz.
- `/map` update interval: 5.000 s, approximately 0.20 Hz.
- Initial stationary grid: 102 x 95 cells at 0.05 m/cell; 2585 known cells,
  comprising 2404 free and 181 occupied cells. This is only the initial map,
  not the final map-quality verdict.

Current checkpoint: ready for the user-controlled real mapping pass. No
autonomous motion or Nav2 goal has been issued. Map saving and Nav2 audit remain
pending until the user reports `MAPPING DONE`.

## Mapping completion, map save, and Nav2 readiness audit

The user response `MAPPING DON` was treated as `MAPPING DONE`. No autonomous
motion was initiated.

### Saved map

The requested command
`ros2 run nav2_map_server map_saver_cli -f ~/robot_ws/maps/totet_test_map`
could not run because `nav2_map_server` is not installed. The
`/slam_toolbox/save_map` service also returned result 255 for the same missing
runtime dependency. Neither failure affected the live SLAM process.

A local ROS 2 OccupancyGrid fallback saver was added at:

`~/robot_ws/src/pi_esp32_bridge/tools/save_occupancy_grid.py`

It subscribes to the transient-local `/map`, performs the standard ROS map row
flip, writes a trinary PGM, and writes the companion map YAML. It successfully
created:

- `~/robot_ws/maps/totet_test_map.yaml`
- `~/robot_ws/maps/totet_test_map.pgm`

Saved grid metadata: 102 x 95 cells, resolution 0.05 m/cell, origin
`[-2.68124025, -2.53746817, 0]`. SHA-256 checksums:

- YAML: `244cf9d1c785bf510b953127eb19a4399330965e8c9f40d85562e4a3ce963966`
- PGM: `86baaeb0b641464f06e54b21483b8231bed714c7a67feea8212adffe4e83f563`

The map files are syntactically valid, but visual inspection shows a sparse,
small scan-star pattern with little continuous wall structure. The final grid
statistics are unchanged from the initial stationary grid: 2585 known cells
(2404 free, 181 occupied) and 7105 unknown cells. This is not yet a sufficiently
distinct or complete map for a trustworthy AMCL/Nav2 run. A longer, slower
teleoperated mapping pass with visible robot displacement and scan overlap is
required before localization.

### Nav2 package and configuration audit

The following required packages are all missing from the current ROS Jazzy
installation:

`nav2_bringup`, `nav2_map_server`, `nav2_amcl`, `nav2_planner`,
`nav2_navfn_planner`, `nav2_controller`, `nav2_dwb_controller`,
`nav2_costmap_2d`, `nav2_behaviors`, `nav2_bt_navigator`, `nav2_smoother`,
`nav2_velocity_smoother`, and `nav2_lifecycle_manager`.

No ROS reinstall or package installation was attempted, as requested. AMCL and
Nav2 therefore cannot be started in the current environment.

A conservative configuration and a minimal custom launch file were prepared
for use after the packages and a suitable map are available:

- `src/pi_esp32_bridge/config/nav2_conservative.yaml`
- `src/pi_esp32_bridge/launch/nav2_conservative.launch.py`

The configuration uses `map`, `odom`, and `base_link`, consumes `/scan`, and
points at the saved YAML. It limits forward speed to 0.12 m/s and angular speed
to 0.40 rad/s, with conservative acceleration/deceleration. The provisional
0.22 m circular robot radius must be replaced by a physical chassis
measurement before navigation. The custom launch routes controller/behavior
commands through the velocity smoother before `/cmd_vel`. YAML parsing, Python
compilation, and the workspace build passed; runtime validation is blocked by
the missing Nav2 packages.

### Final live state

- `/esp32_safety`: `true`; motors are stopped.
- Main firmware remains the guarded ROS runtime: motors can be driven only by
  fresh checksummed commands, PWM is 1 kHz and constrained to 110--140, and the
  independent 500 ms watchdog remains enabled.
- Bridge, SLLIDAR, temporary zero-offset laser TF, and slam_toolbox remain
  running in their assigned tmux windows.
- `/odom`: approximately 20.00 Hz; `/scan`: approximately 10.02 Hz; `/map`:
  approximately 0.20 Hz.
- TF remains `map -> odom -> base_link -> laser`.
- No Nav2 or AMCL process is running, and no autonomous goal was sent.

Readiness verdict: **not ready for the first Nav2 goal**. Actual blockers are
the incomplete map, missing Nav2 runtime packages, unmeasured laser mounting
transform, and unmeasured chassis footprint/radius. After those are resolved,
AMCL must converge after a user-supplied 2D Pose Estimate before any short goal
is authorized.
