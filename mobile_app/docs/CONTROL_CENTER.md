# TOTE AGV Control Center — tiếp tục công việc Codex

## Initial Pose/LiDAR — checkpoint mới nhất 2026-10-11 08:05 UTC

Phần này ưu tiên hơn các checkpoint lịch sử bên dưới. Backend/Web đã reload
riêng khi robot IDLE và RPM/PWM0; ROS core không restart. Runtime hiện có map,
AMCL và TF thật, robot xanh đã hiển thị X=.335,Y=−1.483,yaw90.7°. Nav2 vẫn
NOT READY vì bt_navigator inactive; không tự ARM/activate/resume.

Đã sửa timestamp confirmation: AMCL pose dùng stamp scan nên có thể trước
request79ms. Chỉ callback AMCL mới/causal/fresh cộng TF mới xác nhận định vị.
TF hợp lệ được vẽ ngay khi AMCL đang kiểm tra, không mở Goal sớm. Preview
cam luôn riêng với robot xanh. Xem trace T1–T8 ở panel Initial Pose; 10s là
mốc cảnh báo, không minimum wait hay auto-resend. Refresh không gửi pose lại.

Toolbar ĐỘ RÕ LiDAR: cyan mặc định3.5px/.95, chỉnh brightness/size/contrast;
Laser render trên Costmap, không giữ scan stale. Costmap cell giữ.05m thật,
không dilation do downsample; đỏ lethal, cam inscribed, tím inflation, không
nhầm toàn bộ vùng chi phí với vật cản cứng. Nav2 radius.18/factor4 giữ nguyên;
factor7 chỉ so sánh offline, chưa persist. Không thay đổi PIN/STOP/live lock.

141 Python PASS; JS math/syntax và Chromium5 viewports fixture/production
PASS. Runtime Initial Pose mới, convergence/obstacle avoidance khi chạy chưa
test trên robot. Báo cáo/rollback:
`WEB_INITIALPOSE_LIDAR_OPTIMIZATION_20261011.md`,
`OBSTACLE_COSTMAP_REVIEW_20261011.md`.

## Vị trí thật / AMCL / chassis — cập nhật 2026-10-11

Phần này bổ sung và ưu tiên hơn các hướng dẫn lịch sử bên dưới. PIN operator
đã được cấu hình, không cần tạo lại PIN. Không thay đổi cấu hình điều khiển.

1. Mở `http://tote-pi.local:8765/control`, Ctrl+F5; mở phiên PIN trong CÀI ĐẶT.
2. Dùng runtime navigation hiện có của robot. Map Server và AMCL phải active,
   map đang nạp phải khớp lựa chọn, odom/scan mới, bánh xe đã dừng. Initial Pose
   **không yêu cầu Planner/Controller/BT active**. Trang Web không tự khởi động ROS.
3. Nhấn ĐẶT VỊ TRÍ ROBOT; click vị trí thật trên map rồi kéo theo đầu xe. Có thể
   click lần đầu đặt vị trí và lần hai chọn hướng; cũng có thể nhập X/Y/Yaw.
   Chassis nét đứt cam là VỊ TRÍ DỰ KIẾN, không phải pose robot thật hay ĐÍCH P1.
4. Nhấn XÁC NHẬN VỊ TRÍ ROBOT. Web kiểm tra footprint/map và readiness định vị,
   mở dialog. Chỉ nút XÁC NHẬN THỰC HIỆN trong dialog mới gửi `/initialpose`.
   Quaternion được tính trực tiếp từ yaw ROS, không cộng pi. Covariance giữ
   quy trình cũ: X/Y .25 m², yaw (15 độ)²; không sửa AMCL/EKF parameters.
5. Chờ AMCL mới **và** TF map mới sau request. Publish thành công không đồng
   nghĩa AMCL hội tụ. Sau 10s chưa xác nhận, Web nêu thiếu AMCL hay TF và vẫn
   khóa Goal. Không tự gửi lại pose. Kiểm tra scan khớp map trên robot thực tế.
6. Robot xanh được vẽ từ TF `map -> base_link` còn hạn, +X là đầu xe. Chassis
   thật theo footprint X±.07/Y±.13m; bánh/trục là sơ đồ hiển thị trong footprint,
   không phải collision model mới. LiDAR đặt theo translation TF đọc được,
   không xoay yaw robot theo yaw LiDAR. Yaw và heading có cùng quy ước ROS.
7. VỪA MAP xem toàn cảnh; THEO ROBOT căn giữa và tăng zoom đủ nhìn chassis,
   không phóng đại riêng footprint. Kéo pan ở XEM, wheel/pinch zoom. Các layer
   chassis/heading/goal/inflation tách riêng; inflation không phải vật cản thật.
8. Chuyển CHỌN ĐÍCH sẽ xóa preview AMCL. Click chỉ chọn đích, XEM TRƯỚC ĐÍCH,
   xác nhận riêng. Goal vẫn cần auth, AMCL/TF, sensors, đầy đủ lifecycle Nav2,
   không có goal khác và `agv-goal-ready` PASS. Web không bỏ gate để bật nút.
9. STOP giữ cơ chế cũ; dialog có STOP riêng vì modal làm phần nền không thao
   tác được. Không tự resume. STOP phần mềm không thay thế ngắt nguồn vật lý.

API bổ sung read-only: `GET /api/v1/localization/readiness`. Các endpoint v1
cũ giữ nguyên. Status/WS bổ sung `localization_confirmation`,
`localization_readiness`, `amcl_diagnostics` (covariance và timestamp), `goal_id`.
Subscription AMCL dùng Transient Local/RELIABLE phù hợp publisher thực tế;
không sửa node AMCL. TF robot hết hạn sau 1s sẽ không được vẽ như pose live.

Runtime kiểm tra ngày 11/10 đang IDLE, ROS core/Nav2 OFF, không có map TF.
Map được chọn trên disk vẫn hợp lệ nhưng chưa được Map Server xuất. Đây là
thiếu runtime thực tế, không phải lý do tạo pose giả. Codex không tự bật stack.
Báo cáo và screenshots: `POSE_CHASSIS_WEB_REPORT_20261011.md`,
`../test_reports/pose_chassis_20261011/`. Chỉ fixtures được phép mô phỏng trong
tests loopback; `/control` production không dùng dữ liệu đó.

## Bản vận hành thực tế cập nhật 2026-10-10

Phần này thay thế mô tả UI/demo và workflow cũ bên dưới khi vận hành `/control`.
Tên hiển thị: **TOTET AGV — NAVIGATION CONTROL CENTER**. Giữ FastAPI, service
`agv-mobile-api.service`, port8765, API v1 và frontend Canvas hiện có.
Desktop gồm thao tác bên trái, bản đồ ở giữa, telemetry bên phải; điện thoại
map ở trên. Mặc định theme sáng, có theme tối. STOP vẫn thấy ở fullscreen.
`/control?demo=1` trả410: trang vận hành không chạy mô phỏng. MockBridge chỉ
dùng cho test CLI/fixture loopback; production vẫn từ chối packet mock.

### Mở và thiết lập một lần

URL: `http://tote-pi.local:8765/control`, hoặc `http://<IP-Pi>:8765/control`.
Service hiện có phục vụ cả API, WebSocket và static files.

PIN server hiện chưa cấu hình. Để cho phép thao tác thật có xác nhận, operator
đặt PIN của mình trên Pi bằng lệnh sau (CLI này không khởi động ROS hoặc gửi goal):

```bash
cd /home/nhomtote/robot_ws
mobile_app/.venv/bin/python mobile_app/backend/agv_mobile_api.py --set-control-pin
sudo systemctl restart agv-mobile-api.service
```

Lệnh lưu PBKDF2 hash/salt vào `mobile_app/config/control_pin.json` mode0600,
và bật `safety.live_commands_enabled` trong config Web. Không in/lưu PIN rõ
vào frontend hay README. Có thể tiếp tục dùng `AGV_CONTROL_PIN` trong server
environment nếu đã được quản lý. CLI đặt PIN không tự resume robot.
Sau đó mở tab CÀI ĐẶT, nhập PIN, MỞ PHIÊN. Khi thiếu PIN hoặc Nav2/TF/sensor,
Web vẫn xem được dữ liệu nhưng từ chối lệnh mới. Không cần SSH cho thao tác
map/pose/goal hằng ngày sau thiết lập và khi stack Nav2 đã sẵn sàng.

### Thao tác map, pose, goal

1. Mở mục MAP ở cột trái: chọn bản đồ thật, xem ảnh/kích thước/resolution/mtime,
   NẠP BẢN ĐỒ ĐÃ CHỌN và xác nhận. Robot phải dừng và không có action đang chạy/hủy.
2. Backend dùng service `/map_server/load_map` hiện có, kiểm tra result0 và digest
   của `/map` khớp OccupancyGrid service trả về, rồi gọi hàm `store_selection`
   trong `tools/map_selection.py` đang được `agv-set-map` dùng. Không tạo map_server.
3. Đổi map làm mất hiệu lực preview/readiness và khóa localization. Chọn
   ĐẶT VỊ TRÍ ROBOT; click/kéo hướng hoặc click vị trí rồi click hướng, nhập số
   nếu cần. Nhấn ĐẶT LẠI VỊ TRÍ, xem trước và xác nhận. API publish `/initialpose`
   đúng frame map, không reset odom. Chỉ bỏ khóa khi có cập nhật AMCL mới và TF map hợp lệ.
4. Chọn CHỌN ĐÍCH; click chỉ chọn điểm. Drag đặt yaw, điểm đích luôn là điểm
   pointer-down; độ dài kéo không phải quãng đường. Tap giữ yaw hiện tại nếu có
   pose map hợp lệ. Có thể chỉnh X/Y/Yaw bằng số.
5. XEM TRƯỚC ĐÍCH → XÁC NHẬN HÀNH TRÌNH → xác nhận trong dialog. Web chạy gate
   `agv-goal-ready` hiện có; backend cần preview token, `confirmed:true`, auth,
   selected/loaded map đúng, TF/AMCL/Nav2/sensor hợp lệ. Gửi NavigateToPose frame map.
6. Theo dõi phase, khoảng cách còn lại, thời gian và error_code/error_msg thật.
   ĐÃ ĐẾN ĐÍCH chỉ xuất hiện khi status4/SUCCEEDED từ Nav2; không suy ra từ khoảng cách.
7. HỦY HÀNH TRÌNH gửi cancel Action, giữ khóa cho tới kết quả terminal. STOP gọi
   cancel + zero lặp lại + worker chạy đúng `agv_stop.sh`; chờ các nguồn Nav2
   inactive và RPM thật bằng0 rồi mới xác nhận STOPPED. Nếu thiếu xác nhận thì
   UNCONFIRMED, giữ zero và khóa motion. Đây là STOP phần mềm, không thay công tắc vật lý.
   STOP không tự bật lại lifecycle hoặc resume goal; dùng quy trình Nav2 đã có để khôi phục.

Upload: chọn cặp YAML + PGM/PNG. `image` trong YAML phải đúng tên ảnh và không
chứa đường dẫn. Ảnh tối đa8MiB/16 triệu pixel, YAML64KiB. Backend lưu vào thư mục
`maps/uploads/<timestamp>_<random>/`, không ghi đè và không tự nạp/chọn map.
File hợp lệ không đồng nghĩa môi trường đã được kiểm định an toàn.
LoadMap timeout/không thấy `/map` khớp khiến trạng thái UNKNOWN và khóa điều hướng;
operator cần kiểm tra Map Server/map thực trước khi reload API và nạp lại map.

### Nguồn dữ liệu và API bổ sung

- Pose chính chỉ TF `map -> base_link`, freshness1s; odom riêng dùng diagnostics.
  Thiếu TF map thì không vẽ robot giả hoặc dùng odom như pose map.
- Laser `/scan`, paths `/plan` và `/local_plan`, hai costmap thật. Transform về
  map tại header timestamp. Không hardcode yaw laser, không thêm pi vào robot.
- Một module `web_map/coordinates.js` dùng chung pixel/map và screen/map;
  xử lý origin yaw, pixel center, Y inversion, pan/zoom/resize. Footprint14x26cm.
- Map PNG chỉ tải khi revision thay đổi; WS10Hz, path/costmap2Hz. Dữ liệu cũ ẩn.
- Costmap có toggle riêng và opacity; vùng inflation không phải thân vật cản.
- `GET /api/v1/maps`: danh sách metadata thực và trạng thái nạp.
- `GET /api/v1/maps/preview?id=<relative-yaml>`: thumbnail ảnh map thật.
- `POST /api/v1/maps/upload`: JSON `{yaml_name,image_name,yaml_text,image_base64}`.
- `POST /api/v1/maps/load`: JSON `{id,confirmed:true}`, X-AGV-Token.
- Goal/initial-pose API v1 giữ URL/payload cũ, thêm `confirmed:true` bắt buộc khi live.
- Status thêm action_phase, stop_status, nav_parameters, loaded_map_yaml,
  selected_map_matches_live, map_identity_verified, map_load và lỗi Action.
  BT path/tolerances được đọc từ parameter services; Web không sửa chúng.

### Giới hạn nghiệm thu thực tế

117 Python tests, coordinate round-trip và Chromium viewport tests dùng adapter
in-memory; không gửi production goal/initialpose/nonzero cmd_vel. Live LoadMap,
AMCL convergence, cancel/STOP trong motion và đến đích trên sàn chưa được test.
Khi audit đầu phiên, map_server/AMCL active nhưng các node navigation unconfigured;
filtered odom không publisher và TF map pose chưa có. Điều này thuộc runtime
Nav2, Web hiển thị NOT READY và không tự configure/activate.
BT parameter trỏ tới `totet_nav_direct.xml`, nhưng lifecycle BT chưa active:
không được suy ra recovery behavior đã được kiểm chứng chỉ từ tên file.
`Failed to make progress`/Spin thuộc Nav2, không được sửa tuning trong task Web.

Backup/diff: `mobile_app/backups/navigation_web_20261010_1452/`.
Browser screenshots/report: `mobile_app/test_reports/navigation_web_20261010/`.

## Audit và phạm vi

Workspace không có Git. Đã đọc AGENTS.md, progress/startup, README, API docs,
backend, web_map, tests và backup `.bak_control_center_2026_10_08`.

Codex đã thêm backend WebSocket/visual telemetry, event log bounded, auth PIN,
arbiter và route `/control`; chưa tạo `web_control/` hoặc config. Mount thư mục
chưa tồn tại khiến source không thể import/restart. Báo cáo cũ chưa ghi công
việc Control Center này; diff với backup là bằng chứng phần đang dở.

Tiếp tục đúng backend đó; không tạo API/ROS bridge thứ hai. Giữ API v1, `/map`
và bridge App Inventor. Không sửa MIT .aia, motor/encoder/PWM, geometry,
firmware, IMU, EKF/SLAM/TF, Nav tuning, OLED/INA219 hoặc DDS/Tailscale.

## URL và trạng thái an toàn

- Mục tiêu: `http://tote-pi.local:8765/control`.
- LAN hiện audit: `http://192.168.137.52:8765/control`.
- AP tương lai: `http://192.168.50.1:8765/control` (chưa kích hoạt).
- Demo browser: `/control?demo=1` — **DEMO DATA**, không WebSocket/HTTP API robot.
- Mock backend: `--mock` — không import/start ROS, không đọc hardware INA219.

`mobile_app/config/control_center.yaml` mặc định `live_commands_enabled: false`.
Lệnh thật nonzero teleop, navigation và initial pose trả `503 NOT_READY`, kể cả
khi có PIN đúng. STOP/cancel chỉ có thể dừng và luôn truy cập được. Không bật
lệnh thật trong phiên acceptance này. Không test robot vật lý.

Service cần reload source đã kiểm thử; service cũ không tự nạp Python mới.
Xem checkpoint cuối trong AGV_STARTUP_STATUS.txt để biết reload đã verify hay
còn cần operator. Chỉ restart API riêng, không restart robot stack:

```bash
sudo systemctl restart agv-mobile-api.service
curl -s http://127.0.0.1:8765/api/v1/status
```

Trước vận hành thật sau này phải được người dùng phê duyệt, chọn final map,
đặt AMCL pose thật, chạy `agv-goal-ready`, xác minh stationary telemetry và
kiểm tra an toàn trong vùng trống. Software/mock PASS không phải physical PASS.

## UI

HTML/CSS/JavaScript thuần, Canvas 2D. Không icon, emoji, SVG, icon font hoặc
framework/npm runtime. Năm khu vực: ĐIỀU KHIỂN, BẢN ĐỒ, TRẠNG THÁI, CHẨN ĐOÁN,
CÀI ĐẶT. Header sticky giữ DỪNG KHẨN và status badges khi cuộn.
Desktop map lớn + side panels; phone map phía trên, controls/panels bên dưới;
media queries 900/480 px, nút ít nhất 44 px. Browser acceptance kiểm tra
320/375/390/768/1280/1440 px, không horizontal overflow.

## Bản đồ và tọa độ

`web_map/coordinates.js` là module dùng chung: chuyển nguyên công thức đã
pass từ `web_map/app.js`, giữ pixel-center `+.5`, đảo Y và origin yaw.
`/map` và `/control` gọi module này, không có phép đổi pixel/map thứ hai.

Canvas vẽ occupancy PNG cache, robot outline X ±.07/Y ±.13, heading +X,
scan, goal/preview, global/local path, global/local costmap và trajectory
bounded 1000 points. requestAnimationFrame; không DOM node cho mỗi điểm scan.
Map image chỉ tải lại theo revision; PNG không khớp meta revision trả 409 và
browser tải lại, tránh ghép ảnh với tọa độ sai. Có zoom, drag pan, fit, center robot,
coordinate cursor và toggle layers. Costmap mặc định tắt để bớt rối.

- `/scan`: downsample tối đa 360 điểm mặc định, loại NaN/Inf/out-of-range.
- `/plan`, `/local_plan`: tối đa 500 điểm/lớp.
- Costmaps: tối đa 4000 điểm/lớp mặc định.
- ROS scan/path/costmap dùng QoS best-effort/volatile phù hợp nhận publisher
  reliable hoặc best-effort. Occupancy map giữ transient-local.
- Backend chuyển layer ROS sang map bằng TF tại timestamp của dữ liệu.
  Không giả định `odom == map` hay `laser == base_link`. Thiếu TF thì ẩn layer.
  Demo/mock có scan robot frame và biến đổi qua pose trong module tọa độ chung.
- TF pose cũ >1 s không được coi là localized; odom-only không vẽ trên map.
- Browser ẩn scan >.7 s, costmap >3 s, path >15 s hoặc telemetry stale.

Preview kiểm tra finite/schema, map bounds và toàn footprint against
occupied/unknown raster. Đây không phải chứng nhận toàn đường đi; Nav2 vẫn
phải lập đường và tránh chướng ngại vật.

## Workflow và arbitration

Mọi kiểu đích: chọn -> xem trước -> validation -> nút xác nhận -> dialog
xác nhận lần hai -> readiness -> API hiện có. Click map không gửi lệnh.

- Tọa độ X/Y/Yaw; click map chọn điểm rồi chỉnh yaw.
- Đi theo mét hoặc bước: `steps * step_size_m`, không encoder count/PWM-time.
- Relative ΔX/ΔY/ΔYaw trong robot frame, dùng pose map mới:
  `target_x = x + cos(yaw)*dx - sin(yaw)*dy`,
  `target_y = y + sin(yaw)*dx + cos(yaw)*dy`.
- Rotate +90/-90/180 và absolute yaw là pose target tại vị trí hiện tại.
- Không đảm bảo robot chạy lùi hoặc trượt ngang trực tiếp: Nav2 chọn đường đến pose.
- Saved locations lưu tối đa 50 trên browser; gắn với map YAML, tên HOME,
  TRẠM SẠC, VỊ TRÍ 1. Đổi map thì từ chối vị trí thuộc map khác.
- Waypoints tối đa 50, X/Y/Yaw/wait 0–3600 s, thêm/xóa/đổi thứ tự;
  preview cả chuỗi, xác nhận cả chuỗi, pause/resume/cancel, abort nếu failed
  hoặc mất readiness. Mock tự hoàn tất từng goal sau ~1 s để test sequencer.
  Vận hành thật vẫn khóa; cached agv-goal-ready PASS chỉ có hiệu lực 5 s,
  nên chuỗi thật dài sẽ fail-safe nếu gate không được revalidate. Chưa chứng
  nhận autonomous waypoint vận hành thật.

Arbiter IDLE/MANUAL/NAVIGATING/PAUSED/STOPPED/FAULT; serializes command endpoints.
Nav đang chạy không nhận manual dù `takeover=true`; phải cancel/STOP và đợi
Nav acknowledgment. Manual đang giữ không nhận goal; STOP rồi xác nhận lại.
Không ghi đè goal đang chạy hoặc manual của phiên PIN khác. STOP/deadman
release manual owner; STOP xác nhận software fault nhưng không thay safety
hardware. Pending cancel không được hiểu là đã dừng Nav. Relative pose được
kiểm tra lại ở cả mở dialog và xác nhận cuối, input thay đổi hủy preview.

Initial pose tách riêng chế độ ĐẶT VỊ TRÍ ROBOT: click vị trí, click hướng,
preview riêng, xác nhận riêng. Live còn cần map_server/AMCL active và selected
map; API không giả lập convergence. Phiên này không gửi initial pose thật.

## Realtime và deadman

`/ws/realtime`: telemetry 10 Hz mặc định, clamp 2–20 Hz, ping/pong RTT.
Scan/pose 10 Hz; paths/costmaps gửi 2 Hz; system/battery sampling giữ cache
1 Hz/0.5 Hz hiện có; HUD DOM 2 Hz, map redraw theo rAF. Browser hiển thị
CONNECTED/DEGRADED/DISCONNECTED, telemetry/pose age, API/WS latency.
Auto reconnect backoff tối đa 10 s, không tự replay lệnh chuyển động. Aging dùng server timestamp + monotonic
elapsed, không phụ thuộc clock skew của điện thoại.

Manual mặc định .10 m/s, .30 rad/s. Pointer-down heartbeat, pointer-up/leave/
cancel, lost capture, blur, hidden, pagehide và mất kết nối đều stop.
Heartbeat không chồng request; gửi STOP lập tức và sau heartbeat in-flight để
request đến muộn không khởi động lại. Server giữ clamp .30/.80 và TTL 100–1000
ms, mặc định 350 ms. Worker deadman vẫn chạy khi không có client/ROS, hỗ trợ mock;
ROS safety timer hiện có giữ nguyên. Disconnect một socket có thể dừng manual
an toàn (không dùng socket để phát lệnh robot).

## Auth/security

PIN chỉ lấy từ `AGV_CONTROL_PIN` trên server, không hardcode frontend, không
lưu localStorage. Session token ở RAM browser/server, tối đa 16 sessions,
hết hạn mặc định 1800 s và có logout revoke. PIN login giới hạn 10 lần/phút
(global fail-safe). Lệnh thật còn yêu cầu auth enabled/configured; tắt auth
không thể mở live_commands. Read endpoints/telemetry không yêu cầu PIN.

Không có shell input/eval/subprocess tùy ý. Readiness chỉ chạy script cố định
`tools/goal_ready.sh` hiện có với timeout 20 s; không bật sensor/node.
Preview token 60 s, one-use, bounded 32, ràng buộc kind/points/session/map
revision. Lệnh navigation cần PASS từ `agv-goal-ready` gần đây và fresh state.
Token/PIN không bảo vệ khỏi sniffing HTTP: dùng LAN tin cậy; chuẩn bị HTTPS
reverse proxy trong phiên security riêng trước expose mạng không tin cậy.
MIT client sau này phải gửi X-AGV-Token và preview_id cho lệnh thật; endpoint
paths/base payload vẫn tương thích, không sửa AIA trong phiên này.

## Chẩn đoán/pin/events

Reuse BatterySampler/provider INA219 hiện có. Hiển thị V, percent estimate,
A, W; unavailable là BATTERY DATA UNAVAILABLE, không fake SOC.
Pi/API/ESP32/LiDAR/IMU/Odom/EKF/Map/AMCL/Nav2/Safety/Battery/Wi-Fi chỉ OK/WARN/
FAIL/OFF; CPU/RAM/disk/temp/uptime/IP/WLAN/AP, ROS rates, lifecycle, selected
map, last error và latencies. Event deque tối đa 200, log file rotation giữ
implementation hiện có. Các giá trị demo luôn được đánh dấu DEMO DATA.

## Wi-Fi audit: PREPARED, chưa cấu hình active

Audit hiện tại: wlan0 192.168.137.52, tailscale0 100.109.41.107; không thấy
`/etc/hostapd`, `/etc/dnsmasq.d`, hoặc `tote-robot-ap.service` được ghi ở lịch
sử cũ. Không coi lịch sử là chứng cứ AP đang cấu hình trên máy này.

Chỉ thêm templates trong `mobile_app/config/network/*.example`, không copy
vào /etc, không install hostapd/dnsmasq, không bật AP và không đổi resolver/
route/interface. SSID mục tiêu TOTE_AGV; 192.168.50.1/24. Passphrase template
là placeholder, không phải mật khẩu dùng được. Cần link admin khác đã verify
(ethernet hoặc radio phụ), backup mạng, rollback plan và phê duyệt riêng trước
khi wlan0 đổi từ client sang AP. Tailscale phải được giữ qua uplink đang chạy.

## Tests (không cần LiDAR)

```bash
mobile_app/.venv/bin/python -m py_compile mobile_app/backend/agv_mobile_api.py
mobile_app/.venv/bin/python -m pytest -q mobile_app/tests
node --check mobile_app/web_control/app.js
node mobile_app/tests/test_coordinates.cjs
```

Browser dev test dùng Playwright cài ngoài workspace ở `/tmp`, không thêm
npm runtime/framework vào project. Bắt buộc server loopback `--mock`; test
script từ chối API `mock=false` trước khi gửi POST.

```bash
mobile_app/.venv/bin/python mobile_app/backend/agv_mobile_api.py \
  --mock --host 127.0.0.1 --port 18765
PLAYWRIGHT_BROWSERS_PATH=/tmp/tote-control-browser/browsers \
NODE_PATH=/tmp/tote-control-browser/node_modules \
node mobile_app/tests/browser_control.cjs
```

Acceptance: **39 Python tests PASS**, JS coordinate/syntax PASS, Chromium mock
workflow/deadman/reconnect/responsive PASS và production read-only smoke PASS.
`browser_readonly.cjs` chặn mọi API POST trước khi kiểm tra service thật.
Screenshots/results acceptance ở `/tmp/tote-control-browser/`. Python unit/
API/WebSocket tests dùng `start_runtime=False` hoặc mock, không nối ROS/hardware.
Uvicorn cần `websockets==15.0.1`, đã thêm requirements và cài trong .venv;
không cài package hệ thống. Không đổi ROS package nên không cần colcon build.

Backups mới `.bak_continue_control_2026_10_08`; backup Codex giữ nguyên.

## Control Center UI V2 — 2026-10-08

UI V2 nâng cấp trực tiếp `web_control/` hiện hữu; không tạo frontend, backend
hoặc API thứ hai. Bản đồ là workspace chính (khoảng 65–75% chiều ngang desktop),
status rail và tabs được nén, side panel thay đổi theo ĐIỀU KHIỂN / BẢN ĐỒ /
TRẠNG THÁI / CHẨN ĐOÁN / CÀI ĐẶT. Giao diện chỉ dùng text, border, badge,
Canvas và typography; không SVG/icon font/emoji. Có chế độ VẬN HÀNH và KỸ THUẬT,
dark/light, fullscreen, event filter, map layer toolbar, measure, follow robot,
grid, battery bar và health cards. Mobile giữ DỪNG KHẨN, map ở trên, control ở
dưới, tap target tối thiểu 44 px và không có horizontal overflow.

### Demo không tự chạy

`/control?demo=1` là browser-only, không tạo WebSocket và tất cả API command
được chặn trước `fetch`. Trạng thái khởi tạo luôn:

```text
DỮ LIỆU MÔ PHỎNG
KHÔNG ĐIỀU KHIỂN ROBOT THẬT
MÔ PHỎNG ĐANG TẠM DỪNG
```

- CHẠY MÔ PHỎNG mới cho phép clock deterministic tiến lên.
- TẠM DỪNG đóng băng pose, scan, paths và battery demo tại mẫu hiện tại.
- ĐẶT LẠI DEMO dừng mô phỏng, xóa trail/preview/mission và trả pose chính xác
  về X 0.60 m, Y 0.00 m, yaw 25.0 độ.
- Không random walk, không drift khi pause, không gửi ROS command thật.

Live mode không dùng bất kỳ state demo nào. Khi không có ROS telemetry/pose,
giao diện hiện `KHÔNG CÓ DỮ LIỆU ROBOT`, không hiện LOCALIZED/READY giả và
không vẽ robot cũ. Diagnostics vẫn hiển thị raw pose/rates thực; không che lỗi
localization. `LỆNH ROBOT THẬT: KHÓA` lấy từ backend và đang fail-closed.

### Acceptance UI V2

- Python/API/WebSocket/static safety: **43/43 PASS**.
- Shared coordinate/math and JavaScript syntax: PASS.
- Chromium mock: PASS tại 1920×1080, 1440×900, 1366×768, 390×844,
  412×915 và 320×900; no overflow, no page error, STOP luôn nhìn thấy.
- `DEMO_DEFAULT_PAUSED`, `DEMO_PLAY`, `DEMO_PAUSE`, `DEMO_RESET`, demo network
  isolation và deterministic reset: PASS.
- Production read-only browser: PASS; live lock visible, no fake pose,
  no fake localization/readiness, mọi POST bị test interceptor chặn.
- Screenshots và result JSON: `/tmp/tote-control-browser/`.

Không bật LiDAR, không restart ROS stack, không gửi nonzero `/cmd_vel`,
NavigateToPose hoặc initial pose trong acceptance này.

## Live integration V2 — 2026-10-08

### Chế độ và visual freeze

- Live: `http://tote-pi.local:8765/control`.
- Demo: `http://tote-pi.local:8765/control?demo=1`, mặc định PAUSED.
- `web_control/index.html` và `style.css` giữ nguyên byte-for-byte. Không đổi
  bố cục, panel, font, màu, icon hoặc framework. Chỉ sửa logic `app.js`.
- Engine và play/pause/reset demo giữ nguyên; browser xác nhận không gọi robot
  API hoặc WebSocket. Live gỡ handler của các control demo ẩn để không thể
  vô tình nạp simulation vào live state.

### Data flow thực

Dùng duy nhất `backend/agv_mobile_api.py`: ROS subscriptions/TF listener ->
cache có timestamp và freshness -> `/api/v1/status`, `/ws/realtime` -> HMI V2.
Không tạo bridge/API thứ hai và không publish TF.

- `/map` OccupancyGrid và map được chọn rõ ràng dùng cache PNG/math hiện có.
  Không tự chọn map cũ. Không selected map: NOT SELECTED; không map data:
  HTTP 404, canvas không tạo occupancy giả. Saved map không có localization chỉ
  được hiển thị read-only, không vẽ robot bằng tọa độ odom trên map.
- `/scan` là nguồn scan navigation; `/scan_filtered` chỉ là diagnostics.
  Scan được TF-transform theo stamp, cap 360 points; stale/missing TF bị ẩn.
- `/odom`, `/imu/data_raw`, `/odometry/filtered`, `/amcl_pose` giữ raw data,
  frame, age và measured receive rates. Không suy diễn ESP32 hoặc localization
  từ một topic tồn tại; dữ liệu mất/stale trở về OFF/UNAVAILABLE.
- `tf_health` đo riêng `map -> odom`, `odom -> base_link`,
  `base_link -> laser` bằng lookup thật, không suy diễn từ LiDAR hoặc pose.
  Static laser TF có thể OK trong khi LiDAR OFF. Giữ geometry/chassis/laser cũ.
- Nav2 lifecycle polling loại bỏ stale result, unavailable service và late
  reply. Action readiness lấy từ action-server discovery thật.
- ESP32 đọc lại các topic encoder, RPM, PWM, ultrasonic và safety hiện có;
  không mở serial mới, không đổi firmware. Telemetry từng field có age và
  availability; manual live yêu cầu safety topic còn fresh.
- INA219 dùng nguyên provider/calibration hiện có, sample 1 Hz; trả voltage,
  percent, signed current, power và age. Stale sample chuyển unavailable,
  không thay bằng percent demo. Network/IP/CPU/RAM/temperature lấy từ hệ thống.
- Pose/WS 10 Hz; scan tối đa 10 Hz; health/costmap/paths UI 2 Hz, battery và
  system 1 Hz. Đây là cadence cấu hình, không giả thành sensor rates. Rates
  hiển thị đo từ callback thật và về 0 khi stale. Mỗi WS client nhận slow layers
  riêng, ping/pong đo latency; HMI hiện age/last update và degraded/disconnected.

### Lệnh và fail-closed

Hiện **LOCKED**: `safety.live_commands_enabled: false`, PIN chưa cấu hình.
Không có endpoint tự unlock. Auth/readiness/preview không thể vượt global lock;
RosBridge cũng chặn nonzero Twist, goal và initial pose tại adapter boundary.
STOP, cancel và zero teleop vẫn cho phép khi locked/không có PIN. STOP xóa queue,
preview và readiness lease; readiness đang chạy không thể làm queue sống lại.

Manual giữ nguyên deadman, defaults 0.10 m/s, 0.30 rad/s, clamps 0.30/0.80;
release/cancel/leave/hidden/disconnect/timeout đưa command về zero. Navigation,
meters, steps (0.10 m), relative XY, rotation, saved locations và waypoints dùng
preview tọa độ `map` rồi NavigateToPose, không dùng timed PWM. Initial pose dùng
chế độ riêng, preview và confirmation riêng. Không có silent takeover.

`agv-goal-ready` vẫn là script cố định read-only; PASS có lease 5 giây, gắn
selected map, revalidated trước waypoint tiếp theo khi cần. STOP không bị giữ
bởi subprocess. Waypoint kiểm tra footprint lại; goal result/acceptance quản lý
own goal để status terminal cũ không hoàn thành nhầm waypoint mới. STOP trước
acceptance cũng cancel handle đến muộn. Đây là software/mock validation,
**chưa chứng nhận sequence chuyển động thật**.

### Acceptance và cách mở khóa sau này

- Baseline 43 tests giữ nguyên; tổng **72 Python PASS** (29 live adapter tests).
- Có `LIVE_NO_DEMO_POSE`, `LIVE_NO_DEMO_MAP`, `LIVE_UNAVAILABLE_SENSOR`,
  `LIVE_REAL_BATTERY`, `LIVE_WS`, lock rejection nonzero/goal/initial-pose,
  `STOP_ALLOWED`, `DEMO_STILL_ISOLATED`. Unit tests không khởi tạo ROS và dùng
  message/transport in-memory; positive goal/initial-pose chỉ serialize vào spy.
- JS syntax, shared math, Chromium mock desktop/mobile/deadman/reconnect/demo
  PAUSED/play/pause/reset/isolation, production HTTP/WS/INA219/network/read-only:
  PASS. Production browser chặn mọi API POST và không phát command.
- Frozen hash kiểm tra 54 UI/core/config files PASS; AIA validator PASS, unchanged.
- Production hiện pose/map absent, all motion sensor rates 0, TF/lifecycle/action
  unavailable, LiDAR OFF. Đây là unavailable thật, không phải READY vật lý.
- Chỉ reload `agv-mobile-api.service`; OLED/robot core/network không đổi.

Mở khóa chỉ trong phiên được người vận hành phê duyệt riêng: xác minh map được
chọn, localization/TF/sensors/Nav2, physical STOP/deadman, cấu hình server PIN
`AGV_CONTROL_PIN` an toàn và review trusted-network/HTTPS. Sau đó người vận hành
mới cho phép sửa global lock và reload API; PIN/session vẫn không bỏ qua
`agv-goal-ready`, fresh state, preview và confirmation. Không thực hiện bất kỳ
bước mở khóa hoặc thử chuyển động thật nào trong phiên này.

## Physical core read-only checkpoint — 2026-10-08

Stationary core acceptance PASS, **không mở khóa lệnh**. Core hiện đang chạy
bằng các component cũ riêng lẻ, không tạo startup thứ hai:
`usb_serial_bridge.launch.py` (ESP32 by-id), `tools/start_ekf_shadow.sh`, static
laser command z=0.15 đã có, `chassis_outline_pub.py`. Không chạy full agv,
mapping hoặc nav startup vì các script đó bật LiDAR/SLAM/Nav2.

- Dữ liệu thực: odom 20.0005 Hz, IMU 19.3945 Hz, shadow EKF 19.7483 Hz.
- RPM/PWM 0/0; encoder span 0/0 trong 150 s cuối, không discontinuity warning;
  một tick phải trong toàn phiên chỉ đổi estimate ~0.14 mm / 0.075 độ.
- Bridge vẫn sở hữu odom->base_link; EKF publish_tf=false. robot_localization
  quảng bá một endpoint /tf im lặng: không suy diễn duplicate từ count=2.
  2999/2999 dynamic TF khớp timestamp/pose /odom bridge, TF ~20 Hz; không thấy
  duplicate transform. Static laser có một publisher, [0,0,0.15].
- HMI production HTTP/WS PASS: ESP32/odom/IMU/EKF/TF core/battery/network thực.
  Pose local `odom` ổn định; không vẽ nó trên map vì selected map NONE.
  LiDAR OFF, map NOT SELECTED, localization WAITING/Nav2 NOT READY giữ nguyên.
  `ros_ready=false` vẫn đúng khi scan OFF: không nới motion readiness để đổi
  generic no-data banner. Raw metrics/health/TF vẫn hiển thị đúng dữ liệu core.
- INA219 ~12.46 V / 96%; CPU mean 24.3%, RAM 18.2%, Pi mean 55.5 C khi quan sát
  30 s; không stress, không throttling. WS delivery mean 6.1 ms, RTT ~2 ms.
- UI/JS/backend/core/config không cần sửa, 60 frozen hashes PASS. API/OLED
  không reload trong phiên physical; chỉ append các checkpoint và lưu evidence.

Evidence và running PIDs: `logs/physical_readonly/20261008_core_stationary/`,
`AGV_STARTUP_STATUS.txt`. Các temporary observer đã kết thúc. LiDAR chưa bật;
READY_TO_ENABLE_LIDAR YES **chỉ cho kiểm tra stationary read-only được user phê
chuẩn tiếp theo**. Ultrasonic vẫn báo -1/-1/-1 và chưa nghiệm thu cho chuyển
động; không coi kết quả này là READY để teleop/navigation hoặc unlock.

**Late gate override (latest):** so sánh toàn phiên thấy encoder phải 61 -> 71,
trái vẫn 6985, RPM/PWM 0/0; odom thay đổi ~1.43 mm / -0.749 độ. Cửa sổ 30 s
kiểm tra lại vẫn ổn định, nhưng chưa rõ vì sao count tích lũy. Không tự gọi đó
là nhiễu hợp lệ, không reset odom hay retune để che drift. Startup/data mapping
PASS; physical stationary acceptance chưa PASS, live pose có drift toàn phiên.
**READY_TO_ENABLE_LIDAR hiện NO**, thay thế kết luận YES của các cửa sổ ngắn.
Core giữ sensor-only/LOCKED để operator kiểm tra bánh/encoder phải; LiDAR,
SLAM/Nav2/teleop vẫn OFF. Xem `late_check.json`/`final_summary.json` trong
thư mục evidence. Không đổi bất kỳ UI/backend/core/config nào.

### Web-only hardening — 2026-10-08, latest software checkpoint

Source/fixtures + production GET/WS compatibility PASS. **93 Python PASS**
(72 existing + 21 new), existing desktop/mobile/demo browser and coordinate/AIA
checks PASS. Fixed stale HUD/WS state, automatic recovery, map unload/404 polling,
backend epoch/revision reuse, malformed points, live mock rejection and header
freshness/health agreement. V2 HTML/CSS and coordinate math unchanged; no core,
configuration, hardware, firmware, network or startup edits. STOP/rejection tests
were TestClient-only; production browser generated no API POST or ROS command.

Production still reports actual core streams, LiDAR/map/AMCL/Nav2 OFF, no selected
map, WAITING / NOT READY, and command lock LOCKED. Encoder drift is not fixed or
masked. This software PASS does not override the physical LiDAR HOLD.
Frontend file is active; backend changes are tested but **API not reloaded**, to
avoid its shutdown zero Twist under the no-real-command constraint. Deployment
needs separate approval. NEXT remains NOT_READY for mapping authorization.
Details, commands, performance and evidence: `WEB_HARDENING_2026_10_08.md`.

## PIN / STOP / ARM / Goal — 2026-10-11 (latest)

Lệnh chuyển động thật cần PIN và ARM chủ động, không chỉ `commands_enabled`.
Nút **MỞ KHÓA ĐIỀU KHIỂN** nằm ở panel điều khiển và modal Goal. Kiểm tra
công tắc vật lý/khu vực vận hành rồi tick xác nhận. Backend yêu cầu telemetry
safety/RPM/PWM mới, đứng yên, AMCL/TF/map và lifecycle Nav2 READY. Watchdog STOP
khi idle không phải ARM latch hay phản hồi E-Stop phần cứng.

ARM không gửi vận tốc/Goal hoặc kích hoạt Nav2. Initial Pose có gate định vị
riêng, không cần ARM/Planner/Controller active. Modal hiển thị rõ mọi blocker;
chỉ **XÁC NHẬN THỰC HIỆN** mới gửi Goal đã preview.

STOP dùng cơ chế dừng gốc và thu hồi ARM ngay. Mất kết nối/heartbeat quá 3 s,
PIN hết hạn, logout cũng thu hồi ARM; nếu đang có lệnh thì yêu cầu STOP gốc.
Refresh/reconnect/restart không tự ARM, không tự resume. `sequence/resume`
không mở khóa STOP; chuỗi PAUSED không tự chạy khi ARM. CANCEL bình thường
dùng Action, không tự biến thành hard STOP. Nếu STOP đã deactivate Nav2,
operator cần quy trình Nav2 hiện có đưa server READY trước khi ARM lại.

Endpoint bổ sung: GET `/api/v1/control/state`, POST `/api/v1/control/arm` với
PIN/session, physical confirmation, WebSocket connection ID và command epoch.
Đến cuối phiên kiểm tra production, ROS core/Nav2 đang OFF: ARM bị từ chối
đúng điều kiện, không tạo pose/RPM giả. Chỉ API được reload; không bật ROS core.
167 Python tests, JS math/syntax và Chromium desktop/mobile fixtures PASS;
không thử Goal/initialpose/ARM hay chuyển động robot thật.

Bằng chứng, giới hạn và rollback: `WEB_ARM_GOAL_FIX_20261011.md`.

## Ultrasonic / yaw / Inflation — 2026-10-11

Preview Goal và Initial Pose xuất hiện ngay khi pointer down, cập nhật hướng
trong lúc kéo; giữ điểm neo trong frame map và yaw đầy đủ (không offset pi).
Canvas không bị xóa khi bố cục tạm thời có kích thước0. ROS live pose vẫn chỉ
dựa trên TF mới, không dùng preview thay robot thật.

Panel telemetry bổ sung US1/2/3, tên logical firmware left/center/right. Mét
trong API, cm trong Web; INVALID/STALE/UNAVAILABLE không phải đường trống.
Tên này chưa xác nhận hướng lắp thật, nên không vẽ vùng sonar tưởng tượng.

Bridge có guard tại UART, không thêm publisher cmd_vel. Critical <.05 m;
early STOP .20 m còn là mức thận trọng chưa đo braking; clear≥.22 m liên tục
1 s rồi ARM chủ động, không tự quay/lùi/resume. Firmware hiện disable sonar,
thiếu chân và TEL không có measurement age: **khôi phục hardware BLOCKED**.
`ultrasonic_hardware_verified` mặc định false/read-only trong Bridge, không
có nút Web bypass. Không bật tham số này để ép ARM khi chưa commissioning.
Production API đã reload khi ROS stack OFF, ARMfalse, không activeGoal;
chưa khởi động Bridge mới hoặc thử sonar/motion thật.

Hai Inflation .15 m lưu trong YAML, scaling4/footprint/padding.02 và
Obstacle collision checking giữ nguyên. Padded corner radius .17493 m>.15:
không coi .15 hoặc sonar là chứng nhận clearance an toàn.

Checkpoint: `../../AGV_MASTER_PROGRESS_LATEST.md`; báo cáo và rollback:
`../../AGV_PROGRESS_2026-10-11_ULTRASONIC_WEB_YAW.md`.
