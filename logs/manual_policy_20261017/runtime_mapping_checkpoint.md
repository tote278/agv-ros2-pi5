# Runtime mapping checkpoint - 2026-10-17

## Runtime observation

- Read-only inspection at 2026-10-17 04:27 UTC. ROS 2 Jazzy, domain 7, CycloneDDS.
- API PID 18500 and OLED PID 974 are active. Existing `agv-command` tmux session owns MUX PIDs 14796/14797. Existing `agv-map-ekf` session owns Bridge PID 16744, EKF PID 16940, LiDAR PID 17130, SLAM Toolbox PID 18031, and the existing mapping helper nodes. No duplicate owner was started during this inspection.
- `/dev/ttyUSB0` is held only by Bridge PID 16744; `/dev/ttyUSB1` only by LiDAR PID 17130.
- API reports `mode=MAPPING`, `ros_ready=true`; odom/EKF about 20 Hz, scan/filtered scan about 10 Hz, map about 0.5 Hz. TF `map -> odom -> base_link -> laser` reports OK. Nav2/AMCL are not required for mapping. The selected saved map is not the live SLAM map (`selected_map_matches_live=false`, `loaded_map_yaml=null`); preserve old map files and save any new map under a new name after operator acceptance.
- `/cmd_vel` graph has exactly one publisher (`totet_command_arbiter`) and one subscriber (`cmd_vel_usb`).

## Candidate identity

- Bridge process executable and loaded prefixes point to `logs/manual_policy_20261017/install`; MUX executable and prefixes point to the same candidate overlay after the existing overlays.
- API PID 18500 runs the reviewed `mobile_app/backend/agv_mobile_api.py` source.
- SHA-256: API `27b4448908e02466af18771068d458f98a3f7834aebca34a714ec8bed3d0796e`; Bridge `4d9c7e2bc2b7410874be510915624ba859273d85f11341caabff531e8832c890`; MUX `df99d0804a7743a74d6adc9e00495ad51951d48c788eb35a774a033d2445e7b0`.

## Static safety state

- `armed=false`, `commands_enabled=false`, `motion_permitted=false`; no source, lease, or valid manual approval. No velocity command was sent by this inspection; motor authority was not enabled.
- Fresh ESP32 telemetry reported `safety_stop=true`, both RPMs 0, both PWM values 0. Bridge reports STOP confirmation not pending, `last_stop_sent_mono <= last_stop_ack_mono`, and `stationary_verified=true`. This is software/telemetry evidence only, not proof of physical cutoff or loaded stopping distance.
- Manual approval is revoked/unauthorized with reason `UART_ERR: TOO_LONG`. Bridge log shows a startup burst of R1 checksum mismatch followed by `TOO_LONG` at sequence 0; current error age is several minutes and no newer event appeared in the captured log, but the transport latch remains.
- MUX phase is `STOPPED`, output remains zero, `healthy=false`, reason `Command graph ownership invalid`. MUX started before Bridge; the graph was incomplete at startup, which is consistent with fail-closed revocation. Current graph has no reported errors, but do not infer a motion-ready lease from that.
- Manual gate currently fails: `MANUAL_APPROVAL` (`UART_ERR: TOO_LONG`), `COMMANDS_ENABLED` (live commands locked), `MUX_OWNER` (no selected lease), and `MODE_SOURCE` (no WEB/KEYBOARD source). Physical stop feedback is unavailable. Historical abnormal RPM at PWM=0 remains unverified; current RPM is zero, but no physical test was done.
- Ultrasonic role remains `OPTIONAL_TELEMETRY`; no ultrasonic commissioning or changes were performed.

## Decision and next safe step

- Runtime mapping/telemetry: PASS for software observation. Manual teleop/motion readiness: FAIL. Actual movement: not attempted; distance 0 cm.
- Do not reload or duplicate owners while the current graph is live. Do not select a source, create/sign approval, enable commands, ARM, or publish nonzero velocity until Bridge transport recovery has been explicitly reviewed and an operator with physical access verifies floor clearance, a real motor-power cutoff, physical STOP, key release/deadman, command timeout, disconnect behavior, and loaded stopping distance. Any recurrence of RPM while PWM is zero or inability to prove stationary blocks the trial.
- `agv_context_audit.py check` remains `ready=false`, `fully_read=0`; the full daily documentation audit is outstanding. No suites or builds were rerun because this turn changed no production code.

## Zero-only recovery check - 2026-10-17

- No production files, firmware, serial configuration, or hardware were changed. No owner was restarted and no second Bridge/MUX was started.
- Source review confirms each received ESP32 `ERR` calls `lock_transport_motion`, revokes cached permission/commands, and sends only zero. The observed startup event is exactly one `ERR(seq=0, TOO_LONG)` after a burst of invalid R1 checksums. At 2026-10-17 04:45 UTC, API reported `esp32_error_count=1`, `last_error_age_sec=1336`; at the follow-up check the age was 1424.5 seconds. The count and last-error diagnostic remain historical; no later ERR appeared in captured Bridge output.
- Offline encoder inspection: a current zero `CMD` frame is 31 bytes; the repository's firmware candidate has `RX_LINE_CAPACITY=192`. This does not establish the firmware actually flashed to the ESP32, so it is not a root-cause proof for the original overflow.
- Called existing `/robot/revoke_motion` Trigger once. It returned success, changed authorization reason to `OPERATOR_REVOKE`, and recorded the prior `UART_ERR: TOO_LONG` in the bounded revoke audit. A fresh zero transaction had `last_stop_sent_mono=6113.7779`, ACK `6113.7892`, `stop_confirmation_pending=false`, `stationary_verified=true`.
- Published exactly one `std_msgs/Bool(data=true)` to existing `/command/stop` for an end-to-end MUX -> Bridge -> ESP32 STOP-only check. Result: fresh transaction sent at monotonic `6143.3191`, ACK `6143.3296`; STOP pending false; safety_stop true; RPM/PWM all zero. MUX phase remains STOPPED with `reason=Priority STOP`, `healthy=false`, `graph_errors=[]`, and output `[0.0, 0.0]`. `healthy=false` is expected without a selected source and signed manual approval; do not restart it or bypass that gate.
- `/cmd_vel` still has exactly one publisher (MUX) and one subscriber (Bridge); ttyUSB0 remains owned only by Bridge PID 16744 and ttyUSB1 only by LiDAR PID 17130. ARM=false, `commands_enabled=false`, no lease/source, no approval, and no nonzero command were issued.
- Recovery status: zero-only transport/STOP path PASS; active UART error recurrence NOT OBSERVED; historical `TOO_LONG` diagnostic retained; motion readiness FAIL/CLOSED. Physical cutoff, loaded motor stopping, and the historical firmware-side overflow cause remain unverified.
- Operator may power the motor supply only for a stationary physical safety acceptance after being physically beside the robot, confirming a clear test area, an independent cutoff within reach, and the above fresh STOP/RPM/PWM state. Keep ARM=false, no selected source/lease and no nonzero command. Do not attempt vehicle motion until a separate operator authorization after physical STOP/deadman/timeout/disconnect/stopping-distance acceptance; any new UART ERR or RPM while PWM=0 cancels the test.

## Runtime recheck and zero-only STOP - 2026-10-17 05:05 UTC

- Read-only owner check: tmux `agv-command` and `agv-map-ekf` remain active. MUX PID 14796, Bridge PID 16744, EKF PID 16940, LiDAR PID 17130, SLAM PID 18031, API PID 18500 (`agv-mobile-api.service` active), OLED remains existing. `/dev/ttyUSB0` has only Bridge PID 16744; `/dev/ttyUSB1` only LiDAR PID 17130. No owner restarted or added.
- Bridge/MUX runtime `AMENT_PREFIX_PATH` starts with `logs/manual_policy_20261017/install`; Python editable build links resolve to the current Bridge/MUX source. API runs current `mobile_app/backend/agv_mobile_api.py` from the workspace systemd unit using base workspace ROS overlay. ROS env is Jazzy, domain 7, CycloneDDS. Source SHA remains Bridge `4d9c7e2b...8832c890`, MUX `df99d080...2445e7b0`, API `27b44489...3d0796e` (full hashes are in existing `after_sha.json` / current source files).
- ROS/API: `/api/v1/health` OK, `mode=MAPPING`, `ros_ready=true`; odom/EKF about 20 Hz, LiDAR/filtered scan about 10 Hz, map about 0.5 Hz. API TF checks OK. `/cmd_vel` has exactly one MUX publisher and one Bridge subscriber. `/tf` writers are EKF + SLAM Toolbox (two endpoints on the same SLAM node); `/tf_static` has one static-transform publisher. Nav2/AMCL are off/not required for manual mapping.
- Before zero-only STOP, UART had `esp32_error_count=1`, last `TOO_LONG`, seq 0, age about 2442 s at 05:03 UTC; no later error was observed. Current core telemetry was fresh, STOP pending false, strict boundary owner_fault false. This is a historical diagnostic with no observed recurrence, not a verified root-cause fix or evidence that firmware buffer source matches the flashed binary.
- Executed existing `/robot/revoke_motion` Trigger, then exactly one `true` on `/command/stop`. Latest Bridge transaction: send monotonic 7239.1191, ACK 7239.1295 (~10.4 ms), pending false, stationary_verified true. API then reported `IDLE`, output velocity zero, ESP32 safety_stop true, both RPM 0 and both PWM 0. MUX remained `STOPPED`, reason `Priority STOP`, output `[0,0]`, `graph_errors=[]`, no selected/requested source or lease. `healthy=false` is consistent with fail-closed state; no attempt was made to alter it.
- Live gates: approval unauthorized/revoked (`OPERATOR_REVOKE`, no allowed sources, no expiry); Bridge reported operator approval key unavailable in revoke diagnostics. API `commands_enabled=false`, PIN invalid, no authenticated control WebSocket/lease, `ARM=false`. API arm gate fails `MANUAL_APPROVAL`, `COMMANDS_ENABLED`, `MUX_OWNER` (no selected lease), `MODE_SOURCE`; UART_R1, STOP proof, strict boundary, ESP32 safety, ROS telemetry, zero telemetry, STOP server/latch and idle-command checks PASS. No approval/source/ARM/nonzero was created or sent.
- Current physical motor-supply state, physical STOP/cutoff function, wheel restraint, and loaded stopping distance remain NOT VERIFIED by software. Operator must confirm beside the robot: flat controlled clear area and no people in path; physical STOP and independent motor cutoff reachable and functionally checked; wiring/connectors visually sound and wheels show no uncommanded movement. Only after that confirmation may the operator choose to power motors for stationary acceptance, while ARM=false, no source/lease/approval and zero commands remain in force. Any wheel motion, new UART error, or RPM with PWM=0 means cut motor supply and NO-GO. This is not motion approval.
- Markdown context audit is still incomplete: `agv_context_audit.py check` after acknowledging only files actually read reported `ready=false`, `fully_read=10`, `required=97`. The daily audit and remaining workspace Markdown were not acknowledged or represented as read; do not treat process compliance as PASS.
- Source/config/build/tests were not changed or rerun. No Git metadata exists. This entry records live runtime evidence only.


## Tiếp quản P0 sau reboot — 2026-10-17T11:09:16.177997+00:00

Source9file khớp after_sha.json; không sửa production code/config, không test/build
lại. Issuer chính thức có MANUAL_SUPERVISED, key riêng không dùng MUX key; đã
kiểm source/CLI, không tạo signer/key/receipt. Receipt61 raw là policy trước fix
Bridge-serNone; currentBridge25 theo final_review_checkpoint/SHA, issuer37 theo
operator/API bàn giao (raw bound receipt chưa thấy trong thư mục evidence đã đọc).
Không cộng các counts thành suite mới hoặc tuyên bố vừa testPASS. Build2packages
5.44s và rebuildBridge returncode0 có sẵn, không build lại.

Boot mới f3bee7d8-0dc6-45bd-89c3-219b4f195fc7: ban đầu không tmux/coreowners, chỉ HTTPAPI985; API ROS init
fail tại boot vì tailscale0 chưa sẵn sàng. Totet xác nhận MOTOR OFF và DUYỆT startup
tĩnh+restartAPI nếu cần qua reply hiện tại; chỉ dùng phạm vi này, không motion.
Đã dùng runbook staging đã pin manual_policy/install, MUX trước Bridge; API6415
reload riêng, PIN giữ nguyên/session phải đăng nhập lại. Không launcherlegacy,
không owner trùng. Bridge8492 USB0, MUX6338 solecmd_vel, EKF8706, C1 8929 USB1,
SLAM9788. Nav2/AMCL off, BridgeTFfalse/stricttrue/OPTIONAL_TELEMETRY.
Lần mởBridge đầu BAD_FRAMEseq0 và thiếuodom; existingboundedretry1lần phục hồi.
OwnerBridge mới báo errorcount0 qua capture, lỗiđầu giữ nguyên evidence; không
claim coldUARTrootcausefixed. Không encoder/power/sonar investigation.

LIVE25s: odom20.04/EKF19.97Hz, scan/filtered10.02Hz, map0.50Hz; TF
map→odom→base_link→laser đúngowner. General safetyfresh/owner_faultfalse,
STOPACK≈33.81ms/pendingfalse/stationarytrue/RPM+PWMzero.
Muxgrapherrors[]/outputzero/armedfalse. API GET+anonymousWS PASS live map/scan/TF.
Chưa chứng minh physicalcutoff/braking/điều khiển thực bằng capturetĩnh này.

Ultrasonicisolation source+reusedfakecasesPASS; không commissioning/ACKsonar
trong manual gate, không quay lại sensor tests. Real physical disconnection
NOT_TESTED; không khẳng định ultrasonic là replacementcollisionprotection.
Gate còn chặn: MANUAL_APPROVAL, COMMANDS_ENABLEDfalse, MUX_OWNER(nolease),
MODE_SOURCE(noselectedsource); NAV2_LOCALIZATION NOT_REQUIRED_IN_MAPPING.
Operatorkey và motionreceipt đềuABSENT tại defaultprivatepaths; không provision.
Approval cũ không tái dùng sauboot này. ENCODER_DEFERRED_NOT_VERIFIED, fault giữ.

Prepared ONLY commands_enable_NOT_APPLIED.diff cho1YAMLkey; chưa apply/reload
gate. Runbook teleop_acceptance_NOT_EXECUTED.md ghi rõ operatorchecks/scope/TTL
<=300s/context4ID, KEYBOARD trướcWEB, approval/source/ARM/motorpower/motion riêng.
Không --set-control-pin, không fakephysical_checks để bootstrap phép thử cònthiếu.
Operator alone dùng tools/manual_teleop.sh --linear0.03 --angular0.05 sau khi
đượcphép; không chạy script/keyboard/newpublisher trong chặng này.

NEXT ONE ACTION: operator đứng cạnh robot kiểm cutoff/STOP độc lập trong trạng
thái MOTOR OFF; chưa cấp motion/ARM/globalenable/source approval. Mapping giữ
chạyđểgiám sát, không save/overwrite/finalmap/Nav2. MOTION_NO_GO.
DailyMarkdownaudit vẫnINCOMPLETE riêng, không audittràn/scandocs/PASSgiả.
Evidence: logs/manual_policy_20261017/resume_20261017T110630Z/ (authorization,source_match,owners,steady,API,proposedpatch).


## Operator cutoff confirmation — 2026-10-17T11:14:09.776041+00:00

Totet trả lời “kiem chung r, tiep tuc lam di” cho yêu cầu kiểm STOP/cutoff.
Ghi nhận OPERATOR_REPORTED; không tự nâng thành đo motor/braking/deadmanPASS.
Read-only recheck mappingLIVE, sameUSBowners8492/8929, MUXgrapherrors[], zerooutput,
ARMfalse/commands_enabledfalse, R1errorcount0/ACKsettled/stationarytrue/RPM+PWMzero.
Draft từ issuer chính thức: physical_cutofftrue theo reply, checks command_loss_stop/
supervised_trial vẫnfalse, approvedfalse/provenanceUNVERIFIED, firmware/hardwareSHA
chưa điền. Không ký/tạo key/activate/source/ARM/nonzero.
Đang xin duyệt RIÊNG bật1keycommands và reloadAPI; MUX/Bridge/SLAM giữ nguyên.
Evidence operator_cutoff_confirmation.json/manual_review_DRAFT_NOT_APPROVED.json
trong logs/manual_policy_20261017/resume_20261017T110630Z. MOTION_NO_GO.


## P0 Keyboard software deployment — 2026-10-17T11:20:29.061704+00:00

Totet phê duyệt rõ oneYAMLkey false→true, APIreload, officialissuer if real evidence,
disarmedsourceKEYBOARD; không ARM/nonzero. Backup exactconfig trong logs/manual_policy_20261017/keyboard_deploy_20261017T111711Z,
diff chứng minh chỉ safety.live_commands_enabled đổi; PIN/secretfiles không đổi.
API12054 reload riêng, commands_enabledtrue/modeMAPPING/ARMfalse. Bridge8492/MUX6338/
EKF8706/C18929/SLAM9788 giữ PID/ports/TF. Không production source changes/build/tests.

Officialissuer directcall `python3 tools/commissioning_operator_approval.py --scope
MANUAL_SUPERVISED --template` PASS import; lỗi trước là embeddedimport thiếu tools
trong sys.path, không sửa issuer source đãPASS. Issuer37 giữ reportedreceipt cũ,
không rerun. ReadonlyBridgeparameters xác nhận operator.key/motion_approval.json
ở ~/.config/totet/ultrasonic_commissioning, cả2ABSENT. Chỉ MUXkey hiện có, deliberately
không reuse/replace. Unsigneddraft officialverification exit2 APPROVAL_BLOCKED,
không --issue, không nạp /robot/authorize_motion. Thiếu command_loss_stop/supervised_trial
physicalconfirmation và actual firmware/hardware evidenceSHA; không fakechecks/
SHA/provenance hoặc coi cutoff confirmation là toànbộacceptance.

Totet thao tác thật PINcũ/chọnKEYBOARD và trả lời “da chon”. Runtime KEYBOARD
SELECTED/leasepresent/armedfalse/outputzero/grapherrors[]. OnecmdvelMUXpub+oneBridge
sub, oneprivatekeyboardpub. SafeKeyboardPID13261 chờoperator ở agv-map-ekf:10,
limits0.03m/s+0.05rad/s; Codex không gửi keyláixe hoặc nonzero. FreshSTOPACK
~11.96ms/stationarytrue. PIN thực tế đăngnhập/chọnsource thànhcông.
Không tắt/restart existingstack. User phải giữ WSheartbeat; mấtkết nối thu hồi lease.

ARMgate chỉ còn MANUAL_APPROVAL. Commands/source/transport đãđạt không là motion
acceptance. Receiptchưaký/chưanạp; MOTOROFF/ARMfalse/MOTION_NO_GO giữ. Không audit
encoder/power/sonar/AI/Nav2/UI; existingfaults unchanged. Blocker cần evidence/operator
key hợp lệ trước bước ARM riêng; không ký acceptanceđầyđủ để bootstrap test thiếu.
Evidence logs/manual_policy_20261017/keyboard_deploy_20261017T111711Z/progress.json, keyboard_selected_verified.json, config.diff,
issuer_validation_NOT_ISSUED.log, bridge_approval_parameters.txt, topicowners.


## Operator-key provisioning/schema/evidence — 2026-10-17T11:30:07.384543+00:00

Totet explicittaskitem2 cho phép provisioning. Officialissuer --init-key/name totet/
operator-approval-confirmed đã tạo real cryptographic32byteoperator.key, mode0600,
parent0700, UID1000, separatefileMUXkey. No secretlog, no receipt/activation/ARM.
No runtime restart/source/config change/tests/build. Source/verifier reuse receipts.

SchemaMANUAL không sonar/USTanchor/commissioningtoken/geometry hoặc bắt buộc
ROMreadback currentboot; haiSHA là signeddeclarations validhex, không attestation
tự động. No newgate hoặc bug được chứng minh; không sửa code đãPASS.
Evidence09Oct physicalforward+STOP có thật nhưng timeout/deadman receipt đượcđọc
là isolated no motorsubscriber; không autođổi thành currentmotorcommandlossPASS.
Readback12Oct firmwarefa720... có thật, khác candidate3acf... đãrehashmatchdisk;
chưaproof currentfirmwarecontinuity. Không mởserial/reset/readback/flash mới.
Hardwaremanifest đượcoperatorreview chưađịnhdanh, không yêu cầu sonarGPIO/geometry.
Physicalcutoff operatorconfirmed; command_loss_stop và điều kiện supervised_trial
cầnreview thật. supervised_trial=điềukiệnthửcógiámsát, không completedtrialnewgate.
Không đòi lặp evidence cũ hợp lệ khi chứng minh được continuity.

Current source đãSTOPPED/nolease khi recheck, không dùng snapshotKEYBOARD cũ đểký.
commands_enabledtrue/ARMfalse/outputzero/graphclean/mappinghealthy, stationarytrue.
Trước ký phải actualsourceKEYBOARD hoặcWEB theo scope, current4contextIDs +TTL<=300s.
Draft unsigned/unapproved đã chuẩn bị bằng officialtemplate, khôngsign/activate.
Operatorcommands chính thức trong logs/manual_policy_20261017/approval_provision_20261017T112750Z/operator_steps_NOT_EXECUTED.md.
NEXTsingleaction: operator hoànthiệnreviewvật lý/đưaevidencefiles cóthật cho cácmục
cònthiếu; khôngARM. ENCODER_DEFERRED/sonarOPTIONAL/protection unchanged/NO_GO.


## Reboot recovery + INITIAL_TRIAL offline — 2026-10-17T15:13:55.910254+00:00

Boot 17cd24b4-2774-4790-85f5-9ce162b90eda độc lập bootcũ. Key32byte0600/parent0700/MUXdistinct còn
hợp lệ; không tạo key mới.9SHA khớp baseline trước sửa mới. Globalcommands vẫntrue,
ARMfalse. Totet hiện tại xác nhận MOTOROFF/duyệtstartup tĩnh. Existingrunbook
MUXtrướcBridge, đúngstagingcũ/manual_policy, ekf_promoted. API984 đãROSinitialized
nên giữ, khôngreload/PINchange. Lần graphdiscovery đầu topic chưa thấy: thao tác
đầu dừng trước mapping; retryprobe sau xác nhận soleMUX, khôngstartupMUXtrùng.
Một boundedBridge retry hiệnhữu do odomgate; startup BAD_FRAMEseq0 giữhistory.
MappingLIVE/odom20.01Hz/scan10.01Hz/map/TF PASS, solecmd_vel, ownerfaultfalse;
STOPACK~10.44ms/stationarytrue/RPM+PWMzero. ERRcount1startup không claimfixed.
Capture tĩnh không là motorstop/brakingacceptance. Evidence logs/manual_policy_20261017/reboot_final_20261017T150153Z.

Đã xác nhận circular-admission nếu command_loss_stopphysical phảiPASStrướccấp
quyền lầnthử đầu: issuer MANUAL_CHECKS và verifier physical_checks alltrue;
legacyMOTION_TEST đòi sonarcommission, không là đườngtrialOPTIONAL. StaticACK/
faketests/09Octforward không tự là currentmotorcommandlossPASS. Không giảcờ.
Totet đã duyệt riêng “Duyệt sửa offline và targeted tests” cho INITIAL_TRIAL.

ĐÃ IMPLEMENT OFFLINE trong4file hiện hữu: issuer, AuthorizationGate, CmdVelUSB,
MUXnode; newtest tools/tests/test_initial_trial_manual.py. SameMANUAL_SUPERVISED
scope/key/binding/revoke. Signedacceptance_stageINITIAL_TRIAL giữ command_loss_stop
false, cutoff+supervisedtrue thật, KEYBOARDonly, TTL<=60s, fixedsignedlimits
linearabs<=.03/angularabs<=.05. Bridge/MUX harddeny vượtlimit→STOP/revoke;
không chỉ CLIlimits. Fullacceptance mặcđịnh giữ all3checksTrue, TTL300, oldlimits;
compatibilitynan→zero unchanged đã RED→GREEN regression. Khôngnewcontroller/
framework/sensorcommission; không độngencoder/firmware/Web/API/Nav2.

42 NEW testsPASS0.91s, nooldsuitesrerun. Full2packagebuildPASS6.49s; finalBridge
sourcefixbuildPASS3.66s; stagedimport+syntaxPASS. Diff/backup/before+afterSHA,
officialCLIinitialtemplate, runbook trong logs/manual_policy_20261017/initial_trial_20261017T150501Z. Secretkhônglog; synthetickeys/
receipts chỉ tempfiletest, không sản xuất receipt thật hoặc gọiactivation.
RuntimeBridge/MUX vẫn OLD_RAM policy/ctxsourceSHA99c4516c...; KHÔNGreload initial
policy, không ký/nạpapproval/ARM/nonzero. Approvaloffline không là runtimepolicy
deploymentapproval. Newreviewdraft allphysicalfalse/sourceSHAUNVERIFIEDpending
deploy; currentmotorOFF+ARMfalse flags theoactualreply/read đượcghi đúng.

Hardwareidentitydraft từ actualUSBudev/config, chưareviewphysical; oldimagefa720
readback kháccandidate3acf, cần existingflashreceipt/continuity thật; khôngmặcđịnh
ROMreadbackmới hoặc sonargeometrygate. supervised_trial là điều kiện thử hiện tại,
không completedtrialtrướcapproval. command_loss_stop được thử trong initialtrial
rồi fullacceptance sau, không giảđãPASS.
NEXT: duyệt controlledruntime migration CHỈ Bridge+MUX sang logs/manual_policy_20261017/initial_trial_20261017T150501Z/install, giữ
EKF/SLAM/C1/TF/API/PIN; currentcontext/sourceKEYBOARD phảilấy mới ngaytrướcký.
Sau deployment cần actualcurrentcutoff/supervisedconditions + reviewedFW/HWproof
rồi officialinitialreceipt; operatorARM/motion riêng. Noautomaticrenew/upgrade.
ENCODER_DEFERRED/OPTIONAL/MOTION_NO_GO; dailyfullMarkdownaudit vẫnINCOMPLETE
separate task, khôngPASSgiả.


# TOTET — 2026-10-17T15:45:55.898182+00:00: INITIAL_TRIAL RUNTIME DEPLOY PASS (NOT ACTIVATED)

Boot 17cd24b4-2774-4790-85f5-9ce162b90eda; operator approved staging Bridge/MUX reload,
MOTOR OFF confirmation reused from this same boot, not inferred from ROS.
Staged INITIAL_TRIAL code loaded: Bridge14228/MUX14058/passiveNav2adapter14059;
source fingerprint 2ce9cd30157835d11aa49e20236334801c7d033e84eba97734343422220f619b. New epoch/connection recorded in
logs/manual_policy_20261017/initial_trial_deploy_20261017T154209Z/deployment_result.json, MUST resample before any future signing.
API984/EKF6641/C16837/SLAM7646/staticTF4520 unchanged; PIN/config/maps untouched.
MappingPASS/solecmdvelMUX/strictBridgeTFfalse/OPTIONAL_TELEMETRY; R1 ERRcount0 this
new Bridge session, fresh STOPACK63.45ms/stationarytrue/ownerfaultfalse.
25s live observer: odom/EKF20Hz, scan_filtered10Hz, map~0.53Hz, requiredTFpairs;
no nonzero observed, ARMfalse/sourceNONE/commands_enabledtrue/receiptNOTSIGNED.
SourceSHA match42test/buildreceipt; no code edits/test reruns/rebuilds this deploy.
Old Bridge launch escalated timeout SIGINT/SIGTERM to childSIGKILL; old MUX SIGINT
shutdown traceback preserved. Both owners fully gone/released before replacement,
no duplicate. DeploymentPASS, no rollback; not claiming shutdown anomaly fixed.
INITIAL_TRIAL softwareREADY_DEPLOYED; actual trialBLOCKED by real physical review,
FW/HWidentitycontinuity, no signedreceipt/sourcelease/operatorARM. command_loss_stop
may remainfalse honestly for initialstage; cutoff+supervision still require actual
current operator confirmation. Default FULL_ACCEPTANCE status without receipt is
expected; policy branch loaded != accepted initial authorization. MOTION_NO_GO.
Next exact action: operator reviews logs/manual_policy_20261017/initial_trial_deploy_20261017T154209Z/INITIAL_TRIAL_PHYSICAL_CHECKLIST_NOT_APPROVED.md.
No commissioning/encoder work/firmwarechange/ARM/nonzero/AI. Historical logs retained.



# TOTET — 2026-10-17T16:03:17.819779+00:00: INITIAL_TRIAL SOFTWARE READY / REAL UPLOADER FOUND

No runtime restart/sourcelease/receipt/ARM/nonzero, no old tests/build rerun.
User power rule appended to AGENTS.md: totet manages motor power, enables only
at actual trial/mapping; no repeated motor-power questions during software work.
No STOP/watchdog/deadman/lease/UARTACK/interlock modifications.
Actual 12Oct uploader FOUND at logs/ultrasonic_deployment_20261012_1142/flash_20261012_1148/flash_write.log:
app0 0x10000/296400bytes/hashverified, linked checkpoint and recorded HELLO/TEL.
Firmware image SHA3acf70a0ece42efe3ea1ac287a5d1c9c6748db5a6ad691bfaed36ce6b06f0d7d;
image/uploadlog/boot-summary match historical evidence SHA manifest. Earlier
'missing uploader' assertion corrected; preflash fa720 image is rollback history.
Review evidence fields firmwareSHA+actual current USB/config hardwaremanifestSHA
filled in logs/manual_policy_20261017/approval_ready_20261017T160159Z/review_INITIAL_TRIAL_EVIDENCE_FILLED_NOT_APPROVED.json.
Physical provenance/approval/cutoff/supervision remain PENDING (schema false),
current firmware/hardware continuity needs real review, not arbitrary new SHA.
command_loss_stopfalse honest for initial; true only after measured accepted trial.
Existing operator key32bytes0600/parent0700/distinctMUX and official issuer import
READY; source SHA matches 42test/build receipt, no new software bug identified.
Current commands_enabledtrue/ARMfalse/outputzero, no receipt, no selectedsource.
API984/MUX14058/adapter14059/Bridge14228/EKF6641/C16837/SLAM7646 unchanged.
Exact official KEYBOARD/context/sign/load/operatorARM/short-trial/STOP/revoke/full
acceptance/mapping steps in logs/manual_policy_20261017/approval_ready_20261017T160159Z/OPERATOR_INITIAL_TRIAL_STEPS.md (NOT EXECUTED).
Next: operator accepts actual outstanding physical checks and identity continuity;
then PINKEYBOARD/currentcontext/namedapproval. No new research or framework needed.
ENCODER_DEFERRED/OPTIONAL_TELEMETRY/MOTION_NO_GO preserved until real acceptance.



# TOTET — 2026-10-17T16:14:12.573697+00:00: INITIAL_TRIAL0.05 OFFLINE PASS / RUNTIME STILL0.03

At intake current manualauthorizedfalse/ARMfalse/sourceNONE/outputzero,
blockerMANUAL_APPROVAL_OR_TRANSPORT_PENDING. No motor torque conclusion.
User requested .05m/s initial linear cap, unchanged .05rad/s angular. Minimal source
changes AuthorizationGate constants/predicate + MUX signedmetadata constant;
issuer imports newconstant, CmdVelUSB delegates check, teleop supports --linear.05
without script/default change. Signed old.03 metadata rejected by newpolicy.
19targetedPASS/31deselected; stagedBridge+MUXPASS4.59s; syntax/importPASS.
No suite42rerun/encoder/PWM/firmware/sonar/STOP/watchdog/deadman/lease/TTL changes.
Evidence/backup/before-afterSHA/diff/build/RED-GREEN in logs/manual_policy_20261017/initial_trial_speed005_20261017T161238Z/.
NO DEPLOY/restart/grant/source/ARM/nonzero. Current RAM fingerprint2ce9cd...619b
and .03 policy unchanged; new source/issuer/staging.05 NOT for oldcontext signing.
Wait explicit operator motorOFF/disarmed deployment condition before owner-safe
Bridge/MUX-only reload. API/EKF/SLAM/C1/TF/PIN/maps preserved. New receipt/current
context/physicalchecks still needed; do not edit/replay old signed tokens.
Future operator command ONLY after accepted newpolicyreceipt/operatorARM:
./tools/manual_teleop.sh --linear 0.05 --angular 0.05
Runbook logs/manual_policy_20261017/initial_trial_speed005_20261017T161238Z/DEPLOYMENT_PENDING_AND_OPERATOR_COMMAND.md.
MOTION_NO_GO/ARMfalse/encoderDEFERRED/sonarOPTIONAL retained.



# TOTET — 2026-10-17T17:28:24.914008+00:00: +0.20 MAPPING BLOCKED BY KNOWN FIRMWARE PATH

Read-only limit-chain review, no code/config/policy edits or runtime restart.
User requested forward+0.20 only, reverse/angular unchanged, stop iffirmwareblocks.
Firmware app3acf...06f0d7d linked to real12Oct app0 uploader; candidate source/binary
hashesmatchmanifest. Parserabsmax0.60 is NOT mapping-speed support: motorpath
constrain(targetLinear/0.10,-1,+1) → open-loop PWM, straight0.10 and0.20 identical
output. No calibratedSI0.20 guarantee; hard normalized saturation proven source.
No firmware/PWM/encoder/sonar/architecture changes, hostlimiterNOTrelaxed.
Runtime remains initialcap.03, signedapprovalfalse/ARMfalse/sourceNONE/zero;
pendingoffline.05stage19PASS/build preserved, sourceSHAsunchanged/no rerun.
+0.20 SOFTWARE_PASS=false/BLOCKED, DEPLOYED=false/MOTION_APPROVED=false/
PHYSICAL_TEST_PASS=UNKNOWN. IdleSTOPACK is not loaded braking proof.
All limits/firmwarecallpath/STOP travel calculations and rollback notes:
logs/manual_policy_20261017/mapping_speed020_20261017T172824Z/REPORT.md. No validcurrent.20teleopcommand; don'tbypassMUX.
MOTION_NO_GO. Stop at explicit firmware blocker; separate scope/approval needed
before firmware/speedcontrol changes, no new investigation/controller started.



# TOTET — 2026-10-17T17:47:45.763506+00:00: MAPPING020 SOURCE PATCH / OFFLINE TEST PASS — STOP BEFORE FLASH/DEPLOY

Operator authorized firmware+host SOURCE-ONLY, NOT runtime/flash/ARM/nonzero.
Firmware separate candidate firmware_candidates/totet_mapping020/esp32_robot:
vL=v-w*b/2,vR=v+w*b/2, proportional wheelcommand saturationabs.20, open-loop PWM
110..default120/hard140@1kHz, bounded rising20PWM/s above110, immediate decrease/
STOP, reversal100mszero. Startup110step persists, physical acceleration/velocity
UNVERIFIED. Parser range+.20/-.08/±.30; actual.20 not certified by PWM/170RPM.
No pinout/CPR/encoder routines/sensor/BNO055/geometry/STOPwatchdog500ms changes.
Host7files patch existingKeyboard/MUX/Bridge/issuer/verifier. Legacydefault initial
source.05 and oldFULL.10 retained. New EXPLICIT signedproposal MAPPING_020_V1:
KEYBOARD +.20/-.03/±.05, INITIALTTL60 or explicitFULLTTL300 after realcommandlossstop.
No automatic upgrade or receipt; sourceSHA/boot/connection/scope/HMAC retained.
Current RAM stillinitial.03/fingerprint2ce9cd...619b; no source selected/approval,
ARMfalse/outputzero, same context/generation/owners and soleMUX; no runtime reload.
35newpytestPASS (includes12nativefakeGPIOmotorcases in1test) +5selectedlegacycompat
PASS/45deselected; no full oldsuite/encoder test. Host2packagesPASS4.74s, actualESP32
compilePASS/core3.3.12/program296771/globalRAM23360, image296912bytes SHA
01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe. Partitions match approvedbaseline.
SOURCE_PATCH_PASS=true/OFFLINE_TEST_PASS=true/FIRMWARE_FLASHED=false/
RUNTIME_DEPLOYED=false/MOTION_APPROVED=false/PHYSICAL_SPEED_UNVERIFIED/
STOP_UNDER_LOAD_PASS=NOT_TESTED. Signed review draft allphysicalfalse/unapproved.
Full runbook/real-speed+STOPacceptance/flashplan/app-onlyrollback in docs/TOTET_MAPPING020_SOURCE_PATCH_20261017T173737Z.md;
evidence/backup/sourceSHA/diff/receipts in logs/manual_policy_20261017/source020_20261017T173737Z/.
No AI/Web/Nav2Goal/encoder/sonar work; no physicalPASS from mock or idleACK.
Context limitation: related52Markdowninventory saved; full historical/dailyread
notcompleted/no fakeACK. Latestcheckpoint/source/evidence govern this sourcepatch.
MandatorySTOP now: wait separate flash AND hostdeploy approval, no further motion.



# TOTET — 2026-10-17T18:03:16.755885+00:00: KEYBOARD SPEED ADJUST OFFLINE PASS / FLASH-DEPLOY NOT AUTHORIZED YET

Existingterminal/movement/prioritySTOP/deadman/lease retained. Newmain adjustable
starts.03 evenCLImax.20, +/= orw raise.02, - orx lower.02, min0/maxsignedcap;
no speedincrease byholding i. STOP/disarm/deadman/authoritychange resetselected.03,
clear key; lostmotionauthority STOP/exits, noauto retry. Footer selected/max/grant,
rotation/ARM/lease/profile/commandzero. No directcmdvel publisher restored.
Found real priorcoveragegap: LeaseInput.send stillcap.10 despite35codec/MUX/Bridge
checks. Fixed existingclient with exactauthorizedMAPPING_020_V1status bounds;
MUXexistingstatus advertises actualprofile/caps, no newnode/topic/authority. Legacy
statuscompatibility retained, unknownkeyboardbounds conservative.03.
Only keyboard+MUXclient+MUXnode changed, no Bridge/firmware/encoder/sonar changes.
20newtargetedPASS0.64s; changedMUXonlybuildPASS3.60s; syntax/import/artifactPASS.
Old35+5notrerun, Bridge/firmwarebuildreused; app296912bytes/SHA01438bcc...85801fe.
No runtime restart/serial/receipt/source/ARM/nonzero. Oldruntimecontext/generation
and ARMfalse/zero retained, soleMUX. MAPPING020 proposal stillnotactivated.
Latestcombinedsource/backup/diff/receipts/runbook: logs/manual_policy_20261017/keyboard_adjust_20261017T175829Z/CHECKPOINT.md.
Futuredeploy MUST source prior source020install + thisnewMUXinstall; keep all
protectedstack/keys/PIN/maps. Waiting separate operator FLASH+HOSTDEPLOY approval
and current motorOFF/disarmed/physicalSTOP/cutoffready. No repeatedpowerquestion
for software; this is the explicit flash boundary requested bytotet.
MOTION_NO_GO; physicalspeed/loadedSTOP UNVERIFIED, noencoder/sonar/AI/Nav2work.



# TOTET — 2026-10-17T18:11:57.164448+00:00: MAPPING020 FLASH+HOST DEPLOY PASS — STOP WAIT OPERATOR

Operator explicitly confirmed MOTOROFF/STOPcutoffready and approved app-onlyflash
+hostdeploy, prohibitedreceipt/ARM/nonzero. Performed only these authorized actions.
App296912bytes SHA01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe
flashed0x10000 on ESP32MAC20:50:0d:14:bd:bc/CP2102_0001/USB0, esptoolhashverified.
No eraseall/NVS/bootloader/partitionchanges. Actualflash+boot evidence now exists,
no repeatedreadback/flash required for laterapproval identity review.
Host Bridge(source020 overlay)+latestMUX/keyboard overlay deployed exactowners;
solecmdvelMUX/oneBridge subscriber, stricttrue/TFfalse/OPTIONAL. API984/EKF6641/
C16837/SLAM7646/staticTF4520 startticks/PIN/maps unchanged. No rebuild/test rerun.
Startuprecovery: initial graphprobe tooearly (sameMUXalive); firstBridge32703 lacked
TEL/ACK. Existing approved appreset+passivecapture (no UARTwrites) yielded HELLO+
355TEL/IMU/UST, PWM0/STOPtrue, then singleBridge restored. No reflash/sourceedit;
exact initial line-state stall rootcause unproven, logs retained.
Final12s livePASS: R1 ERR0, STOPACK44.75ms/pendingfalse/stationarytelemetry,
PWMzero/ownerfaultfalse, odom+EKF20Hz/scan_filtered10Hz/mapTF live. Newhostfingerprint
31b6c1a21b5c0d6d5946aa00c0f0f2717c764d27b19d1a95f6cb1ba68a619a0b;
currentcontext/newPIDs recorded logs/manual_policy_20261017/mapping020_deploy_20261017T180602Z/deployment_result.json.
commands_enabledtrue/sourceNONE/profileNOTGRANTED/receiptNOTSIGNED/ARMfalse/zero.
Keyboard startsselected.03, max.20, +/=orw and -orx .02steps, safeSTOP/timeoutreset;
foregroundnotstarted. MAPPING020software loaded is NOT motionauthorization.
FIRMWARE_FLASHED=true/RUNTIME_DEPLOYED=true/MOTION_APPROVED=false/
PHYSICAL_SPEED_UNVERIFIED/STOP_UNDER_LOAD_NOTTESTED. MOTION_NO_GO.
MandatorySTOP now: wait operator; no signing/source/ARM/nonzero/Goal allowed.
Checkpoint/evidence logs/manual_policy_20261017/mapping020_deploy_20261017T180602Z/CHECKPOINT.md. Preserve rollback/logs;
noencoder/sonar/AI work or architecturechange.

