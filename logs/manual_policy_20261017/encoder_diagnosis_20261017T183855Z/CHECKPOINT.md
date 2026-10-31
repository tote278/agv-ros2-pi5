# P0 encoder discontinuity diagnosis — 2026-10-17

ACTIVE_LEFT_COUNTER_ANOMALY / ELECTRICAL_CAUSE_NOT_CONFIRMED / MOTION_NO_GO.
Operator explicitly reopened encoder DIAGNOSIS only; no calibration, CPR/sign,
threshold, wiring, firmware or fault bypass authorization. Motor OFF according to
operator-managed software-test policy; physical switch position not inferred from ROS.

## Root condition / quantified live evidence
35s passive ROS observation:697 samples/channel. Left102555→108549, range101475..108549;
right0→0 throughout. Left RPM telemetry -437.28..1676.92, nonzero674/697, rightRPM0.
All697 observed PWM values per wheel=0; safety_stop=true all697. These RPM readings
are firmware-reported values, NOT proof the physical wheels turn at those speeds.
43 adjacent left deltas >100, max979, right delta0, match all43 current Bridge warnings.
Example2026-10-17T18:39:52.265643Z left102462 →102321 at18:39:52.325756Z;
delta-141, matching warning2.06ms later. Largest left104719→105698 (delta979)
at2026-10-17T18:40:23.125671+00:00→2026-10-17T18:40:23.165754+00:00. Full exact samples in counter_jump_pairs.json.
Not merely a historic latch:43 NEW warnings in this35s capture.

Firmware diagnostics before→after: sequence36524→37219, uptime1826274→1861024ms;
no uptime decrease, repeated sequence or discontinuous pair, stable boot/connection
context. Left counts ~100k, far from int32 wrap. No observed reboot/reset/reconnect,
TEL reorder/duplicate, transport timeout or owner failure explains these samples.
Bridge PID33539/MUX32325 remained unchanged. Existing UART ERR count/status in API.

## Exact call path / set-clear semantics
ESP32 candidate esp32_robot.ino: leftEncoderIsr changes ONLY encoderLeft from
GPIO34 A CHANGE interrupt and reading GPIO35 B; rightGPIO32/33 counterpart.
Counters copied atomically in updateMotorControl()/sendTelemetry(). Firmware RPM
is counter difference per control interval, not a separate tachometer. Serialized
TEL layout matches protocol.py parse_telemetry fields0=uptime,1=left,2=right,
3/4=RPM. Signed ints and frame checksum checked; no host math rewrites raw counters.
Bridge cmd_vel_usb.handle_serial_line decodes R1→handle_telemetry_frame publishes
raw counters/RPM/PWM, stores _commissioning_stationary, calls inherited
cmd_vel_uart.update_odometry. signed_int32_delta already accounts for rollover;
uptime reset handled before discontinuity test. max_tick_jump100 is unchanged.
Discontinuity warning resets baseline without changing pose; it does NOT itself
set stationary_verifiedfalse or an explicit Bridge encoder fault latch.
Keyboard.log latches the exact warning in self.fault; healthy()/health_issue deny
and issue prioritySTOP/zero on exit. This local latch has no auto-clear: closing
and reopening only starts a new receiver, not a cure for recurring live faults.
commissioning_stationary_verified is separate: fresh<=0.5s, safety_stoptrue,
PWMboth0, abs(RPMboth)<=0.1, ACKpendingfalse. Current left RPM violates this predicate;
Bridge authorization and API UART_STOP_PROOF/ZERO_TELEMETRY therefore correctlydeny.
No code sets stationarytrue manually. Fault/transport epoch revocation is separate.

## Host vs firmware vs hardware conclusion
No proven HOST software bug justifies bypassing the current guard. Offline replay
of all697 current counters using recorded HOST receive time (per-TEL uptime not
exposed) reproduced exactly43/43 Bridge warning strings; replay of current RPM
correctly returned stationaryfalse. No old35/20/11 tests/build rerun.
Historical raw UART app boot capture18:09:22..18:09:40:355 valid checksum/TEL,
sequence0..354, uptime74..17774, left/right/RPM/PWMall0, no jumps/order faults.
This is HISTORY, not raw bytes for today's35s interval. Current Bridge does not
expose raw TEL; opening a second serial owner or restarting to add capture was
NOT done. Current accepted-TEL ordering counters and ROS values are retained.

Source localized input anomaly is LEFT encoder acquisition path, not right wheel.
Electrical causes (unpowered/floating encoder output, missing bias, contact/noise,
or actual sensor fault) remain hypotheses until measured; no hardware FAILED claim.
GPIO34/35 have NO internal pull resistors, even if INPUT_PULLUP were requested:
https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/gpio.html
Existing firmware uses INPUT and ISR on A CHANGE; an unstable A input can therefore
create ticks while the wheel is at rest. No pullup/firmware/calibration change made.
Counter/RPM disagreement under operator-declared rest requires electrical diagnosis,
not assuming either observed wheel motion or telemetry correctness is falsified.

## Missing observation / smallest next action
Ask totet for left encoder VCC-to-GND reading with MOTOR OFF and whether that rail
is disconnected with motor power. Async question pending; no answer assumed.
Then, only if needed and operator approves physical inspection, measure the LEFT
A/B lines to commonGND at rest with appropriate meter/scope and compare with right;
no wire move, resistor addition, motor power-on or firmware flash without approval.
If VCCis0/high impedance, confirm supply/interface design before any approved repair;
if powered correctly but A edges at rest, localize at sensor output vs GPIO34 input.
Do not choose a pullup value or connect5V to ESP32 without actual interface evidence.

## Software/runtime preserved and completion path
All six production SHA unchanged. No keyboard key/UI/0.20 max changes, no firmware
flash/restart/serial access/approval/source selection/ARM/nonzero. Passive observer
uses normal rclpy parameter infrastructure; no control publisher or service call.
commands_enabledtrue/ARMfalse/sourceNone/outputzero. Receipt absent/manualfalse.
After real fault source is corrected under separate approval: observe stable raw
counts/RPMzero with fresh STOP ACK; let existing gate evaluate naturally, then
operator closes/reopens keyboard (clears only that old local observer latch), selects
KEYBOARD via unchanged PIN/STOP-before, supplies truthful physical checks for current
signed MAPPING_020_V1 INITIAL_TRIAL receipt; operator alone decides ARM/motion.
No need to alter firmware merely to suppress this warning; firmware repair need is
UNKNOWN until electrical/raw-source cause confirmed. KeepMOTION_NO_GO until then.

Evidence: live_events.jsonl, first_counter_only_events.jsonl, counter_jump_pairs.json,
api_before/after.json, historical_raw_analysis.json, replay_result.json, source_sha,
owner_snapshot.json. Initial passive probe subscribed incorrect RPM/PWM names;
corrected to actual topics /wheel_rpm_left/right,/motor_pwm_left/right,/esp32_safety.
First capture retained explicitly as counter-only evidence; second is full697/channel.
Replay/syntaxPASS; physical causeNOT_TESTED; no production source patch necessary.
