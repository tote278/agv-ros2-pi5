# CHECKPOINT — MIT V3.4.1 P0 mất quyền khi lái

Ngày 2026-10-21 (UTC+7). Phạm vi: app/builder/test MIT; không sửa backend, ROS,
MUX/Bridge, Web/KEYBOARD, Nav2, firmware hoặc cấu hình hệ thống. Không POST
production, không ARM/nonzero vật lý, không khởi động lại stack.

## Kết luận nguyên nhân và bằng chứng

**Đã tái hiện lỗi V3.4 trước khi sửa**, gồm cả Blocks lấy từ AIA cũ:

1. `ForegroundClock.Timer` gap >260 ms gọi `Trip`, tăng nativeTrip và xóa ownershipRisk.
   `Controller.tick` nhận trip mới hoặc JS gap >260 ms gọi `interrupt` →
   `releaseAuthority`: ZERO + release + close, xóa connection/physical check.
   Watchdog dừng input bị dùng thành quyết định thu hồi cả owner/ARM dù server còn hợp lệ.
2. Heartbeat V3.4 nằm trong JS tick, chung đường với render; render bị giữ có thể
   làm heartbeat HTTP_APP thật quá hạn 500 ms. Không thể sửa bằng đổi nhãn UI.
3. TouchUp bản cũ vốn gửi ZERO, nhưng nonzero cũ có thể đến server sau ZERO mới.
   Backend trả đúng `STALE_MOTION_SEQUENCE`; callback cũ bị xử lý như lỗi quyền
   hiện hành và release phiên. Đây là nguyên nhân mất quyền gián tiếp sau thả nút.
4. JS budget timeout xóa pending/channel trước khi Web native thật kết thúc,
   tạo cơ hội request chồng trên cùng component. Motion chậm bị suy thành offline;
   Form.ErrorOccurred cũng Trip toàn cục cho lỗi Web thông thường. Status cũ dùng
   nhãn DISCONNECTED dù kênh HTTP khác vẫn tốt.

RED lưu tại `evidence/js_red.log` (4 FAIL/1 PASS lúc đầu) và
`evidence/native_red.log` (2 FAIL). 30 lần nhấn/thả không jitter tự nó không tái
hiện lỗi cũ; các ca gap/response đảo thứ tự mới tái hiện đúng nhánh lỗi.

Đối chiếu log **backend thật**, đọc bằng GET, không tạo phiên thử trên robot:

| Thời điểm UTC+7 | Event và trạng thái ngay trước release | Kết luận |
|---|---|---|
| 21/10 09:47:29.085959 | OPERATOR_RELEASE; from_phase READY; PIN valid; armed=true; MUX SELECTED; heartbeat age **22.283 ms**; idle 0.944 s; signed TTL còn 293.840 s | Client chủ động trả phiên đang hợp lệ, không phải backend idle/heartbeat/TTL hết hạn |
| 21/10 09:53:01.137112 | WEB_CONNECTION_LOST; WAIT_AUTH; armed=false; heartbeat age **545.749 ms**; idle 0.639 s; TTL còn 299.361 s | Một lỗi heartbeat thực, phải khóa theo policy 500 ms |

Snapshot lúc 10:02:24 UTC+7: HTTP OK, `ros_ready=true`, `mock=false`, mode MAPPING,
không owner/ARM, reason WEB_CONNECTION_LOST. Dữ liệu mới này thay cho snapshot
ROS=false trong checkpoint V3.4 cũ, không sửa lịch sử cũ.
Nguồn: `evidence/readonly_intake.json`, trích event tại `evidence/root_cause_events.json`.
Không có logcat/console Android gốc để gán từng OPERATOR_RELEASE cụ thể cho đúng
frame Clock hoặc callback. Điều đã chứng minh: client release khi server còn
khỏe; source và tái hiện độc lập chứng minh các đường app sai nêu trên. Không
gộp mọi WEB_CONNECTION_LOST thành watchdog giả.

## Thay đổi app

- `build_v341.py`: `PauseInput` khác `Trip`; native timer gap chỉ fence input,
  không xóa owner/ARM hay tắt heartbeat. Hard Trip cho Back/lỗi lập trình vẫn khóa.
  Thêm `Heartbeat`, WebHeartbeat GotText/TimedOut, cấu hình từ WebViewStringChange;
  ping mỗi 200 ms theo Clock 100 ms, một request đang chạy, Timeout 350 ms.
  Ping tách khỏi JS/render/motion; heartbeat sequence do native quản lý, close
  dùng sequence mới hơn. TimerAlwaysFires=false giữ nguyên; không thêm Clock.
- `native_request('motion')`: kiểm tra nativeTrip, inputGeneration, tuổi issuedAt
  và Clock foreground trước gửi. Native STOP tăng trip trước HTTP STOP ưu tiên.
  Form.ErrorOccurred nhận diện Web component và chuyển lỗi đúng channel; lỗi
  lập trình ngoài các Web channel mới Trip toàn cục.
- `source/assets/control.js`: `pauseInput`, `releaseTouch`, `tick`, `response`,
  `heartbeat`, `fail`, `prepare`. Thả nút chỉ tăng fence + ZERO; pause giữ phiên
  nếu server vẫn giữ. Request motion cũ bị ZERO vượt sequence hoặc sai generation
  không thể release phiên từ callback trễ. Không giải phóng channel vì JS budget;
  phải đợi GotText/TimedOut thật. State gắn action/token/connection epoch, command
  epoch không được lùi. Lease chỉ được xác nhận từ heartbeat native hoặc state
  authenticated, có trừ tuổi response; quá 500 ms không xác nhận thì khóa/release.
  Command epoch chống rollback chỉ trong phiên/backend hiện tại; reset baseline
  khi reconnect hoặc backend_id đổi. Callback state trước đó vẫn bị action/net
  epoch chặn. Hai test RED rồi GREEN bổ sung sau review, tại reconnect_red.log.
  `START_PROOF_REQUIRED` dừng input và yêu cầu prepare; không auto ARM/replay.
  Revoke thật giữ reason server, không bị lỗi ZERO trễ che mất.
- `source/assets/app.js`: coalesce render bằng requestAnimationFrame; native
  tick mang thời điểm phát, thêm pause/heartbeat bridge; stale telemetry khác
  transport offline. HTML chỉ đổi số phiên bản. CSS, coordinates, 5 tab, theme,
  D-pad và STOP không thiết kế lại. TinyDB vẫn chỉ API/theme, namespace V3.4.
- `tests/test_v341_control.cjs`, `test_v341_native.py`, `test_v341_bridge.py`,
  `v341_js_worker.cjs`, `browser_v341.py`: regression có native Blocks thực của
  AIA, JS thực và contract backend hiện hữu trong môi trường cô lập.

Không nới ngưỡng an toàn: MUX deadman 250 ms, watchdog, HTTP_APP lease 500 ms,
WEB_IDLE_SEC=30, signed TTL/profile, PIN, STOP ACK và explicit ARM không đổi.
Nếu mất fresh nonzero >250 ms khiến **MUX thật revoke**, app phải chấp nhận và
nhận quyền/ARM lại. Giữ heartbeat không cho phép bỏ qua deadman. Khi Android
đóng băng toàn Activity, app không bảo đảm gửi được ZERO; server watchdog vẫn
phải dừng. Không dùng flag owner RAM để STOP ẩn danh owner Pi/Web khác.

## Kết quả kiểm thử

| Ca | Kết quả phần mềm | Phạm vi/chứng cứ |
|---|---|---|
| A — acquire/ARM một lần; TIẾN 2 s → nhả → TRÁI → nhả → TIẾN | PASS | JS + BKY/ASGI + Chromium touch thật; ZERO, cùng connection/ARM |
| B — 30 nhấn/thả trong một phiên | PASS | BKY/ASGI và Chromium CDP touch; đúng 1 acquire/1 ARM; không release/close sau mỗi lần |
| C — gap 300 ms, render 800 ms, HTTP motion chậm | PASS có giới hạn | Gap khi giữ → ZERO, giữ owner nếu fixture server còn cấp; render 800 ms khi đã ZERO vẫn ping native; HTTP trễ/409 sau ZERO không revoke hoặc false offline |
| D — transport mất thật trong fixture | PASS | Ngừng heartbeat, actual HTTP_APP expiry 500 ms → release/khóa; hồi mạng không replay |
| E — backend revoke thật trong contract fixture | PASS | web_release WEB_SOURCE_LEASE_LOST → khóa; giữ reason |
| F — idle 30 s | PASS | actual advance_web → WEB_IDLE_TIMEOUT; ping không làm mới activity |
| G — STOP khẩn, motion/response cũ | PASS | Native BKY STOP fence trước gửi; queued motion bị chặn, callback không chạy lại |
| H — owner Pi/KEYBOARD hoặc Web khác | PASS | Không acquire/takeover nguồn bận; không STOP ngầm owner khác |
| I — native Clock/Blocks và JS thực | PASS interpreter; Android NOT VERIFIED | Đọc và thực thi chính Screen1.bky đóng gói, có Web/Clock/error/STOP handlers; không chỉ fake JS. Clock Android OS chưa chạy |
| ZIP/Designer/Blocks references/unique events/globals/procs/one Clock | PASS | 7 native tests, ZIP CRC, source bằng archive |
| Android thật/AI Companion/import MIT chính thức/APK | **NOT VERIFIED / NOT BUILT** | Không adb/device, Java/Ant/build server chính thức khả dụng; không ghi Android PASS |

Tổng: **12 JS tests + 17 pytest (7 native, 10 bridge) + 10 Chromium checks PASS**.
Log: `evidence/js_green.log`, `native_bridge_green.log`, `browser_native.log`;
trace: `native_bridge_30_taps.json`, `browser_native_results.json`,
`browser_native_trace.json`. Fixture dùng fake signed admission/ARM/MUX/ROS,
thực thi contract HTTP_APP/model/READY/release hiện hữu; không ký receipt thật,
không thay Runtime ROS production. Chromium dùng Python scheduler 100 ms chạy
BKY, không phải MIT Android TimerInternal. 800 ms renderer stall sau ZERO không
được dùng để kết luận giữ motion/lease MUX thật qua 800 ms. Không thử vật lý.
Một warning Starlette/anyio deprecation từ dependency, không lỗi kiểm thử.

MIT Clock dựa TimerInternal, không phải đồng hồ thời gian thực; Clock
TimerAlwaysFires=false theo onStop/onResume, không có Form.OnPause giả.
[Source Clock chính thức](https://github.com/mit-cml/appinventor-sources/blob/master/appinventor/components/src/com/google/appinventor/components/runtime/Clock.java).
RunJavaScript bất đồng bộ và WebViewStringChange mang từng value qua UI queue:
[Source WebViewer chính thức](https://github.com/mit-cml/appinventor-sources/blob/master/appinventor/components/src/com/google/appinventor/components/runtime/WebViewer.java).

## Artifact, SHA, rollback

- AIA mới: `TOTET_AGV_MIT_V3_4_1.aia`.
- SHA-256: `bb7e2d4233cf4649ce5df53737c9a6dc6e8606f2bccb970035a0b5e0bf88577a`.
- Rollback: `../v3_4/TOTET_AGV_MIT_V3_4.aia`.
- SHA-256 V3.4: `4918a22221d65fbf6e1c6f00c043c2368a0fea0c13f2508d1969d5a0f1836329`.
- 77 file baseline được bảo vệ (V3.4 đầy đủ, builder cũ và các source/artifact
  backend/Web/ROS/V3.2/V3.3 đã chọn) đối chiếu bằng SHA; không khác. Danh sách tại
  `evidence/protected_before.json`, `protected_after.json`. Không có Git commit
  vì workspace này không phải Git repository.
- Hướng dẫn import: [README.md](README.md). APK chưa build; không có APK giả.

Audit tài liệu: AGENTS, master progress, daily audit và MIT docs/checkpoint liên
quan đã đọc/ack bằng hash. Audit toàn workspace vẫn PARTIAL: tài liệu lịch sử
ngoài phạm vi chưa đọc hết; không tự ack inventory hoặc ghi global audit PASS.
Danh sách hash/mtime, exclusions/symlink chưa duyệt được lưu trong
`evidence/context_audit_final.json`; mọi alias chưa kiểm tra không được coi đã đọc.
