# TOTE AGV progress — 2026-10-07

## Current accepted state

`agv-map-ekf` is **READY FOR MANUAL MAPPING**. Its startup now includes the
passive mapping preflight. If the tmux session already exists, the same command
rechecks preflight without creating duplicate nodes or windows.

The accepted tmux layout remains:

- 0: shell
- 1: odom
- 2: lidar
- 3: nav2 (Nav2 is OFF in mapping mode)
- 4: monitor
- 5: tf
- 6: safety
- 7: chassis, with a second pane for RViz heading markers
- 8: filter
- 9: slam_demo
- 10: teleop
- 11: ekf_test

All physical robot movement remains manual. Codex did not publish `/cmd_vel`,
press teleop keys, or send a Nav2 goal.

## TF ownership in `agv-map-ekf`

The validated chain is:

```text
map
 └── odom
      └── base_link
           └── laser
```

Ownership is exactly:

- SLAM Toolbox publishes `map -> odom`;
- the promoted test EKF publishes `odom -> base_link` with `publish_tf=true`;
- the bridge continues publishing `/odom`, but its odom TF is OFF only in this
  mode (`publish_odom_tf=false`);
- the static publisher owns `base_link -> laser`, z = 0.15 m;
- observed dynamic frame pairs are exactly `map -> odom` and
  `odom -> base_link`;
- the observed static frame pair is exactly `base_link -> laser`;
- no duplicate TF authority is present;
- AMCL and Nav2 are OFF in mapping mode.

Stable mapping modes remain unchanged and retain their original bridge TF
ownership. EKF TF promotion is isolated to `agv-map-ekf`.

## EKF motion evidence

The accepted user-operated 360-degree test produced:

- wheel odometry: 323.85 deg (`323.854` recorded);
- EKF filtered yaw: 342.16 deg (`342.161` recorded);
- integrated BNO055 gyro yaw: 342.23 deg (`342.226` recorded);
- EKF-versus-gyro difference: 0.065 deg;
- wheel-versus-gyro difference: 18.372 deg.

The manual nominal 360-degree turn is not laboratory ground truth. The result
was sufficient to classify the EKF as **IMPROVED / CANDIDATE FOR PROMOTION** and
to approve the separate EKF-TF mapping mode. It did not authorize replacement
of all stable modes.

## Chassis and RViz heading

The confirmed physical chassis outline is:

- X forward/backward extent: +/-0.07 m, total X = 0.14 m;
- Y left/right extent: +/-0.13 m, total Y = 0.26 m;
- frame: `base_link`;
- topic: `/chassis_outline`;
- message type: `geometry_msgs/msg/PolygonStamped`;
- status: PASS.

`tools/rviz_heading_display.py` reads `map -> base_link` without publishing or
altering TF and publishes `/agv_heading_markers` as
`visualization_msgs/msg/MarkerArray` at approximately 5 Hz. It displays:

- red `+X FWD` body arrow;
- green `+Y LEFT` body arrow;
- robot center marker;
- `YAW +X`, `TO +Y`, and continuous relative `DELTA` text.

Angle convention and tests:

- +X forward = yaw 0 deg;
- +Y left = yaw +90 deg;
- 0, +90, and -90 degree numeric cases pass;
- relative yaw wrap 179 -> -179 produces +2 deg, not -358 deg;
- relative yaw status: PASS.

The existing user RViz configuration was not overwritten. Recommended mapping
displays are Map `/map`, LaserScan `/scan_filtered`, Polygon
`/chassis_outline`, MarkerArray `/agv_heading_markers`, TF, and Odometry
`/odometry/filtered`, with Fixed Frame `map`.

## Mapping preflight

`agv-preflight` is passive and read-only. It does not move the robot, publish
commands, or restart subsystems. It is also called automatically by
`agv-map-ekf` before mapping is declared ready.

Final accepted preflight status: **PASS**.

Representative accepted rates:

- `/odom`: approximately 20 Hz;
- `/scan`: approximately 10 Hz;
- `/scan_filtered`: approximately 10 Hz;
- `/imu/data_raw`: approximately 19–20 Hz;
- `/odometry/filtered`: approximately 20 Hz;
- `/map`: approximately 0.5 Hz;
- `/agv_heading_markers`: approximately 5 Hz.

The preflight also confirmed:

- timestamps increase and are fresh on mapping inputs and outputs;
- no future/stale timestamp issue;
- no repeated `Failed to compute odom pose`, extrapolation, old-data, or
  encoder-discontinuity spam;
- exactly one `/odom`, `/odometry/filtered`, `/map`, and heading publisher;
- `/cmd_vel` publisher count is 0 while idle;
- wheel RPM is 0/0 and raw encoders remain stationary during the gate;
- `slam_toolbox` is active;
- Nav2 and AMCL are absent;
- chassis and heading marker messages are valid;
- dynamic and static TF frame pairs match the intended chain.

At idle, `/esp32_safety=true` means the firmware no-command watchdog is holding
the motors stopped. This is the expected safe idle state when `/cmd_vel` has no
publisher. Ultrasonic `-1` does not control this flag in the current firmware.

An intermittent left encoder discontinuity was observed on 2026-10-06, but it
did not recur after the 2026-10-07 cold start. Multiple accepted stationary
preflights showed encoder spans L=0, R=0 and no discontinuity warnings. The
preflight retains a hard gate so the condition cannot be silently ignored if
it returns. No CPR, sign, geometry, odometry math, firmware, or motor parameter
was changed during final hardening.

## SLAM configuration

Current EKF mapping uses the existing `slam_tuned.yaml` profile with:

- frames `map`, `odom`, and `base_link`;
- scan topic `/scan_filtered`;
- map resolution 0.05 m/cell;
- scan matching and scan barycenter enabled;
- controlled travel distance/heading thresholds;
- configured scan buffer, correlation search, and loop closure;
- existing transform timeout and TF buffer settings.

Audit result: **SLAM CONFIG VALID / UNCHANGED**. No SLAM tuning parameter was
changed during final pre-mapping hardening.

## Map quality tooling

The existing `tools/map_quality_report.py` is READY and was reused rather than
duplicated. It reports dimensions, resolution, known/free/occupied/unknown
cells, occupied ratios, occupied connected components, isolated and tiny
components, wall-like components, bounding information, and can generate a
debug PNG.

Map acceptance must combine these metrics with visual review of wall
continuity, double walls, wall thickness, duplicated structures, yaw drift,
loop-closure alignment, retained table/chair features, known area, and map
bounding box. A map must not be accepted or rejected from speckle count alone.

## Waveshare UPS Module 3S and OLED

Confirmed power-monitoring state:

- UPS: Waveshare UPS Module 3S with 3 x 18650 Li-ion cells in series;
- monitor: INA219;
- I2C bus: 1;
- INA219 address: 0x41;
- OLED SSD1306 address: 0x3C;
- validated voltage: 11.032 V;
- voltage-derived SOC estimate: 56.4%;
- validated current: 0.132 A;
- validated power: 1.454 W;
- OLED status: PASS;
- `agv-oled.service`: active/enabled at validation;
- sensor failure fallback: `BAT: N/A`, without affecting the robot stack.

The INA219 implementation handles SMBus/INA219 word endianness correctly and
uses the Waveshare 32 V / 2 A calibration profile: 0.1-ohm shunt,
configuration 0x399F, calibration 0x1000, current LSB 0.1 mA, and power LSB
2 mW. SOC uses the documented/configured 3S voltage estimate from 9.0 V empty
to 12.6 V full with EMA smoothing; it is not coulomb counting.

## Files and artifacts completed

New final pre-mapping files:

- `tools/rviz_heading_display.py`;
- `tools/mapping_preflight.py`;
- `tools/mapping_preflight.sh`;
- `docs/EKF_MAPPING_RUNBOOK.md`.

Battery/OLED files extended and retained:

- `src/pi_esp32_bridge/tools/battery_provider.py`;
- `src/pi_esp32_bridge/tools/oled_status.py`;
- `src/pi_esp32_bridge/config/oled_battery.yaml`.

Relevant existing/reused files:

- `start_mapping_tmux.sh` now integrates heading and automatic preflight for
  `agv-map-ekf`;
- `tools/map_quality_report.py`;
- `save_ekf_map.sh`;
- `src/pi_esp32_bridge/config/slam_tuned.yaml`;
- `src/pi_esp32_bridge/config/ekf_wheel_imu_promoted.yaml`.

Aliases/functions available:

- `agv-map-ekf`;
- `agv-preflight`.

Backups from the final hardening work use suffix
`.bak_pre_mapping_2026_10_06`. Battery backups use suffix
`.bak_ina219_2026_10_06`.

## Not completed yet

**FINAL MAP HAS NOT YET BEEN CAPTURED OR DESIGNATED.**

The current `agv-map-ekf` validation proves runtime health and TF ownership; it
does not prove real map quality. The user must manually map the real area,
save a unique map, inspect metrics and RViz appearance, then explicitly select
the final Nav2 map.

**ROBOT AUTONOMOUS NAVIGATION HAS NOT YET BEEN TESTED.**

AMCL/Nav2 runtime validation, real initial-pose convergence, costmap review,
first `NavigateToPose` execution, goal cancellation, and final navigation state
handling remain future human-in-the-loop steps. No autonomous goal has been
sent.

## Next session

1. Run `agv-map-ekf`. It performs automatic passive preflight.
2. Optionally run `agv-preflight` again; proceed only when it prints PASS.
3. Open RViz with Fixed Frame `map` and the displays listed above.
4. The user manually teleops slowly and captures the environment map following
   `docs/EKF_MAPPING_RUNBOOK.md`.
5. Run `~/robot_ws/save_ekf_map.sh`; it creates a unique map and does not
   overwrite older maps.
6. Inspect the saved map with `tools/map_quality_report.py` and visual criteria.
7. Only after a map is accepted and designated FINAL NAV2 MAP: stop mapping,
   start map_server + AMCL + Nav2, set the real initial pose, validate
   localization/costmaps while stationary, then prepare user-selected
   coordinate/RViz goals and cancellation.
8. The first autonomous goal must remain user-approved, short (about
   0.3–0.5 m), and in a clear open area.

## Do not redo

Do not redo encoder calibration, CPR/sign calibration, wheel geometry, motor
pin/direction/PWM work, BNO055 UART discovery/integration, stationary IMU
LiDAR-on/off tests, OLED installation, INA219 integration, EKF shadow tests, or
the accepted 360-degree comparison unless a new current runtime failure gives
specific evidence that one of them is invalid.

Do not create static `map -> odom` or static `odom -> base_link`, do not run
SLAM and AMCL as competing map TF owners, and do not send an automatic teleop
command or Nav2 goal.

## Mobile controller and API — 2026-10-07

The complete mobile integration is now under `mobile_app/`:

- FastAPI/rclpy backend on port 8765, with health and status available even
  when the robot stack is offline;
- server-side teleop clamp and 350 ms deadman, repeated zero on STOP, Nav2
  action client/feedback/result/cancel, `/initialpose`, ROS rate/sensor status,
  system telemetry, and the existing INA219 provider reused directly;
- live OccupancyGrid PNG cache plus saved-map YAML fallback, with the future
  designation point `maps/final_nav2_map.yaml`; the existing temporary map is
  deliberately not selected as final;
- tested top-left image/ROS bottom-left coordinate conversion, including map
  origin yaw and map-to-pixel-to-map round trips;
- Canvas web map with pan, zoom, robot pose/heading/chassis, selected marker,
  active goal marker, yaw selection, live overlay, and App Inventor JSON bridge;
- importable `mobile_app/mit_app/TOTE_AGV_Controller.aia` plus unpacked source,
  one Screen1, Vietnamese four-page HMI, TouchDown/TouchUp teleop at 150 ms,
  explicit goal confirmation, STOP/cancel, TinyDB settings, and 11 local icons;
- whitelisted mode/map-save/LiDAR endpoints return explicit `503 NOT_READY`;
  there is no arbitrary shell/exec/eval endpoint;
- mock mode provides a clearly marked sample map, pose, rates, navigation and
  battery data without creating a ROS node.

Validation results:

- Python tests: 10 passed (coordinate transforms, yaw/quaternion, clamp,
  deadman, status, battery, metadata, health and API errors);
- AIA validator: PASS, 379 unique blocks, 76 defined components, all 11
  referenced assets present, XML/JSON valid, archive CRC valid;
- systemd: `agv-mobile-api.service` active/enabled with `Restart=on-failure`;
- API: `http://tote-pi.local:8765`, hostname and LAN-IP health PASS;
- real INA219 API read PASS; a representative final-session sample was about
  12.47 V, 96.3%, -0.015 A, 0.18 W (values are live and may change);
- zero-only `/cmd_vel` validation PASS: observed linear x=0 and angular z=0;
- STOP PASS and no-active-goal cancel PASS;
- mock map PNG/meta and web-map GET PASS;
- service ROS node `/agv_mobile_api` is present, but the robot sensor stack is
  currently off: `/odom`, `/scan`, and `/imu/data_raw` publisher counts are 0;
  therefore `ros_ready=false`, mode `IDLE`, pose unavailable, and live `/map`
  unavailable are the correct current reports;
- NavigateToPose has one action client (`/agv_mobile_api`) and zero action
  servers, so the API remains `NOT_READY`; no goal was sent.

Persistent host changes made only where required:

- `/etc/systemd/system/agv-mobile-api.service` installed from the checked-in
  service file;
- Ubuntu package `python3.12-venv` (plus its pip/setuptools wheel dependencies)
  installed so the required `--system-site-packages` venv could be created;
- capped rotating logs are under `logs/mobile_api/`.

Robot movement by Codex remained **NONE**. No non-zero Twist, Nav2 goal,
initial pose, mode transition, LiDAR control, stack restart, map save, or map
overwrite was performed. Autonomous navigation live testing remains pending
the manually captured, reviewed, and explicitly designated classroom map.
