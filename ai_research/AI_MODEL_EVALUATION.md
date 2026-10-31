# Model evaluation

## Kết quả kỹ thuật 2026-10-12 — KHÔNG PHẢI MODEL CHÍNH THỨC

Operator tựtrain model; Codex chỉ technicalsmokeSIM36samples/1epochDL vàPPO64
steps. Modelsmanifest ghiTECHNICAL_SMOKE/CODEX_TECHNICAL_SMOKE, deploymentfalse.
Không có model chínhthức dooperator train trong lượt này. Không robotmotion.

### Dataset audit thực

18MCAP/metadata sessions, tổng433009message theoindex. Readallbagheaders/schema
vàrelevantmessages; không khẳng định deserializetấtcả433009message. 0readererrors
trongauditfinal; initialstandaloneMCAPerrorđãsửa bằngofficialMCAPreaderCRC+CDR.
1phiênLiDAR09/10/2026 có1489raw/1489filtered scans; raw ưu tiên, cap1000scans
converted. Header/bagstamp skewp95≈0.101085s; recordedlaser yaw0, khôngsửaTF
robot hoặc nhétπ hômnay vào baglịch sử. Cácbagmotioncòn lại khôngghiLiDAR.
2bagsonartrướcflash thiếuUSTmeasurementage/VALID nên không làmnhãn/fusiontrusted.

Train/validation/testthật BLOCKED: chỉ1phiênscan, không groundtruth va chạm.
Không chia framecùngbag để báo tổngquát giả. Dataset pipeline vẫn dùngđược
khi totet có≥3phiên vànhãn phù hợp; nhãnproxy<.35m chỉWEAK_GEOMETRIC_LABEL.

### DL technical smoke

Run `20261012T140049_217902Z_TOTET-DL-V1`:977parameters,3SIMsessions12samples/
session,1epoch. Split phiên độc lập, validation chọnthresholdF2=.45.
Testknown138sectorlabels,6UNKNOWN. Confusion[[TN0,FP112],[FN0,TP26]].
Precision0.188406;recall1.0;FN0/FNR0;Brier0.244366.
**Model gần như báo nguy cơ mọi sector; rất nhiềufalsepositives.** Recall1
ởfixturetiny không chứng minh phát hiệnnguy cơ thực hoặcgeneralization.
Trainingtime0.248582s (phầnloop,tinyCPU), không trainchínhthức/không phải UIlatency.

Replayfile1000scanthật:1000RISK/0LOW_RISK/0UNKNOWN ởframelevel;1369sectorlabels
UNKNOWN loại khỏiagreement. Weakagreementprecision0.198758,recall1.0,
[[TN0,FP8518],[FN0,TP2113]]. Đây là agreement với nhãn từchínhscan, **không
precision/recall va chạm thật**. Không coi as domain-generalizationPASS.

### RL technical smoke

PPO1callbackstop→checkpoint→resume64requestedsteps;actualtotaltimesteps65
do1steptrướcSTOP. 2evalepisodes×20steps, seed10000/10001 cùngreactivebaseline.
PPO vàbaseline:success0,collision0,timeout1.0. Horizon20stepskhôngđủđếnđích;
không dùng kếtquả này để xếp hạng thuậttoán. PPOmeanpath0.073179m/reward2.553885;
baseline0.399463m/15.621535. KhôngNav2benchmark, không vậtthấp trênrobotthật.
Sonarmount/FOV vàscene làgiảđịnhSIM, dimensions/velocity tham chiếuTOTET.

### ONNX và Pi CPU benchmark thực — MODEL ONLY

| Artifact | Export/parity | CPU1thread p95 |
|---|---|---:|
| CNNmodel.onnx | PASS, maxabs1.86265e-8 |0.055592ms (300iterations,batch1) |
| PPOactor.onnx | PASS, maxabs1.49012e-8 |0.035093ms (100after25warmup) |

CNNp50.039823ms/max.080240ms. Đây là benchmarkCPUaarch64trênPi thực, **không
bao preprocessing/ROS/TF/HTTP hoặcgiấy chứng nhận thời gianan toàn**. CPUprovider
đượcchỉđịnh; cảnhbáodiscoveryGPU khôngthànhGPUbenchmark. ONNXlegacyTorch2.8
export có2deprecationwarnings, khôngsuppression/khôngclaim exporter tương laiPASS.

### Dashboard/control/test

54PythonregressionsPASS (regression_release_final.log);Chromiumfixture/read-only
1440×900/390×844 strictviewportPASS,0JSexception,noautoTRAIN onrefresh.
FixtureHTTPbuttons khôngspawntrain; actualTECHsmokeDLpause/checkpoint/RAMresume,
PPOstop/checkpointloadresumePASS. Sourceuniqueatomicstatus chốngracedisk,
checkpointatomicreplace; genericpause/stop/multiwriter testsPASS.
2tests mới xác minh checkpoint đãđạt targetkhông tựtrainthêm; DashboardResume
giữtarget cũ (PPOrolloutcórounding báoactual). Khôngrerunsmoke đãPASS khôngcần.
BundleGET-only tảimanifest/artifact và đốiSHA PASS; khôngproductionAPIwrite.
MobilePNGfirsttestcócutlayout dùassertion cũPASS; đãgiữbeforePNG/JSON, sửa và
tăngassertions, strictfinalPASS. Không xem chỉPASS tựđộng mà bỏquan sátảnh.

### Chưa nghiệm thu

Officialoperatortraining: NOT_RUN_BY_CODEX. Realgroundtruth/longtraining/
realavoidance/calibration/OOD/sim2real: NOT_TESTED. DLcross-processresume không
bitwiseepoch;PPO env/partialrolloutreset. Windows/macOS/GPU NOT_TESTED.
ROSshadow chỉ code/prepared/offlinereplayPASS, NOT_DEPLOYED. Nav2/Ultrasonic
khôngthayđổi; model không cấpARM/motion hay bỏguard. Khôngtựpromotemodel.

Chi tiếtchecksum/metrics ởmodelmanifest vàevidence/20261012/. Những model
smoke này là fixture kiểmthử phầnmềm, không modeltựtrain của totet.

## Hybrid shadow checkpoint — 2026-10-14

Pipeline/train/model V1 giữ nguyên; operator vẫn tự TRAIN chính thức. Package
độc lập `../src/totet_hybrid_ai` có software adapters/ROS diagnostics/GET-only
dashboard8787/tools,106tests/build/browser PASS; không train/modelpromotion.
DL/RLmodelBLOCKED,constantONNXfixtures chỉ SYNTHETIC_TEST_ONLY;khôngquality hoặc
physicalavoidancePASS. ProductionWeb8765/TrainingDashboard8785 khôngđổi.
Chi tiết `../HYBRID_AI_IMPLEMENTATION_REPORT.md` và `../HYBRID_AI_OPERATOR_GUIDE.md`.

## Phase 2 — 15/10/2026 UTC+7

Hybrid package riêng đã qua independent audit và hardening:116testsPASS/build/browserPASS.
DL/RL pretrained vẫn BLOCKED;15nhóm nghiên cứu,0acceptedweights/manifest, không train
hoặc promote V2.2/V2.3 smoke. V1 training vẫn do operator, weaklabels không groundtruth.
Chi tiết mới: [Phase2 audit](/home/nhomtote/robot_ws/HYBRID_AI_PHASE2_AUDIT.md) và
[model research](/home/nhomtote/robot_ws/HYBRID_AI_PRETRAINED_MODEL_RESEARCH.md).
Production giữ nguyên; sensor publishers0/ARMfalse, live sensor gate chưa duyệt.


## 15/10/2026 — V2.3 evaluation still BLOCKED

No authenticV2.3 final700 episode records/checkpoint found; user rollingmetrics
remain USER_REPORTED_UNVERIFIED. New pairedanalyzer uses sceneSHA+seed, explicit
terminal/uncertainty, Wilson95%, stratifiedpairedbootstrap and exactMcNemar.
19testsPASS validates tooling only; no policyquality/safety/PPO-vs-baseline claim.
DL0newacceptedweights, recorded1489scan audit has no collisiongroundtruth.

## 25/10 — separate NEW TOTET Navigation AI V1
User explicitly authorized from-scratch training in ../totet_ai_lab/totet_nav_ai_v1 (absolute /home/nhomtote/totet_ai_lab/totet_nav_ai_v1). Old V1/checkpoints unchanged and NOT reused as weights. New4096step boundedpilot,128resume,29tests;0/12success10/12collisionSIM, not robotready. See logs/totet_nav_ai_v1_20261025/CHECKPOINT.md in robot_ws. No production changes or live shadow.

26Oct2026 separate TOTET Navigation AI V1: frozen classroom50maps, BEST330k39/50success11wallcollisions; referenceA*50/50NOTNav2. NewrewardV2preparedonly;48technicalsmoketransitions, nottrainedquality. Original330k/400kpreserved,shadowBLOCKED. See logs/totet_ai_classroom_20261026/CHECKPOINT.md.
