# TOTET AI Classroom V1 — 26/10/2026 UTC+7

Status: OFFLINE BENCHMARK COMPLETE; PPO NOT QUALIFIED; production unchanged.
User scope: classroom, tall static lidar-visible obstacles, max0.10m/s. No low/dynamic objects or extra sensors required in this experiment. Physical geometry still UNKNOWN; synthetic dimensions are not measurements.

## Frozen benchmark and result
50 unique synthetic classrooms, seeds28000..28049, independent of train0..9999,
validation10000..19999 and earlier heldout27000..27019. Square18–24m,6desks represented
by24tall legs,6chair backs,1tall partition, enclosing walls/aisles; random placement,
start heading and lateral start/Goal. All solids intersect0.15m scan. Six desks are
not a model of a measured real classroom; other densities/orientations need future
heldout datasets. Planner reference is A*, not Nav2. Same map/uncertainty/path hashes
verified for both policies in all50pairs. Speed/angular/acceleration ceilings unchanged.
Protocol committed to files before rollout, checkpoint fixed toBEST330k; no parameter
or checkpoint selection from this finaltest. If using results to design futurechanges,
reserve a NEW finaltest after validation selection; don't repeatedly optimize thisset.

| Policy | Success | Collision | Timeout | Mean executed path | Mean path deviation |
|---|---:|---:|---:|---:|---:|
| BEST PPO330k |39/50 (78%)|11/50 (22%)|0|21.298m|0.1123m|
| A* tracker NOT Nav2 |50/50 (100%)|0|0|21.118m|0.0221m|

Executed length includes early aborted trajectories; not a success-only efficiency
comparison. PPO fails frozen success>=80%, collision<=5% gate. No superiority claim,
no physical success claim. Summary: benchmark_v1/summary.json; chart rates.png.
All100traces stored, with11collision plots and actual input scans/reward/motion tails.
Every collision is analyzed in COLLISIONS.md / collision_analysis.json.

## Failure evidence
All11PPOcollisions are room boundaries, not hidden low obstacles or movingobjects.
16–19 valid actual input rays at each collision agree with wall ranges within3cm.
9occur within1m ofGoal, generally v≈.097–.10m/s;2during initial orientation correction
(seeds28002/28025, within34/35steps), localtarget behind vehicle. Seed28002 slows to
.044m/s but still contacts wall;28025 continues .10m/s with headingerror≈3.03rad.
Thus slowdown alone is not proof of safe control. PPO fails to turn/align safely in
these cases despite sensor evidence. No LiDAR-height explanation is supported here.
Tail turning-nearGoal/obstacle samples: PPO meanv.0966m/s,89.55%>.09m/s. Reference
also maintains highspeed during its successful tailturns; geometry/pathtracking and
heading matter, cannot attribute all failures to speed alone. These are correlated
last150step samples, not independent trials. All collision-60 penalties retained;
positive totalreturn is not a safety metric. Thin leg visibility can still depend on
36beam angular sampling/occlusion; no leg collision in these50 does not prove safety.

## Checkpoints preserved and export
BEST330k SHA e50e17e3c499758aa56581c3d7716e49ad71dcda0c1e81b6203757cfe0a80118.
LATEST400k SHA fdeb8016a4b0ad6848c52aed0a9b54a44d310c4e460593418615e124093fdbe7.
Both original run pointers and files retained; checkpoints_verified.json has paths.
ONNX export models/export_20261025T172435_454836Z from verifiedBEST330k; manifest in
export.json: max100input parityerror2.98e-7. Pi5 CPU1thread model-only p95.0332ms;
whole PPO.predict mean episodep95~1.645ms under benchmark load. Neither is live ROS
end-to-end latency or watchdog proof.

## Reward V2 prepared, NOT quality-trained
New environments/classroom_reward_v2.py +training/classroom_v2.py and
experiments/train_classroom_v2.sh. Explicit changed-MDP transfer: classroom training
layouts(seeds0..9999) and validation12000..12019, same85D/actions/dynamics, additional
near-finalGoal forwardmisalignment penalty. Coefficient/formula reused from previous
Level6validation-frozen DESIGN.md, not tuned using this final benchmark. Does not
claim to solve initialheading boundary cases. No invisibleobject curriculum.
Unique immutable checkpoints/classroom_reward_v2/<timestamp>/; no writes to old
checkpoints or auto/latest.json. PPO optimizer retained, hash-bound config/RNG/source,
resume starts fresh episode (not bitwise partialrollout). SIGINT/TERM saves final;
step/wall/RAM/CPU limits and shared trainerlock; plateau stops; validation-onlybest;
CSV/TensorBoard metrics. No Codex/network API in loop. No automatic start/reboot job.

TECHNICAL_SMOKE only: initial16steps, final-code16steps +actualresume16steps. Total48
sampled smoke transitions, no full128step PPO update, NO learning/improvement claim.
Initial smoke retained but sourcebinding superseded by explicitseed-validationfix.
Final lineage330000→330016→330032; paths/logs in technical_smoke_final.txt and
resume_smoke.txt. This smoke is NOT the selected BEST or a production checkpoint.

Optional operator command (finite120k additional maximum fromBEST330k,1800sec;
may stop earlier by wall/plateau; run when Pi not operating robot, PC preferred):
```bash
cd /home/nhomtote/robot_ws/totet_nav_ai_v1
./experiments/train_classroom_v2.sh
```
Stop: Ctrl+C. Resume explicit latest model path via `--resume /absolute/model.zip`
and absolute `--max-total-steps` greater than checkpoint step; maximum wall mandatory
in wrapper. View CSV/TensorBoard files in newrun/metrics. This command was NOT run
with its long default budget by Codex.

## Shadow preparation
Existing ROS2 observer reads /scan,/odometry/filtered,/plan,TF plus Nav2 reference
velocity. One String publisher /totet_nav_ai_v1/shadow_diagnostics only. Added
proposed_trajectory_map (1sec slew-limited kinematic projection) inside debug payload;
no Path publisher connected to controller, no Twist publisher/actionclient/ARM/Goal.
Invalid inputs yield no trajectory. Existing scan/odom/pose/path freshness .5sec,
coverage>=90%, output validation and post-inference100ms rejection remain.
STATUS: OFFLINE PREPARED, NOT RUN on ROS/Jazzy production. Live gate CLOSED:
benchmark fails; actual TF/scan alignment and36beam sector-vs-ray equivalence not
verified; /plan actual rate vs.5s freshness needs contract verification; elapsed
inference check cannot interrupt a hung backend, process watchdog still needed.
No independent trajectory collision-certification layer implemented. A suggestion
is not a safe path, and model-only latency does not clear these blockers.

## Verification and protection
71 projecttests PASS, syntax checks PASS; classroom50seed reachability/staticheight,
vectorizedSAT/scan numerical parity tooriginal, pairing, v2test-seed reject, shadow
invalid/noauthority/debugtrajectory tests. Actual checkpoint save/resume smokePASS.
Benchmark firstslow attempt interrupted and retained under benchmark/; vectorized
static SAT/scan verified equal and final100episodes under benchmark_v1/.
classroom_source.py is exact frozen source before harmless later seed-validationhook
for separate training subclass; final benchmark process never reloaded modifiedcode.
Originalcore/phase2/defaultreward unchanged. No production code/runtime/service,
ROSnode/motor/PIN/review/ARM/Goal changes. Eight protected fileSHAs unchanged,
production_unchanged.json. Full unrelatedMarkdown audit remainsPARTIAL/no falseEOFack.
Rollback: remove only newclassroomexperiment programs if desired; restore optional
shadow/export/debug edits from prior version. Never delete historicaldata/model files.

Final shadow exception handler also clears valid/trajectory on any error;10shadowtests rerunPASS. Existing optionaledit diff in optional_existing_edits.patch (reconstructed from inspected originalsource, not a pre-edit backup). Reverse with patch -R -p1 --dry-run first from AIprojectroot, only if files still match. No productionrollback needed.
