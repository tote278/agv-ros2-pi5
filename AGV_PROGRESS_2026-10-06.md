# TOTE AGV progress — 2026-10-06

## 1. Before/audit

- `AGV_PROGRESS_2026-10-05.md` was requested but did not exist. All available `AGV_PROGRESS_*`, `AGV_MAPPING_FIX_*`, `AGV_SLAM_TUNING_*`, README/status files and current source/startup scripts were inspected.
- Pi communication is USB CP2102 at physical path `usb-0:1:1.0` (currently `/dev/ttyUSB0`). LiDAR C1 is `usb-0:2:1.0` (currently `/dev/ttyUSB1`). No active Pi GPIO UART used GPIO16/17.
- Result: **GPIO16/17 FREE for BNO055**. Wiring used: BNO TX (`SDA/TX`) to ESP32 GPIO16 RX; BNO RX (`SCL/RX`) to ESP32 GPIO17 TX; 3V3 and common ground.
- Existing RAW/FILTERED/TUNED SLAM profiles and maps were preserved. Nav2/AMCL were not active during mapping tests.

## 2. Firmware/BNO055

Changed minimally:

- `/home/nhomtote/esp32_robot/robot_config.h`: enables BNO UART on GPIO16/17 only.
- `/home/nhomtote/esp32_robot/esp32_robot.ino`: calls a non-blocking BNO state machine after the existing TEL path.
- `/home/nhomtote/esp32_robot/bno055_uart.h`: new Bosch UART driver, 115200 8N1, IMUPLUS (no magnetic heading), 20 Hz telemetry.

The old `$R1,TEL,...` order, checksum and rate were not changed. A separate `$R1,IMU,...` frame carries sequence/time, gyro, accel, diagnostic quaternion, calibration, presence/validity/age, system and transport health. The module returns CHIP_ID `0xA0` and system status 5.

The clone reports UART bus-overrun if health is polled too aggressively. The final implementation performs one 40-byte data read per 50 ms and reads calibration/system health once after initialization. Freshness remains monitored on every frame. A runtime read error retries without blocking motor/TEL; a disconnected module cannot stop the old firmware functions.

Firmware compile and upload passed. Passive serial test after warm-up: TEL 20 Hz and IMU frame 20 Hz, no corrupt/unterminated input. Motor PWM remained 0/0 throughout.

## 3. ROS IMU

- Parser extended without changing `parse_telemetry()`.
- `/imu/data_raw`: `sensor_msgs/msg/Imu`, `frame_id=imu_link`, receive-time ROS timestamp.
- Gyro converted from BNO register degrees/s to rad/s; acceleration is m/s²; diagnostic quaternion wire order is x/y/z/w.
- Orientation is deliberately marked unavailable (`orientation_covariance[0] = -1`) and is not fused.
- Conservative provisional covariance: gyro diagonal `0.0025`, acceleration diagonal `0.25`. These are configurable in `config/robot.yaml` and must be revisited after more datasets.
- No static `base_link -> imu_link` translation was invented. `config/imu_mounting.yaml` records that translation is unmeasured.

60-second stationary Test B (motor PWM 0, LiDAR ON):

- 1162 samples, 19.344 Hz mean receive rate;
- gyro Z mean `0.00016428 rad/s`;
- gyro Z std `0.00126634 rad/s`;
- gyro Z peak-to-peak `0.00763582 rad/s`;
- acceleration norm mean `10.25684 m/s²`, std `0.01824 m/s²`;
- message age mean `0.000772 s`, max `0.002348 s`;
- longest message interval `0.240 s` (clone UART transient remains a risk).

Magnetic heading is not published or fused. Test A (LiDAR OFF) and Test C (driver energized under user control) remain manual.

## 4. EKF shadow

`config/ekf_wheel_imu.yaml` fuses only wheel `twist.linear.x` and BNO `angular_velocity.z`. It uses `two_d_mode=true`, output `/odometry/filtered`, and **`publish_tf=false`**. It does not fuse magnetic yaw, orientation, roll/pitch, or acceleration.

Runtime output is 20.000 Hz and robot_localization diagnostics are OK. `/tf` pair audit showed:

- `odom -> base_link`: about 19.65 Hz, still from the original bridge;
- `map -> odom`: about 49 Hz, from slam_toolbox;
- EKF does not add transform samples (`/tf` did not double for `odom -> base_link`).

Status: **SHADOW / NOT PROMOTED**. Manual straight, 90°, 180°, 360°, and map A/B tests are required before any TF-owner change.

## 5. Mapping

Old RAW/FILTERED/TUNED files were not modified. New optional command `agv-map-imu-tuned` uses:

- existing light `/scan -> /scan_filtered` filter;
- existing `slam_tuned.yaml`;
- original bridge `/odom` and original bridge TF;
- wheel+BNO EKF as a comparison sidecar only.

Its health gates require `/odom`, `/imu/data_raw`, `/scan`, selected scan topic, both required TFs, active slam_toolbox, and a real OccupancyGrid before reporting READY. Stationary smoke test passed: `/odom 20.007 Hz`, `/scan 10.010 Hz`, `/scan_filtered 10.014 Hz`, `/imu/data_raw 19.268 Hz`, `/odometry/filtered 20.000 Hz`, `/map 0.500 Hz`. No `Failed to compute odom pose`. Nav2 and AMCL were OFF.

Save without overwriting existing maps:

```bash
~/robot_ws/save_demo_map.sh home_demo_imu_tuned
```

## 6. OLED

- Detected real SSD1306 at `/dev/i2c-1`, address `0x3C`; installed `python3-smbus`.
- `tools/oled_status.py` is independent from motor/odom/LiDAR/SLAM/Nav2 and retries slowly if the OLED disappears.
- Pages show Pi temperature/CPU/RAM, ROS rates, SLAM/Nav2/AMCL/safety/mode. Battery always shows `BAT: N/A` because no verified battery monitor exists.
- System service `/etc/systemd/system/agv-oled.service` is enabled and active. Source copy: `config/systemd/agv-oled.service`.

Commands:

```bash
systemctl status agv-oled
sudo systemctl restart agv-oled
```

## 7. Nav2 costmap and keepout

Existing conservative velocity/planner/controller settings were preserved. Costmap layers remain:

- global: StaticLayer, ObstacleLayer, InflationLayer;
- local: ObstacleLayer, InflationLayer;
- obstacle input `/scan`; inflation radius remains 0.35 m.

The temporary circular radius was replaced with the already confirmed chassis polygon, without rotating it: X ±0.07 m, Y ±0.13 m, plus existing 0.02 m padding. Total external wheel/attachment extent should still be checked physically before autonomous navigation.

Keepout is optional and disabled by default. `config/keepout_zones.yaml` has no fabricated zones. `tools/generate_keepout_mask.py` converts measured map-coordinate polygons to a same-size/same-origin mask and refuses overwrite. `tools/keepout_zone_publisher.py` publishes red `/keepout_zones` RViz outlines. `keepout_servers.launch.py` starts only the mask/info lifecycle servers. The normal Nav2 launch uses a no-op overlay by default, so existing navigation does not depend on keepout.

Example only after measured zones are entered and enabled:

```bash
python3 ~/robot_ws/src/pi_esp32_bridge/tools/generate_keepout_mask.py \
  --map ~/robot_ws/maps/totet_nav_map.yaml \
  --zones ~/robot_ws/src/pi_esp32_bridge/config/keepout_zones.yaml \
  --output-base ~/robot_ws/maps/totet_nav_map_keepout

ros2 launch pi_esp32_bridge keepout_servers.launch.py \
  mask:=/home/nhomtote/robot_ws/maps/totet_nav_map_keepout.yaml

ros2 launch pi_esp32_bridge nav2_conservative.launch.py \
  extra_params_file:=/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/nav2_keepout_optional.yaml
```

No Nav2 goal was sent.

## 8. Files and backups

Important backups:

- `/home/nhomtote/esp32_robot/robot_config.h.bak_imu_oled_2026_10_05`
- `/home/nhomtote/esp32_robot/esp32_robot.ino.bak_imu_oled_2026_10_05`
- `src/pi_esp32_bridge/pi_esp32_bridge/protocol.py.bak_imu_oled_2026_10_05`
- `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py.bak_imu_oled_2026_10_05`
- `src/pi_esp32_bridge/package.xml.bak_imu_oled_2026_10_05`
- `start_mapping_tmux.sh.bak_imu_oled_2026_10_05`
- `save_demo_map.sh.bak_imu_oled_2026_10_05`
- `/home/nhomtote/.bashrc.bak_imu_oled_2026_10_05`
- `AGV_STARTUP_STATUS.txt.bak_imu_oled_2026_10_05`
- `src/pi_esp32_bridge/config/nav2_conservative.yaml.bak_imu_oled_2026_10_06`
- `src/pi_esp32_bridge/launch/nav2_conservative.launch.py.bak_imu_oled_2026_10_06`
- `src/pi_esp32_bridge/config/robot.yaml.bak_imu_oled_2026_10_06`

Rollback firmware: restore the two firmware backups, remove/disable the BNO include (`ROBOT_ENABLE_BNO055=0`), compile and upload. Rollback ROS: restore the named backups and rebuild `pi_esp32_bridge`. Stop OLED independently with `sudo systemctl disable --now agv-oled`.

## 9. Validation and current runtime

- Arduino compile/upload: PASS.
- Python compile, shell syntax, all YAML parse: PASS.
- `colcon build --symlink-install --packages-select pi_esp32_bridge`: PASS.
- 21 protocol/odometry tests: PASS, including TEL compatibility.
- OLED service: active/enabled.
- Current tmux: `agv-map-imu-tuned`, windows 0 shell, 1 odom, 2 lidar, 3 nav2-off shell, 4 monitor, 5 TF, 6 safety, 7 chassis, 8 filter, 9 SLAM, 10 manual teleop shell, 11 EKF shadow.
- Robot remained stopped; no `/cmd_vel` or navigation goal was published by this work.

## 10. Manual tests remaining

1. Test A: motor OFF, LiDAR OFF, run IMU report for at least 60 s.
2. Test C: driver powered in a safe setup, controlled solely by the user; compare gyro and magnetic diagnostics. Magnetometer remains not recommended for EKF.
3. User-controlled 90°/180°/360° rotations and straight run comparing `/odom` vs `/odometry/filtered`.
4. User-controlled RAW/TUNED/IMU-TUNED mapping A/B; do not overwrite old maps.
5. Measure any wheel/attachment protrusion and validate footprint/inflation in RViz with the robot stopped.
6. Enter real map coordinates for keepout polygons, generate a new mask, then inspect it in RViz before any navigation goal.

Do not promote EKF TF, magnetic yaw, or keepout until those tests pass.

## 11. Passive validation continuation — 2026-10-06

The existing `agv-map-imu-tuned` session was reused without recreating it. The confirmed layout remains exactly: 0 shell, 1 odom, 2 lidar, 3 nav2, 4 monitor, 5 tf, 6 safety, 7 chassis, 8 filter, 9 slam_demo, **10 teleop**, **11 ekf_test**.

Passive health before Test B:

- publishers: `/odom=1`, `/imu/data_raw=1`, `/odometry/filtered=1`, `/map=1`, `/cmd_vel=0`;
- `/odom 20.0 Hz`, `/scan 10.0 Hz`, `/scan_filtered 10.0 Hz`, `/imu/data_raw 19.36 Hz`, `/map 0.500 Hz`;
- PWM left/right `0/0`;
- `map -> odom`, `odom -> base_link`, and `base_link -> laser` available; laser translation remains z=0.150 m;
- TF pair audit: `map -> odom` about 49.1 Hz and `odom -> base_link` about 19.7 Hz. EKF remained `publish_tf=false`; original bridge remained the only source of `odom -> base_link` samples.

An external subscriber initially received `/odometry/filtered` at exactly 10 Hz even though the EKF parameter and internal diagnostic reported 20 Hz. Only the EKF process in tmux window 11 was restarted; odom, LiDAR, SLAM, session, window indices, and configuration were not restarted or changed. External rate returned to `20.000 Hz` and remained `20.001 Hz` after Test B. Treat recurrence as a runtime issue to record, not as evidence to promote EKF.

The existing passive logger was extended (not replaced) to save timestamped CSV and TXT files and report all gyro/acceleration axes, norm, message interval, receive interval/jitter, and age. Backup: `src/pi_esp32_bridge/tools/imu_stationary_report.py.bak_validation_2026_10_06`.

Test B, robot stationary, motor PWM 0, LiDAR ON, 60 seconds:

- samples: 1163; effective rate: `19.398815 Hz`;
- gyro Z mean: `0.00021198 rad/s`;
- gyro Z std: `0.00137716 rad/s`;
- gyro Z peak-to-peak: `0.02072578 rad/s`;
- acceleration norm mean: `10.26964215 m/s²`;
- acceleration norm std: `0.02116752 m/s²`;
- message interval mean/std: `0.05154912 / 0.01768394 s`;
- message interval max: `0.20004749 s`;
- message age mean/max: `0.00093940 / 0.00249958 s`.

Compared with the prior LiDAR-ON run (gyro Z mean `0.000164`, std `0.001266 rad/s`), mean remains near zero and std increased about 8.8%, which is not a strong regression. Peak-to-peak increased and must be compared against Test A rather than interpreted alone.

Saved without overwrite:

- `logs/imu_tests/imu_stationary_lidar_on_20261006_024038.csv`
- `logs/imu_tests/imu_stationary_lidar_on_20261006_024038.txt`

Stop point reached. LiDAR was not stopped. No motion logger or motion test was started. Test A requires explicit user approval to stop the LiDAR; all motion tests remain human-in-the-loop. EKF remains **SHADOW / NOT PROMOTED**. SLAM TF source remains **original bridge odometry**, not `/odometry/filtered`.

## 12. LiDAR-OFF validation and runtime restoration — 2026-10-06

The user authorized runtime recreation with the existing `agv-map-imu-tuned` command. No firmware/configuration was rebuilt, flashed, retuned, or regenerated. The first scripted startup aborted safely because the ESP32 stream initially produced oversized unterminated input. Restarting only the bridge process in window 1 cleared the runtime serial condition. Since the script had already created the exact session and then aborted, the remaining commands from the existing startup script were resumed in their established windows without changing the layout.

Restored layout: 0 shell, 1 odom, 2 lidar, 3 nav2-off shell, 4 monitor, 5 tf, 6 safety, 7 chassis, 8 filter, 9 slam_demo, **10 teleop**, **11 ekf_test**. Files modified for runtime restart: **NONE**.

Health after restoration, before Test A:

- `/odom 20.000 Hz`, `/scan 10.018 Hz`, `/scan_filtered 10.019 Hz`;
- `/imu/data_raw 19.676 Hz`, `/odometry/filtered 20.000 Hz`, `/map 0.500 Hz`;
- `/cmd_vel` publisher count 0; PWM left/right 0/0;
- SLAM active; Nav2 and AMCL OFF; EKF `publish_tf=false`;
- TF sample rates: `map -> odom` about 49.2 Hz from slam_toolbox and `odom -> base_link` about 19.6 Hz from the original bridge. Static `base_link -> laser` remains z=0.150 m.

The exact LiDAR command was recorded before stopping:

```bash
ros2 launch sllidar_ros2 sllidar_c1_launch.py serial_port:=/dev/ttyUSB1
```

Only that process was stopped cleanly with Ctrl-C in window 2. During LiDAR OFF, `/scan` had zero publishers and `/scan_filtered` delivered no samples as expected. Core runtime remained healthy: `/odom 20.005 Hz`, `/imu/data_raw 20.047 Hz`, `/odometry/filtered 20.001 Hz`, `/cmd_vel` publisher count 0, PWM 0/0.

LiDAR-OFF stationary dataset, 60 seconds:

- samples: 1162; effective rate `19.382262 Hz`;
- gyro X mean/std: `-0.00014175 / 0.00149317 rad/s`;
- gyro Y mean/std: `-0.00006102 / 0.00171129 rad/s`;
- gyro Z mean/std: `0.00010139 / 0.00126038 rad/s`;
- gyro Z peak-to-peak: `0.00763582 rad/s`;
- acceleration X mean/std: `0.39036145 / 0.01163055 m/s²`;
- acceleration Y mean/std: `-0.24338210 / 0.01332068 m/s²`;
- acceleration Z mean/std: `10.25329604 / 0.01542050 m/s²`;
- acceleration norm mean/std: `10.26362551 / 0.01543455 m/s²`;
- message interval mean/std/min/max: `0.05159357 / 0.01837111 / 0.03979254 / 0.24002624 s`.

New logs, created without overwrite:

- `logs/imu_tests/imu_stationary_lidar_off_20261006_074604.csv`
- `logs/imu_tests/imu_stationary_lidar_off_20261006_074604.txt`

Direct OFF minus ON comparison:

| Metric | LiDAR ON | LiDAR OFF | Signed delta | Absolute delta | Percent delta |
|---|---:|---:|---:|---:|---:|
| gyro Z std (rad/s) | 0.00137716 | 0.00126038 | -0.00011678 | 0.00011678 | -8.480% |
| gyro Z p-p (rad/s) | 0.02072578 | 0.00763582 | -0.01308996 | 0.01308996 | -63.158% |
| accel norm std (m/s²) | 0.02116800 | 0.01543455 | -0.00573345 | 0.00573345 | -27.085% |
| effective rate (Hz) | 19.398800 | 19.382262 | -0.016538 | 0.016538 | -0.085% |

Classification: **SMALL LiDAR influence**. The primary EKF input, gyro Z std, changes by only about 8.5%. Peak-to-peak improved substantially with LiDAR OFF, but it is outlier-sensitive and does not override the std-based classification. Acceleration is not fused. Its norm mean is about 0.4570 m/s² (4.66%) above standard gravity, documenting scale/bias/mounting effects without rejecting the gyro for EKF use.

LiDAR was restarted only in window 2 with the exact command above. Post-restore health: `/odom 19.996 Hz`, `/scan 10.019 Hz`, `/scan_filtered 10.018 Hz`, `/imu/data_raw 19.694 Hz`, `/odometry/filtered 20.000 Hz`, `/map 0.500 Hz`; SLAM active, no continuing `Failed to compute odom pose`, Nav2/AMCL OFF, TF chain intact, PWM 0/0.

No existing motion recorder/analyzer was found. Two missing validation tools were added:

- `tools/start_motion_test.sh TEST_NAME`: foreground rosbag2 recorder for `/odom`, `/odometry/filtered`, `/imu/data_raw`, `/cmd_vel`, `/tf`, `/tf_static`; unique timestamped output; never publishes motion or starts teleop.
- `tools/analyze_motion_test.py BAG`: reports start/end/delta/path/yaw for both odometry topics, integrates gyro Z by message timestamp, and labels turn targets as `MANUAL TURN NOMINAL REFERENCE — NOT GROUND TRUTH`.

A stationary smoke bag verified both tools without robot movement: `logs/motion_tests/20261006_074850_tool_smoke_stationary/`. It recorded all available required topics, showed zero odometry displacement/yaw, and integrated gyro drift of 0.000524 rad (0.0300°) over 15.4 s. `/cmd_vel` publisher count remained zero.

Stop point reached. No teleop keys, motion test, Nav2 goal, EKF promotion, TF-owner change, costmap change, or mapping-profile change occurred. EKF remains **SHADOW / NOT PROMOTED** and SLAM continues to use the original bridge TF.

## 13. Persistent EKF startup and final-navigation preparation — 2026-10-06

### EKF startup root cause and fix

The `imu_tuned` branch created tmux window 11 early but did not send its EKF command until after the main startup process had passed the `/odom` and `/imu/data_raw` gates. A transient bridge/serial startup failure therefore left the expected window present but empty. The EKF YAML itself was not the cause and was not changed.

`tools/start_ekf_shadow.sh` now owns the sidecar startup path. It sources the established ROS/CycloneDDS environment, waits up to 120 seconds for live `/odom` (`nav_msgs/msg/Odometry`) and `/imu/data_raw` (`sensor_msgs/msg/Imu`) samples, rejects a live duplicate EKF, and then keeps `robot_localization ekf_node` in the foreground. Stale DDS node entries after a process restart are distinguished from a live local process or live `/odometry/filtered` output.

`start_mapping_tmux.sh` starts that helper immediately in the unchanged **window 11**. Consequently, a later mapping health-gate failure no longer leaves EKF unstarted. The old wheel-only `ekf_test` mode remains unchanged.

Validation:

- recovery after inputs disappeared and returned: PASS;
- controlled kill/restart of window 11 through the helper: PASS;
- exactly one `/ekf_filter_node`: PASS;
- `/odometry/filtered` type `nav_msgs/msg/Odometry`: PASS;
- `publish_tf=false`: PASS;
- original bridge remains the actual `odom -> base_link` transform source: PASS;
- `/cmd_vel` publisher count remained 0 and robot movement remained NONE.

The controlled restart initially yielded 20.0 Hz. After restoring the full SLAM runtime, `/odometry/filtered` was measured repeatedly at exactly 10.0 Hz although the live `frequency` parameter is 20.0 and both inputs are about 20 Hz. No configuration was changed to conceal this discrepancy. EKF remains **SHADOW / NOT PROMOTED** and the 10 Hz recurrence must be evaluated in the manual bags. The navigation baseline continues to use bridge `/odom` and bridge TF.

Backup: `start_mapping_tmux.sh.bak_ekf_persistent_2026_10_06`.

### Mapping runtime restored

The session name and indices remain unchanged: 0 shell, 1 odom, 2 lidar, 3 nav2-off shell, 4 monitor, 5 tf, 6 safety, 7 chassis, 8 filter, 9 slam_demo, **10 teleop**, **11 ekf_test**. Existing commands were reused to restore processes that were no longer running; no mapping profile was modified.

Stationary health after restore:

- `/odom 20.006 Hz`, `/scan 10.023 Hz`, `/scan_filtered 10.025 Hz`;
- `/imu/data_raw 19.999 Hz`, `/map 0.500 Hz`;
- slam_toolbox active; no continuing `Failed to compute odom pose`;
- `map -> odom -> base_link -> laser`, laser z=0.150 m;
- `/cmd_vel` publisher count 0; no teleop key or goal sent.

### Saved-map audit

No existing map was renamed or overwritten. Offline metrics and visual inspection show that none is ready to be designated the final navigation map:

- `totet_nav_map`: 589x550, known ratio 0.278, 2,522 occupied components, 2,296 components of at most five cells; major double walls/drift visible;
- `home_demo_baseline`: 195x186, 570 occupied components and 440 small components; severe rotational duplication visible;
- `totet_test_map`: only 102x95 with no unknown area and incomplete geometry.

Therefore `maps/final_navigation/totet_final.*` was deliberately **not** created. A new manual mapping run and quality review are required first.

### Nav2 startup corrections

The conservative Nav2 YAML, footprint, velocities, costmap layers, keepout state, and AMCL tuning were not changed. `start_nav2_tmux.sh` received only evidence-based startup corrections:

- it now refuses to start AMCL/Nav2 while any known mapping session exists, including `agv-map-imu-tuned`;
- bridge launch argument corrected from nonexistent `serial_port` to `esp32_port`;
- optional map path: `agv-nav /absolute/map.yaml` or `AGV_NAV_MAP=... agv-nav`;
- `ROS2CLI_NO_DAEMON=1` and non-attaching test mode added.

A dry run while mapping was active returned exit 2 and started no AMCL/Nav2 nodes, proving the map-to-odom ownership guard. Full localization runtime is waiting for an acceptable saved map and a user-supplied initial pose.

Backup: `start_nav2_tmux.sh.bak_final_nav_2026_10_06`.

### Goal interface

Added independent `tools/nav_goal_web.py` and `tools/start_nav_goal_web.sh`, exposed as `agv-goal-ui`. It provides:

- user-entered map X/Y/yaw (degrees);
- map click selection using YAML resolution/origin and correct PGM Y-axis inversion;
- user-triggered initial pose publication;
- `NavigateToPose` send, feedback, result and cancel-all support;
- states IDLE, NAVIGATING, SUCCEEDED, FAILED and CANCELED;
- current robot pose, localization/Nav2 readiness, remaining distance and navigation time;
- CANCEL and STOP NAV buttons. STOP NAV cancels Nav2; hard stop remains the established `agv-stop` command.

The UI is optional and does not replace RViz 2D Pose Estimate / 2D Goal Pose. Smoke testing loaded the map and served its status/map endpoints with `IDLE`, `nav2_ready=false`; no goal/cancel endpoint was invoked and no `/cmd_vel` publisher was introduced. Default URL is `http://<pi-ip>:8088`.

Backup for the alias change: `/home/nhomtote/.bashrc.bak_final_nav_2026_10_06`.

### Remaining human-in-the-loop gates

1. Record `short_straight`, `turn_90`, `turn_180`, and `turn_360` separately using the existing motion tools; Codex must not drive.
2. Manually create a clean map, save to a unique name, run `map_quality_report.py`, inspect in RViz, then explicitly designate `FINAL NAV2 MAP`.
3. Stop mapping, start `agv-nav <final-map.yaml>`, set the actual initial pose, and validate AMCL/costmaps while stationary.
4. Only after all gates pass, the user may send the first 0.3–0.5 m goal. No autonomous goal has been sent.

## 14. Manual motion validation — 2026-10-06

All robot motion in this section was performed manually by the user from tmux window 10. Codex only started/stopped passive rosbag recorders and analyzed the recorded topics. No `/cmd_vel` was published by Codex and no Nav2 goal was sent.

The first diagnostic straight bag exposed a real intermittent encoder discontinuity on the left counter. The bridge plausibility guard was therefore reduced from 1000 to 100 ticks/sample after a clean run proved normal maxima of 47/45 ticks and faulty samples were hundreds to thousands of ticks. Wheel geometry, CPR, signs, odometry equations, motor configuration and the `$R1,TEL` protocol were not changed. Backup: `src/pi_esp32_bridge/config/robot.yaml.bak_motion_validation_2026_10_06`.

The initial EKF was not consuming the IMU because `/imu/data_raw` used `imu_link` and no measured `base_link -> imu_link` translation existed. A gyro-only relay, `tools/imu_gyro_base_relay.py`, now publishes `/imu/gyro_ekf` in `base_link`; orientation and acceleration are explicitly unavailable and remain unfused. This avoids inventing an IMU translation and does not publish TF. `ekf_wheel_imu.yaml` now consumes that relay. Backups: `config/ekf_wheel_imu.yaml.bak_motion_validation_2026_10_06` and `tools/start_ekf_shadow.sh.bak_motion_validation_2026_10_06`.

Accepted motion evidence:

- straight plus turn bag `logs/motion_tests/20261006_124008_straight_then_turn90_retry`: straight segment wheel yaw `-37.400 deg`, filtered `-8.570 deg`, gyro `-8.864 deg`; turn-arc segment wheel `105.894 deg`, filtered `109.674 deg`, gyro `108.018 deg`;
- pure-turn bag `logs/motion_tests/20261006_124434_turn_90_pure_retry2`: wheel `84.296 deg`, filtered `104.538 deg`, gyro `104.545 deg`; the user overshot the nominal manual 90-degree reference;
- the closest isolated 180-degree attempt inside `logs/motion_tests/20261006_125222_turn_180_pure_retry2`: wheel `148.268 deg`, filtered `167.803 deg`, gyro `171.332 deg`; manual target undershot by about 8.7 degrees;
- clean 360-degree bag `logs/motion_tests/20261006_125546_turn_360_pure`: wheel `323.854 deg`, filtered `342.161 deg`, gyro `342.226 deg`; EKF-to-gyro difference `0.065 deg`, wheel-to-gyro difference `18.372 deg`.

For the clean 360-degree run, command transitions were zero, pure rotation, then zero; PWM was `-111/+111`; raw encoder sample deltas stayed within `[-36, 0]` left and `[-42, 0]` right with no sample over the 100-tick guard. Final PWM was 0/0.

Result: **EKF IMPROVED / CANDIDATE FOR PROMOTION** for yaw estimation. It remains **SHADOW, publish_tf=false, NOT PROMOTED** pending explicit user approval and a separate TF-owner-safe mapping mode. The original bridge still owns `odom -> base_link`, and current SLAM still uses that original TF. Reducing the teleop turn scale below the motor floor does not further reduce physical turn speed because the accepted nonzero PWM floor remains about 110; no motor/PWM policy was changed.

## 15. Experimental EKF-TF mapping mode — 2026-10-06

The user explicitly approved EKF TF promotion only in a separate experimental mode. Stable commands `agv-map-raw`, `agv-map-filtered`, `agv-map-tuned`, and `agv-map-imu-tuned` remain unchanged in ownership: bridge TF on and EKF shadow TF off.

Implemented `agv-map-ekf` / `start_mapping_tmux.sh ekf_promoted` with the same tuned scan-filter/SLAM pipeline and unchanged window layout. The bridge now has a `publish_odom_tf` parameter whose class, launch, and `robot.yaml` defaults are all `true`. Only the `ekf_promoted` branch passes `publish_odom_tf:=false`. `/odom` publication and all odometry math remain unchanged.

The separate `config/ekf_wheel_imu_promoted.yaml` is functionally identical to the validated shadow config except `publish_tf: true`. It retains `world_frame=odom`, `odom_frame=odom`, `base_link_frame=base_link`, `two_d_mode=true`, wheel `vx`, and BNO gyro `wz`; magnetometer yaw, acceleration, roll, and pitch remain unfused. `tools/start_ekf_promoted.sh` provides bounded input/type gates, duplicate-node protection, the existing gyro relay, and foreground EKF execution.

Startup was made robust after a real Pi-load failure showed the previous fixed gate could interrupt the window while it was still sourcing ROS. The shared startup now waits up to 30 seconds for `/odom` before its one allowed bridge retry and gives USB six seconds before reopening. This changes no runtime parameter and benefits all modes without changing their ownership.

Build and static validation:

- `colcon build --symlink-install --packages-select pi_esp32_bridge`: PASS;
- package tests: `21 passed`;
- Python compilation, shell syntax, and YAML parsing: PASS;
- launch default shown as `publish_odom_tf=true`;
- promoted YAML installed through the existing config glob.

Passive runtime validation for live session `agv-map-ekf`:

- `/odom 19.95 Hz`, `/scan 10.02 Hz`, `/scan_filtered 10.03 Hz`;
- `/imu/data_raw 19.16 Hz`, `/odometry/filtered 20.00 Hz`;
- `/map 0.523 Hz` using a reliable transient-local subscriber;
- bridge parameter `publish_odom_tf=False`; EKF parameter `publish_tf=True`;
- `/tf` endpoint graph contains only `slam_toolbox` and `ekf_filter_node`, not `cmd_vel_usb`;
- observed dynamic frame pairs were only `map -> odom` and `odom -> base_link`;
- `base_link -> laser` remains the sole static transform at z=0.150 m;
- `/cmd_vel` publisher count 0, PWM left/right 0/0;
- SLAM Toolbox active; Nav2 and AMCL absent;
- no continuing `Failed to compute odom pose`, extrapolation, stale-TF, or oversized-UART warnings. One scan queue drop and one invalid serial frame occurred only during startup and did not repeat.

Result: **AGV-MAP-EKF MODE READY FOR MANUAL MAPPING**. This validates software/TF ownership only; it does not yet validate real map quality and does not globally promote EKF. No robot movement or Nav2 goal was generated by Codex.

New safe map-save command: `~/robot_ws/save_ekf_map.sh`. It creates a unique UTC-stamped `maps/final_navigation/totet_ekf_test_<timestamp>.{yaml,pgm}`, requires exactly one `/map` publisher and a valid OccupancyGrid, and refuses overwrite. Rollback helper: `~/robot_ws/stop_agv_map_ekf.sh`, followed by `agv-map-imu-tuned`; it stops only the experimental tmux session without publishing `/cmd_vel`.

Backups:

- `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py.bak_ekf_promoted_2026_10_06`
- `src/pi_esp32_bridge/launch/usb_serial_bridge.launch.py.bak_ekf_promoted_2026_10_06`
- `src/pi_esp32_bridge/config/robot.yaml.bak_ekf_promoted_2026_10_06`
- `start_mapping_tmux.sh.bak_ekf_promoted_2026_10_06`
- `/home/nhomtote/.bashrc.bak_ekf_promoted_2026_10_06`
- `AGV_PROGRESS_2026-10-06.md.bak_ekf_promoted_2026_10_06`
- `AGV_STARTUP_STATUS.txt.bak_ekf_promoted_2026_10_06`

## 16. Waveshare UPS Module 3S battery telemetry — 2026-10-06

Battery-only integration reused the existing independent OLED process and
battery-provider abstraction. No ROS AGV stack component, motor, encoder,
ESP32 firmware, EKF, SLAM, Nav2, LiDAR, DDS, or mapping profile was changed or
restarted.

Confirmed hardware and live results:

- I2C bus 1 contains OLED `0x3C` and INA219 `0x41`;
- the INA219 16-bit registers are decoded MSB-first (SMBus word values are
  byte-swapped before interpretation);
- final validation bus voltage was `11.032 V`, physically plausible for the
  confirmed 3S Li-ion pack;
- voltage-derived state-of-charge estimate is approximately `56%`, using a
  configurable `9.0 V` empty and `12.6 V` full linear profile with EMA alpha
  `0.15`; this percentage is an estimate, not coulomb counting;
- the official Waveshare 32 V / 2 A example profile is used: `0.1 ohm` shunt,
  config `0x399F`, calibration `0x1000`, current LSB `0.1 mA`, and power LSB
  `2 mW`;
- final validation current was `0.132 A`, power `1.454 W`; the independent
  `V * I` cross-check differed from the power register by only about `0.002 W`;
- if the INA219 becomes unavailable or a voltage is implausible, the provider
  returns `UNAVAILABLE`, OLED stays alive, and the display falls back to
  `BAT: N/A`.

OLED pages now show a compact summary such as `BAT 11.03V 56%` and a battery
page containing voltage, estimated SOC, current, and power. Only
`agv-oled.service` was restarted; it is `active`, `enabled`, with zero failure
restarts after activation. The OLED journal confirms both `0x3C` ready and the
INA219 provider `AVAILABLE` at `0x41`.

Diagnostic command:

```bash
python3 /home/nhomtote/robot_ws/src/pi_esp32_bridge/tools/battery_provider.py \
  --bus 1 --address 0x41 --once
```

Files changed:

- `src/pi_esp32_bridge/tools/battery_provider.py`
- `src/pi_esp32_bridge/tools/oled_status.py`
- `src/pi_esp32_bridge/config/oled_battery.yaml`

Backups use suffix `.bak_ina219_2026_10_06` for the three files above and for
this progress report plus `AGV_STARTUP_STATUS.txt`.

## 17. Final EKF mapping preflight hardening — 2026-10-06

No SLAM, EKF, motor, encoder, IMU, LiDAR, OLED, INA219, Nav2, DDS, or
mapping-profile parameter was changed. `slam_tuned.yaml` was audited and kept
unchanged: its frames, `/scan_filtered`, 0.05 m resolution, travel gates, scan
buffer, scan matching, correlation search, loop closure, and transform timing
are internally consistent with the already smoke-tested profile.

Added a lightweight `tools/rviz_heading_display.py`. It reads, but never
publishes, `map -> base_link` TF and publishes `/agv_heading_markers` at 5 Hz in
the `map` frame. Markers include red `+X FWD`, green `+Y LEFT`, a center point,
and text for `YAW +X`, `TO +Y`, and continuous relative `DELTA`. Math tests for
0, +90, -90, and the 179-to--179 wrap all pass. `agv-map-ekf` starts this in a
second pane of established window 7, so all window indices remain unchanged.

Added passive `agv-preflight`, backed by `tools/mapping_preflight.sh` and
`tools/mapping_preflight.py`. It never restarts a subsystem or publishes motion.
It validates topic rates and increasing/fresh timestamps, exact TF publishers,
the three-link TF chain, SLAM lifecycle/frames/topic, absence of AMCL/Nav2,
idle `/cmd_vel`, safety/RPM/raw encoder telemetry, chassis dimensions, heading
markers, and repeated timing/encoder error logs.

Live software checks passed:

- `/odom 20.00 Hz`, `/scan 10.01 Hz`, `/scan_filtered 10.01 Hz`;
- `/imu/data_raw 19.48 Hz`, `/odometry/filtered 20.03 Hz`, `/map 0.544 Hz`;
- all relevant timestamps increased and were fresh, with no repeated old-data,
  extrapolation, or `Failed to compute odom pose` errors;
- bridge `publish_odom_tf=false`, EKF `publish_tf=true`;
- `/tf` publishers exactly `ekf_filter_node` and `slam_toolbox`; one static TF
  publisher; no TF duplicate;
- `/cmd_vel` publisher count 0; Nav2 and AMCL OFF;
- `/chassis_outline` and `/agv_heading_markers` PASS.

Current physical/runtime blockers were also detected, so the final preflight is
intentionally **FAIL** and mapping must not start yet:

- `/esp32_safety` continuously reports STOP while all ultrasonic readings are
  `-1`;
- stationary left encoder changed by 13,757 ticks during a 12-second preflight,
  right encoder span was 0;
- left RPM contained spikes up to 1504.41 RPM although `/cmd_vel` had zero
  publishers;
- window 1 contained 107 repeated left encoder-discontinuity warnings.

These are current hardware/signal conditions, not SLAM/EKF tuning defects. No
encoder parameter, CPR, sign, odometry math, motor setting, safety rule, or
firmware was changed. The user must inspect the physical left encoder
connector/signal and restore valid ultrasonic/safety input, then rerun
`agv-preflight`. Mapping is allowed only after it prints PASS.

Existing `tools/map_quality_report.py` was reused; no second analyzer was
created. The concise procedure is in `docs/EKF_MAPPING_RUNBOOK.md`. There was
no project RViz config to update; `~/.rviz2/default.rviz` was left untouched.

Backups:

- `start_mapping_tmux.sh.bak_pre_mapping_2026_10_06`
- `/home/nhomtote/.bashrc.bak_pre_mapping_2026_10_06`
- `AGV_PROGRESS_2026-10-06.md.bak_pre_mapping_2026_10_06`
- `AGV_STARTUP_STATUS.txt.bak_pre_mapping_2026_10_06`

### 2026-10-07 cold-start validation and safety semantics correction

The Pi was validated from no mapping tmux session. Running `agv-map-ekf` rebuilt
the established windows 0..11, kept window 7 as chassis plus a heading pane,
passed all original startup gates, and automatically ran the new passive
preflight before declaring readiness. Running the same command again detected
the existing session, created no duplicate nodes/windows, and automatically
ran preflight again.

Read-only firmware inspection established that `/esp32_safety=true` at idle is
the expected no-command watchdog state: when no command has been received or
the timeout expires, firmware stops both motors, sets `safetyStop=true`, and
returns. Ultrasonic `-1` does not drive this flag in the current firmware.
Preflight now correctly requires watchdog STOP while `/cmd_vel` has zero
publishers instead of misclassifying the safe idle state as an obstacle fault.
No firmware or safety behavior was modified.

The left encoder noise observed on 2026-10-06 did not recur after this fresh
startup. Two complete 12-second preflights measured encoder spans `L=0, R=0`,
RPM `L=0.00, R=0.00`, and found no encoder-discontinuity warnings. The health
gate remains in place and will fail if this intermittent condition returns.

Final accepted live preflight:

- `/odom 20.02 Hz`, `/scan 10.01 Hz`, `/scan_filtered 10.01 Hz`;
- `/imu/data_raw 19.50 Hz`, `/odometry/filtered 19.83 Hz`, `/map 0.531 Hz`;
- `/agv_heading_markers 5.00 Hz`;
- timestamps increasing/fresh on all mapping inputs and outputs;
- exact `/tf` publishers: EKF and SLAM Toolbox; bridge absent;
- observed dynamic TF pairs exactly `map -> odom` and `odom -> base_link`;
- observed static TF pair exactly `base_link -> laser`;
- one `/tf_static` publisher and laser z = 0.150 m;
- SLAM active; Nav2/AMCL OFF; `/cmd_vel` publishers 0;
- watchdog STOP active, wheel RPM zero, raw encoders stationary;
- no repeated old-data, extrapolation, odom-pose, or encoder-discontinuity
  errors;
- final result: **MAPPING PREFLIGHT PASS**.

No tuning parameter changed. No robot movement or motion command occurred.
