# Chuẩn bị nghiệm thu NAV2 — 2026-10-20T14:41:10.506551+00:00

## Bằng chứng / kết luận
Đọc AGENTS và WebNav2OPERATOR_FLOW, đúng nguồn issuer/API hiện hành. Tìm ứng viên09–20Oct trong1397file unique,166filekhớp; search_inventory.json liệt kêpath/hash/matchinglines/exclusions. Đây không phải toàn bộMarkdownEOF auditPASS hay tất cảvideo/Drive. EVIDENCE_REVIEW.md/condition_matrix.json/evidence_sources.json phânloại chính xác, không dùng testfixtures checks=true hoặc runtimecounters làm phép đo.

- map_environment_verified: VALID_EXISTING_OPERATOR_ACCEPTANCE, đúngmap10/10/YAMLPGM hiện chọn. Bằng chứngoperator_map_acceptance.txt SHA76778620f0cf98c452c92af5ee85e4fb9c19ff1ee67244f4ea59aa8ec5a9bced tái dùng.
- physical_cutoff_verified: TÌMĐƯỢC xácnhận17Oct(operator_reply/scope/provenance) và18Oct approvedmanualreview/cutofftrue/hardwareSHA. Tái dùngthamchiếu nếu cutoff khôngđổi vàoperator nhận vàoNAVreviewhiện tại; không bắt thử lại mặc định, không lấy nguồnOFF/PWM0 làm cutoffverified. Đây khácreviewNAVcurrentapproval/STOPunderload, chưa tựsetcheckNAVtrue.
- odometry_validated: DATA_PRESENT_NOT_ACCURACY_ACCEPTED. Bag09OctUTC=10OctUTC+7, positive46samples/.10command, wheelforward+.284338m/filtered+.254816m/map+.212090m; khôngthước/góc độc lập. ScanICP lịch sửkhác odom vàtrướcTFfix không dùng làm currentaccuracyPASS. direction_execution10Octpositivecount0 khôngphảitestchuyểnđộngmới.19Octoperator confirmskeyboardphysical; noindependentnumbers.
- stop_under_load_verified: historicalphysicalforward/stopconfirmed(09/19/20Oct), chưa actualtime/distance/load/clearance measurement. ROScoasttail/staticACK không thế.
- costmap_obstacle_verified: dữliệu10Octtargetscan68/68rays +.897750m usedorientation;20Octrealcostmaps104x105/40x40 present. Chưa currentlabeledmark/clear +operatoracceptance/stopclearance; khôngclaimavoidancePHYSICALPASS.
- supervised_navigation_trial: manualreview18Octsupervisedtrue thamchiếulịch sử; readinessgiámsátNAVcurrent cần operator xácnhận thật trongworkflowcũ, khôngđòiGoalcompletedtrướcgrant.

## Hoàn tất phần mềm
Khôngpatchproduction vìWebworkflowđãđápứng: navigation_review_context → PIN/noowner/disarmed/ZERO/currentboot/UART/map/session → actualevidencefile/SHA/explicitoperatorapproval → officialissuerNAVreceipt → receiveNAV2 STOPACK/authorize/SELECTED → operatorARM → confirmedGoal. SignedreceiptkhôngtựARM. GiữNAV2_EXISTING_V1 .10m/s; khôngnângprofilecũ,.20/KEYBOARDunchanged. Webmanualẩn, MITmanual/Pikeyboardnguyênvẹn.

Một focusedFAKEtest mới `test_navigation_chain.py`: dùngfixture cũ/tempHOME/key/syntheticphysicalfile táchproduction, actualofficialissuer/API/verifier STOPACK→NAV2SELECTED; noARMGoaldenied; fakeoperatorARM→confirmedGoal; actualfeedback/ETAcallback; Cancelendpoint; actualRosBridge.stop priorityMUX/ZERO/ActionCancel; TTLrevoke. fake_chain.log1PASS/1.32s, khônghistoricalsuite. Khôngsignphysicalreceiptproduction. Existing negativefileSHA/source/context/expiry receipts vẫn áp dụng theo guardedsourceSHA, khôngrerunold45/59tests.

Bộlog mới capture.sh/capture_ros.py/record_qos.yaml chỉROSbag+HTTPGET, khôngUART/ARM/Goal/STOP/nonzero/key. Khôngghi/controlrequest hoặcsignedtokens; statusJSONL whitelistcontext/source/grant/lease/ACK/pose/feedback, khôngPIN/token/operatorsecret. BảngMEASUREMENTS.csv4trialrows PENDING; draftNAV mới giữfalsemọicheckvật lý mới. CHECKLIST.md là checklistDUYNHẤTphiênnày; táidùngmap/cutoff, chỉđoindependentdistance/yaw,STOPunderload,obstacle/costmap chưađủ. Dùngtools/analyze_motion_test.py sẵn cóoffline, khôngsửaencoder/CPR/calibration/firmware.

## Smoke thực ROS — không motion
Finalcapture `/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_acceptance/evidence/20261020T143716_888515Z_STATIC_FINAL` chạy4s sauREADY,837messages: odom87/filtered85/IMU83/TF130/staticTF1/scanfiltered44/globalcostmap4/localcostmap8/map1/commandstatus88. actionstatus/plan/localplan0 lúcIDLE là đúng, khôngfakefeedback. /cmd_vel0samples vìMUXidle khôngrepublishZERO: KHÔNG suyZERO từ khôngpublisher/mẫu;24HTTPsnapshots xácnhận last_output[0,0],disarmed/noowner,phaseSTOPPED. PHYRESULT luônNOT_VERIFIED. metadata bagclosed=true và recorderexit0. Initial3ssmoke warninghiddenactionstatus đãfix include-hidden-topics và finalrunPASS; logs giữnguyên, khônggiấulỗi.

RuntimefinalAPIros_readytrue/mockfalse,NAVIGATION,AMCLLOCALIZED,Navready; nativegrantauthorizedfalse/scopeMANUAL_SUPERVISED/reasonOPERATOR_REVOKE, sourceNONE/STOPPED. LiveNAV2authorization SELECTED NOT_VERIFIED/NOT_GRANTED; receiptNAV2NOT_ISSUED; PHYSICAL_GOALNOT_VERIFIED. KhôngcórealPINsessiondoCodexsởhữu; khônggọiAPIwrite/authorize/review/ARM/Goal/STOP trênrobot.

## Giữ nguyên / rollback / tiếp tục
unchanged_production_sha.json kiểm backend/API/issuer/Bridge/MUX/KEYBOARD/map +2WebNav2staticfiles với receiptprevtask: ALLMATCH. Khôngbuild/reload/restartproduction, nohardwaretest. Recorder discovery node đượcdestroy trướcrosbag, recorderđóngđúngowner; khôngpublishercmd_vel/controlmới. KhôngMIT/Mapping/Nav2config/TF/LiDAR/EKF/encoder/firmware/ultrasonicchange.
Bướcoperator: dùng CHECKLIST.md điềnkếtquả thật và chấpnhậnevidence/reviewcurrent; sauđóissuerhiệnhữu mớiđược kýNAVreceipt. Khôngxem codeapproval làphysicalapproval. Khi đãcó đầy đủevidence+approvalthật, tiếp tục officialreceipt/selection; ARM/Goal dooperator.
ROLLBACK.md: chỉloghelpersadditive, productionNOT_CHANGED/rollbackNOT_EXECUTED. DailybroadMarkdownauditINCOMPLETE, khôngclaimPASS; focusedrequestfollowed.
