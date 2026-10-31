# Actual Nav2 simulator benchmark — DESIGN ONLY, NOT RUN
Freeze modelselection fromvalidation; test20+wide-layouts unused bytraining, plus
>=100freshholdout layouts forconfirmatorystudy. Run isolatedPC/WSLdomain181 with
simulation clock andmotor/odometrysimulator, neverproductionlaunch/serial/domain7.
A: actualJazzyNavfn+DWB at currentfrozenbaselineparameters.
B: sameNavfnglobalpath, validatedlocalPPOadapter inisolatedsimulation only.
C: A*reference tracker clearlylabelledreference, notNav2.
Samepose/goals/maps/seed/obstacletrajectories/noise/delay/limits acrossarms. Need
numerical-to-Gazebo sceneconverter, diffdrive/contactmodel/2Dlaser. No invented
actualNav2scores fromcurrentPythonA*simulator. Preserve20–26mmapfamily; addnewOOD
layoutfamilies separatelylabelled. Include visiblemovingobstacles, lowheightunknown,
staticclutter andGoalapproach; do not scorelowobjects as sensorseen.
Metrics: success/collision/timeout/clearance/trajectory/latency/pathdeviation,
per-objecttype, bounds,95%CIs andpairedoutcomes. Collisionoverridessuccess. Maxv.10,
currentangularaccelcaps; no timeouthacks. Reportno-safe-route separately.
Prerequisites beforeROSshadow: reliableheldoutmodelquality, scan/TF/pathcontract,
freshness at real1Hzplanner vs .5sadaptergate, inferencehangisolation/watchdog;
diagnostics-onlypublisher, noTwist/Goal/ARM. No permission tolaunchshadowproduction.
