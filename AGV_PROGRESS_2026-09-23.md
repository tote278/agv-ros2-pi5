# AGV progress — 2026-09-23 -test

## Scope and safety

- Completed lifted-stand active encoder and odometry tests with the real motors.
- The robot remained lifted; no floor-motion test and no Nav2 were run.
- Active diagnostic PWM was fixed at 100. It was never raised above 100.
- Left and right were verified individually before the two-wheel test.
- The temporary motor diagnostic firmware was removed from the ESP32 at the
  end of the tests. The diagnostic source is retained at
  `src/pi_esp32_bridge/tools/active_odom_test/active_odom_test.ino` for an
  auditable repeat test.

## Audit and build

- Initial ROS graph: no application nodes were running.
- `/dev/ttyUSB0` and `/dev/ttyUSB1` existed and were initially unclaimed.
- The source and Arduino build cache suggested that main firmware was the last
  build, but live serial output was from an older non-R1 diagnostic. Main was
  therefore explicitly rebuilt/flashed before testing and verified with R1
  telemetry.
- Active odometry sources and installed config use the measured CPR values.
  The stale value `193.5` occurs only in backups/historical documentation, not
  in the active odometry path.
- `colcon build --symlink-install --packages-select pi_esp32_bridge`: PASS.
- Unit tests: 13/13 PASS (odometry math, rollover, signs, R1 framing and
  telemetry parsing).

## Active parameters

| Parameter | Active value |
|---|---:|
| wheel radius | 0.034 m |
| wheel separation | 0.218 m |
| CPR left | 747.8 |
| CPR right | 749.2 |
| left sign | +1 |
| right sign | -1 |

The parameters above were verified both in `config/robot.yaml` and from the
running `/cmd_vel_usb` node.

## Direct motor/encoder diagnostics

The direction used was `IN1=LOW`, `IN2=HIGH` on each selected motor. This was
the previously calibrated physical robot-forward direction. The observed raw
signs agree with that calibration.

| Test | PWM | Raw delta | A edges | B edges | Revolutions | Duration | RPM | Raw sign | Stop |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Left only | 100 | +2243 | 2293 | 2261 | 2.9995 | 2.455 s | 73.31 | positive | target reached |
| Right only | 100 | -2248 | 2252 | 2247 | 3.0005 | 2.277 s | 79.07 | negative | target reached |

- Both channels were present for both encoders.
- Encoder discontinuities reported by the diagnostic: zero for both tests.
- The unselected wheel had zero encoder edges in each individual test.
- Both motor outputs were stopped after every test.

## Active ROS odometry tests

The ROS-triggered individual tests cut PWM at 2.75 revolutions to compensate
for stand-test coast after PWM is removed. Final settled deltas, rather than
the cutoff deltas, are used in all calculations below.

### Right wheel only

- Final raw deltas: left `0`, right `-2243`.
- Normalized deltas: left `0`, right `+2243`.
- Settled right wheel revolutions: 2.9944.
- Actual odom: `x=0.022487347 m`, `y=0.215697435 m`,
  `yaw=+2.933822242 rad`.
- Final stopped twist: `linear.x=0.0 m/s`, `angular.z=0.0 rad/s`.
- Last nonzero sampled twist: `linear.x=0.00570284 m/s`,
  `angular.z=+0.0523196 rad/s`.
- Theoretical normalized right distance: `0.639573249 m`.
- Theoretical center arc length: `0.319786624 m`.
- Theoretical integrated pose:
  `x=0.022484387 m`, `y=0.215655766 m`,
  `yaw=+2.933822242 rad`.
- Odom sampled path length: `0.319786585 m`.
- Path-length difference: `-0.000000039 m`.
- Pose differences: `dx=+0.000002960 m`, `dy=+0.000041669 m`,
  `dyaw` below `1e-15 rad`.

For a one-wheel test, approximately 0.32 m is the robot-center **arc length**,
not the final Cartesian `x`. With roughly 2.94 rad of heading change, the ideal
final `x` is only about 0.02 m. This matches the bridge's differential-drive
integration.

For the nominal exactly-three-revolution case, the ideal values are wheel
distance `0.640884901 m`, robot-center arc length `0.320442451 m`, heading
change magnitude `2.939838997 rad`, Cartesian `x=0.021842262 m`, and
`|y|=0.215789117 m`.

### Left wheel only

- Final raw deltas: left `+2203`, right `0`.
- Normalized deltas: left `+2203`, right `0`.
- Settled left wheel revolutions: 2.9460.
- Actual odom: `x=0.027464072 m`, `y=-0.214519873 m`,
  `yaw=-2.886897259 rad`.
- Final stopped twist: `linear.x=0.0 m/s`, `angular.z=0.0 rad/s`.
- Last nonzero sampled twist: `linear.x=0.00571351 m/s`,
  `angular.z=-0.0524176 rad/s`.
- Theoretical normalized left distance: `0.629343602 m`.
- Theoretical center arc length: `0.314671801 m`.
- Theoretical integrated pose:
  `x=0.027462620 m`, `y=-0.214483669 m`,
  `yaw=-2.886897259 rad`.
- Odom sampled path length: `0.314671796 m`.
- Path-length difference: `-0.000000005 m`.
- Pose differences: `dx=+0.000001452 m`, `dy=-0.000036204 m`,
  `dyaw` below `1e-15 rad`.

### Both wheels physical-forward

- Motor-on time limit: 2.0 s at PWM 100.
- Final settled raw deltas: left `+1924`, right `-2112`.
- Final normalized deltas: left `+1924`, right `+2112`.
- Normalized distances: left `0.549640078 m`, right `0.602219662 m`.
- Actual odom: `x=0.572103647 m`, `y=0.056878259 m`,
  `yaw=+0.241190753 rad`.
- Final stopped twist: `linear.x=0.0 m/s`, `angular.z=0.0 rad/s`.
- Both wheel contributions were forward-positive. The positive yaw drift is
  consistent with the right wheel being faster; no speed/PID tuning was done.

## Scale and polarity conclusion

- Left/right assignment: PASS.
- Raw encoder polarity: PASS (`left +`, `right -` in physical forward).
- ROS sign normalization: PASS (both physical-forward distances become
  positive).
- Differential-drive yaw signs: PASS (right-only positive, left-only
  negative).
- CPR scale/order of magnitude: PASS. There is no observed 4x, 2x, or 0.25x
  scale error.
- Numeric integration agrees with the encoder-derived theory to micrometre
  position scale and floating-point yaw precision in the individual tests.

## Runtime output and TF

- `/odom` measured rate: 20.000 Hz (observed range 19.812–20.001 Hz while the
  sample window filled).
- `odom -> base_link`: PASS, dynamically published by `/cmd_vel_usb` on `/tf`.
- No `/tf_static` topic existed during bridge-only validation, so there was no
  static `odom -> base_link` publisher.
- C1 `/scan` measured rate: 10.003 Hz (observed range 9.995–10.066 Hz).
- C1 health: OK; Standard scan mode, 5 kHz sample rate, nominal 10 Hz scan.
- Temporary project test transform: zero-offset `base_link -> laser`, static.
- SLAM Toolbox: configured, activated and registered the laser sensor.
- Full TF tree from `view_frames`:
  `map -> odom -> base_link -> laser`.
- `view_frames` measured TF rates:
  `map -> odom` 10.206 Hz, `odom -> base_link` 20.243 Hz,
  `base_link -> laser` static.
- `Failed to compute odom pose`: zero occurrences during the run.
- One laser message was dropped because the filter queue was full during SLAM
  startup; it did not recur in the captured log.

## Final ESP32 and process state

- Main firmware was rebuilt and flashed after all active motor tests.
- `ROBOT_ENABLE_MOTORS = 0`.
- `ROBOT_ENABLE_ENCODERS = 1`.
- Final live frames were `$R1,TEL,...` with both encoder fields present and
  safety stop asserted.
- Final stationary encoder fields were `0,0` after the main-firmware reset.
- Bridge, LiDAR, static TF and SLAM processes were stopped.
- `/dev/ttyUSB0` and `/dev/ttyUSB1` were released; no process retained either
  port.

## Remaining issues / deferred work

1. Left/right open-loop motor speeds differ (73.31 versus 79.07 RPM in the
   individual PWM-100 tests). This was deliberately not tuned.
2. Wheel coast after PWM removal is material. The first uncompensated right
   odom trial coasted from -2248 to -2432 raw counts. The reported odom trials
   used an early cutoff and settled close to three revolutions.
3. The zero-offset `base_link -> laser` transform is only the existing project
   test transform. Physical LiDAR extrinsics still need measurement before
   real mapping/navigation.
4. Before ever enabling the normal main-firmware motor controller, review its
   use of raw negative right-wheel RPM inside the PID path. ROS normalization
   is correct, but the currently disabled firmware PID path needs an explicit
   polarity design/verification.
5. Floor calibration (1 m distance and 360-degree rotation), PID/speed balance,
   production mapping and Nav2 remain intentionally deferred.

## ROS command environment used

All ROS commands were run only after the complete environment below (the
SLLIDAR setup line was included for LiDAR/SLAM commands):

```bash
source /opt/ros/jazzy/setup.bash
source /home/nhomtote/sllidar_ws/install/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
source /home/nhomtote/robot_ws/install/setup.bash
```
