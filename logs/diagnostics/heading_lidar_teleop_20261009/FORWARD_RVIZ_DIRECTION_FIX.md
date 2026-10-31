# Forward / RViz direction — 2026-10-09

Latest status: **FORWARD DISPLAY FIX APPLIED AND SOFTWARE VERIFIED**.
The initial diagnosis below is preserved; completed current-mode measurement,
patch and validation follow in the final-results section.

## Physical evidence supplied by operator

Holding `i` in manual_teleop makes the real robot move toward its physical nose.
The visual-front marker currently has +π offset and was confirmed to face that
nose in a static view. The reported on-map motion looks backward relative to it.
This is accepted evidence, not dismissed as an operator mistake.

## New separation of hypotheses from recorded data

Offline analysis of existing bag
`logs/motion_tests/20261006_124008_straight_then_turn90_retry`:

- 67 pure-positive straight command messages, linear.x = +0.10 m/s.
- Raw wheel forward-projected displacement sum +0.94120 m; 81 positive steps,
  no negative steps. Mean vx +0.22680 m/s.
- Filtered forward-projected displacement sum +0.92799 m; 82 positive steps,
  no negative steps. Mean vx +0.21551 m/s.
- In the TF map chain, odometry contribution +0.94118 m; SLAM map→odom
  correction contribution **−1.48962 m**; signed map-forward projection sum
  **−0.54844 m**. Seven negative correction updates, maximum magnitude 0.26947 m.
- These sums are projections along the preceding robot heading, not an external
  measurement or a Euclidean net-distance calibration.

This shows a real historical map-frame correction opposite to wheel odometry,
not just an arrow label. It does **not** prove which sensor/mounting/SLAM cause
is present now: that bag used original bridge TF with EKF shadow. Current mode
uses EKF TF and has very large reported covariance. A repeated old bag cannot
replace a current synchronized measurement.

Separately, the visualization offset is a deterministic opposition:
v·[cos(yaw+π), sin(yaw+π)] = −v·[cos(yaw), sin(yaw)]. Positive motion along
raw +X is necessarily displayed as backward relative to the offset arrow.
Both effects must be measured independently before choosing a patch. No blind
π addition to TF/pose, no blind encoder inversion, and no marker-only masking.

Analysis evidence: `FORWARD_RVIZ_historical_projection.json`.
Read-only analyzer: `analyze_forward_direction.py`; Python syntax PASS.

## One current-mode operator-controlled sample

Passive recorder started successfully; all requested topics subscribed:

`logs/motion_tests/20261009_173059_forward_rviz_current/`

Topics: /cmd_vel, /odom, /odometry/filtered, /imu/data_raw, /tf, /tf_static,
/scan, /scan_filtered, /agv_heading_markers, /rosout.

The recorder does not publish robot commands or replay bags. Tool session ID
25813 owns only this recorder; stop it after the operator says DONE, allow MCAP
to close, then analyze the existing raw samples and correction decomposition.

Required only once, if the robot is in a clear area with supervision: operator
holds `i` just long enough to advance roughly 10–20 cm, stops using k/Space in
teleop window 10, leaves the robot stopped for at least 3 s, and reports DONE.
Do not spin, run a navigation goal, lift/move the body manually or repeat old
encoder/PWM tests. Codex sends no motion command.

## Changes / backups / restart / map impact

- Core, marker and RViz configuration changes in this stage: NONE.
- Only read-only analysis source/report/evidence added in this diagnostics folder.
- No heading, bridge, EKF, SLAM, LiDAR or teleop restart performed.
- No calibration, covariance or threshold changes.
- Saved map YAML/PGM remains untouched; no selection or final-map promotion.
- Backup/diff/rollback for a real fix: pending root-cause identification.
- No Nav2 startup, goal or initial pose. NAV2 remains blocked until direction
  is validated and map is explicitly approved.

## Interim gates (not a completed-fix claim)

PHYSICAL_FORWARD: CONFIRMED

CMD_VEL_FORWARD: PASS — keyboard/recorded command +X; current controlled sample pending

ODOM_FORWARD: UNVERIFIED — historical forward math PASS; current sample recording

EKF_FORWARD: UNVERIFIED — historical forward math PASS; current promoted-mode sample recording

RVIZ_FORWARD: UNVERIFIED — marker offset and SLAM correction effects not yet isolated in current mode

NAV2_READY: NO

## Final results after operator DONE — 2026-10-09

### Cause isolated in the current mode

Recorder was stopped cleanly via Ctrl-C; MCAP cache flushed, metadata written.
No motion was sent by Codex. The bag records the one operator-controlled test;
analysis reads it offline and never plays it into ROS.

Current-mode evidence (fresh positive-straight command windows):

| Quantity | Signed forward projection / value |
|---|---:|
| /cmd_vel linear.x | +0.10 m/s, 46 positive command samples; angular.z=0 |
| wheel /odom displacement along its raw forward | +0.284338 m |
| EKF /odometry/filtered displacement along its raw forward | +0.254816 m |
| map displacement from EKF TF motion | +0.254815 m |
| additional SLAM map→odom correction | −0.042725 m |
| combined map-forward displacement | **+0.212090 m** |
| same displacement projected along the old +π visual arrow | **−0.212090 m** |

The control windows include transition samples: tiny EKF negative steps up to
about 0.0000123 m do not change the positive translation result. No discontinuity
threshold or measurement was filtered/changed to obtain this result.

Independent full-pulse endpoint check, including stopping/coasting/filter tail:

| Frame/source | Projection along start raw heading, 3 s after last positive command | 10 s after |
|---|---:|---:|
| wheel odom | +0.351643 m | +0.351643 m |
| filtered odom | +0.374374 m | +0.374307 m |
| map→base_link | +0.327788 m | +0.327723 m |

Thus neither odom nor EKF reversed the forward translation, and SLAM did not
reverse it in this current test. The old bag's large opposing map corrections
were real historical evidence, but they are **not** the current cause.

**The display-only π offset is the identified cause of travelling backward
relative to the displayed nose:** it reverses the dot product of a forward
displacement with the arrow direction. A static comparison previously used to
approve that cosmetic offset cannot override measured motion plus the operator's
confirmed physical forward. The correct fix is removing the artificial display
offset, not inverting encoder/motor/IMU or altering real TF/quaternions.

### Minimal patch and backups

Runtime files modified:

1. `tools/rviz_heading_display.py`: display yaw now equals normalized raw TF yaw,
   **offset 0**. Red label `FRONT (+X)`, green `LEFT (+Y)`; real TF/yaw/relative
   diagnostics remain unchanged. Added positive-forward projection unit checks.
2. `config/agv_mapping_clean.rviz`: display name updated to offset 0 only.
   Map/scan/chassis/marker settings and TF/Odometry OFF defaults retained.

Source backup:
`logs/diagnostics/heading_lidar_teleop_20261009/rviz_heading_display.py.before_forward_fix_20261009_173807`.

Profile backup:
`logs/diagnostics/heading_lidar_teleop_20261009/agv_mapping_clean.rviz.before_forward_fix_20261009_173807`.

Exact diffs: `FORWARD_RVIZ_source.diff`, `FORWARD_RVIZ_profile.diff`.
Documentation is appended/annotated to make the earlier +180° decision explicitly
historical, not the current accepted setup.

### Minimal restart performed

Rechecked old marker PID 20781 / parent pane shell 4076, then:

```bash
kill -INT 20781
# Wait until this PID exited and pane 7.1 returned to bash, then:
tmux send-keys -t agv-map-ekf:7.1 'source /home/nhomtote/robot_ws/agv_env.sh; python3 /home/nhomtote/robot_ws/tools/rviz_heading_display.py' Enter
```

New marker PID **33794**. One publisher, about 5.003 Hz.
Core PIDs unchanged: bridge 8226, EKF 3772, SLAM 4236, LiDAR 3868, teleop 16641.
No full-stack restart, no extra bridge/filter/SLAM, no robot command.

### Tests after fix

- Python syntax PASS; RViz YAML/zero-offset display label PASS.
- 0/90/180/270° heading identity PASS; forward vector dot arrow = +1 for each.
- RAW yaw functions, relative unwrap and perpendicular left arrow PASS.
- **24 live MarkerArray messages**: arrow quaternion equals raw TF yaw within
  numeric text rounding; left arrow is +90°; offset-zero labels correct. PASS.
- Offline reprocessing of the same captured motion: previous −0.212090 m visual
  forward projection becomes +0.212090 m; no second physical test or ROS replay.
- Whole-motion map projection stays positive through 10 s after STOP.
- Available live outputs after restart: odom ~20.25 Hz, EKF ~20.01 Hz, IMU
  ~19.56 Hz, scan/filter ~10.08 Hz, map ~0.62 Hz in the short regression sample.
- No current warning observed in that passive sample; PWM/RPM 0/0.
- Teleop remains running and publishes zero: no idle-only preflight was run.

This is a numerical/topic-level rendering verification; operator's WSL image
after patch still needs visual acknowledgement. Do not falsely describe an
unobserved screenshot as tested. No further robot movement is required to
confirm the updated arrow on-screen.

### Separate EKF/covariance observation — not retuned

The last filtered covariance during positive commands was approximately:
x=7.62248e15 m², y=1.23216e15 m², yaw=5.79999e6 rad².
Forward translation and its sign were correct in this test; that does not make
these uncertainty values acceptable or establish their cause. No EKF reset,
fusion-mask change, covariance change, signs or thresholds were applied.

### Map / Nav2 / operator handoff

Saved `totet_ekf_20261009_163652.yaml/.pgm` checksum PASS and unchanged. The fix
only alters visualization, so it introduces no map-coordinate or sensor-
extrinsic change. The map remains an unapproved candidate, not auto-selected.

RViz WSL already receives the new marker topic directly: no close/reopen or file
copy is required for the directional fix. The optional profile copy updates only
its display-name caption. Red must now be labelled FRONT (+X), green LEFT (+Y),
and the red arrow agrees with the actual TF/filtered forward direction.

Do not send Nav2 goals yet. Map approval/selection and physical LiDAR alignment
remain pending; the current EKF uncertainty warning also remains unresolved.
The existing navigation mode uses original bridge TF, not a newly promoted EKF
nav architecture; no navigation tuning or mode selection was changed here.

### Rollback (diagnostic only: restores the known-bad +π display)

If explicitly needed, verify current marker process ownership; stop only that
process, restore these backups, and restart only pane 7.1. Restoring the source
backup reintroduces the identified forward-rendering bug, so it is not the
recommended operational state.

```bash
(
cd /home/nhomtote/robot_ws
heading_pid=$(pgrep -f '^python3 /home/nhomtote/robot_ws/tools/rviz_heading_display\.py$')
[[ "$heading_pid" =~ ^[0-9]+$ ]] || exit 1
ps -p "$heading_pid" -o pid,ppid,args
kill -INT "$heading_pid"
for attempt in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$heading_pid" 2>/dev/null || break
    sleep 0.2
done
kill -0 "$heading_pid" 2>/dev/null && exit 1
[[ "$(tmux display-message -p -t agv-map-ekf:7.1 '#{pane_current_command}')" == bash ]] || exit 1
cp -p logs/diagnostics/heading_lidar_teleop_20261009/rviz_heading_display.py.before_forward_fix_20261009_173807 tools/rviz_heading_display.py
cp -p logs/diagnostics/heading_lidar_teleop_20261009/agv_mapping_clean.rviz.before_forward_fix_20261009_173807 config/agv_mapping_clean.rviz
tmux send-keys -t agv-map-ekf:7.1 'source /home/nhomtote/robot_ws/agv_env.sh; python3 /home/nhomtote/robot_ws/tools/rviz_heading_display.py' Enter
)
```

### Final gates — forward-direction scope

PHYSICAL_FORWARD: CONFIRMED — operator, one current-mode controlled test

CMD_VEL_FORWARD: PASS

ODOM_FORWARD: PASS — positive vx/forward translation in that test

EKF_FORWARD: PASS — positive vx/forward translation; not a covariance-quality certificate

RVIZ_FORWARD: PASS — marker/TF/topic geometry and same-data projection; WSL visual acknowledgement pending

NAV2_READY: NO
