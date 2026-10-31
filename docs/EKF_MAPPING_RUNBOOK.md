# TOTE AGV — EKF mapping runbook

## Start and check

1. Place the robot stationary in a clear starting area.
2. Run `agv-map-ekf`.
3. Wait for the startup health gates to finish, then run `agv-preflight`.
4. Do not teleop unless the final line is `MAPPING PREFLIGHT: PASS`.

At idle, `/esp32_safety=STOP` is expected: current firmware uses this flag for
the no-command watchdog and holds motor PWM at zero. Ultrasonic `-1` is not an
obstacle decision in this firmware. If preflight reports nonzero wheel RPM or
raw encoder changes while stationary, do not map. Inspect the physical encoder
connector/signal wiring first; do not hide the fault by changing CPR, signs,
wheel geometry, or the odometry guard.

The experimental ownership in this mode is intentionally:

- SLAM Toolbox: `map -> odom`;
- EKF: `odom -> base_link`;
- static publisher: `base_link -> laser`, z = 0.15 m;
- bridge: `/odom` topic only, no odom TF;
- Nav2 and AMCL: OFF.

## RViz on Ubuntu/WSL

Use Fixed Frame `map`, then add:

- Map: `/map`;
- LaserScan: `/scan_filtered`;
- Polygon: `/chassis_outline`;
- MarkerArray: `/agv_heading_markers`;
- TF;
- Odometry: `/odometry/filtered`, Keep 1–10.

The red `+X FWD` arrow is the physical front of the robot. The green
`+Y LEFT` arrow points left. `YAW +X` is normalized to -180..180 degrees;
`DELTA` is continuous relative yaw since the heading publisher started.

## Manual mapping

Only the user operates teleop. Start conservatively around:

- linear speed: `0.10 m/s`;
- angular speed: `0.30 rad/s`.

Drive slowly. Avoid repeated fast spins in place. Prefer turns with a radius
when space allows. Map the perimeter, then aisles/branches. Revisit already
scanned geometry to create overlap and close loops, and finish near the start.
Avoid wheel slip, lifting, impacts, strong vibration, and driving so close to a
wall that the LiDAR loses useful geometry. A short pause near distinctive,
stable geometry can help visual inspection, but is not an automatic command.

## Save and assess

Save a unique map without overwriting older maps:

```bash
~/robot_ws/save_ekf_map.sh
```

Then run the existing analyzer on the new YAML:

```bash
python3 ~/robot_ws/tools/map_quality_report.py MAP.yaml \
  --debug-dir ~/robot_ws/maps/final_navigation/metrics
```

Review metrics together with the RViz image. Check wall continuity, double
walls, wall thickness, duplicated structures, yaw drift, loop-closure
alignment, occupied components, tiny components, known area, and bounding box.
Do not accept or reject a map from speckle count alone.

No Nav2 goal or autonomous movement belongs in this mapping procedure.
