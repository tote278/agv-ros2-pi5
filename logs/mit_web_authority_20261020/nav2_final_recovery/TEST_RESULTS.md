# Verification — 2026-10-20T15:27:42.885732+00:00

## Mới thực hiện, chỉ read-only / unsigned validation
- nav_preflight.log: actualexit0 **NAV PREFLIGHT: LOCALIZED_READY**. Map10/10valid/104x105/.05, SLAMOFF, EKFodomTF+AMCLmapTF,8lifecycleactive, /odom20.08Hz/scan10.06Hz/IMU19.23Hz, timestampsfresh. PWM0/0 và existingRPMmax0 quan sát trongpreflight, khôngauditencoder/tuning/motiontest.
- cmd_vel_topology.txt/control_topology.txt: một /totet_command_arbiter publishcmdvel → /cmd_vel_usb; một /agv_mobile_api publishcommandcontrol → existingMUX. Actioninfo một /bt_navigator server, APIclienthiệnhữu; khôngGoal.
- Paramdump actual: DWBmax_vel_x.10, velocitysmoothermaxlinear.10; SimpleProgressChecker .05m/15s; goalcheckerxy.10m/yaw.7rad. Đây là configuredtolerance, khôngphysicalprecisionmeasurement. Local/globalObstacleLayerenabled, /scan marking/clearingtrue. BTerror_code_names khớp follow_path/compute_path, defaultdirectXML; API gửi explicitboundedWaitBT trênofficialGoal hiệncó. Khôngretune/activatebehavior.
- runtime_verification.json: actualHTTPROSreadytrue/mockfalse, Navready/AMCLlocalized, anonymousWS telemetry/pong, unsignedreviewGET401AUTH_REQUIRED; notREAL_PINPASS. NoactiveGoal/owner/lease, disarmed/ZERO. ObserveoldACK~4814.8s/latency19.741ms; **notfresh**, khôngfakeACK/newSTOP.
- issuer_draft_validation.json: officialPUREpayloadvalidator rejectsrealcurrentdraft forpendingphysicalchecks. No key/signaturecall, no load/ARM/sourcechange. Vìcheckfailtrướcsessionfieldcheck, khôngclaimcurrentPINbindingvalidated.
- production_sha_check.json:13guardedproductionfiles stillMATCH previousreceipts (API/issuer/MUX/Bridge/WebUI/Pi/map). served_ui.json GET/control/JSexactSHA/no-store đúng deployedNav2UI.
- historical_goal_sources.json/rawcopies: rawNav11/10Goal+controller+map/UART chứngminhexecutionSUCCESS lịch sử. KhôngthửGoal mới, khôngbagreplay.

## Receipt cũ giữ nguyên — KHÔNG chạy lại
`../nav2_acceptance/fake_chain.log`:1focusedfakechainPASS/1.32s, officialissuer/verifier/API+fakeSTOPACK/SELECTED/fakeARM/confirmedGoal/realfeedbackcallback/CancelSTOP/TTL. CurrentAPI/issuer/MUX/BridgeSHA matches receipt, testfileSHA saved inprovenance. `../web_release_nav2_fix/`21targeted và `../web_nav2_only/`8UIgroups PASS lịch sử giữnguyên, khôngtínhnhưtestmớiphiên này. No45/59/21rerun/fullbuild.

## Chưa xác minh
RealPINauthority/realNAV2SELECTED/ARM/Goal/Cancelunderload chưathực hiện; currentPHYSICALGOALNOT_VERIFIED. Realglobal/localpath/ETA có thể0/null khiIDLE, khôngfakedata. No stoppingdistance/odomaccuracyPASS từrates/lifecycle/ACK. Khôngproductiondiff/reload/build nên không cầnrollbackprocess; chỉ docs/evidence thêm dướifolder này.
