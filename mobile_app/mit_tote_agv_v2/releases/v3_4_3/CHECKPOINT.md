# CHECKPOINT V3.4.3 — điều tra HTTP409 ARM/STOP proof

2026-10-21 UTC+7. App-only; không sửa backend/ROS/MUX/Bridge/Nav2/map/encoder/
firmware, không POST production, PIN thật, ARM/nonzero vật lý hoặc restart.
Giữ nguyên giao diện. V3.4.2 đầy đủ được bảo vệ để rollback.

## Endpoint và nguyên nhân đã chứng minh

Chuỗi trong ảnh “Transport/approval chưa xác nhận an toàn; không ARM, không gửi
chuyển động” chỉ có một nơi trong API source: `Runtime.arm_control`, sau
`bridge.acknowledge_control()==False`, gọi bởi **POST `/api/v1/control/arm`**.
Response là HTTP409 với `detail` chuỗi; **không có structured backend code**.
Không gán giả code STOP_PROOF_STALE hoặc OPERATOR_RELEASE cho response này.

Access log systemd của API PID13776 xác nhận:

| UTC / UTC+7 ngày21/10 | Request | Kết quả | Authority đã quan sát trong phiên |
|---|---|---|---|
| 07:29:40.686729 / 14:29:40 | arm?v34=2-54 | 200 | connection b8df1803ca220a4c854e0d8a7a143de7; WEB; epoch0; READY; lease66a5b37a3a604f3683378760aa0c9923 |
| 07:29:49.701332 / 14:29:49 | arm?v34=2-113, ARM lại sau hai chu kỳ lái/ZERO | **409** | Cùng phiên; event NORMAL_ZERO trước đó READY/armed=true/MUXSELECTED, context_matches=true |
| 07:30:34.769258 / 14:30:34 | arm?v34=2-340 | 200 | connection2d627a110e480c5869d2cab85999eabd; WEB; epoch4; READY; lease10dc052f2fa24faaaff3c929c3a69b6d |
| 07:30:39.181720 / 14:30:39 | arm?v34=2-368, ARM lại sau lái/ZERO | **409** | Cùng phiên; NORMAL_ZERO07:30:37 vẫn READY/armed=true/MUXSELECTED |
| 07:30:47.569238 và48.269420 | arm?v34=2-412 và2-416 | 200,200 | connection400d724d576f66b622d42140c4fbad11; epoch6; ARM lặp trước nonzero cũng được gửi |

Backend thật có NEW_MANUAL_INPUT/NORMAL_ZERO và ARM accepted; không kết luận
mọi409 là callback cũ hoặc timeout. GET mới07:32:08UTC HTTP OK/ros_ready=true/
mock=false/MAPPING, MUX STOPPED/outputZERO/noowner/disarmed sau revoke đã xong.
GET `/control/state` không token chỉ là observer, không dùng session_valid=false
của observer để kết luận PIN operator hết hạn.

**Root cause app đã tái hiện trên V3.4.2:**

1. `Controller.arm()` và điều kiện enabled của nút ARM không kiểm tra phiên đã
   ARM. Vì vậy UI tiếp tục cho gửi ARM sau khi lái, thay vì dùng continuation
   STOP proof/prepare của lease đang giữ.
2. Bridge đánh dấu `_open_loop_start_consumed=true` khi gửi nonzero. Sau đó
   `manual_start_ready=false` cho admission/ARM mới. Backend có
   `web_cycle_stop_ready` riêng cho continuation cùng owner/epoch/lease đã ARM,
   kiểm ZERO/ACK mới. Khi app xin ARM lại, `arm_gate` có thể PASS nhờ continuation,
   nhưng `acknowledge_control → manual_transport_ready(stationary=True)` vẫn đòi
   proof admission chưa tiêu thụ, nên trả đúng chuỗi409 trên.
3. `arm()` đặt `blocked=true` trước POST. Khi409 chung được xử lý bằng PAUSE,
   app không gỡ khóa dù state mới vẫn xác nhận cùng owner/ARM. Đây là nguyên
   nhân UI “đã nhận quyền, lái đang khóa” có thể tồn tại sau request bị từ chối.
   State cũ trước response cũng có thể mở lại nút ARM và gửi ARM lặp.

Đã chạy nguyên `Runtime.arm_control`, `arm_gate`, `RosBridge.acknowledge_control`
trong fixture không ROS: cycle STOP proof hợp lệ, grant/lease/heartbeat còn tốt,
ARM hiện tại vẫn giữ, nhưng ARM lặp trả **đúng409/detail trong ảnh**, không
revoke hoặc ZERO. Evidence `exact_arm_409_reproduction.json`.
Actual route prepare + `Runtime.refresh_web_cycle_zero` được kiểm tra riêng:
ACK cũ8s không được chấp nhận; fake physical send ZERO tạo ACK mới sau baseline,
route trả requires_arm=false, không đổi owner/ARM/epoch. Không ký receipt thật.
Đây là backend giữ đúng ràng buộc của ARM/continuation, không đủ bằng chứng
để thay backend hoặc nới proof/timeout.

## Phần lịch sử không có dữ liệu, không tự điền

Access journal có endpoint/status/request nonce và microsecond timestamp, không
lưu HTTP body/header. Events có authority/ACK/MUX nhưng không snapshot mọi request.
Vì vậy code/detail của từng **teleop409**, teleop sequence, UART sequence/epoch
đúng tại409, và mọi field signed grant tại đúng instant **NOT RECORDED**.
Không lấy context sau revoke làm UART epoch cũ; request_id URL không phải
motion sequence. 409 ARM của ảnh nhận diện được bởi chuỗi source duy nhất và
access log; chưa có Android console gốc để ghép ảnh với một nonce duy nhất.

Phân biệt theo bằng chứng hiện có:

| Nhóm | Kết luận |
|---|---|
| STOP_PROOF_NOT_READY lúc authorize | Không có AUTHORIZE_REJECTED trong event window mới; không gán từ lịch sử V3.4.2 |
| START_PROOF_REQUIRED/STALE lúc bắt đầu lại | Cần response body teleop để xác nhận từng request; source có START_PROOF_REQUIRED khi chỉ UART_STOP_PROOF fail. Đã kiểm thử app/prepare riêng |
| Signed approval/transport hết hiệu lực | Không có WEB_AUTH_REVOKED/WEB_CONTEXT_CHANGED trước hai ARM409; consume admission proof khác mất signed grant. Không ghi mọi permission còn tốt ở instant không có snapshot |
| MUX lease/source mất | Event lân cận còn SELECTED/cùnglease; không thấy WEB_SOURCE_LEASE_LOST trong window. Tests vẫn khóa/không continuation nếu lease bị đổi |
| Heartbeat hết hạn | Không mặc định từ reason WEB_CONNECTION_LOST. Hai release sau đó có age276ms/34ms và POST close200, nên không chứng minh server timeout500ms |
| ZERO/callback cũ bị từ chối | Teleop409 có thật ở2-90,240,307,433,445; body không lưu nên không gán chính xác code. ZERO/old-sequence regression giữ nguyên |
| App PAUSE/RELEASE | ARM409 generic PAUSE đặt khóa app; release riêng sau đó có WEB_CONNECTION_LOST/close thắng trước release403. Không suy caller cụ thể khi thiếu Android trace |

Bridge log thật có Motion start ZERO seq7,17,53,74 và các Command timeout STOP;
đây là UART sequence của những event đó, không tự gán thành sequence request409.
Giữ log startup checksum/BAD_FRAME và watchdog nguyên, không che fault; không có
Motion STOP evidence mới quanh hai ARM409 trong log đã lấy. Không mở serial.

Nguồn: `api_journal.log`, `api_journal.jsonl`, `http_409_correlation.json`,
`readonly_intake.json`, `bridge_runtime.log` trong evidence/.

## Thay đổi V3.4.3

- `source/assets/control.js`: `alreadyArmed`, `canArm`, `needsStopProof` dùng
  state/authority/MUX, physical check và arm_gate fresh. ARM đã bật hoặc gate
  chưa sẵn sàng/STOP proof cũ → không POST ARM; không tự cấp proof hoặc tự ARM.
- `armPendingState`, outcome timestamp và request-id fence chờ state được
  **yêu cầu sau** ARM response. State request cũ không dùng để gửi ARM tiếp hoặc
  mở motion. Prepare và ARM không chồng nhau với motion/ZERO đang pending.
- `fail/response`: ARM409 gắn rõ ARM endpoint, không gọi đó là ZERO failure.
  Request ARM lỗi chỉ được gỡ blocked khi state mới ràng buộc đúng connection,
  action/command epoch, session/arm_owned, READY và ARM=true từ server. Không
  nhận response409 như ARM success, không retry ARM/motion, không bỏ fault.
- `prepare` vẫn explicit, đợi server STOP/ACK mới và requires_arm; không tự ARM
  từ callback. Proof thay đổi/owner mất/revoke vẫn giữ khóa và không replay.
- `app.js`: dùng canArm cho trạng thái enabled nút có sẵn; hướng dẫn Làm mới STOP
  ACK khi gate đòi proof. Không thay bố cục/theme/tab/Canvas/D-pad/STOP.
- `trace/httpDiagnostics`: endpoint, request id, code/detail thực, sequence,
  connection/command epoch, grant/source/MUX/lease, ACK timestamps, UART/context
  epoch từ snapshot. HTTP ring128, general160, release128; RAM/console, không
  PIN/token/key/body/receipt. Đây là snapshot gần request, không giả đo realtime
  tuyệt đối; field thiếu giữ undefined. Không sửa API để thêm logs.
- `../../build_v343.py`: chỉ tên/version/package/artifact V3.4.3, tái dùng Blocks
  V3.4.2, một Clock100ms. Native heartbeat/STOP/TinyDB/guard không đổi.

## Kiểm thử

RED trên V3.4.2: `js_red.log` **20 PASS/4 FAIL**, gồm ARM lặp, stale STOP proof,
khóa sau409, callback state trước ARM response. Fixture đầu hai ca chưa chờ
READY đủ; đã sửa chờ đúng, chạy lại RED trên V3.4.2 trước đánh giá GREEN. Test
Runtime mới ban đầu set property motion_enabled không có setter; đã sửa fixture
dùng arm_owner/epoch/connection thật, không đổi production để ép test.
Chromium có một lần startup quá5s; log browser_startup_failure.log, chỉ tăng
chờ khởi động process test lên10s, không đổi timer robot.

| Ca | Kết quả phần mềm |
|---|---|
| Acquire1/ARM1 → TIẾN2s → nhả → TRÁI → nhả → TIẾN;30tap | PASS JS/BKY/Chromium; cùngowner/ARM, ZEROoutput fixture, khôngrelease |
| ARM lặp khiđãARM; statecũ sauARMresponse | PASS bịchặn ởcontroller/UI; không POST ARM mới |
| ARM409 exact +state mớixácnhận vẫnARM | PASS giữphiên/gỡkhóa theo state;khôngautoretry/replay |
| ACKcũ chuẩn bịcontinuation | PASS actualprepare/runtime; đòi NEWsent/ACK sauZERO/baseline, requires_arm=false,cùngARM |
|30chu kỳ START_PROOF_REQUIRED409→prepare→ACKmới→touchmới | PASS actualprepare route/BKY/JS,fakeACKIO;1acquire/1ARM;khôngauto motion |
|30tap vớiZEROcallbackmất | PASS actualZERO fixture giữowner/ARM |
| Callback đảo thứtự/Clockgap/renderdelay/STALEseq | PASS,fence/ZERO,no replay |
| Mấtheartbeat/owner/epoch/grant/lease thật | PASS fixture khóa;continuation không chấp nhận auth loss |
| Idle30s/nativeSTOP/queuednonzero | PASS giữpolicy/no replay |
| KEYBOARD/Pi/Web khác | PASS khôngacquire/takeover/STOPngầm |
| ZIP/SCM/BKY/source/reference/events/TinyDB/oneClock | PASS structural/interpreter |
| Android/AICompanion/officialMITimport/physical | **NOT VERIFIED** |
| APK | **NOT BUILT** |

Tổng **24 JS +31 pytest (11native,14bridge,6actualARMcontract) +12Chromium PASS**.
Log js_green.log/pytest_green.log/browser_green.log; actualARMcode dùng Runtime
không constructor/ROS, fixture signed state/physicalIO không receipt thật.
Chromium chạy DOM thực và BKY interpreter bằng Python clock, không Android
TimerInternal. NORMAL_ZERO handler/sequence trướcactualIO được kiểm tra bằng
production teleop tríchAST; chưa đo MUX/Bridge ZERO latency vật lý.
Một Starlette/anyio DeprecationWarning dependency hiện hữu.

## Bàn giao và giới hạn

AIA `TOTET_AGV_MIT_V3_4_3.aia`, SHA256
`cbf47cff245f7644a0c2eb2208d18a9f21930021f2cf11bb8cf8899c17065a13`.
ZIP8files/1709Blocks/45213bytes; CRC/source equality/Python+JS syntax/rebuild SHA PASS.
Rollback `../v3_4_2/TOTET_AGV_MIT_V3_4_2.aia`, SHA256
`a6f7f7e95a7b4ab9fb11909b2387683787f855299931e0de07c1794848ebbe27`.
151protectedfiles đối chiếuSHA trước/sau, gồm V3.4.2, các bản cũ và source
backend/Web/ROS đã chọn. API source giữ SHA
cac7170bde07970ca7f23641c52ab72f9a2d062b6ef2357268be2d1d0dc756fb,
mit_sessions giữ5650ec10ff8af8d1e509a4ea944b4f89b8bd405a8b096e11fdf58eef58d153fd.
Manifest SHA256SUMS.json; hướng dẫn [README.md](README.md).

Không nới MUX250ms/heartbeat500ms/idle30s/TTL300s, không bỏ signed authorization,
STOP ACK, watchdog hoặc explicit ARM. Backend revoke thật vẫn phải xin lại
quyền/ARM; không dùng fix app để giữ lease đã mất. Chưa chứng minh xe chạy PASS.
Android cần đối chiếu endpoint/code/caller trace mới với API+MUX+UART trong lần
operator thử, nhất là teleop409 chưa có body lịch sử, freshACK và ZERO thật.

AGENTS/checkpoint/source liên quan đọc; master/daily hash không đổi từ EOF
receipt cùng ngày, đọc delta trước cập nhật. Daily inventory vẫn PARTIAL với
lịch sử ngoài phạm vi chưa đọc; không fake globalREADY hoặc ACK inventory.
Danh sách hash/mtime/read/unread/exclusions/alias tại evidence/context_audit_final.json.
