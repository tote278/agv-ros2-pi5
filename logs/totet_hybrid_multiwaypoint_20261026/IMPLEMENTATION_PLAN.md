# Hybrid + mission staging implementation plan

Goal: sequential NavigateToPose missions via existing handler; passive PPO observer.
Spec: operator detailed request, no deployment approval requested in this phase.
Architecture: independent mission queue in existing API process, shared command lock,
existing signed authorization/STOP/ARM/goal handler; browser never advances queue.
ComputePathToPose start support added only to copied bridge. No ROS core changes.

- [ ] Freeze source hashes and interfaces; no Git init or symlink edits.
- [ ] RED tests for sequencing, action identity, home binding, pause/reboot, invalid authority.
- [ ] Engine + existing-handler adapter + planner-only whole-route preview and history.
- [ ] Web panel in copied existing UI, numbered markers, edit/reorder and once-confirm.
- [ ] RED/GREEN shadow contracts: transform scan endpoints into trained ray bins,
      age/coverage, 85D parity, dynamics/footprint costmap check, inference process timeout.
- [ ] Offline HTTP/JS tests on actual copied handlers with ROS/actions/authority mocked.
- [ ] Patch replay equality, syntax, untouched production hashes, docs/rollback; STAGED.

Review focus: STOP during slow planning; late result from another generation;
manual relocation invalidates mission; RETURN POSITION not silently forcing home yaw;
preview expiry/owner change and duplicate start request. Tests pin each behavior.

Alternatives: existing experimental sequence lacks UUID/result binding; FollowWaypoints
would add an action client and runtime assumptions. Choose per-leg existing NavToPose.
Return yaw-free Nav2 execution is not claimed: send arrival heading for POSITION,
ignore final yaw in acceptance; POSE separately checks proposed15deg and reports failure
if actual estimator outside it, despite native checker yaw tolerance0.70rad.
