# CHECKPOINT MIT V3.4.4 — cadence / WEB_SOURCE_LEASE_LOST

2026-10-21 UTC+7. Status: PATCHED / SOFTWARE REGRESSION VERIFIED;
**ANDROID / PHYSICAL STABILITY NOT VERIFIED.** Không coi công việc nghiệm thu xe
đã xong. Không thay backend, ROS package, MUX policy, launcher, Bridge, Nav2,
encoder, firmware, map hoặc thiết kế UI. Không production POST, ARM, nonzero,
restart hay tự khởi động stack. Mọi admission/ARM trong fixture là synthetic.

## 1. Ai thu hồi lease đầu tiên? Vì sao?

Production GET events và journal API PID13776, connection
`4e29db7b526dfca61ca9ef5a70868849`, source WEB/profile WEB_MAPPING_010_V1:

| UTC 21/10 | Sự kiện thực tế |
|---|---|
| 07:49:47.446554 | ARM accepted, command_epoch8 |
| 07:49:48.473006 | NEW_MANUAL_INPUT, READY, MUX SELECTED/armed=true; lease35738e6f467e47ab9dab7a0bcef97c16; generationb0997e1318604d79a0f7d201cc59aeba |
| 07:49:48.474211 / .599875 / .695311 | POST /api/v1/teleop ?v34=2-92 /2-94 /2-95: HTTP200 |
| 07:49:48.972198 | WEB_RELEASE reason WEB_SOURCE_LEASE_LOST, MUX đã STOPPED, lease=null, mux_reason **Command deadman expired**, generation52468293f173463baf61e9b84e6acc31 |
| 07:49:49.081880 / .099165 / .143190 | teleop2-98 /2-96 /2-100: HTTP409; stale epoch sau revoke là hậu quả, không phải nguyên nhân đầu tiên |

Tại release: mono8010.486910869; idle .277368512s; heartbeat age .196767556s;
signed TTL còn288.798686s; PINvalid=true; API vẫn armed=true trước disarm.
STOPsent8010.022348876/ACK8010.043195991. Không có NORMAL_ZERO giữa
NEW_MANUAL_INPUT và release đầu tiên. **MUX nonzero deadman thu hồi trước;
API thấy source/lease mất rồi thực hiện revoke/disarm đúng.** Không phải
OPERATOR_RELEASE, PIN/TTL/idle expiry; không phải HTTP disconnect.

Không có HTTP body hoặc Android console trong journal cũ: không tự gán code
của từng teleop409, UART sequence, input sequence/age tại MUX tick, hoặc lấy URL
nonce làm command sequence. UART epoch tại đúng instant không được ghi đủ.
Correlation từ workspace: logs/mit_lease_p0_20261021/production_correlation.json.

## 2. MUX sau reboot có đúng bản ZERO fix không?

Lúc intake07:54UTC, có: PID10366 khởi động07:21:54; agv-command launcher10359;
entrypoint thuộc speed020_completion_073550Z/install. /proc/10366/environ
PYTHONPATH resolve đến cùng overlay build -> stage/src. `start_mapping_tmux.sh`
thực sự chọn prefix này, không phải workspace install khác.
Source và installed core.py SHA cùng
52a08cc40dd6cf52093840b8c66d4002bcf069c34eec7aab255ddf7f61b5658d;
node.py cùng3743c4593a8f25af6912499ab9c12345fcc25d069d1a9322d9b91ea1983f3ae8.
core/node mtime20/10 trước process start21/10. CPython pyc header mtime/size
khớp và code object pyc của core/node/protocol/client bằng compile(source).
ZERO WEB frame=None và node explicit ZERO đang nằm trong overlay đó.
Không thấy bằng chứng launcher quay về implementation ZERO cũ. Đây là kiểm
tra process/environment/artifact/cache read-only, không attach debugger RAM.
Evidence runtime_environment.json, runtime_fingerprint.json và mux_pane_before.log.

**Runtime đổi ở lần đọc cuối08:18UTC:** Pi đã reboot bên ngoài phiên Codex;
API mớiPID993/start08:12:11, boot5251d7c4-88ec-4ece-aa92-28d6cd28e207,
uptime khoảng9phút. Không có tmux/MUX/Bridge, APIros_ready=false/mock=false,
MUX UNAVAILABLE, safety_stop=true. Không gán bằng chứng PID10366 cho tiến trình
hiện tại không tồn tại. Không tự launch/reboot để làm PASS. Khi operator chạy
mapping lại cần kiểm actual process/overlay một lần nữa; launcher trên disk
không bị sửa. Evidence readonly_final.json/runtime_final_environment.json.

## 3. Lỗi app đã tái hiện trước patch và sửa cụ thể

Controller.tick V3.4.3 chỉ gửi motion khi kênh rảnh. GotText hoàn tất request
không tiếp tục nhịp gửi; app còn chờ Clock100ms kế tiếp. Callback trễ210ms
cho một lệnh được server nhận ở2200ms -> callback2410ms, nhưng lần phát kế
tiếp2500ms. MUX deadman thu hồi2450ms. Heartbeat độc lập vẫn còn hợp lệ.
Regression RED trên AIA/BKY V3.4.3 + JS thật + nguyên handler teleop serialized
+ TeleopSafety + LeaseInput + callback/tick/zero của CommandArbiter/LeaseMux,
không chỉ fake MUX. Logs cadence_node_baseline.log/cadence_results.json.

Đây là một lỗi cadence chắc chắn của source, phù hợp khoảng trống production.
**Chưa đủ Android trace để chứng minh mọi ms chậm trong lần lỗi thực tế đều
đến từ lỗi này**, hoặc loại trừ thêm network/UI queue/ROS transport jitter.
Không tuyên bố sửa triệt để vật lý từ mô phỏng. API _publish_twist hiện bỏ qua
bool send(): có khả năng HTTP200 không đồng nghĩa MUX accepted; chưa có bằng
chứng nó gây lần lỗi này nên không sửa/deploy backend theo suy đoán.

V3.4.4 source/assets/control.js:

- pumpMotion dùng chung từ tick và response motion thành công, phát intent
  mới ngay khi callback hoàn tất và Clock/input/state/owner/epoch vẫn fresh.
- Chỉ1motion in-flight; không thêmtimer, không tăng tần suất quá10Hz, không
  retry body cũ, không tự nhận quyền/ARM. Không dispatch từ callback thất bại,
  stale generation/epoch, sau ZERO, STOP hoặc quá request budget.
- TouchUp vẫn ZERO riêng, sequence/fence hiện hữu giữ nguyên; accepted ZERO
  không release/logout/clear ARM. Mất input thật>=250ms vẫn MUX STOP/revoke.
- Trace bổ sung request sequence, callback latency, native dispatch time,
  Clock age và native->JS queue age; không PIN/token/key/receipt/body bí mật.

build_v344.py giữ Designer và Blocks100ms/heartbeat hiện hữu, thêm timestamp
vào GotText/dispatch để đối chiếu Android; app.js chỉ nối callback diagnostics.
index.html chỉ đổi số version. style.css/coordinates.js không đổi. Native
traces đến JS console TOTET_MIT; controller.diagnostics có ring buffer.
Read-only observer logs/mit_lease_p0_20261021/observe_trial.py đã smoke1s,
chỉGET status/events200ms, không cấp quyền hoặc publisher robot.

## 4. Kết quả kiểm thử và giới hạn

- RED V3.4.3: callback210ms -> Command deadman expired, giữ đúng250ms.
- GREEN14cases cadence: callback110/150/200/210/240ms với hold5s;30tap cùng
  connection/lease/ARM và1ARM; actual node explicit ZERO; idle29s giữ/30s release;
  old request/response sau ZERO bị sequence fence; old epoch bị từ chối trước
  publish; input400ms, native Clock gap, held render stall, renewal expiry và
  health fault -> STOP/revoke/khóa/no replay. Heartbeat fresh không che deadman.
- Final regression39PASS (14cadence +1schema +10native +14bridge),1test
  V343 hardcoded archive/version deselected, thay bằng V344 schema check. Admission/signed
  grant, health, physical IO là synthetic; không gọi đây là hardware PASS.
- 24JS PASS,1AIA schema/components/procedure/events/assets PASS.
- 12Chromium touch/render/native-BKY checks PASS (Python scheduler mô hình
  Clock, **không phải Android Clock runtime**). Renderstall sau ZERO giữ owner;
  stall khi nonzero mà mất input thật thì deadman vẫn bắt buộc.
- 4ROS executor tests PASS trên domain181 LOCALHOST cô lập, synthetic guard/
  Bridge/key; không liên lạc domain7 production, không serial/motor.
- Bộ MUX rộng58PASS/**3FAIL** trên code production không đổi: test_core còn
  kỳ vọng0.101 bị decoder chung từ chối dù hiện giới hạn chung.20 và profile
  layer riêng;2test_stationary_cadence fixture thiếu node.guard. Không chỉnh
  policy để chiều test cũ, không ghi toàn suitePASS. Log mux_regression.log.
- Python syntax PASS.45protected file SHA giữ nguyên, gồm toàn bộ V3.4.3 và
  API/mit_sessions/command_mux_client/launcher. Source MUX SHA trùng intake.
- Official MIT import/AI Companion/Android/APK/physical stability **NOT VERIFIED**;
  không có adb/java/ant build tool sẵn. APK **NOT BUILT**. Không chạy động cơ.

## 5. Bàn giao, import, rollback và nghiệm thu còn lại

AIA: TOTET_AGV_MIT_V3_4_4.aia
SHA256: 9340191d11090df90768d17c1c8475a94b2fb8ff29aee8b0effeb705cd3e977d

MIT App Inventor -> Projects -> Import project (.aia) from my computer -> chọn
file V3.4.4 -> mở Designer/Blocks -> thử Companion hoặc Build APK bằng tài khoản
operator. Không overwrite V3.4.3; TinyDB giữ cùng namespace theme/API URL,
PIN/token không lưu. Rollback: import lại releases/v3_4_3/TOTET_AGV_MIT_V3_4_3.aia,
SHA cbf47cff245f7644a0c2eb2208d18a9f21930021f2cf11bb8cf8899c17065a13.
Backend/MUX không deploy nên không có rollback service hoặc ROS package mới.

Android cần operator kiểm 1acquire/1ARM ->TIẾN/nhả/TRÁI/nhả/TIẾN,30tap vàhold5s,
đối chiếu same connection/lease/ARM, actual ZERO/STOP ACK, không release ngoài ý.
Trong lúc operator thử, chạy read-only:
python3 logs/mit_lease_p0_20261021/observe_trial.py --seconds 90
Ghép Android TOTET_MIT diagnostics (request_id/sequence/wall_ms/native timestamps)
với events và access log. Nếu FAIL: dừng tại đó, giữ đúng reason/first MUX event;
không tự ARM/retry/replay hoặc tăng250/500ms. Nếu Android UI/network thật không
đảm bảo input<250ms thì app phải fail closed; patch này không che giới hạn ấy.

Broad Markdown audit **PARTIAL**, không globalREADY. Focused source/runtime,
checkpoint, previous EOF receipts và same-day deltas được sử dụng; required/
excluded/hash/mtime/symlinkaliases trong context_audit_final.json. Không fakeack
lịch sử chưa đọc. Nhật ký cũ giữ nguyên; snapshot mới không được gọi ROSready.
