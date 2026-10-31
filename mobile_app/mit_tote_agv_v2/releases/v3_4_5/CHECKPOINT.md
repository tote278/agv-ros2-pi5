# TOTET MIT V3.4.5 — P0 STOP ACK nhấp nháy và callback cũ

Ngày 2026-10-22 (UTC+7). App-only patch; chưa nghiệm thu Android/robot thật.

## Kết luận theo bằng chứng

1. **Nguyên nhân nhấp nháy đã xác định và tái hiện:** V3.4.4 `app.js:render()` đặt
   `prepare.disabled` theo `channels.has("motion")` mà không xét `held`.
   Mỗi motion request hoàn tất, nút bật lại giữa các request dù ngón tay vẫn giữ.
   Chromium chạy đúng assets + Blocks interpreter: giữ 60.18 giây với telemetry
   và jitter callback 15/40/80/25/60ms, nút bật khi held **334 lần**.
2. `Controller.prepare()` cũng thiếu kiểm tra held: test gọi prepare ở khoảng
   giữa hai request khi đang giữ TIẾN được chấp nhận, xóa held và gửi prepare.
   Đây là lỗi có thể tái hiện, **không phải bằng chứng Android đã tự gọi prepare**.
   Trong baseline Chromium không có prepare/STOP/release tự phát; owner/ARM còn
   nguyên, D-pad/prepare giữ cùng node DOM, không pointercancel/up trong hold.
   Toàn bộ D-pad không bị thay DOM. Chỉ `authorityDetails` từng replaceChildren
   mỗi render; polling/Clock cũng gây nhiều phép ghi DOM không đổi.
3. **Callback cũ đã tái hiện:** status trước ARM và state trước khi prepare trả
   lời có thể ghi đè snapshot sau handshake; status thiếu chặn epoch thấp hơn.
   Test RED trên V3.4.4: 4 FAIL (held prepare + 3 stale telemetry), 25 PASS.
4. **Chưa xác định được sự kiện đầu tiên làm mất lease trên Android hôm nay.**
   API đã khởi động lại PID984 lúc 13:29:23 UTC trước khi điều tra. GET events
   hiện chỉ còn hai sự kiện startup/state; ros_ready=false, mock=false, MUX không
   sẵn sàng. Không có logcat/Android trace và không có adb trong môi trường.
   Không lấy lỗi STALE_COMMAND_EPOCH phía sau làm nguyên nhân.

## Journal production còn giữ được

Bằng chứng: `logs/mit_v345_20261022/api_access_events.json` (257 dòng được lọc,
UTC, PID và endpoint; không body/PIN/token). Một lượt thử PID995:

| UTC 2026-10-22 | Request | Kết quả |
|---|---|---|
| 13:22:24.248243 | ARM, v34=2-333 | 200 |
| 13:22:26.453297 | teleop, 2-344 | 200 |
| 13:22:26.557028 | teleop, 2-346 | 200 |
| 13:22:26.796931 | teleop, 2-348 | 200 |
| 13:22:26.910351 | teleop, 2-350 | 200 |
| 13:22:26.978881 | teleop, 2-351 | 200 |
| 13:22:27.392031 | teleop, 2-353 | 409 |
| 13:22:27.442728 | teleop, 2-356 | 409 |
| 13:22:27.545661 | web_authority, 2-357 | 403 |

Không có web_authority/stop giữa ARM và 409 đầu trong đoạn này. Không biết action
của request web_authority từ access log; không gọi nó prepare/release khi thiếu
body. Khoảng 413ms giữa response 200 cuối và 409 là **response timestamp gap**,
không chứng minh khoảng MUX nhận nonzero, command sequence, ZERO hay deadman.
connection_id/lease/epoch/ACK age/UART epoch của lượt này không được journal lưu.
Historical V3.4.4 checkpoint đã chứng minh deadman trong lượt 2026-10-21;
không dùng kết luận đó thay dữ liệu Android 2026-10-22.

## Thay đổi thực tế

- `source/assets/control.js`: `canPrepare()` dùng chung cho UI và controller,
  từ chối prepare khi held/kênh bận/authority chưa hợp lệ; không tự prepare/ARM.
  `fenceTelemetry()` gắn generation tại acquire/open/ARM/prepare và khi handshake
  trả lời; state/status được ràng buộc connection/token/action/generation.
  Callback cũ chỉ được bỏ sau khi trả kênh HTTP; không hủy giả request đang chạy,
  không mở request chồng nhau. Status cùng backend nhưng epoch thấp hơn bị loại.
  Đợi snapshot mới để mở input; revoke cùng epoch từ snapshot mới vẫn phải khóa.
- `source/assets/app.js`: STOP ACK luôn disabled suốt hold; D-pad không bị tái tạo.
  `renderTelemetry()` chỉ cập nhật khi snapshot/freshness/tab/map đổi; giữ nguyên
  node dt/dd, cập nhật text khi đổi; theme/tab không bị ghi lại mỗi Clock/motion.
  Controller/native heartbeat không phụ thuộc callback render để chạy.
- Trace thêm `POINTER_DOWN`, `POINTER_END`, `UI_PREPARE_CLICK`, `PREPARE_INTENT`,
  `PREPARE_REJECTED`, `TELEMETRY_FENCE`, `OLD_TELEMETRY_IGNORED`,
  `DRIVE_GATE_CLOSED`. Có caller/trigger, wall_ms, request_id, connection, epoch,
  nativeTrip, generation, phase, owner/ARM/MUX reason, tuổi Clock/state/status,
  heartbeat proof, STOP/ACK/UART context. Không log PIN/token/key/body/receipt.
  Trace hiện hữu HTTP_REQUEST/RESULT/FAILURE/RELEASE vẫn giữ.
- `build_v345.py`, `index.html`: version mới; Designer/Blocks thực trong AIA.
  BKY byte-identical V3.4.4. Single native Clock100ms, heartbeat cadence và proof
 500ms giữ nguyên. Không tăng deadman250ms, idle30s, signedTTL300s.
- Tests mới: `test_v345_control.cjs`, `browser_v345.py`, `test_v345_cadence.py`,
  `test_v345_aia.py`. Reuse fixture qua export trong `test_v343_control.cjs` và
  tham số hóa archive checker `test_v344_aia.py`; không sửa AIA/source cũ.

Không deploy backend/MUX/Bridge/ROS, không restart/reboot/ARM/nonzero production,
không đổi firmware/encoder/Nav2/map/UI layout/style. Production API vẫn PID984.
16 protected hashes (13 AIA cũ, API, MUX core/node) giữ nguyên.

## Kiểm thử

- V344 RED: 4 test lỗi có bằng chứng; baseline60s có334 lần bật prepare khi held.
- V345 JS: **29 PASS**, gồm callback đảo thứ tự, epoch, revoke thật, STOP, idle,
  một acquire/ARM và30 lần nhấn/thả; không auto replay.
- Python: **41 PASS**,1 legacy version-hardcoded test deselected và thay bằng
  checker V345 + BKY equality. Bao gồm10 native Blocks interpreter,14 bridge,
  2AIA/schema/assets và15 actual MUX cadence cases. Warning pytest/anyio không
  phải failure. Hai failure ban đầu ở test runner: archive checker shadow biến
  `name`, test cũ hardcodeV343; đã sửa runner/checker, không sửa app để chiều test.
- Chromium final: giữ **60.23s** +30 lần nhấn/thả, telemetry và jitter callback
  15–80ms; **0** lần prepare bật khi held, cùng owner/ARM,1ARM,31ZERO, không
  prepare/release/close/STOP ngoài thao tác; node DOM giữ nguyên. Không JS error.
- Actual MUX source + actual teleop/sequence/LeaseInput + BKY/JS: hold60s với
  jitter callback110/150/200/210ms,380 accepted inputs, gap lớn nhất210ms,
  first_loss=null; nhả -> actual node output(0,0), cùng lease/ARM.30tap giữ owner.
  Clock/render stall, inputgap400ms, expiry/fault thật vẫn STOP/revoke/khóa;
  idle29s giữ,30s thu hồi; old epoch/sequence sauZERO không publish lại.
- 12 Chromium safety checks bổ sung PASS: blur/cancel/800ms render stall khi idle,
  delayed HTTP, callback sauZERO, stale telemetry badge và emergency STOP/no replay.
  Hai lần runner cũ FAIL ở fixed sleep400ms: request bị giữ mới có tuổi dưới
  budget280ms tại assertion, held cònforward/ownerARM vẫnvalid, không có lỗi
  revoke. Đã lưu `evidence/browser_failure.json` và sửa `tests/browser_v343.py`
  chờ actual pause event (timeout assertion chính xác vẫn có ở deterministic
  tests), thêm failure snapshot. Không sửa timeout app. Log cuối
  `logs/mit_v345_20261022/browser_safety_final.txt` có12PASS.
- Chỉ syntax/structural archive được kiểm; không có official MIT compiler.
  Các test mô hình signed admission/health/physical IO, không cấp approval thật.
  Native BKY được interpreter thực thi; **không phải Android Clock runtime**.
- Android AI Companion/APK, official MIT import và xe thật: **NOT VERIFIED**.
  APK **NOT BUILT** (không adb/java/ant). Không tuyên bố mất quyền Android đã hết.

Chi tiết logs: `logs/mit_v345_20261022/` gồm baseline_control.txt,
baseline/browser_hold60.json, patched_control.txt, patched/browser_hold60.json,
final_python.txt, cadence_results.json, readonly_intake.json, api_access_events.json.

## AIA, import, SHA, rollback

AIA: `TOTET_AGV_MIT_V3_4_5.aia`
SHA256: `8a3329132236cadd484ec3ba9f025714c36988b061ee6f22f0521c30c4bb5f38`
Build lại: `python3 mobile_app/mit_tote_agv_v2/build_v345.py`.

MIT App Inventor → Projects → Import project (.aia) from my computer → chọn
AIA V3.4.5 → kiểm Designer/Blocks → Companion hoặc Build APK bằng tài khoản
operator. V3.4.4/V3.4.3 giữ nguyên; TinyDB namespace theme/API giữ nguyên,
không lưu PIN/token. Rollback import lại `../v3_4_4/TOTET_AGV_MIT_V3_4_4.aia`,
SHA `9340191d11090df90768d17c1c8475a94b2fb8ff29aee8b0effeb705cd3e977d`.
Không có backend/service cần rollback.

## Còn phải kiểm chứng trên Android thật

Trước phiên operator tự thử, chạy observer chỉ đọc đã có:
`python3 logs/mit_lease_p0_20261021/observe_trial.py --seconds 120`.
Thu Android `TOTET_MIT` console/logcat đồng thời (khả năng xuất WebViewer log
trên APK thực chưa được xác minh); debug handle `TotetApp.controller.diagnostics`
là ring160 entries, phải lấy ngay hoặc stream console; không dump controller/token.
Ghép `wall_ms`, request_id, connection_id, generation, command_epoch với API
journal và events để tìm **first event**. Trình tự cần xem: POINTER_DOWN → native
motion dispatch → input/MUX → response → POINTER_END/DRIVE_GATE_CLOSED hoặc
RELEASE_INTENT. Mọi prepare phải có UI_PREPARE_CLICK/explicit intent tương ứng;
không được suy action từ riêng endpoint web_authority.

Operator:1acquire/1ARM → TIẾN/nhả/TRÁI/nhả/TIẾN →30tap → hold60s. Xác minh
STOP ACK không nhấp nháy, ZERO dừng thật và owner/ARM giữ nguyên; nếu có revoke,
khóa đúng và giữ log, không tự ARM lại. Không chạy thử động cơ tự động.

Trạng thái bàn giao: app patch + isolated regressions hoàn tất; **P0 ổn định
Android còn IN_PROGRESS**, thiếu trace đồng bộ và nghiệm thu thiết bị thật.

Audit ngày mới hoàn tất268originalMarkdown read/ACK;105dependency/cache/license
exclusions và103directoryaliases cópath/hash/mtime/reason trong context audit.
Master/daily/checkpoint cập nhật và ACKdelta; context_audit_final.json là trạng
thái cuối. Runtime final14:07:54UTC vẫnAPI984, rosreadyfalse, MUXUNAVAILABLE,
armedfalse/epoch0,2eventsstartup. ChỉGET; không xác nhận hardware switch.
