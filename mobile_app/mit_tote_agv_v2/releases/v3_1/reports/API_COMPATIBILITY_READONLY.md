# API compatibility — read-only inspection

Evidence: `../evidence/production_routes.json` từ OpenAPI runtime; `readonly_http.json` từ GET. Không gọi POST production trong phiên này.

| Endpoint | Phân loại | V3.1 |
|---|---|---|
| GET /api/v1/health, /status | VERIFIED EXISTING, HTTP 200 | giám sát |
| GET /api/v1/control/state, /control/capabilities | VERIFIED EXISTING, HTTP 200 | PIN/session và giới hạn |
| POST /api/v1/control/session, /control/session/logout | VERIFIED EXISTING theo OpenAPI/source; chưa POST kiểm thử thật | PIN thật / logout explicit |
| POST /api/v1/teleop | VERIFIED EXISTING | không gọi: authority bị chặn |
| POST /api/v1/stop | VERIFIED EXISTING | chỉ nút STOP explicit; chưa POST thử thật |
| GET /api/v1/map/meta, /map/image.png | VERIFIED EXISTING, HTTP 200 | meta + saved PNG 104×105 |
| GET /api/v1/nav/readiness, /nav/status | VERIFIED EXISTING, HTTP 200 | readiness và status qua dữ liệu API |
| POST /api/v1/nav/goal | VERIFIED EXISTING | không gọi, nút disabled |
| POST /api/v1/nav/cancel | VERIFIED EXISTING | nút cancel explicit, chưa thử thật |
| /api/v1/app/login, /api/v1/control/connection | SOURCE_ONLY_NOT_DEPLOYED | không gọi |
| HTTP LaserScan/path | MISSING trong OpenAPI production | Canvas/parser chờ dữ liệu, không thêm endpoint |

Snapshot trả `ros_ready=false`; HTTP 200 không chứng minh ROS/MUX authority. Map là saved, không phải SLAM live. Pose unavailable; không có dữ liệu scan HTTP. Nguồn visual WebSocket hiện hữu không được biến thành endpoint mới hay WebView.

Giới hạn app WEB ≤0.10 m/s, quay ≤0.15 rad/s và clamp thêm theo capabilities. Không nâng policy. Không tự đổi source/ARM hoặc chiếm owner đang lái.
