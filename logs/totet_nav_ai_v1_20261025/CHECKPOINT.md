# TOTET Navigation AI V1 — software pipeline ready, model NOT ready for robot

25/10/2026. Latest operator request authorizes new from-scratch PPO, superseding
prior pretrained-reuse and operator-only-training instructions for this task.
Project: /home/nhomtote/totet_ai_lab/totet_nav_ai_v1. Production code/config untouched.
Operator confirms prior Web/RViz/relocation physical success; keep that fact.

## Implemented
- Private venv, own copies of dependencies; no global installation or bashrc/ROS overlay.
  Initial dependency copy interrupted/incomplete; repaired13611files by size check;
  imports and pipcheck PASS. No old model weights copied into new project.
- New Gymnasium environment with six synthetic layout levels: open/static clutter/
  alternating gaps/connected rooms/long routes/moving and low obstacles.
- Differential drive, planar LiDAR36beams at0.15m, valid-mask, noise, odometry noise,
  command delay0–2steps, kinematic randomization, hard velocity/accel ceilings.
  Nominal rectangle only; protrusion ~20mm is approximate operator statement.
  Complete envelope UNKNOWN;0/1/2/3cm synthetic boundary cases are not calibration.
- Shared observation85D:36range+36valid+13local target/motion/previous/path features.
  Actor and critic each128→128Tanh, PPO Gaussian2actions. Fresh weights, no pretraining.
- Route supplied by numerical A* reference; policy learns local tracking. This is
  NOT yet live/offline Nav2 global planner integration and NOT Gazebo physics.
- Reward decomposition, once-only waypoint reward, path progress/deviation, near
  obstacle/collision/stuck/oscillation/time/distance; fixed normalization saved.
- Atomic initial/latest/best checkpoint+optimizer, SHA/config/source manifests,
  metricsJSONL/progressCSV/RNGstate, validation-only best selection, plots/export.
- Resume verifies ownV1 SHA/config/source, restores policy+optimizer; episode/rollout
  and RNG restart, not bitwise resume. Source-drift guard prevents old dynamics resume.
- Shadow core and ROS2 node prepared. Only diagnostic publisher; no Twist/Goal/ARM.
  Stale/coverage/TF/frame/NaN/timeout gates. NOT launched against production or DDS.

## Actual training / evidence
Pi5aarch64 4cores8GB, noCUDA, production workload at start. Bounded lowpriority
CPU1thread only; no long job left running. GPU not required for this smallMLP but
full training should run on separatePC. Do not call lackGPU a PPO impossibility.

1. Fresh TECHNICAL_SMOKE256steps run20261025T124101_775236Z. Real weight updates.
   Precedes finalkinematic-scale placement/sourcehash guard; preserved as historical.
2. Fresh BOUNDED_PILOT4096steps run20261025T124311_222674Z, wall26.856s.
   latest.zip and best.zip actual SB3 models incloptimizer. Initial hash62baa460...
   final67c983eb... (policytensorhash). No reused pretrained initialization.
3. Explicit128step resume test run20261025T124636_165131Z reaches4224steps,
   starts exactly from pilotfinalweights; separate output, original preserved.

Main pilot checkpoint:
/home/nhomtote/totet_ai_lab/totet_nav_ai_v1/checkpoints/20261025T124311_222674Z/latest.zip
SHA256: 94699e04f9b49b431dc99233d57412ff00af6a8a4aea49c91900c603fa37774c

Evaluation evaluation_20261025T124657_053780Z.json:12held-out episodes,2perlevel,
600steps/.2s =120s horizon, pairedscenariohashes, no training on testseeds.
PPO:0/12success,10/12collision,2/12timeout;0actionlimitviolations.
Reference path tracker NOT NAV2:5/12success,0/12collision,7/12timeout.
Many long routes cannot fit120s at.1m/s; results are screening, not convergence/
fullgeneralization. PPO clearly NOT ready. Collision rates are simulated only.
No claim RL superior to productionNav2. Full Navfn+DWB vs Navfn+PPO NOT RUN.

ONNX export20261025T124636_850685Z:paritymax4.47e-8, CPU1thread model-only
p50.03028ms/p95.05556ms. Not ROSendtoendlatency. CPUprovider explicit;
GPUdiscoverywarning and legacyexportdeprecation retained in log. Export not approved.

29unit tests PASS freshfinal (reports/tests_verified.txt), Gymcheck/all6levels,
limits/invalid/dropouts/delay/lowobstacle/randomseeds/reward, shadow stale/timeout/
SHA/no motorpublisher. Pythoncompileall and pipcheckPASS. Real shadow executor/
TF/Jazzy integration NOT VERIFIED. No pretrained or user-trained quality claim.

## Remaining engineering / blockers
- Long curriculum training and enough held-out maps/episodes; currentpilot cannot navigate.
- Actual Nav2 simulator comparison not implemented/executed; A*tracker is notNav2.
- Full3Dphysics/contact/friction and robust longpath/replanning benchmarks absent.
- Shadow accepts onlyfreshpath<=.5s; production1Hzplanner contract requires review.
- Timeout discards late inference result but cannot preempt a hung nativeONNX call;
  process isolation/watchdog design needed beforelive. Nav2 has no dependency on it.
- Geometryuncertainty does not prevent offline continuation; no request to remeasure.
- CLI is forPCtraining; don't auto-source lab into robot workspace or launchliveadapter.
No hardware/STOP/LiDAR/encoder acceptance repeated. No ARM/sign/lease/Goal/pose.

## Production check
Protected8 source/map/configSHA unchanged (production_after.json). Initial read-only
snapshot READY/LOCALIZED/8ACTIVE. Final snapshot APIalive butROSnotready/Navinactive,
noGoal/commandIDLE. Uptime at12:48UTC~21min, versus initial12:23UTC~1h19min:
boot changed during session. No agent restart/stop/launch/systemctl command issued
in AIwork. Do not assert Nav2 remainedACTIVE, infer exact rebootcause, or auto-start.
No AI source imported byproduction. Snapshot is not a physical source-switch check.

## Next / rollback
Use README exactPCcommands; continue curriculum only as offline research. Preserve
latest/best/initial manifests. No production rollback needed: none changed. Stop
only a labtraining process if operator startsone; never stopROSforAI. Removing lab
is unnecessary; no service/autostart created. Current artifacts remainavailable.
Daily contextauditPARTIAL; no false fullMarkdownEOF acknowledgements.
