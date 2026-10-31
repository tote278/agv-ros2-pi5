# TOTET AI V1 — Level6 debug & independent wide-map benchmark

25/10/2026. Production Web/RViz/Nav2/MUX/Bridge/map/limits untouched. Existing
project/symlink reused. No training, checkpoint overwrite, ARM/Goal or live shadow.
All analysis/inference/replay executes local Python; no model/API/token calls inloop.

## BEST versus LATEST, provenance
Source report: reports/auto_validation_20261025T160333_020289Z.json.
LATEST400000step model SHA:
fdeb8016a4b0ad6848c52aed0a9b54a44d310c4e460593418615e124093fdbe7.
BESTLevel6 is330000step model SHA:
e50e17e3c499758aa56581c3d7716e49ad71dcda0c1e81b6203757cfe0a80118.
Both exact paths/hashes: history.json and matched_validation.json. Latestisnotbest.
Original checkpoints, latest/best pointers and all training history preserved.

| Same validation seeds11000–11019 | Success | Collision | Timeout | Meanreward | Quality |
|---|---:|---:|---:|---:|---:|
| BEST330k |17/20|3/20|0|498.0067|0.70|
| LATEST400k |11/20|9/20|0|443.2608|0.10|

BEST evaluation rows reused from actualtraininghistory with identical policyweights
hash bound to330kmanifest. Both20rows have same seed/scenarioSHA. All9latestcollision
rows replayed exactly against400k: steps/time/pose/scenarioSHA match; lateststandalone
report lacks modelSHAheader, so this replay supplies concretebinding. BEST's3failure
rows also replayed/exactsteps+scenario match. Historical validation—notheldouttest—
selectsBESTprovisionally. Bothstillfailcollision<=5%; no Level6PASS orshadowapproval.
Levels1–5 promotionproofs preserved in history.json; no repeatqualification requested.

## All9LATEST failures — verified captured inputs and contact candidate
Everyfailure has JSONtrajectory +PNG3panels (map/zoom/inputbeams/motionrewardhistory).
See FAILURES.md, failure_analysis.json and latest_failures/trajectories/.

| Seed | Contact | Height0.15m | Inputrange-consistentbeams | v(m/s)/w(rad/s) | Goalremaining |
|---|---|---|---:|---:|---:|
|11000|room boundary|yes|17/17|.099/−.300|.75m|
|11002|room boundary|yes|18/18|.100/−.293|.75m|
|11003|room boundary|yes|18/18|.098/−.292|.74m|
|11006|lowstatic box11,zmax.08m|NO|0|.100/.024|5.25m|
|11010|lowstatic box11,zmax.08m|NO|0|.100/.024|8.42m|
|11012|lowstatic box11,zmax.08m|NO|0|.099/−.002|9.45m|
|11013|room boundary|yes|17/17|.100/−.293|.76m|
|11018|room boundary|yes|17/17|.100/−.291|.65m|
|11019|movingbox10|yes|8/8|.100/.023|11.73m|

Fiveboundaryfailures: forwardnearmaxwhileturningnearmax, terminalapproach/heading
correction rather than absenceofwallscan. At11000 localheading~−1.92rad behindbody,
rangeinputshowswall; actualpolicymaintainsv~.099, minimumtailGoaldistance~.232m.
The policy needs learned slowdown/pivot/arrival behavior; no evidence of a new
ROSframe or velocitycap failure. Limits respected but geometryunsafe.

Three lowboxes: excludedbyoriginalscan zfilter, alsoexcludedfromglobal2Dmapper.
Theseare sensor-information failures. Training cannot make a2Dplane see a0.08m
object. A learnedlayoutprior is not evidence of observability or safe3D avoidance.

One dynamicfailure11019: validinputbeams supportmovingboxrange, policycontinues
~.10m/s withlittleturn. No proof it can predict/misslessdynamicobjects fromoneinstant
scan. BESTfailures11006low/11011boundary/11019dynamic: oneeachcategory, not allblind.

Inputrayconsistency means geometricrays +actualpreviousnoisyrangeagreementwithin3cm;
notsemanticobjectidentity or claim allobservableobjects always seen. Contactevent
stores true rejected substeppose; committedodompose canstillbenonoverlapping.
No extra scan()/RNGcall in instrumentation; originalstep semantics unchanged.

## Reward analysis: evidence versus hypothesis
All9collisionepisode totalspositive(210.96–599.71) because longroute denseprogress
and once-onlywaypointreward accumulate. This alone doesNOT prove reward favors
crashing: finalcollisionpenalty−60 andclearancepenalty−.15 arepresent. Lastboundary
stepsalreadynegative (11000laststep≈−60.2704), so no claim "collisionwasrewarded".
Existingqualityscore/collisiongate correctlyrejects suchpolicies. Gamma.995 andlate
collisioncredit/turntracking maywarrantablation, but coefficientcausality unproven.
No reward/observation/action/dynamics change was made.

Versionedcandidate design:
experiments/level6_goal_alignment_v2/DESIGN.md, statusSTAGED/NOTTRAINED.
SingleproposednearfinalGoalforwardmisalignmentpenalty; explicitlychangedMDP transfer
ifimplementedlater, separatecheckpointsrequired. No newV2weights/checkpointfabricated,
no silentresume intoalteredreward. It cannotresolve lowheightblindspot.

## Independent held-out wide maps — actually executed
Protocol frozenbeforetest in benchmark_protocol.json.20newseed27000–27019,
width20–26m, samegeneratorfamily withnewwallgaps/start/Goal/noise/delay/dynamicmotion.
Thisiswithin-family generalization, notOOD/physicalproof. All60pairedepisodescomplete;
no timedoutresourcegroups. CPU1thread/nice19/onecore;600swallbudget. No training.
FullJSONtraces/plotsunderheldout_wide; metrics/CIs in heldout_metrics.json.

| Policy | Success | Collision | Timeout | Meanpath | Meanepisode | Meanp95inference |
|---|---:|---:|---:|---:|---:|---:|
| LATEST400k |11/20|9/20|0|29.365m|296.32s|1.425ms|
| BEST330k |12/20|8/20|0|29.089m|293.84s|1.349ms|
| A*reference tracker |11/20|9/20|0|27.115m|276.97s|.026ms|

BESTsuccessWilson95%~38.7–78.1%; latest~34.2–74.2%; broad/overlapping, no proven
superiority. BESTwins4pairedcasesandloses3versuslatest. Do notswitchcheckpointor
retunerewardfromtest. Referencecollisions5dynamic+4low; it is NOT Nav2 and cannot
represent DWBavoidance. BESTheldoutcollisions2boundary+4low+2dynamic; latest2boundary+
3low+4dynamic. Teststilldoesnotjustifyshadow. Rawsummary.complete=false for test
reflects validation-onlypromotionfunction, NOT incompleterollouts: actual20pairs are
complete; heldout_metrics.json clarifiescomplete=true/selection=false.

## Program changes, tests and operational commands
Added evaluation/level6_debug.py and tests/test_level6_debug.py. Originalenvironment,
model, optimizer and auto-training unchanged. Added optional scripts:
- experiments/continue_level6_best.sh: VERIFIEDBEST330k, SAME MDP/optimizer, absolute
  max450000steps /1800s, currentCPU/RAMlimits. Newrun only. **NOT EXECUTED**; provided
  as boundeddiagnosticcontinuation, not promise moredatafixessensorblindness.
- experiments/benchmark_level6_frozen.sh: repeatfrozenheldoutbenchmark toNEWtimestamp
  reportdirectory. No learning/selection orcodexcall. Don'tuseforhyperparamtuning.
ActualNav2simulationbenchmark DESIGN ONLY: NAV2_SIM_BENCHMARK_PLAN.md. Needsisolated
PC/domain181, simulatornode/motorsink andactualNavfn+DWBcomparison, notproductionlaunch.

5newtests +60related =65PASS. Actualcollisioncandidatecapture, RNG/rollout equivalence,
lowheightunobservability/dynamic/boundarylabels. Python/shellsyntaxPASS. Initialreplay
hit NumPyboolJSONserializationerror, fixedexplicitboolconversion; failedartifactskept.
FirstallpolicyreplaystoppedwithSIGINT toreusehash-boundhistoryandtargetneededfailures;
validation_replay_02partialfileskept. Fullfinaltargetedreplays/heldoutcompleted.
Savedinstrumentationsourcecopy/SHA withdatasets. No trainingartifacts overwritten.

## Readiness, preservation, next decision
ROS2shadowNOTREADY: policycollisionrateunstable, lowobjectsnotobservable, adapter
scanbin/TF/pathfreshness(.5s vs1Hz)/inferencehangwatchdogcontracts stillunverified.
Adaptermustremain diagnostic-only, nopublishTwist/cmd_vel/Goal/ARM. No prodshadowstart.
Protectedproductionhashes checked; no runtimechange/ROSrestart/physicaltrials. Maxv.10.
Allselectedcheckpoints/hashsidecarsvalid. No newtraining started. Contextaudit remains
PARTIAL (441inventory/0fullyread); onlyrelevantdocuments/source read, nofalseEOFACK.
Nextsmallstep: decideobservabilityforlowobstacles offline, implement/testsingleV2Goal
alignmentablation as separateexperiment ifchosen. Existingbaselinecontinuationscript
isoptional; do notlabelmoresteps or meanreward as Level6acceptance.
