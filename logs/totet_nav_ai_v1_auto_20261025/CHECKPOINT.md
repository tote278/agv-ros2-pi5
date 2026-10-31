# TOTET AI V1 — AUTO TRAINING IMPLEMENTED + BOUNDED SMOKE VERIFIED

25/10/2026. Existingproject `/home/nhomtote/robot_ws/totet_nav_ai_v1` symlink to
`/home/nhomtote/totet_ai_lab/totet_nav_ai_v1`, reused. No move/delete/recreate.
Original12544step parent f8446b875c73c919ba17f4d5f3f2b15458e0db5a9dba40fef681b93de220aa44
retained. Coreenvironment/reward/actionlimits/production untouched. No Codex/API
inside trainingloop. No autostart/reboot/service. Onlyboundedsoftware smoke run here.

## Delivered
- `train_auto.sh`: onecommand, canonicalpath, privatevenv, scrubPYTHONPATH/PYTHONHOME,
  BLAS/OMP1, execPython. Commands train/status/stop/evaluate.
- `training/auto_curriculum.py`: continuouslocalPPO orchestration; mandatoryfinite
  max-totalsteps (includesparent) and max-wallseconds; CLIinterval/device/seed/level/
  RAM/thread/patience settings. No externalLLM/network/ROScontrolclients in loop.
- Atomicimmutable snapshotdirectories withmodel/optimizer+normalization+config+
  RNG+trainerstate/options, hashes, sourcebinding. File anddirectoryfsync before
  atomicallyadvancinglatestpointer. Historicalmodel files not overwritten.
- weights+optimizerhashchecked onresume; globalPython/NumPy/Torch/CUDARNG restored.
  Environment/partialrolloutrestartatnextseed; NOTbitwisecontinuation. Owntrusted
  snapshots only; pickle/SB3loading is not sandbox for untrusteddownloads.
- Level1..6 existingPhase2curriculum, exactoneleveladvance onlycomplete20+unique
  independentvalidationseeds10000..19999,success>=80%,collision<=5%. Train0..9999;
  no testselection. Bestperlevel retained. No silentreward/dynamics/normalization
  orvelocitychange. Maxlinear.10m/s/currentangular+accel/decelcaps unchanged.
- Learningmetrics success/collision/timeout/reward/pathdeviation/stuck, SB3losses,
  eventfiles/CSV/JSONL/curves.png. Fixedplateauscore success-collision-.1timeout;
  default10completeevaluations withno>.01improvement -> warning+controlledstop.
  Partialvalidation cannotselectbest/promote/incrementplateau. Policyconfigurable.
- SIGINT/SIGTERM flags checked inenvstep andvalidation; finalsavebeforeexit.
  SIGKILL/powerloss/nativehang cannotguarantee finalsave; lastcommittedsnapshotusable.
- Oneprojectflock; targetedstop verifiesPID/starttime/bootID, no broadprocesskill.
- PiCPUonly1thread/nice19/onecoreaffinity; hardCPUvirtualmemorylimitdefault2048MiB
  plusaggregateRSSmonitortrainer+TensorBoard. Observed~444MiBRSSinfirstsmoke.
  Thisreducescontention, cannotguaranteeallROSdeadlines. PC/WSLrecommendedlongtrain;
  CUDAoptionexplicit/no silentfallback; GPUexecution NOT VERIFIED here.
- TensorBoardchild localhost8786, terminatedwithtrainer; persistedlogscanbeviewed
  offline. Dependencyinstalled ONLYprivatevenv. No systempip/sudo/bashrcchange.
  Initialmirror slowdownload interrupted, officialPyPIretrysucceeded. Initialsmoke
  beforeinstallfailedonmissingSummaryWriter beforetraining; failedrun/logpreserved.
  Addedpreflight dependencycheck. requirements/lockupdated.
- READMEappended +training/AUTO_TRAINING.md exactoperatorcommands. COLCON_IGNORE kept.

## Verification
15newunit tests RED(beforemodule)/GREEN forbudget/plateau/gates/atomicJSON/tamper/
PIDidentity/noLLMimports. Fullrelatedsuite60testsPASS4.710s, Pythoncompile/shellsyntax
PASS. PrivatepipcheckPASS. Actualsubprocesssmoke (smoke_results.json):
1. Parent12544→12800;30smaxwallstop,2validations (20complete +8partial). No false
   promotion onpartial.7immutablesnapshots,latest/bestpointers/curves/eventfile exist.
   TensorBoardactualGETlocalhost8786HTTP200. Secondtraineractualflockrejected.
2. Resume12800→12928,exactMAX_TOTAL_STEPSstop. Initialweights/optimizerhashverified,
   13optimizerentries restored, weightsupdated. Not justfileexistencecheck.
3. SIGTERMviaofficial`train_auto.sh stop`duringevaluation:final12992checkpoint,
   reasonSIGTERM, confirmedSTOPPED, model/RNG/statehashvalid.
4. SIGINTduringevaluation:separatefinal12992checkpoint/reasonSIGINT, no overwrite.
5. ActualresumeafterSIGINT12992→13120,128moresteps;weights+optimizerhashmatchparent,
   updatedweights, MAX_TOTAL_STEPSstop. Verified resume_after_signal_verified.json.
Totalexecuted640newsteps acrosssmoke branches (lineage576stepsfrom12544), notlong
training. StopsatLevel1; testsproveorchestrationonly, notnavigationqualityimprovement.
Defaultpatienceexpiry and promotion threshold testedunit-level; actualPPO didnot
qualifyforpromotion. No simulatedPASSassertionclaimingusefulmodelorrobotmotion.
Actualstandaloneevaluatecommand alsoexecutedwith2sbudget; reportsPARTIALcompletefalse,
notreportedcomplete20episodebenchmark. No newtestset usedforselection.

Latestcommittedauto model (smoketraining, NOTdeploymentapproved):
/home/nhomtote/totet_ai_lab/totet_nav_ai_v1/checkpoints/auto/run_20261025T143136_496533Z/snapshots/000000013120_final_20261025T143137_248372Z/model.zip
SHA256 a8c5d3332d060d8971204bf59fc2ba6a624b7d33f2171cc2d2249f2a6d95c9a0
Stablepointer:checkpoints/auto/latest.json. Original12544modelkeptunchanged.
No trainer/TensorBoardchild left running atverification. No longjoblaunched.

## Operator — one invocation then localPython alone
Fromcanonicalproject orworkspacealias:
`./train_auto.sh --max-total-steps 200000 --max-wall-time 3600 --device cpu --threads 1 --ram-mb 2048`
Defaultsresumelatestautopointer ifexists, otherwiseverified12544stepPhase2parent.
Explicitparentwith`--resume` supported. Status:`./train_auto.sh status`.
Stop:`./train_auto.sh stop`; Ctrl+Cworks. Resume:`./train_auto.sh --resume checkpoints/auto/latest.json --max-total-steps 200000 --max-wall-time 3600`.
Validate:`./train_auto.sh evaluate --resume checkpoints/auto/latest.json --max-wall-time 120`.
TensorBoardhttp://127.0.0.1:8786whiletraining; sshlocaltunnelifremote. Docsinclude
postrunTensorBoardeventviewer. Linux/WSLsupported; nativeWindowsbash/resourceuntested.
Wallcapincludesvalidation; finalflush/plotordinaryoverheadmayextendexitbyseconds.
Oneenvstep/nativeONNX/Torchhangisnotpreemptible; no connectiontomotor exists.

## Production / rollback / limits
Protected8productioncode/config/mapSHAunchanged(production_hashes.json). NoROS,
Web/RViz/MUX/Bridge/firmware/encoder/runtime/STOP/authoritychanges orstackstartup.
No physicaltrials/ARM/sign/Goal/InitialPose. FullNav2benchmark/shadow/motorintegration
stillblockedbypriorpoorpolicyandsensor/TF/freshness/watchdogcontract. Noautoenable.
RollbackneedsnoROSaction:stoplabtrainerwithowncommand; keepartifacthistory anduse
previousPhase2entrypointsifdesired. Don'tdeleteproject/checkpoints/symlink. Noautostart.
DailycontextauditremainsPARTIAL; relatedscopeonly,nofalsefullMarkdownEOFclaim.
