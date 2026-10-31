# TOTET AGV MIT V3.4

Import **TOTET_AGV_MIT_V3_4.aia** trong thư mục này. Đây là app Android App
Inventor với Designer, Blocks và giao diện local tương tác; không phải ảnh hoặc
URL mở Web robot. AIA V3.2/V3.3 giữ nguyên để rollback.

## Import và build bằng MIT App Inventor

1. Mở [MIT App Inventor](https://ai2.appinventor.mit.edu/), đăng nhập tài khoản MIT/Google của bạn.
2. **Projects → Import project (.aia) from my computer** → chọn `TOTET_AGV_MIT_V3_4.aia`.
3. Mở **Screen1 → Designer**: có AppRoot, OperatorUI, NativeEmergency, các Web component, TinyDB1 và ForegroundClock.
4. Mở **Blocks**: kiểm tra WebViewStringChange, các callback Web, Clock, native STOP, BackPressed và ErrorOccurred.
5. **Connect → AI Companion** để xem trên điện thoại. Giao diện nằm trong `assets/index.html`, `style.css`, `app.js`; logic điều khiển trong `control.js`.
6. **Build → Android App (.apk)** nếu MIT import/compile thành công. Phiên này **chưa build APK, chưa xác minh import chính thức hoặc Android**; không có APK giả trong bộ bàn giao.

Không cần cài extension hoặc mở thêm server UI. `http://localhost/index.html`
là asset nội bộ WebViewer, không phải địa chỉ API robot. Cơ chế hai chiều theo
[hướng dẫn MIT](https://appinventor.mit.edu/explore/ai2/webview-javascript.html).

## Sử dụng

- **ROBOT**: kết nối để xem HTTP, ROS, MUX, nguồn/owner, ARM, STOP ACK, LiDAR, IMU, encoder/odometry, pin, map và Nav2. Thiếu/cũ là chưa biết hoặc chưa sẵn sàng. Tốc độ đo lấy velocity/odom mới, không dùng tốc độ chọn thay số đo.
- **CÀI ĐẶT**: API mặc định `http://100.109.41.107:8765`; ngắt phiên trước khi đổi địa chỉ. Bấm Lưu/Kết nối. Nhập **PIN thật của backend** rồi Đăng nhập. PIN được xóa khỏi ô nhập; PIN/token không vào TinyDB. Login học phần `/app/login` không cấp quyền robot và không được dùng thay PIN.
- **LÁI XE**: bấm Nhận quyền; chờ backend hoàn tất handshake, xác nhận vật lý bằng checkbox, rồi **bấm ARM riêng**. Không tự ARM từ login/acquire. Nếu thiếu start proof, bấm Làm mới STOP ACK, chờ dữ liệu mới và ARM nếu server yêu cầu. Phải nhấn lại nút lái, không replay input cũ.
- Giữ TIẾN/LÙI/TRÁI/PHẢI để gửi intent theo Clock. Thả, rời hit area hoặc touch bị hủy → ZERO có sequence mới. DỪNG ưu tiên, không tự chạy lại. Nút STOP native màu đỏ nằm dưới WebViewer, dùng được trước PIN và khi phần HTML bị lỗi sau cấu hình API.
- Tăng/giảm chỉ đổi tốc độ chọn trong **0,02–0,10 m/s**; lùi ≤0,03, quay ≤0,15 và clamp thêm theo **limits đã ký server trả về**. Không suy luận quyền .20 từ capabilities hoặc tự xin profile cao hơn.
- Đổi tab/rời app/mất focus/mất mạng/ngắt phiên → xóa giữ, ZERO và release/close phiên riêng nếu có. Trả quyền vẫn chờ server STOP/ACK/revoke; HTTP thành công chưa chứng minh dừng vật lý. Observer không tự STOP owner khác; nút STOP explicit luôn có hiệu lực theo backend.
- Sáng/tối đổi ngay bằng nút trên header hoặc Cài đặt. **TinyDB chỉ lưu `api`, `theme`**; namespace V3.4 độc lập, không lưu quyền/ARM.
- **BẢN ĐỒ** đọc metadata + ảnh occupancy thật, phân biệt saved/live. Pose chỉ từ API frame map; chỉ chồng ảnh khi cùng backend/revision. Lỗi có placeholder. **ĐIỀU HƯỚNG** chỉ giám sát, chưa có Goal/waypoint/initialpose.

## Contract và sửa lỗi policy cũ

Thông báo “policy hiện hành không cấp phiên WEB cho app HTTP” là `PermissionInfo`
cố định còn sót từ V3.1 trong cả V3.2/V3.3. Backend hiện tại có:

| Thao tác | Endpoint / ràng buộc |
|---|---|
| PIN | POST `/api/v1/control/session` → token RAM, header `X-AGV-Token` |
| Phiên app | POST `/api/v1/control/connection` open/ping/close → kind HTTP_APP do server tạo |
| Nhận/trả quyền | POST `/api/v1/control/web_authority` acquire/release, connection_id + command_epoch, profile WEB_MAPPING_010_V1 |
| Chuẩn bị STOP ACK | Cùng endpoint, action prepare; không phát lại vận tốc hoặc tự ARM |
| ARM explicit | POST `/api/v1/control/arm`, confirmed + operator physical check, connection_id + epoch |
| Motion/ZERO | POST `/api/v1/teleop`, connection_id + epoch + sequence tăng, ttl_ms 250, takeover false |
| STOP | POST `/api/v1/stop`, không cần PIN, kênh riêng |
| Giám sát | GET status/control-state/capabilities/map-meta và PNG r/e binding |

**HTTP_APP là loại kết nối; WEB là nguồn MUX hiện hữu.** Không có nguồn MIT mới;
không giả WebSocket, KEYBOARD hoặc signed receipt. App chỉ xin quyền qua API
hiện tại. Backend vẫn kiểm PIN, lease 500 ms, signed scope/session/context,
watchdog, MUX, Bridge, STOP ACK, commissioning và giới hạn. Idle/TTL không được
gia hạn giả bằng heartbeat. WAIT_STOP/WAIT_AUTH không được ghi thành đã cấp quyền.
Lỗi API, lỗi PIN và reason từ server/authority được hiển thị riêng.

Snapshot GET của phiên này: HTTP OK, ROS false, MUX UNAVAILABLE, mode IDLE,
chưa owner/ARM, pin INA219 có số đo, map saved 104×105. Đây là quan sát tại thời
điểm ghi evidence, không chứng minh runtime tương lai hoặc lỗi phần cứng.
App giữ khóa khi các điều kiện trên chưa đạt; không sửa backend để mở khóa.

## Source và kiểm tra lại khi có thay đổi

Builder tái sử dụng helper SCM/BKY cũ, native WebViewer bridge V2, math tọa độ
hiện có và contract V3.3; không chạy builder cũ hoặc ghi đè artifacts cũ.
HTTP JSON đi qua Web Blocks; ảnh PNG read-only được Canvas HTML tải từ API.
Chỉ một ForegroundClock 100 ms, không có timer JS phát motion.

```bash
cd /home/nhomtote/robot_ws
python3 mobile_app/mit_tote_agv_v2/build_v34.py
V34_TRACE=mobile_app/mit_tote_agv_v2/releases/v3_4/evidence/synthetic_contract_trace.json /home/nhomtote/.local/share/pi-node/node-v22.23.3-linux-arm64/bin/node --test mobile_app/mit_tote_agv_v2/tests/test_v34_control.cjs
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 mobile_app/.venv/bin/python -m pytest -q -p no:cacheprovider mobile_app/mit_tote_agv_v2/tests/test_v34_aia.py mobile_app/mit_tote_agv_v2/tests/test_v34_contract.py
PYTHONDONTWRITEBYTECODE=1 mobile_app/.venv/bin/python mobile_app/mit_tote_agv_v2/tests/browser_v34.py
```

Xem kết quả và giới hạn tại [CHECKPOINT.md](CHECKPOINT.md), evidence/ và previews/.
Preview Chromium có watermark, dùng snapshot GET thật và map saved; không phải
ảnh chụp app Android đã cài. Fixture điều khiển synthetic chỉ dùng kiểm thử,
không nằm trong AIA, không POST production hoặc chạm động cơ.

Clock `TimerAlwaysFires=false` theo [source MIT Clock](https://github.com/mit-cml/appinventor-sources/blob/master/appinventor/components/src/com/google/appinventor/components/runtime/Clock.java)
dừng event khi Activity onStop; đây không phải event OnPause cho Blocks.
App kết hợp blur/visibility/pointercancel/pagehide, native trip fence và khoảng
Clock >260 ms. Native Trip/Back/error không gửi STOP ẩn danh vì owner RAM có thể
cũ sau khi lease hết; chỉ ZERO/release phiên riêng. Nút DỪNG explicit vẫn dùng
priority STOP native độc lập. Khi hệ điều hành không cho gửi ZERO/release, backend deadman/lease
phải tự hết hạn. **Chưa xác minh Android/Companion**: pause ngắn, khóa màn hình,
đa chạm, kill app và độ trễ mạng thật. Không suy từ mock PASS ra lái xe vật lý PASS.

Rollback app bằng cách import lại AIA V3.2/V3.3 còn nguyên. Không có thay đổi
firmware/backend/ROS/Web/KEYBOARD/Nav2/MUX/Bridge hoặc service cần rollback.
