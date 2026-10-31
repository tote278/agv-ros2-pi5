# Final manual source gate / deployment — 2026-10-20T08:41:50.538129+00:00

## Root cause and deployed patch
- API `mobile_app/backend/agv_mobile_api.py:2652` dispatched readiness to Nav2 from stack NAVIGATION plus presence/absence of API local/web registry. `arm_gate:2686` repeated this dispatch. A signed manual KEYBOARD on a navigation stack could therefore receive NAVIGATION_APPROVAL_PENDING / ODOMETRY_UNVERIFIED. Gate now follows actual active/requested source: WEB/KEYBOARD manual; NAV2 autonomous; no source denied as SOURCE_NOT_SELECTED. Scope/signature/session ownership and STOP validation remain mandatory.
- Web `mobile_app/web_control/app.js:275` always requested WEB_MAPPING_020_V1, blocking the existing WEB010 path; `:288` also required WEB grant READY even for KEYBOARD/NAV2. WEB now requests 010 at selected speed <=.10, 020 only above .10; the WEB-owner precheck is confined to WEB. Backend still checks actual owner for every ARM. Web default/normal preset .10 restored in JS/index.html; max .20 is unchanged and requires signed020 physical evidence.
- Native MIT V3.3 builder selects the corresponding profile in both acquire branches and starts selected speed .10. Native AIA artifacts rebuilt with backed-up originals. Official MIT import / Android build / physical app operation NOT VERIFIED; do not treat XML validation as import acceptance.
- Four existing source files changed (+19/-16); changes.diff, diff_summary.json, before_sha.json and after_sha.json are authoritative. No Bridge/MUX/issuer/firmware/keyboard timing/Nav2 configuration changes. API-only restart once after STOP proof; PID49244 is a snapshot, not a future fixed identifier. MUX35057, adapter35058, Bridge40122, LiDAR8856 and EKF retained. No ROS package source changed: no colcon build.

## STOP/ARM ordering — preserved, verified without robot ARM
- Existing LOCAL prepare is triggered by a NEW operator drive input. It performs same-source STOP/ACK, waits READY_ARM, requires subsequent input after ARM; does not replay old motion. Existing WEB explicit ARM refreshes STOP only when UART_STOP_PROOF is the sole failing check for a still-current same-owner grant. No receipt/TTL extension, no idle auto-ARM. These branches were verified offline with fake transports.
- Real terminal opened twice with .03/.05, NO driving keys, NO ARM request. Actual foreground UID/PTY authenticated using existing LOCAL_KEYBOARD workflow (identity capability, not a signed claim of physical acceptance). Live KEYBOARD SELECTED, MAPPING_020_V2, MANUAL_OPEN_LOOP, motion_authorized=true, healthy=true, ARM=false/output00 observed in keyboard_open_status.json. Ctrl+C returned source/lease NONE and output00 (keyboard_closed_status.json). No physical review was issued by Codex.
- ACK older than5s while idle correctly blocks UART_STOP_PROOF. This is not a Nav2 acceptance error. The polling attempt keyboard_fresh_gate_observed.json ended before SELECTED, so it does NOT prove live ARM readiness. Real ARM was intentionally not requested. Offline local_stop_prepare.log proves fresh STOP preparation -> READY_ARM without ARM/nonzero; targeted_final.log verifies the actual ARM gate through fake transport only.
- Final real priority STOP at 2026-10-20T08:38:35.432582+00:00: one publish through /command/stop -> sole MUX -> Bridge R1; matched ACK latency 16.270ms, age 0.565s when checked. MCU STOP=true/PWM00/disarmed/output00/noowner/nolease. Numeric ACK sequence is not exposed; current Bridge ACK handler accepts only current outstanding sequence. No raw numeric sequence invented. ACK freshness is an observation, not a permanent certificate and not stopping-distance evidence.
- One report-copy command used a nonexistent destination-source name after the successful helper and failed; corrected by copying helper's actual one_stop_result.json to final_stop.json. It did not resend STOP or alter the actual PASS result.

## Verification
- New targeted Python: 8 PASS in targeted_final.log plus 1 distinct LOCAL prepare case PASS in local_stop_prepare.log. Signed fake keys and transport only; no physical PASS. Red source-gate / UI reproductions retained.
- New targeted JS: 4 cases PASS in green_ui.log; node syntax and Python AST PASS. Native AIA structural checks recorded in aia_artifacts.json; both conditional blocks have TEST/THENRETURN/ELSERETURN, Public has no coursework credential. Official AIA_IMPORT/APK_BUILD NOT_VERIFIED.
- Actual NAV PREFLIGHT: LOCALIZED_READY (nav_preflight.log), map10/10 unchanged, SLAM OFF, all8 Nav2 lifecycle active, actual EKF TF, /scan10Hz and /odom20Hz. Frequency is not odometry accuracy acceptance.
- Actual API ros_ready=True, mock=False; /command/control one publisher agv_mobile_api, /cmd_vel one publisher totet_command_arbiter / subscriber cmd_vel_usb. USB0 sole40122, USB1 sole8856 at check. No extra controller/publisher/UART owner.
- Final idle gate correctly reports SOURCE_NOT_SELECTED + missing SELECTED/current start proof, not autonomous acceptance. healthy=false at no-owner idle is not a reason to weaken policy.

## Acceptance table — current task, historical claims kept separate
| Hạng mục | PASS / FAIL / NOT VERIFIED | Bằng chứng |
|---|---|---|
| KEYBOARD nhận nguồn | PASS | keyboard_open_status.json: SELECTED, signed MAPPING_020_V2, MANUAL_OPEN_LOOP; Ctrl+C release observed |
| KEYBOARD ARM hợp lệ | NOT VERIFIED | Real ARM not requested; signed gate and ARM path offline PASS, 9 new Python cases |
| KEYBOARD xe chạy thật | NOT VERIFIED | No Codex nonzero; historical10/19Oct movement not reused as current physical acceptance |
| KEYBOARD STOP thật | NOT VERIFIED | Real zero-only ACK PASS; no moving robot stop trial |
| WEB nhận nguồn | NOT VERIFIED | WEB010 full signed fake chain PASS; no real PIN client acquire performed by Codex |
| WEB ARM | NOT VERIFIED | Fake ARM/owner/STOP refresh PASS; actual client must authenticate and request |
| WEB xe chạy thật | NOT VERIFIED | Operator physical test pending |
| NAV2 nhận quyền | NOT VERIFIED | Nav runtime READY; physical acceptance and current NAVIGATION_SUPERVISED receipt absent |
| NAV2 hoàn thành Goal vật lý | NOT VERIFIED | No real Goal sent |
| STOP dưới tải / quãng dừng | NOT VERIFIED | No independent measurement; static ACK does not establish stopping distance |

## Remaining exact blockers / next action
- Manual gate regression is deployed and source selection verified on the real system. At rest with terminal closed, no owner is expected. Reopen official terminal; new operator input performs bounded fresh STOP/ARM preparation. A stale ACK cannot be reused; fault/reconnect/expired capability remains fail-closed.
- WEB010 uses the existing signed WEB session and real PIN/physical checkbox; WEB020 still requires real signed speed/STOP review. No receipt was forged or promoted. Actual Web/MIT PIN-controlled handover/ARM/drive needs operator verification.
- Nav2 authorization remains distinct. Missing independent odometry distance/yaw, STOP under load, costmap obstacle/physical cutoff/supervised-trial acceptance must be measured and officially reviewed. See ../nav2_completion/NAVIGATION_OPERATOR_ACCEPTANCE.md. Accepting unchanged encoders is not evidence of odometry accuracy. No encoder audit is requested.
- One next operator action: perform the existing keyboard trial at low selected speed after personally verifying test area and STOP/cutoff, controlling motor power. Run `source ./agv_env.sh; bash tools/manual_teleop.sh --linear 0.03 --angular 0.05`. Only operator sends driving keys. Observe direction/STOP and record physical result; if fault, STOP/cutoff, no automatic retry. Target .20/.15 remains supported but is not the first acceptance speed.

## History / limits
- Historical10/10 ROS displacement ~+.212m and19/10 keyboard movement are references, not independent physical speed/odometry/STOP proof for this session. Referenced logs remain unchanged.
- Physical drive, autonomous acceptance, AIA official import, APK build are NOT VERIFIED. No NAV receipt, initialpose, Goal, ARM, nonzero, encoder/ultrasonic tests, firmware flash, geometry/TF/EKF changes. Existing broad daily Markdown audit remains INCOMPLETE; no false audit PASS.
- Rollback NOT_EXECUTED; exact instructions ROLLBACK.md. Source SHA below and after_sha.json.

```json
{
  "mobile_app/backend/agv_mobile_api.py": "fbdd33517e4173f62031b8a3acb11503e10da90683e90ccb1f01f2675b942f8b",
  "mobile_app/web_control/app.js": "3e641c14a25a4da6c452a75a5616cd721fe1b3a1cbf9d0e00138b3353b3aa616",
  "mobile_app/mit_tote_agv_v2/build_native_v33.py": "b55eb0c973a84bde536f4aab39e9f383b6b65d1e75a46a7accbf700ec3aa1a32",
  "mobile_app/web_control/index.html": "946d59ff84e3f1688d7aa7e996a227566df393c13c90e17794f9e84ffdf59284"
}
```
