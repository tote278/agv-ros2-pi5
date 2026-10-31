# AI training checkpoint

## Bàn giao AI V1 — 2026-10-12 21:12 UTC+7

**OPERATOR tự train chính thức.** Không có phiên/model OPERATOR_TRAINING nào
được Codex chạy. Mục20:50 và TODO ban đầu là lịch sử, trạng thái hiện hành dưới đây.

| Giai đoạn | Trạng thái / bằng chứng |
|---|---|
| Audit | PASS:18bag/433009message theoindex,0readererrors saufixMCAPstandalone |
| Dataset | PASSpipeline:1489rawscan+1489filtered trong1phiên;1000rawscans converted cap;3session splitBLOCKED |
| DL | PASScode/technicalsmoke36SIMsamples1epoch; modelchínhthức NOT_TRAINED |
| RL | PASSGymAPI/kinematics/collision/reward/PPO; technical64steps, không chất lượngpolicyPASS |
| Dashboard | PASSChromiumfixture+read-onlydesktop1440×900/mobile390×844; Start/Pause/Stop/Resume/checkpoint/plots/modelcompare |
| Checkpoint | PASScooperativepause/stop; DLcheckpoint+RAMresume/PPOstop+checkpointloadresume thửthật bằngSIMtiny |
| Export | PASSCNN/PPOactorONNXparity/CPU1thread; bundleSHA verifiedGET-only |
| Shadow | PASSofflinereplay1000scanfile; UNKNOWN/time/coverage/approvalgates; liveROS NOT_DEPLOYED |
| Regression |54PythonPASS,2ONNXdeprecationwarnings; syntaxPASS;JS thực thiChromium0exception |

Source độc lập: common/data/env/dl/rl/inference/shadow/control/worker/dashboard,
dashboard_uiHTML/CSS/JS,tests vàboundedrun_smoke.py. Không sửa productioncode.
Venv dependencies đã cài riêng; pipcheck envkhôngPYTHONPATH PASS. Installlầnđầu
PillowchecksumFAIL; retry no-cache giữhashvalidation PASS. Không bypasshash.
requirements.lock.txt lưu môi trường Pi; không cài packagehệthống/sudo.

Evidence: ai_research/evidence/20261012/. Auditchuẩn mới:
runs/20261012T1400_data_audit/dataset/{dataset_audit.json,real_scans.npz,scan_context.json}.
Auditchưa hỗ trợMCAPstandalone lúc đầu vẫn giữ runs/20261012T1356_data_audit/,
không coi lỗi đó chưa khắcphục hay dùng dataset cũ để suy ra firmware hôm nay.
REALbag09/10 extrinsiclaser yaw0 được lưu đúnglịch sử, không épπ hiện hành.
Legacyultrasonic2bagtrướcflash-1/thiếumeasurementage không dùng nhãn.

Technicalsmoke: runs/20261012T140047_085312Z_TECHNICAL_SMOKE/smoke_report.json.
DLrun20261012T140049_217902Z_TOTET-DL-V1; RLstoprun140056_765121;
RLresumerun20261012T140101_773707Z_TOTET-RL-V1. TấtcảauthorCODEX_TECHNICAL_SMOKE,
purposeTECHNICAL_SMOKE/deployment_approvedfalse. Modelprecision rấtthấp,
PPOtimeout cả2episode; KHÔNG đề xuất dùng model này trênrobot.

Mobile layout ban đầu bịcắt khi xemPNG dùoverflowassertionPASS; đãsửa
minwidth/grid và tăngassertioninnerWidth/canvasRight. Backupbefore_layout_fix
giữevidence; strictbrowserfinalPASS. Không che/làmgiả trainingmetrics.

Dashboardlocalhost8785 chạy riêng, khôngservice/autostart vàkhôngROS. Khôngcó
trainingjob đangchạy; jobs=[] lúcGETbàn giao. ProductionBridge87039/API52194
khôngrestart/thayđổi. ARM/STOP/ultraguard giữ nguyên trạng thái bàn giao trước,
không đọcserial/PubGoal/nonzeroCMD/InitialPose/ARM hoặc khởi độngNav2.

### TODO / NOT_TESTED

- totetcopy source/dataset sangPC, tạo venv mới và tựTRAIN; không copyvenvPi.
- Bổ sung≥3phiênLiDAR độc lập, đa cảnh vànhãn groundtruth trước đánh giáthật.
- GPU/Windows/macOSPC NOT_TESTED; CPUmodule trênPi PASStechnical.
- DLResume bắt đầu lạiepoch; PPO resetpartialrollout/env. Khôngbitwise resume.
- DashboardResume giữtarget banđầu,khôngcộnglại budget;2regression mớiPASS.
- Longrun/learningquality/confidencecalibration/OOD/sim2real NOT_TESTED.
- ROSshadowlive cần approvalriêng; deploymentnotapproved. Không tránhvậtcảnthật.

NEXT: operator mở Dashboard (README) chọn cấu hình và TRAIN trênPC/laptop.
Codexkhông tựtrainbù vì thiếu dữ liệu, không chạy lạismokePASS khôngđổi source.
Resume/Stop không điều khiển robot; không thay Guard/Nav2 bằngCNN/PPO.
Rollback: dừng riêng Dashboard bằngCtrl+C vàgiữfolderAI/evidence; không có
productioncode cầnrollback. Backupdocs trướcfinaltrongevidence*.before_ai*.

## Cập nhật operator — 2026-10-12 20:50 UTC+7

CHỈ OPERATOR huấn luyện model chính thức. Codex xây pipeline/dashboard và chỉ
chạy smoke kỹ thuật ngắn, dữ liệu fixture/SIM có nhãn. Chưa chạy training nào.
Mã data/DL/RL/inference/shadow/run_smoke đã lưu; syntax PASS. Chưa có metrics,
model chính thức hoặc ROS shadow node. Không train dài hạn trong lượt này.
IN_PROGRESS: Training Dashboard Start/Pause/Stop/Resume/checkpoint/comparison;
test ngắn và audit bag. Dependencies retry có giới hạn: checksum lỗi Pillow
đã xác định từ metadata PyPI; không bỏ kiểm tra hash. Install riêngvenv.

2026-10-12: IN_PROGRESS — audit bag và cài dependencies trong .venv riêng.
Đầu phiên daily check: 66 Markdown,56 dự án đã đọc cùng ngày,10 exclusions,
required=[]; tái sử dụng EOF receipts. AGENTS và checkpoint mới nhất đã đọc.
Runbook ROS đã đọc; runbook cũ nói ultrasonic-1 không phải obstacle decision
đã superseded bởi commissioning/guard hiện hành. Không thay production.

TODO: bag audit/preprocess/session split; DL; RL; training/evaluation/export;
offline shadow replay/tests; ghi metrics thật và giới hạn ground truth.
Runtime robot không can thiệp; ARM=false/BLOCKED giữ trạng thái bàn giao.
Không tạo publisher điều khiển/Goal/InitialPose/ARM hoặc node robot.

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


## 15/10/2026 — offline evaluation tooling only

Added rl_offline.py +19 targetedtestsPASS/7.18s, independent review CLOSED.
No newPPO project/training/weights; old54PASS receipts not rerun. ActualV2.3
A10Beta300032/manifest/final700 missing locally; WSL runner not accessible here.
Proposed700paired protocol needs actualcontract/split review before execution.
Encoder DEFERRED/NOT VERIFIED; MOTION_NO_GO; details masterintegration checkpoint.

## 25/10 — separate NEW TOTET Navigation AI V1
User explicitly authorized from-scratch training in ../totet_ai_lab/totet_nav_ai_v1 (absolute /home/nhomtote/totet_ai_lab/totet_nav_ai_v1). Old V1/checkpoints unchanged and NOT reused as weights. New4096step boundedpilot,128resume,29tests;0/12success10/12collisionSIM, not robotready. See logs/totet_nav_ai_v1_20261025/CHECKPOINT.md in robot_ws. No production changes or live shadow.

26Oct2026 separate TOTET Navigation AI V1: frozen classroom50maps, BEST330k39/50success11wallcollisions; referenceA*50/50NOTNav2. NewrewardV2preparedonly;48technicalsmoketransitions, nottrainedquality. Original330k/400kpreserved,shadowBLOCKED. See logs/totet_ai_classroom_20261026/CHECKPOINT.md.
