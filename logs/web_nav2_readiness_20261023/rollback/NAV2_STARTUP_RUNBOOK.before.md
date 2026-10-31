# TOTE AGV Nav2 startup (after the new map is accepted)

The final map is deliberately not selected automatically when it is saved.

## Select and verify the accepted map

```bash
agv-set-map /home/nhomtote/robot_ws/maps/final_navigation/NEW_MAP.yaml
agv-map-selected
```

The selector validates both the YAML and its referenced image. `agv-nav` refuses
to start if no valid map is selected.

## Start localization/navigation

```bash
agv-nav
agv-nav-preflight
```

Before an initial pose, a healthy result is
`NAV PREFLIGHT: READY_FOR_INITIAL_POSE`. This is not a localization failure.

On the Ubuntu/WSL desktop, open the dedicated RViz config:

```bash
rviz2 -d ~/robot_ws/config/agv_nav.rviz
```

1. Confirm Fixed Frame is `map`, `/map` and `/scan` are visible.
2. Choose **2D Pose Estimate**.
3. Click the robot's real map position and drag the arrow along physical +X
   (the front of the robot).
4. Wait for the scan/particle cloud to align with map walls.
5. Run `agv-nav-preflight` again, then `agv-goal-ready`.

Only `READY FOR FIRST GOAL: YES` permits a future user-approved goal. The first
goal should be 0.3-0.5 m away in a clear open area. No startup or readiness tool
sends a pose, goal, or velocity command.

Navigation TF ownership is intentionally:

- AMCL: `map -> odom`
- original ESP32 bridge: `odom -> base_link`
- static publisher: `base_link -> laser` at z=0.15 m

SLAM and the EKF TF publisher are off in navigation mode.
