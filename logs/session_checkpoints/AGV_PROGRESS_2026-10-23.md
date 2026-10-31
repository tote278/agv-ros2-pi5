# TOTET AGV — nhật ký kỹ thuật 23/10/2026

Nguồn hiện hành: `logs/web_nav2_readiness_20261023/CHECKPOINT.md`.

- MIT acquire đã kiểm tra một lượt AIA/Blocks/JS + journal đầy đủ + MUX.
  Local V345 đúng SHA, journal có đăng nhập/STOP200 nhưng không có POST mở
  HTTP_APP/web_authority trong cửa sổ đã thu. A/B click-intent/dispatch thiếu
  Android trace, chưa đủ root cause: **BLOCKED, dừng nhánh MIT**, không tạoV346.
- Web `/control` trên LAN hiện tại192.168.137.248 phục vụ đúng source/cacheversion;
  liveChromium1366x768 và390x844 PASS giám sát mapSLAM/pose/scan, STOPvisible,
  khôngtrànngang/JSerror/nonGET. Android/laptop thật quaLAN chưa nghiệmthu.
- Totet xác nhận map10/10 **không khớp**, phải lấy/lưu/duyệt map mới. Chưa có
  saved map mới; không dùng acceptance hoặcselection cũ làm NAVready.
- Mapping cảm biến/TF dataflow tĩnh khỏe; soleMUX/Bridge, nguồnNav2 chưachọn,
  ARMfalse. Nav2 packages/config đã có; AMCL/lifecycle/costmap/action chưa chạy
  vì đangMapping. Không chuyểnmode, khôngkýreview/ARM/Goal/motion production.
- Sửa runbook TF cũ: reuse-core giữEKF sởhữuodom→base_link, BridgeTFfalse;
  chỉ dừngSLAM trướcAMCL. Chuyểnruntime chờmapmới vàoperatorcho phép.
- Sửa observer MessageInfo.dictkhôngGID trênJazzy, khôngsửaapp/policy.
  3tracechecksPASS; ROSconfig/source15protectedSHA nguyên. SyntaxPASS.
- Còn số đo envelope/lốiđi; nguồnUPS/cell/5V vàloadedSTOP/odom độc lập/costmap
  theo phươngánđượcduyệt. Không auditencoder hoặc biếnoptionalultrasonic thànhgate.
- Không coi preflightMapping hoặc GoalSUCCESS lịch sử là Nav2acceptance hiện tại.
  Quy trình lưu/chuyển/đo/approval/rollback nằm trongcheckpoint vàrunbook.


## Tiếp: map cả phòng bằng keyboard

Totet chốt lại dữ liệu: Nav2/Web đã LOCALIZED/READY/Goal thật11/10; footprint
X±70/Y±130mm, LiDAR150mm sođất/+Xtiến/+Ytrái, CPRx2~747.8/749.2 đo10vòng và
inflation.15m đã có. Bỏ yêu cầu đo lại/đo hành lang nếu chưa có bằng chứng sai
khác; không đổi laserTFyawπ. Chuẩn bị operator lấy map mới, giữSLAM/Mapping.

Read-only07:49:19UTC: sourceNONE/ARMfalse/ZERO, keyboardtopicfree, soleMUX/Bridge,
authorize service/key metadata có; Mapping/sensors/SLAM khỏe, pack12.29V/throttled0.
READY mở workflowLOCAL_KEYBOARD, không gọi thiếuNAVreview là blocker manual.
Operator tựchạyofficialmanual .03mps/.05radps→signedscope/SELECTED→driveintentARM.
Agent không mởsession/ARM/motion/save. Sau mapđủphòng: helperUTCsave/nooverwrite,
validate/qualityreport/preview→operator duyệt. Checkpoint room_mapping_20261023.


## NAV2 READY / evidence handoff (sau operator chuyểnmode)

Mapmới08:14:41 đãđượcoperator duyệt; Nav2/AMCL/lifecyclesACTIVE/LOCALIZED/READY,
IDLE/noGoal. Không debug/restart lại. 3factsVALID/REUSABLE: newmapoperatorapproval,
cutoff18 + explicitcurrentcontinuity, currentNAVsupervisionreadiness. Xácnhận
readinesskhôngchoCodex ARM/Goal. Path/hash: nav2_review_evidence_20261023/
evidence_for_web.json. 3missing: odometrydistance/yaw độc lập, loadedSTOPsốđo,
currentlabeledobstacle/costmap/clearance. OldGoal11/10vàCPR10vòng giữnguyênPASS,
khôngthaygroundtruth. 11source+6historyloghash verified,15bagmetadata không có
externalreference/camera, CSVstillPENDING. Khôngbịa/xácnhậnthayoperator.

Read-onlycostmapbaselineupdates/ObstacleLayermarkclearenabled/BTplan1Hz; dynamic
avoidance/STOPrealNOTVERIFIED, khôngGoal. Bộthửchuẩnbị tốithiểu3lượt(gộp thẳng+
STOP, quay, đặt–bỏvật đứngyên) dùngworkflow/logger cũ. 17productionSHAunchanged,
khôngpatch/deploy/sign/auth/ARM/motion. Checkpointnav2_review_evidence_20261023.
