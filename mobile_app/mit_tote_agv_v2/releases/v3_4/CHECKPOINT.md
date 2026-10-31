# TOTET AGV MIT V3.4 — APP_ONLY_OFFLINE_VERIFIED

2026-10-21 UTC+7. Bàn giao source/AIA, chưa chứng nhận Android hoặc lái xe vật lý.
Không POST production, PIN thật, ARM/nonzero/Goal/initialpose, serial, ký approval,
khởi động/reload stack hoặc sửa backend/ROS.

## Bàn giao

- TOTET_AGV_MIT_V3_4.aia: 34.057 bytes, 972 Blocks; Designer + Blocks + assets thực.
- SHA256: 4918a22221d65fbf6e1c6f00c043c2368a0fea0c13f2508d1969d5a0f1836329.
- source/: HTML/CSS/SVG/Canvas tương tác, controller JS; SCM/BKY/project.properties.
- Builder: ../../build_v34.py. Tái sử dụng schema helpers cũ, native bridge V2, coordinate math hiện hữu và HTTP contract V3.3; không chạy builder hoặc ghi đè app cũ.
- previews/: 8 ảnh Light/Dark của ROBOT, LÁI XE, CÀI ĐẶT, BẢN ĐỒ. Watermark Chromium; dữ liệu snapshot GET thật HTTP OK/ROS unavailable và PNG saved. Không phải Android screenshot.
- [README.md](README.md): import MIT, sử dụng, contract, rollback và giới hạn.
- APK NOT_BUILT: thiếu java/ant/adb/sdkmanager/aapt/d8 và phiên MIT builder. Evidence/apk_build_availability.json. Không upload AIA hoặc giả APK.

## Giao diện và điều khiển

5 tab ROBOT/LÁI XE/BẢN ĐỒ/ĐIỀU HƯỚNG/CÀI ĐẶT; navy/blue/white, card bo góc,
icon SVG, D-pad lớn, STOP đỏ. Light/Dark tức thì; TinyDB chỉ lưu api/theme.
API mặc định http://100.109.41.107:8765, chỉnh sau khi ngắt phiên cũ. Một native
ForegroundClock100ms; JSON qua MIT Web Blocks, native STOP kênh độc lập.
Map/pose thật, nhãn saved/live và placeholder rõ. Nav2 chỉ quan sát, không Goal.

PIN → HTTP_APP open/ping → explicit acquire WEB010 → chờ READY → physical check
của operator → ARM explicit riêng → đợi server/MUX xác nhận → nhấn giữ. Không
ARM từ login/acquire hoặc nhận ARM HTTP200 thay actual owner/MUX. WAIT_STOP và
WAIT_AUTH chỉ là reservation/handshake, không ghi đã cấp quyền. Source vẫn WEB
trong MUX hiện hữu; HTTP_APP là loại connection, không giả browser/KEYBOARD.
Signed receipt/context, STOP ACK, source lease, watchdog/commissioning giữ nguyên.

Hold: intent mỗi100ms, ttl_ms250, takeoverfalse; token/epoch/connection/sequence;
một motion outstanding. Thả/rời hit area/cancel → ZERO sequence mới. STOP, đổi
tab, lỗi, mất mạng, nền/focus loss xóa touch, chặn replay; trả/đóng phiên riêng
nếu có. Native trip fence chặn queued motion cũ sau STOP hoặc Clock gap. Observer
không tự STOP owner khác. STOP explicit vẫn không cần PIN. Trả quyền chờ actual
state/barrier backend, không coi NONE chỉ vì HTTP200. App chỉ WEB010, chọn .02–.10,
lùi≤.03/quay≤.15 và clamp thêm theo signed limits. Không tự nâng profile .20.

## Nguyên nhân và sửa lỗi

PermissionInfo trong AIA V3.2/V3.3 còn thông báo cố định từ V3.1: “policy hiện
hành không cấp phiên WEB cho app HTTP”. Đây không phải kết luận từ runtime mới.
V3.3 đã gọi HTTP connection/web_authority nhưng còn text sai và acquire đặt
armIntent, tự gửi ARM sau READY. V3.4 hiển thị reason API/authority thật, phân
biệt API/PIN/quyền lái và tách ARM explicit. Backend không sửa để vượt chặn.

Browser touch tests còn tìm thấy: checkbox bị render đồng bộ ghi đè trước khi
đọc giá trị mới; compatibility click trễ của touch đã cancel có thể kích hoạt
phần tử trang mới. Đã cache checkbox trước render, clear pointer trước release
capture và chặn ghost click. Logs RED giữ tại evidence/browser_before_checkbox_fix.log
và browser_before_ghostclick_fix.log. Pose hiện hành không có age_sec riêng: dùng
available do backend kiểm freshness + snapshot mới; từ chối explicit stale age,
sai frame/backend/revision, không suy pose từ odom.

## Kiểm thử — 124 software checks PASS

| Kiểm tra | Kết quả |
|---|---|
| Shipped controller JS | 27 PASS: startup/PIN/acquire không ARM, 4 hướng, ZERO mới, STOP/late callbacks, stale/owner/epoch/lease, network/background, giới hạn, observer không phá owner |
| Native Blocks + AIA | 10 PASS: ZIP CRC/XML/source bằng archive, references/events/procedures/globals, TinyDB hai chiều, một Clock, native STOP/trip fence, protected SHA |
| Current backend contract | 6 PASS: actual production models chấp nhận request trace; actual HTTP_APP/acquire endpoint tới WAIT_STOP với fake transport; late motion sau ZERO và foreign-owner rejection |
| Chromium UI/input | 81 PASS: 320/360/390/412/600px, Light/Dark/5tab, TinyDB restore, PIN clear, hold/up/leave/cancel, STOP/tab/focus/visibility/offline, denial, real map PNG, current/stale pose schema, WAIT_STOP không báo granted |
| Syntax | Python4 + JS2 files PASS |
| Source guard | 36 tracked files SHA byte-identical, gồm4 AIA V3.2/V3.3 và backend/Web/Bridge/arbiter/issuer |

Evidence: verification.json, control_tests.tap, native_tests.log, contract_tests.log,
browser_results.json và browser_tests.log. Contract test có1 DeprecationWarning
Starlette/anyio hiện hữu; không che warning hoặc đổi dependency. Các lần đỏ khác
là fixture: V3 interpreter seed lastTick, token trống trước PIN, limits qua JSON
clone, CDP dynamic-port file, và thao tác resume phải chờ state/release barrier.
Không chạy hardware/ROS suites cũ hoặc colcon vì không sửa ROS package.

## Runtime và giới hạn chưa xác minh

Anonymous GET intake: HTTP reachable, ROSfalse/MUX unavailable/IDLE/noowner/disarmed;
INA219 có số đo, map saved104×105. readonly_intake.json kèm timestamp/OpenAPI.
Không dùng snapshot READY20/10 hay map saved làm live PASS21/10. Không thử PIN thật,
grant thật, ký receipt hoặc động cơ. Không sửa firmware/Nav2/KEYBOARD/launch/config.

- MIT official import/compile/Companion NOT_TESTED; ZIP/XML không thay MIT importer.
- APK NOT_BUILT; không có toolchain/phiên builder phù hợp.
- Android thật NOT_TESTED, đặc biệt pause ngắn, screen lock, multitouch, kill app và Wi-Fi/Tailscale latency.
- Physical manual/STOP/handover NOT_TESTED. ROS/MUX hiện không sẵn sàng; app giữ khóa, không khởi động stack để vượt blocker.
- Clock MIT dùng onStop, không có event OnPause giả. Có blur/visibility/pointercancel/pagehide + native/JS gap guard. OS/network có thể chặn HTTP ZERO/release; deadman/lease backend là bắt buộc.
- Broad Markdown audit INCOMPLETE. Intake363 Markdown:258required/105exclusions. Không ACK từ output bị cắt. Master/daily mới đọc từng phần, không khai EOF. Context intake/final JSON chứa toàn bộ path/hash/mtime/read/unread/exclusions/canonical aliases; historical/backup chưa đọc vẫn required, không âm thầm bỏ hoặc ghi READY.

Rollback: import AIA V3.2/V3.3 còn nguyên; không có thay đổi robot/service cần hoàn tác.

Final inter-client review: bỏ anonymous STOP tự động trong native Trip/gap/Back/error.
Cờ owner RAM có thể cũ sau khi HTTP lease hết và owner Web/Pi mới đã nhận quyền.
Trip chỉ fence queued motion + gọi JS ZERO/release/close gắn token/connection riêng;
JS/OS không chạy thì server deadman/lease tự hết hạn. Chỉ nút DỪNG explicit dùng
anonymous priority STOP. Native regression kiểm cả ownershipRisk false/true đều
không POST /stop khi gap/Back, explicit native STOP trước PIN vẫn PASS.
