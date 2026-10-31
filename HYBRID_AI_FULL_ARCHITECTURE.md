# TOTET Hybrid AI — approved shadow architecture

2026-10-14. Operator approved FULL **SHADOW-ONLY** implementation and inline
execution; no further design approval gate. This is not a motion authorization.

## Boundaries

New ament_python package `src/totet_hybrid_ai`, no production package edits.
Nav2/DWB, Bridge, AMCL, TF, firmware, Web8765 and all saved models remain intact.
No training, camera, action clients, motor publishers, parameter writes,
ARM/STOP changes or production sensor startup. Standalone dashboard localhost8787.
Optional systemd template stays uninstalled/disabled. Workspace is not Git:
backup/checksum/diff replace commits/worktrees; no new repository is created.

## Flow and modules

1. `sensors.py`: bounded latest samples, header/monotonic age, publisher/type/QoS
   health, scan geometry/ranges and temporal synchronization. Raw `/scan` is
   transformed once at its timestamp into base_link; no assumed laser yaw.
   Odom must have child base_link. IMU frame is preserved, never invent mounting.
   Sonar uses read-only `/ultrasonic/status` Trigger (metres + source age/state),
   not the legacy headerless Float32 mm stream as measurement-time evidence.
2. `geometry.py`: vectorized bins/masks and footprint-relative observed risk,
   explicitly ALGORITHMIC_BASELINE, not DL or calibrated collision probability.
   Unknown beams never become CLEAR; proximity can be detected despite gaps.
3. `models.py`: versioned ONNX manifest SHA/license/schema/normalization/output
   validation; CPU thread1, bounded one-job worker process, hard deadline,
   crash/timeout isolation and explicit restart/backoff. TEST_ONLY artifacts
   work only in offline tests/benchmark, never accepted by live node.
4. `supervisor.py`: separate sensor, TF, model and overall readiness; bounded
   event/metric history. Outputs expire with their input and deadline. RL/Nav2
   disagreement only when both proposals share compatible frame/freshness.
   Missing model does not hide geometric diagnostics. Fallback discards AI
   results; it never takes over control. No physical stopping claims.
5. `node.py`: subscriptions + read-only sonar RPC, TF listener, executor timers;
   callbacks store latest input, inference is outside executor. Publishers are
   guarded by resolved-name allowlist with diagnostic/visualization types only.
6. `dashboard.py` + `web/`: GET-only observer, bounded HTTP clients/snapshot,
   responsive Vietnamese cards/charts/scan visualization, explicit source labels,
   unavailable fields remain null. No ARM/MOVE/GOAL/TRAIN controls or POST routes.
7. `tools.py`: offline reproducible benchmark, preflight/health, bounded launch
   runner, own-process stop, no broad pkill/systemd production changes.

## Interfaces

DiagnosticArray: /ai/status, /ai/sensor_health, /ai/model_health, /ai/dl/risk,
/ai/rl/proposal, /ai/supervisor, /ai/metrics. Standard typed DiagnosticStatus
and KeyValue, not JSON strings in ROS payloads. Header is output ROS time;
keys include input_stamp_sec, frame, age_sec, provenance, valid, reason and
explicit units. Proposal is diagnostics, never Twist. MarkerArray only on
/ai/visualization_marker, frame base_link, finite lifetime. Resolved publisher
name/type must match exact allowlist even when ROS remapping is requested.

Default required sensors scan+odom; optional IMU/sonar/path/costmap reported
independently. Model manifests declare additional required evidence; no fake
missing fields. Default required DL+RL for READY_SHADOW: missing models are
MODEL_BLOCKED once sensors/TF are available. Sensor absence has priority
WAITING_FOR_SENSORS. Readiness never implies robot is safe to move.

## Timing and resource budget

Sensor/TF freshness .5s, synchronization .2s, supervisor/inference5Hz, graph1Hz,
sonar RPC2Hz/deadline .3s, HTTP2Hz. These are provisional display/inference
budgets, not hard-real-time certificates. Latest-sample queues have capacity1,
history300, events100, worker input capped; CPU/RAM/temperature measured on Pi.
Costmaps retained only as bounded summaries; plans bounded/downsampled, not
interpreted as ground truth or published into Nav2.

## Model compatibility

DL schema totet.scan.v1: float32 [1,2,144], range/4m and valid mask; output
12 sector scores in [0,1], uncalibrated. No pretrained artifact verified yet.
RL schema totet.context.v1: scan ranges/mask288 + vx/wz2 + subgoalXY2 + sonar3
+ gyroZ1 =296. Units/normalization and physical frame compatibility mandatory.
Action schema totet.action.si.v1: [linear_m_s,angular_rad_s], limits
[-.08,.10]/[-.30,.30]. Equal shape alone is insufficient; mounting/goal/gyro
evidence required. No automatic conversion of an unrelated PPO checkpoint.

DROW3/DR-SPAAM are person detectors, not all-obstacle risk models; DRL-VO
requires pedestrian kinematics and subgoal. Weights/license/schema/Pi latency
must be verified before enabling an adapter. Default models BLOCKED. Existing
technical-smoke and unqualified PPO V2.2/V2.3 are not promoted.

## Verification

TDD pure adapters/policies, ONNX TEST_ONLY fixture actual inference, timeout/crash
recovery, frame/time/NaN/QoS/missing publisher, typed ROS serialization,
runtime guarded publisher-remap rejection, isolated ROS_DOMAIN_ID181 integration,
Chromium desktop/mobile offline dashboard, GET-only live WAITING observation.
Bench naive/vectorized geometry on identical fixture workload with p50/p95/p99,
CPU/RAM/temp; no navigation success/risk accuracy without ground truth.
Acceptance separates platform software readiness from DL/RL model readiness
and real navigation improvement (NOT_TESTED).

## Implementation checkpoint 2026-10-14

Software shadow platform implemented and106tests/build/browser/isolatedROS PASS.
`observations.py` now owns RLcontext296/latest ModelRunner thread plus per-tick
required-input gates; ROS never waits for inference. Inputage uses oldest required
measurement. DiagnosticStatus.level uses Jazzy octet constants, not integers.
Built-in parameter-event publisher suppressed; no rosout/parameter write services.
Provenance ROSparam defaults LIVE; offline/synthetic rejected on productiondomain7.
Resource hostCPU delta/RSS/temp measured; no blocking system process scan in callbacks.
Launch only observer; env.sh reuses existing AIwheels+systemROSdeps. Exact PIDfd
owned start/stop; service remains disabled. Live no-sensor observer verified then
stopped. DL/RL acceptedweights still BLOCKED; riskmodelquality/liveNavcomparison/
Nav2jitter underAI load and physicalavoidance NOT_TESTED. Six reports give evidence.

## Cập nhật Phase 2 — 15/10/2026 UTC+7

Số106tests và runtime/PID phía trên là snapshot Phase1. Package đã harden sau
independent audit7findings;116PASS/build/browserPASS,5modules+10regressions mới.
DL/RL pretrained vẫn BLOCKED,0acceptedartifact; production không đổi.
Xem [Phase2 audit](HYBRID_AI_PHASE2_AUDIT.md), [artifact gate](HYBRID_AI_ARTIFACT_VERIFICATION.md)
và [bàn giao/commands](HYBRID_AI_PHASE2_NEXT_STEPS.md). Dashboard8787 hiệnSTOPPED.
