# Heading / LiDAR / RViz / teleop diagnostic — 2026-10-09

## A. Teleop: evidence and repair

At initial audit, `/cmd_vel_usb` was absent. `/odom` and `/imu/data_raw` had
zero publishers; `/cmd_vel` did not exist. Window 1 history shows bridge PID
3597 exited cleanly after Ctrl-C. Window 10 was also a shell, not an active
teleop process. Restored **only** the bridge in window 1 with its previous command:

```bash
source /home/nhomtote/robot_ws/agv_env.sh
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false
```

Current bridge PID: 8226. Existing EKF PID 3772, LiDAR PID 3868, SLAM PID
4236 and static TF PID 4015 were not restarted. No new bridge duplicates.

Input path: keyboard → `geometry_msgs/msg/Twist` → `/cmd_vel` →
CmdVelUART.cmd_vel_callback → CmdVelUSB.send_command → checksummed R1 CMD →
ESP32 command watchdog → motor PWM. Bridge subscription is Reliable/Volatile,
depth 10. The native teleop publisher also uses this compatible QoS/type unless
explicitly configured `stamped=true`. No type/QoS conflict found.

Installed `/opt/ros/jazzy/lib/python3.12/site-packages/teleop_twist_keyboard.py`
version 2.4.1 publishes once per keypress. It does **not** implement repeat_rate
or key_timeout. PTY/ROS test on `/diagnostics/keyboard_stock` proved `i` generates
exactly one positive Twist in 850 ms; `k` generates zero. Thus keyboard input
and publishing work, but a single tap cannot sustain the bridge's unchanged
500 ms watchdog. No continuous heartbeat is provided by this version.

Added `tools/safe_keyboard_teleop.py`, used via `bash tools/manual_teleop.sh`:

- 20 Hz heartbeat with fixed speed ceiling 0.10 m/s / 0.30 rad/s.
- Hold/key-repeat renews a 250 ms lease; no key expiry means STOP, not latched motion.
- `k`, Space, Ctrl-C, missing encoder telemetry, missing bridge subscriber,
  competing publisher, or a new bridge encoder-discontinuity/serial error stops.
- Initial discovery is bounded to 5 s; both encoder telemetry streams must be fresh.
- Exiting repeats zero for 1 s. No firmware/bridge/ESP32 watchdog was disabled.
- Keyboard terminals lack key-up events; initial OS repeat delay may cause the
  first tap to expire before the held key repeats. This is intentional fail-safe.
- q/w/e speed increase commands are not supported; they stop instead.

Isolated test `/diagnostics/keyboard_safe`: 19.965 Hz heartbeat, key expiry STOP,
Space STOP, competing-publisher STOP PASS. This diagnostic topic has no motor
subscriber. No nonzero `/cmd_vel` was sent, including during these tests.

`agv-teleop` previously attached the wrong session (`agv-map-imu-tuned`). It now
selects existing `agv-map-ekf:10` first, supports being called inside tmux without
nested attach, and prints the safe helper command. Startup's window 10 hint now
points to this helper; it still does **not** auto-start teleop or press a key.

Physical forward/reverse/rotation, callback→PWM under nonzero input, and observed
motor directions are **NOT TESTED**: no fresh wheels-lifted confirmation received.
Do not treat the isolated test as proof of physical motor operation.

## B. Heading and chassis

Physical front: **WAITING FOR OPERATOR CONFIRMATION**. Do not infer it from color.

Observed `/chassis_outline`: PolygonStamped, frame base_link, 5 Hz, four corners
X ±0.07 / Y ±0.13 m, z 0.01. Existing source remains unchanged.

Observed heading MarkerArray (not modified):

| Namespace / ID | Type / frame | Meaning | Geometry / color |
|---|---|---|---|
| agv_heading / 0 | ARROW / map | local +X forward | pose yaw equals map→base_link; 0.23 m long; red |
| agv_heading / 1 | ARROW / map | local +Y left | points rotate +90° from forward; 0.23 m long; green |
| agv_heading / 3 | TEXT_VIEW_FACING / map | yaw, to +Y, relative delta | z 0.36, font height 0.075 m; white |

ID 0 has empty points and pose quaternion from TF, scale 0.23/0.04/0.055.
ID 1 uses start/end points, scale 0.018/0.04/0.055, identity marker pose.
IDs are stable and lifetime is 0.4 s. Math tests for 0°, ±90°, 180°, wrap
179°→−179° PASS. The green arrow is **not** physical forward.

Stationary snapshot: raw wheel odom yaw 0° after bridge restart; EKF yaw about
11.86° (state retained because EKF was not restarted). Over 15 s, wheel yaw
delta 0°, EKF delta −0.214°. This establishes numerical pose differences,
not physical reversed heading or a motor/encoder sign defect. No zeroing or
retuning was performed. Gyro-only yaw integrates bias; map axes need not align
with walls. The missing-input interval before bridge recovery must not be
treated as a valid mapping interval.

Physical gyro sign, wheel odom yaw sign and EKF yaw direction during real rotation
still require a supervised bounded test. The current relay copies gyro from
imu_link into base_link using the previously accepted axis mounting; it is not
a measured physical orientation test in this session. Relay/EKF config unchanged.

## C. LiDAR alignment

- Current scan frame `laser`; 720 samples, angle_min ≈−180°, angle_max ≈+180°,
  positive increment ≈0.500695°; raw and filtered angular metadata agree.
- SLLIDAR runtime inverted=false, angle_compensate=true.
- Driver source `sllidar_node.cpp` publish_scan converts SDK angles using
  π−angle and reverses range ordering for the non-inverted ascending SDK scan.
  Do not assume the vendor's 0° mark equals the published ROS 0°.
- Static base_link→laser remains translation (0,0,0.15), identity rotation.
- In ROS LaserScan, polar x=r·cos(angle), y=r·sin(angle): 0° +X, +90° +Y,
  −90° −Y. Physical alignment is not proven by message metadata alone.
- Snapshot nearest ranges in ±5° sectors: 0° 0.239 m, +90° 0.3985 m,
  −90° 1.8785 m, 180° 0.85925 m. These are **unlabelled environment returns**,
  NOT measurements of a deliberately placed front/left/right target.

Measured physical front/left/right: **PENDING**. No laser yaw offset changed.
Operator must identify physical front and place a broad, detectable target
approximately 0.4–0.8 m away, first in front, then left, then right while robot
is stopped; avoid touching the rotating LiDAR. Codex can record each confirmed
position with `heading_lidar_snapshot.py` and compare changed scan returns.
Only a measured, repeatable offset warrants changing the sensor TF yaw.

## D. Clean RViz profile

New `config/agv_mapping_clean.rviz`; existing profiles untouched:

- TopDownOrtho; Fixed Frame map; light background.
- Map /map: alpha 1, map colors, Transient Local, draw behind geometry.
- /scan_filtered: Points 2 px, flat blue, no rainbow, no scan accumulation.
- Orange /chassis_outline; one short red /odometry/filtered forward arrow.
- Covariance off, Keep 1: no old wheel-odom arrows or oversized uncertainty clutter.
- Heading diagnostic and TF axes are separately toggleable, initially off.
- Grid light, initially off. No initial-pose or navigation-goal tool in this profile.

On Pi with an actual X display: `source ~/.bashrc; agv-map-rviz`.
On Ubuntu WSL (Pi cannot edit its local RViz files), copy then open using WSL's
already working ROS/DDS environment:

```bash
scp nhomtote@tote-pi.local:/home/nhomtote/robot_ws/config/agv_mapping_clean.rviz ~/agv_mapping_clean.rviz
rviz2 -d ~/agv_mapping_clean.rviz
```

YAML schema/static property inspection PASS. Pi session has no GUI display/Xvfb;
actual rendering and visibility on operator's WSL screen remain to be confirmed.
No attempt was made to manipulate the existing remote RViz process.

## E. Validation, files and rollback

Evidence: bridge_before.txt, teleop_before.txt, nodes_restored.txt,
cmd_vel_restored.txt, stationary_restored_3/{samples.jsonl,summary.json},
teleop_isolated_result.json, preflight_after_bridge_restore.txt, preflight_final.txt.
The first two snapshot attempts aborted due to Jazzy MessageInfo API differences;
their partial evidence is retained, not used as completed samples. The corrected
snapshot collects successfully. Initial stock-teleop PTY exit cleanup needed
passing raw Ctrl-C, not just SIGINT to the ros2 CLI parent; final test PASS and
all owned diagnostic processes removed. No core process was killed for these tests.

15 s stationary: raw encoders 301 samples each, L span 0, R span 0; RPM 0/0,
PWM 0/0, safety true, no warnings observed. Rates: odom 20.008, IMU 19.253,
EKF 19.944, raw scan 10.026, filtered scan 10.025, map 0.521 Hz.

TF observed pairs: map→odom, odom→base_link, base_link→laser only. Graph and
runtime parameters confirm bridge has no /tf publisher, publish_odom_tf=false;
EKF publish_tf=true; SLAM is sole node eligible for map→odom; static publisher
count 1. SLAM has two /tf publisher endpoints inside the same node; this is not
a second bridge or a second map owner. Jazzy MessageInfo here omits publisher_gid,
so the snapshot honestly records GID_UNAVAILABLE instead of inventing per-packet
authority. No duplicate TF node/pair was observed; full existing preflight PASS.
Nav2/AMCL/map_server OFF. /cmd_vel publishers 0, one bridge subscription.

Modified existing files:

- `start_mapping_tmux.sh`: window 10 guidance only; no stack configuration changes.
- `/home/nhomtote/.bashrc`: corrected teleop session selector, new RViz helper.
- `AGV_PROGRESS_2026-10-09.md`: factual append only.

New tools/profile: safe_keyboard_teleop.py, manual_teleop.sh,
heading_lidar_snapshot.py, agv_mapping_clean.rviz; diagnostic test/report/evidence.

Exact backups (relative to this report directory):

- `start_mapping_tmux.sh.before_20261009_161005`
- `bashrc.before_20261009_161005`
- `AGV_PROGRESS_2026-10-09.md.before_heading`
- `default.rviz.reference_20261009_161005` is reference only; original not edited.

Rollback: with teleop stopped, restore the two modified startup/shell files from
their backups after reviewing startup.diff/bashrc.diff for later user changes;
source ~/.bashrc. Old RViz config is still available untouched. No firmware flash,
package rebuild, EKF/SLAM reset, or map overwrite required. No ROS package code
changed; colcon rebuild not needed. Python syntax, shell syntax, YAML parse,
heading math and isolated teleop integration tests PASS.

No physical motor test, actual initial pose, Nav2 goal, or physical movement by
Codex. No CPR/sign/PWM/geometry/IMU/EKF/SLAM/Nav2/DDS/laser TF changes.

## Gate at handoff

TELEOP_WORKING: NO — software isolated PASS; physical motor test pending

ROBOT_FORWARD_AXIS_VERIFIED: NO — physical-front confirmation pending

LIDAR_ALIGNMENT_VERIFIED: NO — labelled front/left/right target test pending

EKF_YAW_VERIFIED: NO — new physical rotation/sign check pending

RVIZ_MAPPING_VIEW_READY: YES — new profile ready; WSL visual check pending

MAPPING_PREFLIGHT: PASS — see preflight_final.txt for final run

READY_FOR_MANUAL_MAPPING: NO — physical orientation/alignment checks still pending
