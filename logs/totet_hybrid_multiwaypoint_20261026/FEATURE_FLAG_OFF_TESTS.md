# Feature capability OFF / ON

| Trường hợp | Kết quả |
|---|---|
| OFF chưa login | PASS: không module/panel/mission timer/request |
| OFF đã login | PASS: một health capability probe, không mission request404; mode chỉ pan/goal/initial/measure |
| Backend cũ không có features | PASS: giữ Web baseline |
| ON nhưng chưa xác thực server | PASS: không mount |
| ON + capability/version/backend đúng + authenticated mission GET | PASS: module thật, toàn bộ panel/mode/editor hoạt động |
| ON health/mission API401/404/503 hoặc asset lỗi | PASS: fail closed; không loop hoặc tự retry Goal |
| Backend/socket/token đổi trong lúc đợi | PASS: stale response không mount |
| Callback lỗi cũ đến sau phiên mới | PASS: phiên UI mới giữ nguyên |
| Logout/reconnect | PASS: destroy/poll stop; probe lại bằng backend, không tự start/ARM |
| Feature ON nhưng thiếu signed motion receipt/ARM | PASS: API Goal/mission giữ gate; capability không cấp motion |

index không có option mission hoạt động hoặc script mission static; template inert
không render. Chỉ callback show sau handshake mới clone option. JS capability cache chỉ
điều khiển UI, không phải authority. Token/receipt/ARM/lease vẫn kiểm ở API thật.
Không dùng localStorage để mở feature hoặc xác nhận quyền.

17 Node capability assertions dùng function thực trích app.js; browser14checks dùng
function gate + mission.js/CSS thật, API in-memory MOCK. ASGI factory OFF/ON kiểm response
và route registration thực. Không phải browser kết nối ROS production.
UI/health/API contract được giữ version1. Khi được phép deploy, operator dùng backend
AGV_ENABLE_STAGED_MISSIONS=1 rồi login PIN/WS hợp lệ như cũ; không chỉnh source client.
Sau lỗi cùng context bị cache fail-closed để tránh404storm; F5/login/reconnect hợp lệ
thực hiện handshake mới. Không tự resume mission từ snapshot.
