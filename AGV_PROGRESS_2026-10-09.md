# TOTE AGV progress — 2026-10-09

## Post-reboot EKF mapping validation

- Audit time: 2026-10-09 11:06–11:10 UTC.
- Post-reboot state was clean: no tmux runtime, bridge, EKF, SLAM, LiDAR, or
  static TF process was left running.
- No stale `agv-encoder-recheck` session or sensor-only bridge was present.
- `agv-mobile-api.service` was the only `/cmd_vel` publisher and was stopped
  for mapping. `agv-encoder-diag.service` was already inactive. OLED remains
  active.
- ESP32: CP2102 `0001`, `/dev/ttyUSB0`, physical path `usb-0:1:1.0`.
- SLLIDAR C1: CP2102N `c25e5748536eef11a030e5c2c169b110`,
  `/dev/ttyUSB1`, physical path `usb-0:2:1.0`.
- Started only the established `agv-map-ekf` mode. Its existing startup gate
  restarted the bridge once after the first attempt produced no `/odom`; the
  second attempt passed `/odom` and IMU gates. No manual duplicate component
  was started.

## Verified mapping architecture

- Bridge publishes `/odom` with `publish_odom_tf=false`.
- EKF publishes `/odometry/filtered` and owns `odom -> base_link` with
  `publish_tf=true`.
- `slam_toolbox` is active, consumes `/scan_filtered`, and owns `map -> odom`.
- One static transform owns `base_link -> laser`, z = 0.150 m.
- Nav2, AMCL, and map_server are OFF.
- Dynamic TF pairs are exactly `map -> odom` and `odom -> base_link`.
- Static TF pair is exactly `base_link -> laser`.

## Final passive preflight

- `/odom`: 20.035 Hz, one publisher.
- `/scan`: 10.016 Hz.
- `/scan_filtered`: 10.016 Hz.
- `/imu/data_raw`: 19.431 Hz.
- `/odometry/filtered`: 19.689 Hz, one publisher.
- `/map`: 0.505 Hz, one publisher.
- `/agv_heading_markers`: 5.001 Hz, one publisher.
- `/cmd_vel`: zero publishers while idle.
- `/tf_static`: one publisher.
- Wheel RPM: L=0.00, R=0.00.
- Raw encoder stationary spans: L=0, R=0.
- ESP32 safety reports watchdog STOP.
- Chassis outline: base_link, X +/-0.07 m, Y +/-0.13 m.
- No repeated TF, old-data, odom-pose, or encoder-discontinuity spam.
- `MAPPING PREFLIGHT: PASS`.

## Current state

- `agv-map-ekf` remains running with the established 12-window layout.
- Robot movement by Codex: NONE.
- Nonzero `/cmd_vel` by Codex: NONE.
- Manual mapping is ready; operator controls all physical movement.
- New map has not been saved yet and no map has been selected as final.
- Evidence: `logs/post_reboot_validation/20261009_110958/`.

## Heading / LiDAR / teleop diagnosis — afternoon 2026-10-09

- Initial audit found bridge and teleop stopped; `/odom` and `/imu/data_raw`
  publisher counts 0. Restored only the bridge in window 1 using its existing
  launch with publish_odom_tf=false. Existing EKF/SLAM/LiDAR/static TF not restarted.
- Passive mapping preflight PASS after recovery; raw stationary encoder spans
  0/0, wheel RPM 0/0, PWM 0/0, no new discontinuity observed.
- Installed teleop 2.4.1 publishes once per keypress, no repeat_rate/key_timeout.
  Isolated diagnostic test confirmed this; added lease-based 20 Hz keyboard helper
  with STOP on expiry/fault, without changing either watchdog or motor settings.
- Corrected agv-teleop selector to prefer existing agv-map-ekf window 10 and avoid
  nested tmux attach; startup guidance now references the safe helper.
- Added separate clean top-down mapping RViz config; old profiles unchanged.
  Markers confirmed red=local +X forward, green=local +Y left; existing marker
  publisher and chassis geometry unchanged. No sensor yaw offset was inferred.
- Physical front, labelled LiDAR front/left/right and bounded motor/yaw tests
  remain pending fresh operator safety/physical confirmation. Manual mapping is
  held at this diagnostic handoff despite passive preflight PASS.
- No physical movement or nonzero /cmd_vel by Codex. No core calibration/config
  change; no map overwrite. Report, exact backups and tests:
  `logs/diagnostics/heading_lidar_teleop_20261009/REPORT.md`.

## Forward-direction fix after current-mode operator test

- User confirmed positive teleop `i` drives toward physical nose. Recorded once
  in current EKF mapping mode: `logs/motion_tests/20261009_173059_forward_rviz_current/`.
- Positive-command windows: wheel forward +0.28434 m; EKF +0.25482 m; SLAM
  correction -0.04273 m; combined map-forward +0.21209 m. Old +pi marker made
  that same movement project -0.21209 m relative to its displayed nose.
- Full pulse plus STOP remained forward in map (+0.32772 m at +10 s). Current
  forward reversal was therefore the artificial **visual** +180° offset, not
  an odometry sign reversal or current dominant SLAM reverse correction.
- Removed that cosmetic offset from heading display; FRONT (+X)/LEFT (+Y) now
  agree with actual TF and filtered pose. Do not reapply the earlier +180° patch.
- Updated RViz display-name caption only. Restarted only marker publisher in
  pane 7.1, new PID 33794. Core processes/configuration unchanged.
- Syntax/math/live marker checks and offline same-bag reprocessing PASS. No
  motion sent by Codex, no second physical test. WSL on-screen acknowledgement
  after the zero-offset fix remains pending.
- Saved map unchanged/not promoted. Nav2 READY remains NO: explicit map approval,
  LiDAR physical alignment and EKF uncertainty warning remain unresolved. No
  covariance retune or motor/encoder/IMU/SLAM/Nav2 change was made.
- Authoritative report/diffs/backups:
  `logs/diagnostics/heading_lidar_teleop_20261009/FORWARD_RVIZ_DIRECTION_FIX.md`.
