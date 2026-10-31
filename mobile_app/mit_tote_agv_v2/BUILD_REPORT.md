# TOTE AGV V2 — BUILD REPORT — 2026-10-09

OUTPUT_AIA:
`mobile_app/mit_tote_agv_v2/TOTE_AGV_V2.aia`

MIT_PROJECT:
PASS — project source có Screen1.scm/Screen1.bky, Designer components và blocks.

IMPORT_STRUCTURE:
PASS — canonical `youngandroidproject/project.properties`, package `appinventor.ai_nhomtote.TOTE_AGV_V2`, source và assets, CRC/reference/unique-ID validation.

SCREENS:
Screen1 có login và bảy trang: TRANG CHỦ / ĐIỀU KHIỂN / BẢN ĐỒ / TỰ HÀNH /
CẢM BIẾN / NHẬT KÝ / CÀI ĐẶT. UI offline trong WebViewer; native Web/TinyDB/Clock/
STOP button là components thật của App Inventor. Không phải AIA chỉ chứa URL.

FEATURES:
Login local và remember TinyDB; setting host/port/speed/refresh/theme; server PIN
session; differential-drive demo; Canvas robot/wheels/LiDAR/heading/trail/map;
manual deadman; coordinate/touch goal; preview/confirm/readiness; cancel; initial
pose confirmation; telemetry sensor/system/battery; timestamp timer; bounded log.

API_ENDPOINTS_USED:
Xem [API_CONTRACT.md](API_CONTRACT.md). Tất cả endpoint được đối chiếu AST route
backend thật; không thay API. Mapping/save/LiDAR hiện trả NOT_READY đúng contract.

DEMO_MODE:
PASS — mặc định paused, explicit hold/GO mới chuyển động; không gọi robot.

DEADMAN:
PASS trong mock/browser — hold heartbeat, release/leave/cancel/screen change/
disconnect/hidden stop; native foreground gate + server TTL. Phone-side Android
background lifecycle còn phải kiểm tra bằng mock trước physical operation.

COMMAND_LOCK:
PASS — IDLE/SENDING/EXECUTING/STOPPING/ERROR; request per channel và epoch/id;
STOP ưu tiên; callback cũ không replay motion.

EMERGENCY_STOP:
PASS trong mock — nút web luôn thấy, thêm nút native độc lập. Không confirmation.

MAP_GOAL_SELECT:
PASS — chạm chỉ chọn; conversion shared nguyên bản; preview/GO/confirm riêng.

ELAPSED_TIMER:
PASS — monotonic performance.now() difference; pause accumulated; không cộng tick.

SENSOR_MULTITOOL:
PASS trong fixture — encoder/RPM/PWM/gyro/heading/odom/EKF/system/health; live
missing là N/A, không thay dữ liệu bằng demo.

PRODUCTION_ROBOT_COMMANDS_SENT:
NONE

ROS_CORE_MODIFIED:
NONE

CONTROL_CENTER_MODIFIED:
NO

VALIDATION:
Python syntax, JS syntax, archive/source/reference check; 13 engine/math tests PASS;
6 FastAPI TestClient mock tests PASS; 31 Chromium bridge-fixture checks PASS + responsive screenshots
ở 320x700, 390x844, 412x915, 768x1024. Chi tiết `validation/browser_result.json`.
Tests không import ROS node hoặc connect production. `.aia` mới được đóng gói
từ source V2; app cũ giữ nguyên.

Archive: 10 components, 448 blocks, 15 procedures; 14 API routes được đối chiếu.
SHA256: `65528c3b3302629c7718bf36452d6534caadd95a58397df6ce18d57415fba229`.

KNOWN_LIMITATIONS:

- Không có tài khoản/browser session MIT để thực hiện thao tác import/compile
  online; không tuyên bố đã build APK hoặc chạy trên điện thoại Android thật.
  Archive/schema source được kiểm tra offline, còn MIT import thực tế là bước
  operator cần xác nhận. Không dùng extensions không chuẩn.
- Hybrid Designer: chỉnh giao diện ở `assets/`, giao tiếp native ở `.bky`; bảy
  trang không phải bảy Activities. Điều này giảm race lifecycle/chuyển screen.
- App local password là khóa UI đơn giản, không phải credential backend hoặc
  secure key store. Ghi nhớ không giữ quyền robot/token. Server phải configure PIN.
- Mất Wi-Fi có thể làm STOP HTTP không tới được robot; backend deadman cần giữ.
- Live command lock hiện chưa được mở; app không override. Navigation/localization
  robot chưa được test bởi công việc này; cần final map/AMCL trước goal thật.
- Mapping start/save và LiDAR on/off đang backend-disabled. UI trả lý do thật.
- Xuất log bằng text JSONL để copy; chưa tự ghi vào Downloads hoặc chia sẻ file.
- DEMO sensor/battery được ghi rõ mô phỏng; tránh vật cản demo chỉ dừng, không
  tuyên bố thực hiện Nav2 planning.
- Timer được lưu trong phiên app, không tiếp tục qua process kill/reboot.

NEXT:
Import `TOTE_AGV_V2.aia` into MIT App Inventor and perform phone-side UI validation
with DEMO/mock first.
