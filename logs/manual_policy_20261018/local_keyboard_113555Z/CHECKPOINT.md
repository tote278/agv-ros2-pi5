# LOCAL_KEYBOARD — DEPLOYED; official manual review ACCEPTED — 2026-10-18T11:47:38.472633+00:00

Changed only3hostfiles +13new targetedchecks:
- mobile_app/backend/command_mux_client.py: signed local identity/intent client,
  same operator key; bounded HTTP, foreground TTY, boot/API/UID/PIDstart/session/
  sequence/nonce binding, no physical claims, no ROS authority/velocity publisher.
- mobile_app/backend/agv_mobile_api.py: existingAPI route LOCAL_KEYBOARD open/ping/
  arm/stop/close; API remains sole MUXauthoritypublisher. Scopedlocal owner replaces
  PIN/WebSocket, never fakes a PINsession or sensor/physical approval. Source SELECT
  disarmed/zero, no takeover of an existing source. .3s heartbeat/300s maxlocalauth
  TTL (not motionreceiptTTL). Shared originalARMchecks, signedopenloopreceipt still
  mandatory; sourceowner rechecked before/after ACK. Webgate unchanged, PIN not a
  local dependency, another Websession cannot ARM a terminal-owned source.
- tools/safe_keyboard_teleop.py: automaticlocalopen/heartbeat; removed a/JSON/Web
  activation path from keyboard. Only a real movement-keyevent requestsARM. Never
  replay that pre-handshakekey; freshrepeat required to sendcommand afterARM.
  k/Space/Ctrl+C/deadman STOP/release; no autoretry afterfailure or lostauthority.
  KeyLease AST unchanged (.03initial/.02step/.20forward/.03reverse/.05angular
  signed bounds); no motion on launch. Terminal keyup is repeat-based<=250ms,
  not hardware keyup feedback or physical braking-distance proof.

Verification: red8 then10PASS; new actualpeerTTYbugred1→green1, independentPINgate
red1→green1, foreignWebARM red1→green1. 13unique newchecks, plus2narrowARMrechecks
when sharedownercheckchanged. No old48/35/20/11 suite/build rerun. Existing library
Starlette deprecation warning retained. Backend/tools only; no ROSpackage build.
AST3PASS. ActualTTY auth/KEYBOARD SELECTED withoutPIN/Web, continuouszero/disarmed,
close/heartbeattimeout source STOPPEDzero PASS. Actualkeyboard opened and selected;
Ctrl+C initially hit existing rclpy context-shutdown ordering, fixed with Python
SIGINT handling/context keptuntil STOP+APIclose, then actualexit0 PASS. Not an
encoder/transportfault. API-only reloads loaded these corrections; finalPID32831.
One earlypostrestart probe got connectionrefused before APIreadiness, no command
sent; bounded readiness then finalauthprobePASS. Do not claim no transientfailures.
All protected Bridge11161/MUX9158/EKF11449/C111675/SLAM12502 startticks unchanged.
1cmdvelpub/1Bridge subscriber. No Bridge/MUX restart/flash/serial/hardware checks.
No productionARM or velocitynonzero sent byCodex, no movementkeypressed byCodex.
No physicalmotion/speed/stopping distance or mapaccuracy acceptance performed.
EncoderDEFERRED/odomUNTRUSTED and sonarOPTIONAL unchanged.

Physical authorization boundary actually completed with operator, not fabricated:
User replied 'Xác nhận đủ và duyệt issuer' to actualcurrentstandstill/MOTOROFFatissue/
physicalcutoffready/supervisedcleararea/odomUNTRUSTED acceptance question. Recorded
operator_physical_confirmation.json with receptiontime as observation timestamp,
not nativeRPM/PWM-derivedstandstill. Existingfirmware/hardware hashes reused.
Sent only prioritySTOP via MUX; fetchedfreshACK/currentcontext. Existing official
commissioning_operator_approval.py --issue signed MANUAL_SUPERVISED/
MANUAL_OPEN_LOOP/MAPPING_020_V1/INITIAL_TRIAL/KEYBOARD, truthfulcommand_loss_stopfalse;
existing /robot/authorize_motion ACCEPTED (issuer_actual.log/authorize_actual.log).
Receipt at ~/.config/totet/ultrasonic_commissioning/motion_approval.json; private
key unchanged/no secret printed. Review/context privately stored approved_operator_review.
No future observation timestamp or indefinite approval. At acceptance ARMfalse,
output00, allowedKEYBOARD, odometrytrustedfalse. Receipt TTL60 expires
2026-10-18T11:47:46.371005+00:00 UTC / 2026-10-18T18:47:46.371005+07:00 UTC+7.
Later sessions must checkactualTTL/context; thischeckpoint is historicalacceptance,
not permission to reuse expiredreceipt, auto-renew or assert standstill later.
Codex must not reissue/reload silently after TTL/reconnect/fault or source consumed.
The13unitchecks include synthetic acceptedBridge metadata for localARMlogic only;
that is NOT actualproductionARM/physicalstopproof. Realreceipt was issued only
AFTERactualoperatorconfirmation separately above. Do not conflate this distinction.

Next operator, while authorization/gatesremainlive:
cd ~/robot_ws; source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05
No a/Web/PIN/source-selection/manualARM UI. Foregroundterminal autoSELECTS KEYBOARD;
i (or otherdrivekey) requestsARM via API onlyif actualsignedreview/STOP/core/owner
checks pass; hold for freshrepeat. .03start, +/=w increases, -x decreases,
k/Space STOP and releases, Ctrl+C STOP/exit. Deadman releases authority too.
This is INITIAL_TRIAL, not full mapping/autonomous acceptance. After STOP/expiry/
fault do not auto re-sign/ARM/retry; actualoperator may need a new currentreview.
Use limitsascommandbounds, not certifiedphysicalspeed. No map saved/overwritten.

Rollback (only if operator requests, keyboard STOP/disarmed/source released):
restore only these3files from thisdirectory backup/, restart ONLY agv-mobile-api
with sameunitowner to loadoldAPI, no Bridge/MUX/EKF/SLAM/LiDAR/firmware changes.
Before/afterSHA +3diffs + runtime/unit evidence retained. No wholeworkspace reset.
Daily audit still scoped/incomplete per P0 instruction, no historicalreread/fakeacks.
