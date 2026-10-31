# CHECKPOINT V3.4.2 — P0 MIT tự gửi RELEASE

2026-10-21 UTC+7. Chỉ app MIT/builder/tests. Không sửa backend, ROS, MUX/Bridge,
KEYBOARD/Web, Nav2, encoder hoặc firmware; không production POST, PIN thật,
ARM/nonzero vật lý hoặc restart stack. Giao diện giữ nguyên.

## Bằng chứng thật và giới hạn kết luận

GET `/api/v1/events?limit=1000` đã lấy được **đúng event totet nêu**:
`2026-10-21T03:53:59.757185Z` = 10:53:59.757185 UTC+7,
connection `d623a1b773948b337f3e20d6da1545ca`, reason OPERATOR_RELEASE,
from_phase READY, armed=true, PIN valid, MUX SELECTED, heartbeat **90.050 ms**,
TTL còn **287.814 s**, idle **3.3465 s**. Trước đó WEB_READY, ARM accepted,
NEW_MANUAL_INPUT và NORMAL_ZERO; sau đó DISARM/RELEASING/NONE.
Nguồn đầy đủ: `evidence/readonly_intake.json`; trích timeline tại
`evidence/root_cause_events.json`.

Backend đang thu hồi theo request, không phải idle/PIN/TTL/heartbeat hết hạn ở
event này. Backend chỉ ghi OPERATOR_RELEASE khi endpoint nhận action=release;
nó không biết caller JS/native. V3.4.1 chưa ghi caller/trigger đầy đủ, không có
console/logcat Android gốc. Vì thế **không thể gán duy nhất event lịch sử này
cho blur hay ZERO callback**. Không tự ghi Android root-cause correlation PASS.
Các đường RELEASE sai dưới đây được tái hiện trực tiếp trên V3.4.1 trước sửa,
không đoán timeout hoặc tăng timeout để che lỗi.

GET cuối lúc07:10:52UTC ngày21/10 (xem timestamp chính xác readonly_final.json):
HTTP OK, ros_ready=false, mock=false. Đây là snapshot sau thời điểm operator
ghi log READY; không dùng nó phủ nhận event thật trước đó hoặc kết luận ROS
là nguyên nhân tự RELEASE. Không khởi động/sửa ROS để đổi trạng thái này.

## Những hàm thực sự phát RELEASE sai

| Đường V3.4.1 | Tái hiện trước sửa | Thay đổi V3.4.2 |
|---|---|---|
| app.js `window.blur → setForeground(false) → interrupt → releaseAuthority → request('release')` | Chromium DOM thật, trang vẫn visible, owner/ARM hợp lệ nhưng RELEASE | Blur chỉ `setInputFocus(false)` + PAUSE/ZERO. Focus hoặc touch tin cậy mới mở input; hidden/pagehide thật vẫn exit/release |
| control.js `response/failure → fail` của ZERO code=0/timeout hoặc STALE_MOTION_SEQUENCE; fail generic gọi releaseAuthority | 3 ca JS RED; 30 taps với ZERO đã thực thi nhưng callback bị mất cũng RED trên BKY/JS/HTTP_APP V3.4.1 | ZERO transport chưa xác nhận và sequence cũ chỉ pause, hiển thị lý do và đọc server; không xóa connection/ARM |
| control.js `tick`: cache leaseUntil JS cũ → releaseAuthority | JS RED và callback renderer đảo thứ tự sau idle dưới 30 s RED trong native bridge | Cache cũ chỉ khóa nonzero/PAUSE/ZERO; native ACK độc lập render quyết định mất transport, server state quyết định revoke |
| response ZERO epoch cũ; nonzero hiện hành nhận STALE_MOTION_SEQUENCE | JS RED trên V3.4.1 | Bỏ callback connection/epoch cũ; sequence rejection không dùng làm bằng chứng owner mất |
| interrupt không phân loại; generic lỗi request | V3.4.1 có đường gọi thẳng releaseAuthority | Phải có cause phân loại; interrupt không cause chỉ pause; generic conflict giữ lý do và chờ state, fault xác nhận vẫn khóa/release |

Evidence RED: `js_red.log` (12 PASS/5 FAIL), `browser_red.log` (blur),
`bridge_red.log` (2 FAIL), `native_red.log` (2 FAIL guards/log),
`native_expiry_red.log`; đều trong evidence/. Lần đầu Chromium GREEN thất bại
vì test còn giữ CDP contact sau blur; đã kết thúc touch trước thao tác mới,
không đổi production để ép PASS.
Một lần rerun cuối còn bấm Đăng nhập trước animation frame bật nút; đã sửa test
chờ nút enabled, giữ log browser_login_fixture_failure.log và chạy lại11PASS.

Review độc lập tìm thấy lỗi mới ở bản đang chuẩn bị: deadline native tính từ
send khiến RTT 300 ms tự expire khi ACK tiếp theo đang về. Đã ghi RED
`native_rtt_red.log`, sửa native transport silence thành **500 ms từ ACK native
thực nhận**. JS motion proof vẫn bảo thủ từ send và server vẫn 500 ms tính từ
ping nhận. Không thay ngưỡng/backend. Reviewer đã recheck source/BKY fix;
review cuối dừng do hạn mức công cụ, không tự ghi review toàn bộ PASS. Toàn bộ
11 native tests đã chạy PASS bằng venv có dependency; system Python của reviewer
thiếu FastAPI là lỗi môi trường, không cài thêm package.

## Phân biệt hành vi và mọi điểm RELEASE

- **ZERO:** teleop(0,0), sequence mới, xóa touch. Không logout/close/release/ARM.
- **PAUSE INPUT:** fence input, ZERO nếu đang giữ, cần nhấn mới. Owner/ARM do
  server giữ; không replay, không suy mất focus/render delay thành revoke.
- **STOP:** thao tác explicit, native priority STOP độc lập JS; fence trước gửi,
  khóa và thu hồi phiên theo policy. Không dùng STOP ẩn danh tự động khi có thể
  đã là owner Pi/Web khác.
- **RELEASE OWNER:** một writer `Controller.releaseAuthority → request('release')`.
  `close` cũng bị guard vì close có thể gây WEB_CONNECTION_LOST. Không có timer
  hoặc pointer handler native tự POST release ngoài route dispatcher có intent.

| Caller/trigger được phép | Nguồn |
|---|---|
| ui.release / OPERATOR_RELEASE; ui.physicalCheck / OPERATOR_UNCHECK_PHYSICAL | Operator click rõ ràng |
| disconnect / OPERATOR_DISCONNECT; logout / OPERATOR_LOGOUT | Thoát phiên rõ ràng |
| setTab / OPERATOR_TAB_EXIT; setForeground / APP_HIDDEN | Đổi tab, visibility hidden/pagehide thật |
| emergency / OPERATOR_STOP; native.Trip/native.back / BACK_PRESSED | Nút STOP hoặc Back |
| native.Trip/native.error / NATIVE_RUNTIME_ERROR; window.error / JS_RUNTIME_ERROR | Lỗi thực thi; resource load error chỉ pause |
| window.offline / NETWORK_OFFLINE | Network offline event |
| native.Heartbeat / NATIVE_HEARTBEAT_UNCONFIRMED | Native không ACK hợp lệ trong 500 ms; fence motion, tắt heartbeat, báo JS release phiên riêng |
| heartbeat / AUTH_REQUIRED, CONNECTION_NOT_OWNED, CONNECTION_EXPIRED hoặc HTTP401 | Server từ chối phiên thực; sequence ping generic chỉ pause |
| response.state / server revoke reason, OWNER_LOST, PIN_EXPIRED; response.status / BACKEND_CHANGED | State/identity phản hồi ràng buộc phiên, không stale callback |
| fail.channel / lỗi quyền/safety xác định (REVOKE_ERRORS), HTTP401/403 | App_connection/lease/owner/epoch mất, CONTROL_LOCKED/MANUAL_START_BLOCKED và lỗi quyền thật |
| tick / ACQUIRE_TIMEOUT | Handshake chưa xong quá 6 s, không tự nhận lại; không dùng khi READY đã xác nhận |

`PauseInput`/Clock gap/pointerup/pointercancel/leave/lostcapture/contextmenu không
gửi RELEASE. BackPressed/native runtime error đặt trigger rõ trước Trip.
Mỗi release/close đòi kind operator/exit/fault cùng caller/trigger ở cả JS lẫn
Blocks; `releaseAuthority` thiếu cause mặc định bị chặn, không coi là operator.

Log RAM/console: RELEASE_INTENT, RELEASE_DISPATCH, RELEASE_NATIVE_DISPATCH,
RELEASE_SUPPRESSED. Có caller, trigger, kind, nativeTrip, connection_id,
generation, phase, wall_ms; native dispatch có timestamp/generation/phase tại
điểm phát. `releaseDiagnostics` giữ riêng tối đa128 sự kiện, `diagnostics`160;
không PIN/token/key/body/receipt. Log native qua RunJavaScript vẫn phụ thuộc JS
có thể nhận callback; chưa có persistent Android file/logcat collector.
Backend reason giữ nguyên: fault release cũng có thể ghi OPERATOR_RELEASE,
nên cần ghép caller/trigger phía app. Hướng dẫn lấy log tại README.

## NORMAL_ZERO và MUX ZERO

Đã đọc handler production và chạy **nguyên hàm teleop + serialized_command**
trích AST từ source hiện hành, chỉ fake physical IO. Handler gọi
`runtime.bridge.teleop.stop()` rồi web_trace NORMAL_ZERO; snapshot MUX có thể
còn output [0.1,0] do phản hồi transport bất đồng bộ. NORMAL_ZERO vì vậy không
là ACK vật lý. Khi ZERO101 được xử lý, sequence gate cập nhật101 trước transport;
nonzero100 đến sau bị STALE_MOTION_SEQUENCE, không tới command IO. Sau queued
ZERO hoàn tất output fixture [0,0], owner/ARM còn giữ.
Evidence `actual_teleop_order.json`. Không sửa backend; actual MUX/Bridge vật lý
chưa đo độ trễ ZERO, phải xác minh trên Android/robot có giám sát.

## Kiểm thử bản cuối

| Kịch bản | Kết quả / phạm vi |
|---|---|
| Acquire1/ARM1; TIẾN2s → nhả → TRÁI → nhả → TIẾN | PASS, JS + BKY/ASGI + Chromium touch |
| 30 nhấn/thả bình thường, không release/close | PASS, cùng connection/owner/ARM, đúng1acquire/1ARM |
| 30 nhấn/thả, mọi ZERO thực thi nhưng mất callback | PASS, native TimedOut đưa về JS, output ZERO; không release |
| Clock gap300ms, render stall800ms, motionHTTP chậm, late409 sauZERO | PASS, input dừng/no replay, giữ quyền khi fixture server giữ |
| Renderer callbacks đảo thứ tự sau 29.3s idle | PASS, native heartbeat còn live, không RELEASE/close trước30s |
| Visible WebViewer blur/pointercancel/TouchUp | PASS Chromium, ZERO/no release, owner/ARM giữ |
| RTT300ms ACK + request tiếp đang chạy | PASS BKY, không native expire giả |
| Mất mạng/heartbeat thật; revoke WEB_SOURCE_LEASE_LOST | PASS fixture, ZERO/STOP theo contract, khóa/no replay |
| Idle30s; native STOP + queued motion/callback cũ | PASS, WEB_IDLE_TIMEOUT vẫn hoạt động; STOP chặn lệnh cũ |
| KEYBOARD/Pi/Web đang owner | PASS không acquire/takeover/STOP ngầm |
| ZIP/source/Blocks events/references/1Clock/TinyDB | PASS interpreter/structural |
| Android thật/AI Companion/MIT official importer/physical drive | **NOT VERIFIED** |
| APK | **NOT BUILT**, không toolchain/thiết bị/phiên MIT build |

Tổng **20 JS +24 pytest (11 native,13 bridge) +11 Chromium checks PASS**.
Log `js_green.log`, `native_bridge_green.log`, `browser_green.log`;
trace `native_bridge_30_taps.json`, `lost_zero_replies.json`,
`browser_native_trace.json`, `browser_native_results.json`.
Fixture dùng fake signed admission/ARM/MUX/ROS, actual HTTP_APP/authority/sequence/
idle/revoke contract; Python100ms scheduler thực thi BKY, không MIT Android
TimerInternal. Không phát physical approval/receipt thật, không chạy động cơ.
Một warning Starlette/anyio dependency hiện hữu. Chỉ chạy tests liên quan,
không hardware/Nav2 suites hoặc colcon.

## File, artifact và rollback

- Builder `../../build_v342.py`: tái dùng schema helpers; native release guard/log,
  Trip reason, ACK monitor. Một ForegroundClock100ms, TimerAlwaysFires=false.
- `source/assets/control.js`: fail/response/tick/heartbeat/releaseAuthority/
  interrupt/setInputFocus/request/trace; `app.js`: focus/lifecycle/error/release
  intent và bridge. HTML chỉ số phiên bản; CSS/coordinates/giao diện giữ nguyên.
- AIA `TOTET_AGV_MIT_V3_4_2.aia`; SHA256
  `a6f7f7e95a7b4ab9fb11909b2387683787f855299931e0de07c1794848ebbe27`.
  ZIP8files,1709Blocks,44089bytes; CRC/source equality/syntax và rebuild cùngSHA PASS.
- Rollback `../v3_4_1/TOTET_AGV_MIT_V3_4_1.aia`; SHA256
  `bb7e2d4233cf4649ce5df53737c9a6dc6e8606f2bccb970035a0b5e0bf88577a`.
- 110 protected files SHA unchanged, gồm V3.4/V3.4.1 đầy đủ, builder cũ và source
  backend/Web/ROS/artifact V3.2/V3.3 đã chọn. before/after tại evidence/.
- Import: [README.md](README.md). SHA manifest toàn release tại SHA256SUMS.json.

Không đổi deadman250ms/heartbeat500ms/idle30s/TTL300s, signed/PIN/STOP ACK/MUX.
Nếu MUX thật revoke do thiếu fresh input, phải khóa và nhận quyền/ARM lại; giữ
heartbeat không bypass deadman. Android freeze có thể ngăn ZERO/release gửi ra,
server watchdog vẫn bắt buộc. Cần đối chiếu Android caller trace và MUX ZERO
trong lần operator thử; chưa thể khẳng định đã hết mọi tự RELEASE trên điện thoại.

AGENTS/master/daily và checkpoint/source liên quan đã đọc; cùng ngày kế thừa
receipt không đổi, cập nhật delta. Broad audit lịch sử toàn workspace vẫn
PARTIAL, không fake EOF/READY hoặc ACK tài liệu chỉ inventory. Danh sách path/
hash/mtime/exclusions/alias tại evidence/context_audit_final.json.
