# Latest turn24Oct — offline analysis and NAV2 preparation

New bag20261024T101052_774337Z_turn; excluded20261024T100849_172736Z_turn. Closed captureexit0. Wholebag108.74s: wheel56.3629°,EKF95.2271°,gyro94.8059°.

Commandangular+0.05rad/s10:11:52.305120→ZERO10:11:53.413555UTC (1.108435s); MUXPrioritySTOP10:11:53.455007, ownerNone/disarmed. Nonzerowindow sampleangles48.4940/74.5923/74.0111°. Firstnonzero→commonbagend56.3629/95.1362/94.7156°. Wholebag and commandwindow must not be conflated; nonzerowindow excludes stoppingtail, longbag includes gyrodrift.

Samples actualbag/header timestamps retained; no interpolation of angle endpoints. Unwrapquaternion yaw and integrateIMUgyro withheaderdt. Command0.05 for1.108s is not measuredphysicalangle. No calibration/encoderaudit. Compare actualoperatorangle only whenprovided, retainnull errors untilthen.

OperatorSpace immediateSTOP confirmed, video15.27s/audio reported. Newvideofile not found in logs/Downloads/Videos; no fabricatedSHA/videoinspection. OriginalexistingSTOPvideo preserved. No request forrepeatturn/STOP/LiDAR.

Read-only runtime nowNAVIGATION, sessionsagv-core/agv-command/agv-nav alreadyexist. Correctselectedmap23Oct081441 valid464x259/.05m, combinedSHA2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106. Thus DO NOT executeMapping→Navlauncher again. RuntimeWAITING_FOR_INITIAL_POSE, mapserver/AMCLactive, otherNavserversunconfigured; map→odomstale; odom→base andlaserTFvalid. Noowner/armedfalse/outputZERO/noGoal.

NextoperatorWeb: initialpose mode → click realposition on selectedhome map, setrealbodyheading+X → preview → confirminitialpose (notARM). Then requireAMCLLOCALIZED/TFvalid/lifecycleactive and run `bash tools/nav_preflight.sh --require-localized`. No launcher/restart/Goal/ARM byagent. HistoricalGoal11Oct acknowledged; do not assert23mapGoal success merely from selection.

Updated onlyodometrymanifestentry +measurementCSV; newturnfacts andoldstraight/gócreferences aggregated. Other5manifestentries identical, deployedSTOPpatch intact. Webodometrypath/hash below; checkboxremainsPENDING untilindependentreference supplied.

/home/nhomtote/robot_ws/logs/nav2_turn_20261024/odometry_review_evidence.json

e149df7ea58ac9a269be753167ca81f3aedd34b1cab9bff8d88b1c049b2ddf7d

Validation: offlineMCAPread successful, existinganalyzer andsegmentedanalysis consistent forwheel withinwindow limits; SHA6manifestfiles verified; PythoncompilePASS. No code/ROSconfigdeploy. RollbackCSV/manifest frombeforecopies ifneeded, preserveactualrawbags.
