# Đối chiếu baseline11/10 với V3.2

## Đường chạy thành công11/10
Rawlaunch `~/.ros/log/2026-10-11-13-33-46-082889-tote-pi-33777/launch.log` ghi10process gồm map33780/AMCL33781/controller33782/planner33784/BT33786/smoother33787; Bridge33508 từlaunch13:33:30. BT13:40:41→13:40:53 và13:55:30→13:55:42GoalSUCCESS, controllerReachedgoal; mapserver ghi map10/10/104×105/.05. Chi tiết fullrawcopies/timestamp/SHA giữ ở../nav2_final_recovery/historical/.

Launcher hiệnhữu lúcđó: `start_nav2_tmux.sh`/`agv-nav`, resolvesselectedmap, BridgeUSB0→odom/IMU, LiDARC1USB1→scan, staticbase_linklaser yawpi/z.15, rồi `ros2 launch pi_esp32_bridge nav2_conservative.launch.py use_sim_time:=false map:=$MAP`. Backup11/10củalauncher vàNavYAML/API cófile/SHA trongold_baseline_sha.json; rawlaunchPIDs/sequence/maplog khớp. Khôngcó fullargv/completeparameterdump của13:40 cònlại đểkhẳngđịnh mọibyteconfigruntimecũ; khôngbịaSHAloadedcũ.

WebGoal: PIN → phiênWebSocketheartbeat → explicitARM/physicalcheckbox → preview/currentmap/passivereadiness → POST/api/v1/nav/goal confirmedpreview_id → ActionClientNavigateToPose(frame map,xy,yawQuaternion) → plannerNavFn/DWBFollowPath → /cmd_vel_nav → velocity_smoother → /cmd_vel → cmd_vel_usbUART115200 → ESP32. Baseline Bridge logpublish_odom_tf=true; AMCLmapodom, khôngEKFodomTF trongNavcũ. Khôngphục hồiboundary/tfownerlegacyđèlênV3.2.

APIbackup11/10đãcó commands_enabled/PIN/heartbeat, ARMowner, ROSsafetyfresh, mapAMCL/Navactive, RPM/PWMzero/STOPstate, noactiveGoal/cancel/mapload, explicitpreview/Goalconfirmed, naviarbiterinprocess, cancelaction/STOP/commandexpiry. UARTlegacyCMDtimeout phátzero vàMCUwatchdog dừng khi khôngcommand. Khôngcó signedNAVreview6checks/currentbootUARTsessionreceipt hay ROSsoleMUX. APIcũcòn/ cmd_velpublisher đểmanual/STOP, khôngđưađườngđó trởlại.

## Thành phần sau11/10 và phân loại vai trò

| Lớp | Khi bổ sung / vai trò | Quyết định |
|---|---|---|
| Approvalcommissioning15/10 | Signedoperator proof, trướcđâygắnsonar | SonarhiệnOPTIONAL, khôngáp lạicommissioningsonar; signedauth đangdùng thìgiữ. |
| MUX16/10 | Solecmd_vel/authority/sourcelease/deadman, giải quyết cạnhtranhWeb/Pi/Nav | Bảo vệthật, giữ nguyên. |
| Manualsupervised/openloop17–18/10 | Signedmanualscope, localidentity, táchencoderdataquality vớimotorcontrol | Giữ MIT/Pi vàdiagnostics, khôngdùngmanualreceiptchoNav. |
| NAVIGATION_SUPERVISED20/10 | SignedscopeNAV2, map/client/session/bootUARTbinding, odom/STOP/cutoff/obstacle/supervisionevidence | Bảo vệtựhành, khôngxóa chỉvìNav2cũtừngSUCCESS. Khôngđòtínhlạihardware. |
| Nhập lạipath/SHA và tickmap đãaccepted | Thủtục trùnglặp hiểnthị, khôngcungcấpbằngchứngmới | Đãhợpnhất trongWeb: mapaccepted auto táidùng chỉkhi combinedmaphashkhớp; cutoffautođiềnnguồn nhưngcheckgiữnguyênfalseđểoperator xácnhậnhiệulực. ServervẫnđọcfileSHA. |
| LẤYCONTEXT→KÝ→bấmNHẬNQUYỀNlầnnữa | Thủtục nhiềuthao tác trêncùngworkflow | KÝREVIEW&NHẬNQUYỀNNAV2 lấyfreshcontext/officialsignPOST rồigọisourceNAV2existing. KhôngARM/Goal; duplicateclickpendingguard. |
| ACK≤5s admission / lease /TTL /revoke | Proofdừngfresh khiadmitmotion, expiry/connectionfault bảo vệ | Giữnguyên, khôngtăngTTL. IdleACKoldkhôngPINexpiry. Oldfixpreflightordering/none-replay khôngđổi. |

## Gate còn thiếu — không gọi là regression planner
`navigation_review_payload` cần6checks+actualfileSHA, draftchỉmaptrue; noindependentdistance/yaw/loadedSTOP/currentobstacleacceptance. Cutoff17/18cóhistory nhưngcurrentNAVreviewoperatorchưaadopt/confirmcontinuity. `begin_navigation` chỉacceptNAVscope/session/map/bootUART/context/expiry; diskWEB010expiredkhôngNAVreceipt. Đây lànguồnNAVIGATION_REVIEW_REQUIRED; rollbacklegacy sẽxóabảo vệ chứkhôngsửachứngcứ. Khôngcóreviewapprovedcurrent thìkhôngsourceSELECTED/ARM.

KhôngcầncalibrateCPR/wheel/motor/IMU/TF/EKF/firmware/sonar haymapmới. BackupNavYAML11/10vàcurrentruntimecùngforward.10/angular.30/accel.25/decel-.30/progress.05m15s/goaltolerance.10/.70; khôngtínhtoántune lại. CurrentEKFownsodomTF vàMUXsolepublisher giữ.
