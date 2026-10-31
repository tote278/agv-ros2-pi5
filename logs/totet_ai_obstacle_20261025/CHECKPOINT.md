# 25/10/2026 — AI obstacle research, scope superseded by NEW AI V1

Operator confirms Web/RViz and relocation work physically. Production untouched.
Read-only live baseline: READY/LOCALIZED/8 ACTIVE, IDLE; live_parameters.json,
live_baseline.json include graph/PIDs/authority and actual parameters. baseline_sha.json
protects map, BT, MUX, Web/API and Nav2 config. Read-only costmap/scan snapshot saved.

Operator later paused geometry/collision/inflation: protrusion diagonal approximately
20 mm is USER ESTIMATE, full envelope UNKNOWN. No footprint/config edited. Earlier
inflation_comparison.json is analytical reconstruction, not incident proof or Nav2
benchmark. critic_probe compiled offline but NOT executed after scope pause.
No claim of exact physical collision cause. BT source has 1 Hz replanning, no recovery;
BaseObstacle center check is not full rectangular footprint checking. Further work PAUSED.

Clones outside workspace:
- DRL_robot_navigation_ros2 main 7dfbe3aa21213613dff57b631eaedc7d8dcfb2db
- rosnav-rl ros2 18edebc54ebbf88c3542edd3ec85846fca04cb84
repositories.json hashes actual actor/critic. Actor149e0cf... restricted weights_only
strict-load PASS; exported research ONNX under totet_ai_lab/models/td3_velodyne_research.
No upstream scripts executed. TD3 code MIT; inherited weights provenance incomplete.
Rosnav README/setup MIT, package.xml BSD, actual LICENSE.md Apache2: unresolved;
no weights in clone or attached release assets. Random test-agent is not pretrained.
Foxy/Python3.8/Gazebo11 TD3 vs Jazzy/Python3.12/aarch64 integration NOT VERIFIED.
Pure CPU tensor inference/export works, not a ROS compatibility or safety claim.

Existing local PPO/CNN artifacts match manifests (existing_models_verified.json),
but are CODEX_TECHNICAL_SMOKE, not operator-trained navigation models. V2.3/A10Beta
300032 checkpoint missing locally; path requested, no new training to replace it.

Wide-map scope: new pure numeric 8m/16m layouts, TD3 direct vs reference A* subgoals,
4 paired scenarios, limits .10m/s/.30rad/s and .25/.50 acceleration. Both0/4success,
0/4collision,4/4timeout. Inference plus state preprocessing p95~4.317ms. This is a
screen with 2D sectors replacing trained3D input and rescaled actions, NOT Nav2 or
Gazebo comparison.14unit testsPASS. No new model quality acceptance or real shadow.

Latest user replaced reuse-pretrained task with TOTET Navigation AI V1 trained FROM
SCRATCH. Continue at logs/totet_nav_ai_v1_20261025/CHECKPOINT.md. Do not load these
weights into the new V1. Keep original research artifacts unchanged.
No production change/restart/ARM/Goal/sign/InitialPose; no ultrasonic re-enable.
