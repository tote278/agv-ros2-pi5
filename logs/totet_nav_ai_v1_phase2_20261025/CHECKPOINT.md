# TOTET Navigation AI V1 Phase2 — bounded continuation complete, navigation quality NOT achieved

25/10/2026. Alias `/home/nhomtote/robot_ws/totet_nav_ai_v1` is symlink to
`/home/nhomtote/totet_ai_lab/totet_nav_ai_v1`. Used existing canonical project;
no move/delete/recreate. Added COLCON_IGNORE. No production build/runtime changes.

## Read/source and parent integrity
Inspected original README/config/environment/world/observation/model/train/eval/
export/plot/adapter/tests,25Octcheckpoint, both manifests, training/evaluationmetrics.
Protected original core files retained. Original4096step SHA matches user value:
94699e04f9b49b431dc99233d57412ff00af6a8a4aea49c91900c603fa37774c.
Selected latest verified4224step continuation, not selected by testscore:
af7d50a9d5bba26b687534d2a981f9ec8bf615c624280f1cac8de2a25d543ba4.
Its parent/initialweights match4096final, optimizer state exists and is restored.
Newrun manifests retain fullparentSHA, sourceSHA, configSHA, initialpolicyhash.
No network randominit, no pretrained external weights, no optimizerreset.

## Diagnosis with evidence
`diagnosis.json`:
- Training horizon was1800, validation128, evaluation600: these are DISTINCT.
- Validation128 allows2.56m withoutturning, inadequate for many3m+routes.
- OriginalLevel5/6 routes31.18–51.64m require1559–2583steps atMAX.10m/s,
  so600step120s evaluation cannot finish them. Even1800training budget insufficient
  for some longroutes. No increase of velocity is an acceptable fix.
- Pilot logged8completedtrain episodes, all8collisions/0success. Thus underexposure
  and failure to learn tracking remain; horizonalone cannot explain collisions.
- Example failedwandering episode progress+40.95, pathdeviation−249.17. This shows
  penaltydominance on a badtrajectory, not proof that coefficient is intrinsicallywrong.
- a0=0 maps .05m/s and a1=0 maps0turn: nearzeroinitialmeans are not stationary,
  so a randomheading policy must learn turn/slow controls. Mapping is consistent
  withcheckpoint; no silent remap/speedhack. Newtests verify robotframeheading,
  waypointadvancement and old/newLevel1observation/dynamics/reward equivalence.
- LiDAR invalidmask remainsUNKNOWN, no sonar. Shadow scanbin-vs-simray andfreshness
  contracts still need review; not mistaken for a proved trainingbug.

## Changes and explicit compatibility boundary
New `environments/phase2.py`, `training/phase2.py`,
`evaluation/phase2_compare.py`, `evaluation/phase2_validate.py`,
`experiments/diagnose_phase2.py`, `tests/test_phase2.py`, COLCON_IGNORE, READMEappend.
Oldsource/checkpoints/reports preserved; nooriginal reward/dynamics/modeledit.

Routebudget=path/.06+sumheadingchanges/.15+10seconds, dividedby.2; min300,max12000.
RejectRESOURCE_HORIZON_INFEASIBLE whenabove cap, don't count resourcecap as failure.
Nominal budget enough forreference route; no guarantee througharbitrarydynamicblock.
Curriculum1open2sparse3dense4corridors5connectedlarge6dynamiclarge. Level2removes
5of8syntheticboxes and replans; phases5/6keep longpaths. No occupancy productionmap.

This is explicit PHASE2_HORIZON_CURRICULUM_V1 branch, **changed horizon/layout MDP**,
not exact same-environment resume.85D/action/normalization/reward/physics/limits
unchanged, sameweights+optimizer reusable. Episode/rollout/RNGrestart documented.
No rewardretuning based on heldoutresults. Criterion20uniquecompletevalidation,
success>=80%,collision<=5%; exactparentSHA/previouslevelrequired forpromotion.

## Tests
Before:3REDtests inclreal51.64mroute exceedingold36mtraininglimit. After42testsPASS.
One newrotationbudgettest initiallyfailed because1mcasehit300stepminimum inboth
orientations; changedfixture to4m, no implementationtimeouttweak. Added3contract/
optimizer/tampertests:45testsPASS. Rawred/failed/green outputsretained. Sourcecompile
and hashchecks in finalverification. No ROSexecutor or motor used.

## Training actually executed
CPU1thread, OPENBLAS/OMP1, nice19; no indefinitejob. Pi4cores8GB/noCUDA andlowload;
no productionstack launched. maxwall45s smoke,180s pilot, separateevaluationcaps.
- SMOKE128 additional:4224→4352,runphase2_20261025T132108_898649Z,wall.396s.
- Pilot8192 additional:4352→12544,runphase2_20261025T132128_833793Z,wall23.898s.
Totalnew8320steps. Realpolicyweightschanged; optimizerretained. No leveladvance.
Latest:
/home/nhomtote/totet_ai_lab/totet_nav_ai_v1/checkpoints/phase2_20261025T132128_833793Z/latest.zip
SHA256 f8446b875c73c919ba17f4d5f3f2b15458e0db5a9dba40fef681b93de220aa44
Pilot'sinitialSHA/weights bindsmoke; historical4096/4224untouched.
No bestfromtest; explicitlatestcomparison. No longtraining duefailureofLevel1gate.

## Matched evaluation — no Nav2 claim
comparison.json/phase2_results.png/paired_paths.png:9frozen scenarios (4Level1+
1eachLevel2–6),27completeepisodes, identicalscenarioSHA/seed/horizon acrosspolicies.
Wall52.79s; noresource-incomplete episodes. NEWtestseeds22000+, nottrain/validation.

| Policy | Success | Collision | Timeout | Meanpath | Meanepisode | Minclearance* | Meanp95inference |
|---|---:|---:|---:|---:|---:|---:|---:|
| Old4096 |0/9|7/9|2/9|3.686m|51.789s|−.002113m|1.317ms|
| Phase2 12544 |0/9|2/9|7/9|21.046m|247.189s|−.000971m|1.333ms|
| ReferenceA*tracker NOTNAV2 |9/9|0/9|0/9|11.864m|122.289s|.112883m|.024ms|

*SimulatorSAT conservative clearance estimate; negativecollisionoverlap, notphysical
measurement. Episodeelapsed stopsatfailure: shortoldtime is not betterperformance.
Newpolicy stillwanders; reducedcollisioncount tradedfortimeouts, NOproved navigation
improvement. SmallN/no significanceclaim. Prior83.3% useddifferent12cases and600step
budget: comparewithmatchedold77.8%, notdirectlywiththatoldaggregate. NoactualNav2run.
Rewardmean old−73.37/new−89.52/reference227.96; no convergenceclaim.

promotion.json:20independentLevel1validation seeds11000–11019,0success,10collision,
10timeout. allowed_next_level=false. **StillLevel1NOTPASSED.** Do not pushLevel2.
PCboundedcontinuationinstructions inREADME; checkpointportable, recreatePCvenv.
Phase2export/livepromotion not enabled by relabelingoldexportmanifest.

## ROS shadow and production
Reviewedadapter: onlydiagnosticpublisher; noTwist/Goal/ARM. Keptoffline. Stillblocked:
0.5spathage vs1Hzproductionplanner, exactlaserextrinsic/binning andpathprojection
contract, independentwatchdog/nativeinferencehangisolation, modelqualitybenchmark.
No attempt to runshadow whileblocked; nochange toMUX/STOP/watchdog/Bridge/map.
Protected8filesSHAunchanged, read-onlyAPIROSnotready/Navinactive/noGoal/IDLE.
Do not restartNav2afterreboot; noagentstart/restart/sign/ARM/Goal/pose/serialcommand.

## Completion boundary / rollback
Completed analysis/fixes/boundedresume/evaluation. NOT achieved usefulPPO navigation,
notreadyforrobot, notclaimfullPhase2training success. Next: boundedPCLevel1training
withfrozenvalidation; ablate reward/turnlearning only in separatelylabelledexperiments
andreservefreshfinaltestset (do not tune againstthesetestresults). No physicalretake.
Rollback: originalcore unchanged; use originalentrypoints/checkpoints ifneeded, keep
Phase2artifacts. Do not removeproject/symlink or alterproduction. DailyfullauditPARTIAL.
