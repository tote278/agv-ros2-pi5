# AGV Mapping Fix — 2026-09-29

## Scope

Restore the mapping-only ROS 2 Jazzy pipeline on the Raspberry Pi 5:

```text
/odom + /scan
map -> odom -> base_link -> laser
```

No autonomous motion, Nav2 goal, firmware flash, encoder calibration, motor
tuning, or DDS/Tailscale change was performed.

## Root cause

The direct cause of the SLAM failure was absence of `/odom` and dynamic
`odom -> base_link`, not a slam_toolbox frame-name or clock-epoch error.

Evidence from the first stationary start:

- `/scan` was healthy at about 10 Hz with `frame_id=laser`.
- `base_link -> laser` was correct at `[0, 0, 0.150]`.
- `/odom` produced no samples and `odom -> base_link` did not exist.
- `cmd_vel_usb` repeatedly logged
  `Discarding oversized unterminated UART input`.
- A passive read while the bridge was stopped showed repeating binary bytes,
  not newline-terminated R1 ASCII telemetry.
- slam_toolbox therefore filled its scan message-filter queue while waiting
  for the missing odometry transform.

After the serial device was reopened/reset and the bridge restarted, R1
telemetry recovered and `/odom` returned at about 20 Hz. The lower-level cause
of that one corrupt ESP32/USB serial state is not proven; firmware was not
changed. The mapping startup now prevents the symptom from reaching SLAM by
requiring a real `/odom` sample and retrying the bridge once before SLAM starts.
If the second health gate fails, startup stops with SLAM OFF for diagnosis.

Timestamp diagnosis after telemetry recovery:

- `/odom.header.frame_id=odom`, `child_frame_id=base_link`.
- Both odometry message and dynamic TF use the same ROS clock `now()` stamp.
- `/scan.header.frame_id=laser` and its stamp uses the same system/ROS epoch.
- tf2 lookup at an actual LaserScan timestamp succeeded for both
  `odom <- base_link` and `base_link <- laser`.
- No odometry math, CPR, signs, geometry, or timestamp code change was needed.

## Files changed

- `src/pi_esp32_bridge/config/slam_online_async.yaml`
  - retained `odom`, `map`, `base_link`, and `/scan` frames/topics
  - `map_update_interval: 2.0`
  - `minimum_travel_distance: 0.10`
  - `minimum_travel_heading: 0.10`
- `start_mapping_tmux.sh`
  - dedicated `agv-map` session
  - Nav2/AMCL/map_server remain off
  - physical USB-path discovery only
  - `/odom`, `/scan`, and TF health gates before SLAM
  - one clean bridge retry if the first `/odom` gate fails
  - absolute slam params path
  - static `base_link -> laser` z=0.15
  - raw `/scan` baseline; filter window remains off
  - teleop shell is prepared but teleop is not auto-started
- `save_demo_map.sh`
  - requires a `/map` publisher and a received OccupancyGrid
  - waits up to 20 seconds for the map sample
  - uses standard `nav2_map_server map_saver_cli`
  - refuses to overwrite an existing baseline
  - never touches `totet_nav_map.*` or `totet_test_map.*`
- `~/.bashrc`
  - one `agv-map` function
- `AGV_STARTUP_STATUS.txt`
  - mapping status appended; prior history retained

## Backups

- `src/pi_esp32_bridge/config/slam_online_async.yaml.bak_codex_mapping_2026_09_29`
- `start_mapping_tmux.sh.bak_codex_mapping_2026_09_29`
- `save_demo_map.sh.bak_codex_mapping_2026_09_29`
- `~/.bashrc.bak_codex_mapping_2026_09_29`
- `AGV_STARTUP_STATUS.txt.bak_codex_mapping_2026_09_29`

## Build

```bash
cd /home/nhomtote/robot_ws
colcon build --symlink-install
```

Result: `pi_esp32_bridge` built successfully.

## Stationary test results

- mapping nodes only; no AMCL, map_server, planner, controller, or BT navigator
- `/odom`: approximately 20.0 Hz
- `/scan`: approximately 10.01 Hz
- `/map`: valid transient-local OccupancyGrid, `92 x 119 @ 0.05 m`
- `/map` update rate after conservative tune: 0.500 Hz
- `slam_toolbox`: `active [3]`
- current run `Failed to compute odom pose`: 0
- current run `ERROR/FATAL`: 0
- one bounded queue-full drop occurred during lifecycle activation before the
  laser was registered; it did not continue
- TF: `map -> odom -> base_link -> laser`
- scan-timestamp tf2 lookup: both required transforms OK
- `/map` publisher: exactly one, `slam_toolbox`
- `/odom` publisher: exactly one, `cmd_vel_usb`
- `/cmd_vel` publisher: 0 during all stationary tests
- motor PWM: left 0, right 0
- wheel RPM: left 0.0, right 0.0
- ESP32 safety stop: true
- standard ROS map saver test succeeded to a temporary `/tmp` path

## Mapping command

After a reboot or after all other AGV tmux sessions are stopped:

```bash
agv-map
```

Equivalent direct command:

```bash
/home/nhomtote/robot_ws/start_mapping_tmux.sh
```

The startup prints:

```text
MAPPING MODE
NAV2 OFF
AMCL OFF
SLAM ON
```

For the current diagnostic session, the mapping stack is in tmux session
`agv`; window `10:teleop` is intentionally only a shell. The user may start
conservative teleop there after the stationary gate:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard \
  --ros-args -p speed:=0.10 -p turn:=0.30
```

Only the user may press motion keys. Do not use the teleop speed-increase keys.

## Save command

After the user completes a short manual mapping pass and verifies the map in
RViz:

```bash
/home/nhomtote/robot_ws/save_demo_map.sh
```

Expected output paths:

```text
/home/nhomtote/robot_ws/maps/demo_home/home_demo_baseline.yaml
/home/nhomtote/robot_ws/maps/demo_home/home_demo_baseline.pgm
```

The final baseline files are intentionally not created before the manual pass.

## Not changed

- ESP32 firmware and pin mapping
- encoder CPR, signs, calibration, or odometry integration math
- wheel radius or wheel separation
- motor behavior, 1 kHz PWM policy, or mapping PWM range
- CycloneDDS/Tailscale configuration and RMW implementation
- LiDAR frame or z=0.15 transform
- chassis dimensions/orientation and `/chassis_outline`
- Nav2 planner/controller configuration and startup script
- laser filter tuning
- existing maps

## Remaining risks and next steps

- The underlying reason for the initial corrupt serial byte stream is not yet
  proven. The startup health gate contains the failure and exposes it clearly,
  but recurring failures after its single retry require USB/power/ESP32 runtime
  diagnosis before mapping.
- The current `92 x 119` map is only a stationary acceptance map. It is not the
  requested home demo baseline.
- The user must perform a short conservative manual pass, verify that `/map`
  expands without obvious duplicate walls, then run the save script.
- After a clean baseline map is obtained, add/fuse IMU and EKF as a separate
  task; do not introduce EKF while validating this baseline.

Current handoff: **READY FOR MANUAL DEMO — YES; FINAL BASELINE SAVE — PENDING**.
