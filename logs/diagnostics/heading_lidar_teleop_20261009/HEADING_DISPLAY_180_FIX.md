# RViz heading display 180° — source identification gate

Date: 2026-10-09. Historical status: HEADING_DISPLAY_OFFSET_APPLIED.
**SUPERSEDED:** the +180° display offset was removed after a current-mode
forward-motion recording proved it inverted the displayed direction of travel.
Current source uses offset 0. See `FORWARD_RVIZ_DIRECTION_FIX.md`; retain this
document as history, not as the current operational configuration.
The initial read-only audit below is preserved; the approved fix and final
results are recorded in the appended section.

## Confirmed evidence

- Marker publisher source: `/home/nhomtote/robot_ws/tools/rviz_heading_display.py`.
- Node: `/agv_heading_display`, PID 4304, parent pane shell PID 4076.
- Startup: `agv-map-ekf:7.1`, `python3 /home/nhomtote/robot_ws/tools/rviz_heading_display.py`
  after sourcing the existing ROS/domain/CycloneDDS/workspace environment.
- `/agv_heading_markers`: MarkerArray, one publisher, RViz subscriber present.
- Application marker `agv_heading/0`: red pose-based ARROW, yaw from map→base_link.
- Application marker `agv_heading/1`: green +Y arrow, yaw +π/2 from the same TF.
- A subscribed MarkerArray does not by itself identify the visible red arrow:
  RViz can also draw red TF axes. Remote WSL display settings cannot be inferred
  solely from the Pi profile or ROS graph.
- Operator reports Odometry display disabled and the reversed arrow remains.
  Need isolate MarkerArray versus TF before changing visualization source.

## Required source isolation

In operator's RViz, disable only the MarkerArray display whose topic is
`/agv_heading_markers`, keeping TF display unchanged. Report whether the reversed
red arrow disappears. No need to close/reopen RViz.

- Disappears: identifies application marker; then back up source, apply π only
  to visual_front (not TF +X), clearly label display offset, test four yaw cases,
  and restart only the independent marker publisher.
- Remains: application-marker offset would not fix that arrow. Check TF display
  Show Axes/Show Arrows; never rotate the real TF to correct visualization.

## Changes and tests at this gate

- Source/profile modifications: NONE. Source backup/diff/restart: NOT PERFORMED
  because display source has not been confirmed yet.
- Requested 180° unit tests: NOT RUN AGAINST A FIX; no fix has been applied.
- Preflight: NOT RUN, because `/agv_safe_keyboard` is active and `/cmd_vel` has
  one publisher; do not force an idle-only preflight during operator teleop.
- Evidence: heading_180_topic_before.txt, heading_180_message_before.yaml,
  heading_180_processes_before.txt, heading_180_map_sha256_before.txt.
- Bridge PID 8226, EKF PID 3772, SLAM PID 4236, LiDAR PID 3868 unchanged.
- No motion/goal/initial-pose command sent by Codex; no marker process stopped.
- No firmware, encoder/motor/PWM/geometry, IMU/relay, odom/EKF/SLAM, LiDAR/TF,
  map selection/Nav2/AMCL, Control Center, teleop or saved-map change.
- Rollback: no software change to roll back. Re-enable the same MarkerArray
  display after identifying the arrow source.

HEADING_DISPLAY_OFFSET_APPLIED: NO

RVIZ_VISUALLY_CONFIRMED: NO

ROBOT_FORWARD_AXIS_VERIFIED: NO — not established by this display-only task

LIDAR_ALIGNMENT_VERIFIED: NO — not tested by this task

EKF_YAW_VERIFIED: NO — not tested by this task

## Approved fix — 2026-10-09 17:00–17:04 UTC

### Confirmed source and cause

Operator explicitly confirmed the new RViz view: TF OFF, Odometry OFF,
MarkerArray ON, and red arrow still reversed relative to physical front.
This identifies the application's `agv_heading/0` red arrow, not TF axes.
The old marker directly represented TF +X; operator's observed physical front
requires a 180° **display** offset. This is not proof that real base_link +X,
IMU or navigation frames are physically correct. That distinction stays visible.

### Source change

Only runtime source modified:
`/home/nhomtote/robot_ws/tools/rviz_heading_display.py`.

- `visual_front_yaw(yaw) = atan2(sin(yaw + pi), cos(yaw + pi))`.
- Red ID 0 uses display_yaw and is labelled `FRONT (VISUAL)`.
- Green ID 1 uses display_yaw + pi/2 and is labelled `VISUAL LEFT`, not TF +Y.
- Namespace, IDs, topic, frames, geometry, scale, lifetime and rate preserved.
- Text retains original TF yaw, angle to TF +Y and raw relative delta as explicit
  RAW diagnostics. Only arrow rendering orientations get the offset.
- Visual degree labels use 0..360; tiny floating-point negative zero is formatted
  as 0°, not 360°. Initial unit test caught this formatting boundary and it was
  corrected before restarting the publisher.
- Restart resets this display's relative-zero origin, as before. It does not
  zero robot odometry, EKF orientation, or any TF transform.

Full exact diff: `heading_180_source.diff` in this directory.

Backups:

```text
/home/nhomtote/robot_ws/logs/diagnostics/heading_lidar_teleop_20261009/rviz_heading_display.py.before_180_20261009_165911
/home/nhomtote/robot_ws/logs/diagnostics/heading_lidar_teleop_20261009/HEADING_DISPLAY_180_FIX.md.before_apply_20261009_165911
```

### Minimal restart performed

Rechecked PID 4304, source command and PPID 4076 against pane 7.1. Sent SIGINT
only to that standalone Python process; waited until it exited and pane returned
to bash; then reused the same command/environment:

```bash
kill -INT 4304
# After confirming exit and pane_current_command=bash:
tmux send-keys -t agv-map-ekf:7.1 'source /home/nhomtote/robot_ws/agv_env.sh; python3 /home/nhomtote/robot_ws/tools/rviz_heading_display.py' Enter
```

New marker PID 20781, same pane/node/topic. Restart PASS. No stack restart.

### Tests and runtime evidence

- Python syntax PASS.
- Unit offset PASS: 0→180°, 90→270°, 180→0°, 270→90°.
- Raw yaw functions unchanged, visual left perpendicular, raw ±pi unwrap PASS.
- Live validation: 25 MarkerArray messages, front = RAW TF yaw +180° (within
  text rounding), left = front +90°, correct labels, frame map PASS.
- `/agv_heading_markers`: one publisher, approximately 5.000 Hz, RViz subscribed.
- `/odom`: one publisher, 20.084 Hz; `/odometry/filtered`: one, 19.879 Hz.
- IMU 19.486 Hz; raw scan 10.063 Hz; filtered scan 10.073 Hz; map 0.592 Hz
  during the short five-second passive regression sample. No topic outage.
- Core PIDs unchanged: bridge 8226, EKF 3772, SLAM 4236, LiDAR 3868; teleop
  16641 unchanged. No new bridge, EKF or SLAM process started.
- Saved map YAML/PGM SHA256 verified unchanged against pre-fix checksums.
- No idle-only preflight run: existing teleop publisher is active. Previously
  accepted MAPPING PREFLIGHT PASS remains history, not a fabricated new test.
- Evidence: heading_180_unit_tests.txt, heading_180_live_check.txt,
  heading_180_topic_after.txt, heading_180_message_after.yaml,
  heading_180_live_after/, heading_180_*_after.txt, heading_180_restart_pane.txt.

### Unchanged scope

Firmware, motor/encoder directions/CPR, PWM, wheel geometry, IMU/relay,
odom/actual yaw, EKF config, SLAM config, LiDAR driver/laser TF, all real TF,
map files/selection, Nav2/AMCL, teleop and Control Center unchanged.
No robot command or goal was sent. No ROS package code changed; no colcon rebuild
needed. RViz profile was not edited.

### Full rollback (only this display)

Run on Pi, after checking the current marker process belongs to pane 7.1:

```bash
(
cd /home/nhomtote/robot_ws
heading_pid=$(pgrep -f '^python3 /home/nhomtote/robot_ws/tools/rviz_heading_display\.py$')
[[ "$heading_pid" =~ ^[0-9]+$ ]] || { echo 'Expected exactly one marker PID'; exit 1; }
ps -p "$heading_pid" -o pid,ppid,args
kill -INT "$heading_pid"
for attempt in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$heading_pid" 2>/dev/null || break
    sleep 0.2
done
kill -0 "$heading_pid" 2>/dev/null && { echo 'Marker still running; abort'; exit 1; }
[[ "$(tmux display-message -p -t agv-map-ekf:7.1 '#{pane_current_command}')" == bash ]] || { echo 'Pane not at shell'; exit 1; }
cp -p logs/diagnostics/heading_lidar_teleop_20261009/rviz_heading_display.py.before_180_20261009_165911 tools/rviz_heading_display.py
tmux send-keys -t agv-map-ekf:7.1 'source /home/nhomtote/robot_ws/agv_env.sh; python3 /home/nhomtote/robot_ws/tools/rviz_heading_display.py' Enter
)
```

### Operator observation on WSL

No command or profile copy is required; existing RViz receives the updated
topic directly. Keep MarkerArray ON and TF/Odometry OFF for comparison. Red is
`FRONT (VISUAL)`, green `VISUAL LEFT`; raw TF yaw remains in the text.
Confirm the red arrow now matches physical front. Do not use this cosmetic
offset as proof of the real navigation coordinate convention.

HEADING_DISPLAY_OFFSET_APPLIED: YES

RVIZ_VISUALLY_CONFIRMED: PENDING_OPERATOR_OBSERVATION_AFTER_PATCH

ROBOT_FORWARD_AXIS_VERIFIED: NO — real TF +X not verified by cosmetic offset

LIDAR_ALIGNMENT_VERIFIED: NO — not re-tested/changed in this task

EKF_YAW_VERIFIED: NO — not re-tested/changed in this task
