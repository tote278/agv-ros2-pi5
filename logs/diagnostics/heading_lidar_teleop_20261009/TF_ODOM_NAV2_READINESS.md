# TF / odometry / Nav2 readiness — 2026-10-09

## Decision

**No real TF/odometry heading patch is justified yet. NAV2_READY: NO.**

The operator confirms FRONT (VISUAL) matches physical front, while TF/Odometry
arrows appear reversed. The visual marker explicitly applies +π to TF-derived
yaw, so its opposition to a true TF +X arrow is expected from the previous
display-only patch. This is not an independent repair or validation of physical
ROS axes. Do not rotate quaternion/TF solely to make the displays agree.

The recorded motion has internally consistent positive forward velocities and
yaw signs, but does not record an independent physical-front direction. Thus
this cannot honestly be classified as “ROS verified correct; RViz only wrong”
or as a proven motor/encoder/LiDAR mounting inversion requiring a source patch.
The operator's 180° observation remains a physical-integration warning.

## 1. Actual TF and filtered odometry

Runtime `/odometry/filtered`:

- header.frame_id = odom; child_frame_id = base_link.
- Quaternion is finite, unit norm; no display-specific quaternion inversion.
- A read-only five-second comparison found **98 timestamp-matched samples**:
  filtered pose position/quaternion equal the actual odom→base_link transform,
  component differences below 1e-9. PASS.
- Example q(x,y,z,w) = (0,0,0.5982511481,0.8013086570), odom yaw 73.4895°.
- At that stationary observation: vx ≈0 (−1e-323 numerical underflow),
  angular.z 0.00059837 rad/s. No command sent.
- Odometry display applies this pose in the odom frame. RViz then transforms
  it to map; it is not a separate orientation source to “fix” independently.

Frame identity:

- The robot's relevant body frame is **base_link**, not global map/odom axes.
- With the unchanged identity base_link→laser rotation, laser +X and base_link
  +X are parallel. Looking at a laser axis instead cannot explain a different
  body/sensor yaw in the current TF.
- Map/odom global +X need not point toward physical front. Their red axes must
  not be used as body-heading evidence.
- The Pi cannot inspect which specific TF arrow the operator selected on WSL.
  The new profile restricts the optional TF display to named base_link only.

Evidence: `TF_ODOM_live_comparison.json`.

## 2. Effective configuration and source path

Existing processes retained:

- Bridge PID 8226; launch `usb_serial_bridge.launch.py`, runtime base_frame
  base_link, odom_frame odom, publish_odom_tf=false, left_sign +1/right_sign −1.
- EKF PID 3772; actual process command references
  `src/pi_esp32_bridge/config/ekf_wheel_imu_promoted.yaml`.
- Direct live parameter reads confirm base_link_frame=base_link, odom0=/odom,
  imu0=/imu/gyro_ekf. Its command/config retain publish_tf=true.
- Source bridge integration initializes yaw zero and uses signed wheel distances
  with ordinary differential-drive integration; no fixed π heading offset found.
- IMU orientation is unavailable. Gyro relay copies the previously accepted
  aligned angular velocity into base_link; no absolute compass yaw is fused.
- Chassis is 180° symmetric: X±0.07/Y±0.13 polygon cannot identify physical front.

`TF_ODOM_runtime_bridge.yaml` records live bridge parameters. CLI EKF parameter
dump returned an empty mapping; it was **not** treated as proof that the running
EKF had no parameters. Direct get calls, actual process command and live message
frames are the evidence used instead.

No wheel geometry/CPR/sign, motor, IMU, EKF, SLAM, LiDAR or TF change.

## 3. Existing motion evidence — no repeated physical tests

Read existing MCAP bags offline; did not play them into ROS:

| Bag | Command | Relevant recorded result |
|---|---|---|
| 20261006_110629_short_straight_retry | linear.x +0.10 | wheel vx mean +0.19065; EKF vx +0.18130 m/s; wheel forward-projected steps positive, no negative steps |
| 20261006_124008_straight_then_turn90_retry | linear.x +0.10 | wheel vx +0.22680; EKF vx +0.21551 m/s; forward-projected displacement positive |
| 20261006_125546_turn_360_pure | angular.z positive | wheel wz +1.60215; EKF wz +1.74056; gyro wz +1.80764 rad/s average during command windows |

These are correlations, not new speed calibrations. Manual open-loop motion
need not equal the numeric requested velocity. Startup/transition samples are
included, explaining tiny opposite/no-motion samples.

Previously accepted total rotation remains wheel 323.854°, EKF 342.161°,
gyro 342.226°. No reinterpretation of a human nominal turn as laboratory truth.

**Missing information:** none of these bags contains camera/external tracking or
a labelled physical-nose direction. Encoder-derived vx and odometry displacement
are not independent proof of body mounting. A 180° rotation around body Z also
does not reverse gyro Z; agreement of yaw rate alone cannot establish nose +X.

Full computed evidence: `TF_ODOM_recorded_motion_evidence.txt`.

### Minimal remaining operator observation

Asked only the unresolved physical-direction question: in the mapping run just
completed, did holding `i` drive toward the confirmed nose or toward the tail?
If remembered reliably, use that observation without repeating motion tests.
Do not ask again whether the already-confirmed visual marker is correct.

If that observation is unavailable, the smallest replacement is one **operator-
controlled**, short straight movement (about 5–10 cm), supervised in a clear area,
with command/odom/gyro/TF/scan recorded and physical direction explicitly labelled.
Codex must not send motor commands. No encoder/PWM recalibration is involved.

LiDAR physical zero has not been labelled with a front/left/right target; software
scan angles and zero laser-TF yaw do not replace that physical observation.

## 4. Additional current EKF observation

Filtered pose covariance is very large and persists in live samples:

- x variance ≈3.26302e15 m²;
- y variance ≈8.45142e14 m²;
- yaw variance ≈5.79993e6 rad².

The earlier same-turn topic sample also had x≈2.49865e15, y≈7.29613e14,
yaw≈5.79991e6. This is a new numerical-state warning; a fresh output timestamp
and 20 Hz rate alone do not certify uncertainty quality. Its cause is not
established in this heading task. No covariance retuning, filter reset, or
warning suppression was applied. Do not fix it cosmetically.

The existing initial Nav mode uses original bridge TF and `/odom`, not EKF TF.
Consequently this observation is not asserted to be the cause of the RViz
180° discrepancy or of a Nav2 mode that has not been started. It is an additional
issue before any decision to rely on the current EKF for navigation.

## 5. RViz change only

Modified: `/home/nhomtote/robot_ws/config/agv_mapping_clean.rviz`.

- Map, filtered scan, Polygon and MarkerArray ON.
- TF and Odometry OFF by default.
- Optional TF diagnostic: named **base_link only**, no connecting arrows;
  excludes map/odom/laser axes to make the observed frame unambiguous.
- Marker display name explicitly says VISUAL FRONT/LEFT, display +180° offset.
- Keep 1 and covariance OFF retained; TopDownOrtho/map frame unchanged.
- Marker publisher itself is unchanged in this task: no double offset.

This cleans the view; it is **not** a real coordinate repair. No node restart
needed or performed. Operator's WSL copy does not update automatically.

Backup:
`logs/diagnostics/heading_lidar_teleop_20261009/agv_mapping_clean.rviz.before_TF_ODOM_20261009`.
Exact diff: `TF_ODOM_rviz_config.diff`. Static YAML/defaults test PASS:
`TF_ODOM_rviz_config_test.txt`. No ROS package edit/build needed.

On WSL, preserve any current local profile before copying; then:

```bash
cp -p ~/agv_mapping_clean.rviz ~/agv_mapping_clean.rviz.before_TF_ODOM_20261009
scp nhomtote@tote-pi.local:/home/nhomtote/robot_ws/config/agv_mapping_clean.rviz ~/agv_mapping_clean.rviz
rviz2 -d ~/agv_mapping_clean.rviz
```

Pi-profile rollback (no ROS restart):

```bash
cd /home/nhomtote/robot_ws
cp -p logs/diagnostics/heading_lidar_teleop_20261009/agv_mapping_clean.rviz.before_TF_ODOM_20261009 config/agv_mapping_clean.rviz
```

## 6. Saved map and Nav2 gate

Saved YAML/PGM verified present and checksum unchanged:
`maps/final_navigation/totet_ekf_20261009_163652.yaml` and `.pgm`.

- 104×97, 0.05 m/cell, origin [−2.987, −2.673, 0].
- 5,904 known cells / 10,088 = 58.525%; unknown 41.475%.
- Occupied 2,106 (20.876% total); free 3,798 (37.649% total).
- 91 occupied connected components; 71 components ≤5 cells, 141 tiny cells.
- Generated diagnostic PNG/metrics with existing tool; source map untouched.
- Visual review shows irregular/thick occupied structures and significant unknown
  regions. These may include real furniture; no metric or small preview is used
  to unilaterally accept/reject the physical environment map.
- Explicit map approval pending; selected final map helper reports **NONE**.

Only RViz changed, so no map-coordinate change was introduced. A later genuine
motion-frame or LiDAR-extrinsic repair could affect the trajectory/scan geometry
used to build this map; compatibility must then be evaluated, not assumed.
Do not rotate/rename/overwrite/promote it to conceal a frame error.

Existing Nav architecture is retained: stop SLAM before AMCL owns map→odom;
navigation bridge owns odom→base_link; one unchanged static laser edge.
Accepted ownership/encoder/PWM/heartbeat checks were not repeated.
No Nav2 startup, initial pose, goal, map selection or robot motion by Codex.

**No executable Nav2-start sequence is released as the next step yet:** physical
forward/LiDAR checks and explicit map approval remain unresolved. Existing
startup correctly refuses a final-map-less run. Preparing a command cannot
make these gates safe.

## Final state

MARKERARRAY_VISUAL_FRONT: PASS — operator confirmed

TF_PHYSICAL_FORWARD: UNVERIFIED — software transform matches pose, physical-frame cause unresolved

ODOMETRY_FORWARD: UNVERIFIED — forward math/log signs consistent; physical nose relation missing

LIDAR_PHYSICAL_ALIGNMENT: UNVERIFIED

MAP_SAVED: PASS — integrity only, not final-map approval

NAV2_READY: NO
