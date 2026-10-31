# NAV2 final recovery — 2026-10-20T15:27:42.885732+00:00

## Phát hiện mới quan trọng
Đãtìm rawROSNav2GoalSUCCESS ngày11/10:13:40:41→13:40:53 và13:55:30→13:55:42UTC; pairedcontrollerReachedgoal, same map10/10,mapserver104x105/.05 và BridgeUSB0. Earlierreports thiếurawlogs không phủ nhận V2từngNav2đếnđích; bổ sungnguồnkhôngphục hồi codelegacy. 10/10rawlogs còn3+24successes nhưng nhiều trivialnearGoal khôngđượcclaimhàngchụclượtxechạy. historical_goal_sources.json+historical/ exactcopies+SHA. CurrentNav2V3.2 PHYSICALNOT_VERIFIED, khôngtái dùnglegacyGoal đểgiả measuredSTOP/odomaccuracy/review.

## Evidence / nguyên nhân hiện tại
EVIDENCE_MATRIX.md dùng4classifications yêu cầu từngđiềukiện/path/observedtime/fullSHA. Map10/10VALID táidùng. Cutoff17/18operatorconfirmed lànguồncógiátrị, chưacócurrentNAVreviewadoption/continuity; khôngđòiretestmặcđịnh. Odometrylog09forward+.212090map/.284338wheel/.254816EKF, 07Octreport342.16EKF/342.23gyro từbag06Oct nhưng gyro làEKFinput/360nominalnotgroundtruth; chưa currentindependentdistance/yaw. STOPunderloadkhôngactualdistance/time; scan/costmapcódata chưalabeledcurrentacceptance; supervisionmanual18khácNAVtoday. Khôngtựtickphysicaltrue.
Exactblockers: officialpayloadissuer:88-94 rejectsPENDING; begin_navigationAPI:510-537 requiresdistinctNAVreceipt, diskexpiredWEB010wrongscope/context. CurrentnoPINsessionavailable/anonymous401correct. No evidence of currenthandshakebug; incompleteevidence khônggọi làbug. BLOCKERS.md tracesflow/phases/linepredicates, oldACKidleclassification.

## Runtime mới
2026-10-20T15:25:16.240524+00:00: rosreadytrue/mockfalse, NAVIGATION/map10/10/AMCLLOCALIZED/8lifecycleactive; preflightexit0LOCALIZED_READY; /cmd_vel soleMUX/Bridge, /command/control soleAPI. ActualforwardDWB+smoother.10 (NAV2_EXISTING_V1), progress/goalcheckers, scanmarkclear hiệncó. SourceNONE/STOPPED/noowner/nolease/disarmed/outputZERO/noGoal. UART R1/corefresh, STOPconfirmationpendingfalse; ACKlastlatency19.741ms nhưngage~4814.8s, NOTFRESH, khôngdùngadmitmotion. MUXhealthyfalsewithoutauthorizationexpected, khôngpatchgate.
No reboot/start/reload/publisher/UARTowner thêm; mapping/Bridge/MUX/API/keyboard/MIT/firmware/encoder/ultrasonic/map/Navconfig khôngđổi.13sourceSHA exactprevious, servedJSmatch. KhôngtựARM/Goal/nonzero/STOP/callauthorizeservice/signphysicalreview. KhônglấyPINtoken/key hoặc giảsafety/MOTOROFF. PhaseDread-only khôngcầnphysicalswitchconfirmation.

## Tests / trạng thái / điểm dừng đúng
TEST_RESULTS.md tách freshread-onlychecks và reusedfakePASS; khôngrerunold45/59/21/fullbuild. PUREissuerdraftreject recordedunsigned. Sourceunchanged, no bugfixneeded, nofeaturedevelopment. KhôngđổiUI/authorizationarchitecture/profile/scope/lease/deadman/watchdog.
Signed NAV2 receipt **NOT ISSUED**. NAV2 source **BLOCKED**; currentNONE/STOPPED. RealPIN **NOT VERIFIED**. CurrentV3.2physicalGoal **NOT VERIFIED**. Historical11/10NavGoalSUCCESS confirmedbyrawexecutionlogs+prioroperatorstatement, khônghiểu làcurrentFULLPASS.

BướcoperatorDUYNHẤT tiếp theo: thực hiện mục đo cònthiếu trong checklistcũ `../nav2_acceptance/CHECKLIST.md`, bắt đầu ghi bằng `bash logs/mit_web_authority_20261020/nav2_acceptance/capture.sh straight` ởterminalriêng rồioperatorPi/MITđiềukhiểnđúngquyền/đosốthật. Khôngtạochecklist/loggertrùng. Khi đủactualevidence+explicitreviewapproval, issuerhiệnhữu mớiđượckýcurrentboot/UART/map/PINsessionNAVreceipt; sourceSTOPACKauthorizeSELECTED→operatorARM→confirmGoal, noautonomousactionbyCodex.

## Rollback / audit
ProductionNOT_CHANGED, diff0/rollbackNOT_REQUIRED; chỉ reports/rawlogcopies/currentreadonlyevidence ởfoldernày vàmasterprepend. GiữmọipreviousPASS. BroadMarkdownauditINCOMPLETE; focusedrelevantrecordsread/search, khôngclaimđọcEOFmọibackup. `AGENTS.md`/currentcheckpoints loaded, history07/09/10/15/17/18/19/20 đốichiếutheonguồn; earlierunrelatedcontent không làm lạivìexplicituserlimit. Source/hashartifact manifestkhôngsecret.
