# API ROS recovery — 2026-10-20T01:08:32.928759+00:00

Operator authorized one sudo systemctl restart agv-mobile-api.service with unchanged production. Precondition MUX STOPPED/disarmed/noowner/nolease/output00 and Bridge fresh R1/ACK not pending confirmed; MOTOR OFF operator confirmation retained. Restart executed exactly once, PID989→15400. tailscale0 UP. Journal ROS2 bridge started, health ros_ready=true/mock=false, mode MAPPING. /agv_mobile_api exists, /command/control exactly one API publisher; /cmd_vel sole MUX + Bridge subscriber. Bridge11895/MUX9410/LiDAR12746 unchanged. No other restart/source/network/config modification.

Fresh full agv-preflight exit0: MAPPING PREFLIGHT PASS, including ownership, TF, map/scan/IMU/EKF and idle checks in this observation window. Prior encoder-related FAIL not erased; no encoder investigation/reset/calibration or physical verification claim.

Fresh PWM topic samples0/0 and esp32_safety=true. API/MUX armed=false/noowner/nolease/output00. Bridge corefresh/stop_confirmation_pendingfalse. Last ACK remains original current-connection transaction1981.120070466→1981.159088878 (39.018ms), NOT a new ACK after API restart. No STOP command issued to manufacture fresh ACK. Existing manual authorization false with reason UART_ERR: TOO_LONG; motion not approved. No latch reset/receipt/ARM/nonzero.

Seven production+candidate hashes still match manifest. V3.2 NOT DEPLOYED, no staging changes. Evidence preflight_after_api.log, after_api_final.json. Before future V3.2 deployment: separate operator approval, refresh current safety/owner/STOP-proof gate; existing MIT_RUNTIME_ROLLBACK.md specifies exact API/Bridge/MUX reload and rollback. No physical MIT PASS.

---

# Mapping static restored — 2026-10-20T01:00:22.326414+00:00

Operator explicitly confirmed MOTOR OFF and approved existing ekf_promoted launcher only. Executed once with AGV_NO_ATTACH=1. Existing launcher performed its one Bridge restart after UART garbage/R1_prefix_present=False. One hung read-only ros2 topic echo /odom process PID9967 was terminated after timeout failed; no source edits/application reset/flash. Second Bridge PID11895 receives fresh R1. USB1 LiDAR PID12746, MUX PID9410. agv-command and agv-map-ekf exist, no teleop/Nav2 started.

Mapping data PASS: odom20.039Hz, IMU19.509Hz, EKF19.918Hz, scan10.022Hz, filtered10.025Hz, map0.544Hz. TF ownership/pairs PASS; no duplicate publishers. /cmd_vel sole totet_command_arbiter publisher + cmd_vel_usb subscriber. /command/control zero publishers: FAIL.

Current safety service success: core_telemetry_fresh=true, R1, stop_confirmation_pending=false, STOP sent1981.120070466/ACK1981.159088878 monotonic (39.018412ms, new current boot connection). PWM left/right topic samples0/0, esp32_safety=true. MUX STOPPED, armed=false, active/requested source and lease null, output[0,0]. Bridge owner_fault=false. No authorization issued; motion_permitted=false, approval reason UART_ERR: TOO_LONG after seq0 startup. Do not reset latch or claim motion GO. Snapshot stationary_verified=true is service observation only; preflight independently observed L18tick span and maxRPM16.05, so no physical standstill certification inferred.

Launcher final passive preflight FAIL: missing API authority publisher; idle RPM/noise and left counter span18. Do not audit/change encoder. Earlier separate preflight overlapped startup and is not final evidence; use startup.log final preflight output. API PID989 still ros_ready=false from old boot DDS tailscale0 absence, current interface UP. No API/network restart. Mapping components left intact.

Production7 files and V3.2 staged SHA match manifest, no deploy/build/test rerun. V3.2 pending exact API/Bridge/MUX replacement per MIT_RUNTIME_ROLLBACK.md, +356/-18 across7files; reload invalidates sessions; rollback exact backups/old overlays. Need separate deployment approval and valid current safety gate, not granted by static restoration.

Next approval needed: restart ONLY agv-mobile-api.service unchanged to retry ROS initialization with tailscale0 now UP; then read-only recheck authority/preflight. No guaranteed full preflightPASS because existing idle gates also failed. No ARM/nonzero/receipt/hardware action.

---

# Static mapping recovery — 2026-10-20T00:52:51.358692+00:00

Operator authorizes existing ekf_promoted static startup only; V3.2 deployment NOT authorized.
Read-only: boot 9a5273f2-485f-4757-a879-903612a1492f; API PID989 active HTTP, ros_ready=false, IDLE, armed=false, source_owner=null. No tmux, Bridge/MUX/LiDAR process or USB owner. ROS graph only /agv_oled_status; /cmd_vel and /command/control absent. Zero output/STOP ACK UNKNOWN because control stack absent, not inferred from API disarmed.

API journal root cause at 2026-10-19 18:32:42: tailscale0 unavailable during CycloneDDS domain/node creation. tailscale0 currently UP, API has retained failed ROS initialization. Per operator request no API restart/network change.

Existing start_mapping_tmux.sh ekf_promoted uses deployed teleop_session_150604Z MUX and mcu_stop_152537Z Bridge overlays, strict boundary + OPTIONAL_TELEMETRY, no auto teleop. V3.2 candidate not selected. Manifest production/staging hashes all match.

Startup NOT EXECUTED: current MOTOR OFF confirmation requested and pending. No preflight run against absent stack; no fresh STOP proof. No source changes, restart, serial open, approval, ARM, nonzero or historical tests.
Next: receive current motor OFF confirmation, recheck owners, run existing launcher once; API ROS failure remains explicit blocker for authority topology/preflight, no permission to repair API in this task. V3.2 remains staged; exact diff/reload/rollback in MIT_RUNTIME_ROLLBACK.md (+356/-18 across seven host files; API + exact Bridge/MUX owners only after separate approval and valid STOP proof).
