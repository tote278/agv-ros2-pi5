# Local auto PPO training design, authorized operator implementation
Existing canonical project reused through operator symlink. Keep phase2 model,
environment, dynamics/reward/observation/action contract; no production changes.
One local process and project flock. Fresh timestamp run and immutable snapshot
directories. Absolute lifetime step cap + per-invocation wall cap, no autostart.
Resume verifies model/config/source/sidecar SHA, restores optimizer/global RNG and
curriculum/plateau state, restarts episode/partial rollout explicitly. No bitwise
trajectory guarantee. Per-level best selected only complete validation. Independent
fixed validation seeds, >=20 unique episodes, >=80%success/<=5%collision to advance
exactlyonelevel. Never use testset for selection, no automatic reward/dynamics edits.
Default plateau score success-collision-.1timeout; ten evaluations without>=.01
improvement -> warning+controlledstop. Track reward/deviation/stuck/loss too.
PPO chunks<=128 and nearest eval/checkpoint boundary; exact totalstep cap, remaining
one step stops at rollout boundary. Wall/SIGINT/SIGTERM checked each envstep and
validationstep. Final model+optimizer always attempted; interrupted rollout may not
be optimized. Checkpoint finalflush/plot has bounded ordinary overhead afterwallcap;
SIGKILL/powerloss/nativehang cannot run signal cleanup, use last committed snapshot.
Pi:CPU1thread/nice19/onecoreaffinity; CPU virtual memory hardlimit+aggregateRSS monitor
(main+TensorBoard), no CUDA. SeparatePC deviceCUDA explicit; RSSstop only onGPU.
TensorBoard child localhost8786, no telemetry/auth controls; terminated onrunexit.
Metric/eventlog andstaticcurves persist. ShellunsetPythonpath so no ROSoverlayimport.
No network/APIclients in loop. Dependencyinstallation issetup, neverintrainingloop.
Smoke:smallboundedruns, verifyactualoptimizerresume/hash and signals, readTensorBoard
GET locally only. No robot ROSnode/action/ARM/Goal. No longtraining inCodexsession.
