# Cập nhật runtime mới nhất — 16/10/2026: mapping/ultrasonic LIVE

Snapshot OFFLINE/boot cũ bên dưới là lịch sử. Đã startup tĩnh `agv-map-ekf`
ekf_promoted cùng sole MUX, new Bridge overlay/strict boundary;3kênh ultrasonic
LIVE/VALID, R1STOPACK/stationary hợp lệ. Giữ MOTOR OFF/ARM=false/MOTION_NO_GO;
startup1BAD_FRAMEseq0 không lặp trong cửa sổ20s+65s, không nói UART sạch tuyệt đối.
Commissioning/key/cert/motion chưa cấp. CENTER đã chỉnhxuống bởioperator;
low-object30cm coverage PENDING operator placement +height/handdistance.
Không production sourcechange/build/tests rerun/encoder audit. Chi tiết/PID/SHA:
`docs/TOTET_ULTRASONIC_LIVE_MAPPING_2026-10-16.md`, `logs/ultrasonic_live_20261016/`.

---

# TOTET — ultrasonic và phân quyền điều khiển, 16/10/2026

Trạng thái: **OFFLINE_VERIFIED**, Web diagnostics đã được cập nhật;
**MOTION_NO_GO / COMMISSIONING_PENDING / ENCODER_DEFERRED_NOT_VERIFIED**.
Ưu tiên checkpoint này hơn các snapshot runtime cũ. Không kiểm tra encoder,
nguồn Pi, AI hoặc chạy lại toàn bộ tests.

## Quyền độc lập và bảo vệ phải giữ

| Thao tác | Điều kiện | Vai trò ultrasonic |
|---|---|---|
| Mở Web, xem map/scan/TF/sensor/log | API; dữ liệu vắng/cũ phải ghi rõ | Không yêu cầu commissioning, PIN, ARM hoặc lease |
| Chọn WEB/KEYBOARD | PIN, một WS owner mới, MUX/key/graph hợp lệ; chuyển nguồn STOP và ACK/stationary | Không yêu cầu commissioning hoặc ARM; chỉ chọn lease chưa ARM |
| SLAM quan sát | LiDAR, TF, EKF và SLAM hiện hữu | Không yêu cầu commissioning; không đồng nghĩa robot được chạy để lấy map |
| ARM và vận tốc khác zero | Toàn bộ gate motor hiện hữu, commissioning và approval boot/context hiện tại | Vẫn bắt buộc; invalid/stale/-1 không CLEAR |
| NAVIGATION_AUTO | Thêm đầy đủ localization/Nav2 readiness | Không thay costmap/controller hay gate hiện hành |

Source selection gate và các predicate ARM/motion đã độc lập trước lần sửa này;
không viết lại Web/MUX hoặc nới gate. MAPPING_MANUAL bỏ yêu cầu AMCL/Nav2 readiness
đã có receipt trước đó; không thay đổi thêm.

## Thay đổi thật

- Tái sử dụng `UltrasonicGuard` thuần Python, UST parser và authorization gate
  hiện hữu. Serial vẫn thuộc duy nhất Bridge; không thêm node đọc USB0.
- Bản sửa đang dở bổ sung lý do sensor/obstacle/freshness/approval, cửa sổ release
  **chỉ chẩn đoán**, tình trạng private approval files và default path rõ ràng.
  Không tạo key/certificate, không ký hay chấp nhận approval tự động.
- Web phân biệt số đo VALID với commissioning và motion approval. Không suy ra
  GPIO hỏng từ `hardware_verified=false`; GPIO không được báo riêng là
  `NOT_SEPARATELY_REPORTED`.
- Sửa lỗi kết luận commissioning/key chưa đạt khi Bridge chưa báo trạng thái:
  `GUARD_UNAVAILABLE`, commissioning `UNKNOWN`. Guard cũ không báo ACCEPTED hiện tại.
- Review độc lập phát hiện chẩn đoán release có thể READY dù tuổi phép đo
  `.30 + .25 = .55 s`. API nay dùng tuổi kênh đã cộng cache; Web cộng tiếp tuổi
  frame, chỉ hiển thị READY khi cả ba kênh VALID/fresh. Không sửa predicate ARM.
- UI nói rõ ultrasonic bảo vệ **chuyển động**, không khóa giám sát/chọn nguồn/
  SLAM quan sát. Trường `restriction_scope=MOTION` chỉ mô tả, không cấp quyền.

Files: `src/pi_esp32_bridge/pi_esp32_bridge/{ultrasonic_guard.py,
commissioning_authorization.py,cmd_vel_usb.py}`, launch `usb_serial_bridge.launch.py`,
test `test_commissioning_launch.py`, `test_ultrasonic_blocker_reasons.py`;
`mobile_app/backend/{web_ultrasonic.py,agv_mobile_api.py}`, Web `app.js`, tests
`test_ultrasonic_blocker_display.py`, `test_source_selection_without_arm.py`.

## Mapping thủ công và phương án STOP độc lập Nav2

Hiện tại mapping không chạy Nav2 costmap/controller, vì vậy không được dựa vào
Nav2 để dừng vật cản. Đường bảo vệ hiện hành là ultrasonic guard/authorization
trên Bridge, hardware faults, UART STOP ACK, watchdog, MUX/deadman và STOP latch.
Giữ nguyên tất cả. LiDAR phục vụ SLAM không tự tạo chức năng tránh va chạm.

Phương án tối thiểu dưới đây là **DESIGN_ONLY / NOT_DEPLOYED / NOT_PHYSICALLY_VALIDATED**:

```mermaid
flowchart LR
  U[UST từ Bridge duy nhất] --> G[UltrasonicGuard + authorization hiện hữu]
  U --> D[Chẩn đoán ba kênh]
  D --> W[Web giám sát]
  L[LiDAR C1 + TF theo timestamp] -.-> H[Detector nguy hiểm độc lập Nav2: dự kiến]
  H -.-> Q[Trạng thái hazard + freshness: dự kiến]
  Q -.-> M[MUX duy nhất /cmd_vel]
  M --> B[Bridge strict boundary]
  G --> B
  B --> S[UART R1 + STOP/watchdog hiện hữu]
```

Detector dự kiến chỉ đọc scan/TF, xử lý latest frame bằng queue bounded; đầu ra
diagnostics trước, không publisher velocity thứ hai. Contract hazard phải có
timestamp, frame, coverage và trạng thái CLEAR/HAZARD/UNKNOWN; scan/TF cũ, mất
sensor hoặc mask không đủ coverage là UNKNOWN, không đủ quyền motion. Khi được
nghiệm thu riêng, hazard đi vào đường zero/STOP ưu tiên của MUX; Bridge vẫn giữ
gate cuối. Chuyển source không xóa hazard/latch. Không nối nhánh này vào runtime
trong nhiệm vụ hiện tại.

So với thêm publisher `/cmd_vel` hoặc bỏ sonar commissioning, phương án đọc
passive rồi nối STOP có kiểm chứng giữ sole publisher và ranh giới an toàn.
Chưa chọn ngưỡng, vùng quét hoặc deadline mới: phải dựa trên geometry/coverage và
thời gian dừng đo thật trước khi phê duyệt. LiDAR 2D có mặt phẳng quét; chưa chứng
minh thấy vật thấp hoặc gần chassis, nên chưa thay được sonar bảo vệ gần.

Gate trước mọi thay thế: khảo sát coverage vật thấp/biên/điểm mù/tiến-lùi-quay;
invalid/NO_ECHO và TF/freshness; độ trễ sensor→hazard→STOP ACK→dừng thực; mất sensor,
worker và reconnect; deadman/chuyển source; operator approval riêng. Không có
bằng chứng này thì sonar guard vẫn bắt buộc và motion vẫn NO-GO.

## Evidence và runtime

Evidence nằm ở `logs/ultrasonic_blocker_20261016/` và `separation/`:

- Receipt bản sửa đang dở: guard/launch 6 PASS; guard safety subset 12 PASS;
  Web diagnostic ban đầu 3 PASS; isolated colcon Bridge 1 package PASS/5.46 s.
  Không cộng các lần chạy trùng thành số tests mới. Các suite UART192,
  commissioning41, arbiter50 không chạy lại.
- Chặng tách quyền: diagnostic/API 7 PASS, gồm 4 regression mới và 3 test cũ
  liên quan helper vừa thay đổi; characterization permission mới 3 PASS, các
  test selection cũ deselected. Missing/invalid/commissioning pending vẫn xem
  GET status và chọn lease; motion bị từ chối 409. Fixtures SYNTHETIC_TEST_ONLY.
- Regression thiếu guard/UNKNOWN/scope RED3→GREEN; cache-age RED1→GREEN.
  Independent review xác nhận không đổi gate motor; finding freshness đã đóng.
- Python syntax PASS. `node --check` không chạy được vì Node.js không cài;
  Chromium kiểm tra JavaScript thực, không cài thêm dependency.
- Browser desktop/mobile chỉ GET/WebSocket, không login/ARM/select/teleop/Goal.
  Runtime snapshot, owner, kết quả và screenshot cuối trong `separation/`.
  Một attempt sát reload không nhận UI mới trong timeout; lưu log thất bại,
  thêm bounded HTTP readiness vào harness rồi retry 2 layouts PASS. Chưa xác
  minh nguyên nhân attempt cũ, không xóa hoặc gọi attempt đó PASS.

Boot quan sát `65023022-b430-4071-a766-ed9b89f035a5`: không có tmux/Bridge/MUX/
SLAM/EKF ở lần kiểm tra đầu, chỉ API. Đây là **transport OFFLINE**, không phải
ultrasonic gây khóa Web/chọn nguồn. API được reload theo quyền kiểm thử tĩnh;
PIN không đổi, phiên RAM cần đăng nhập lại sau reload. Chưa khởi động mapping
chỉ để vượt blocker, chưa nghiệm thu nguồn lease trên robot trong boot này.

## Migration / rollback tối thiểu

1. Giữ motor OFF/ARM=false và cấu hình motion disabled; chụp owner/port/graph.
   Nếu stack đang có owner, chỉ reload API và đúng Bridge, không restart SLAM/
   EKF/LiDAR. Không chạy wrapper legacy tạo publisher cạnh MUX.
2. API dùng source hiện tại. Bridge staging đã build:
   `logs/ultrasonic_blocker_20261016/install/setup.bash`; MUX runtime overlay và
   key riêng giữ nguyên. Khi startup/restart Bridge được thực hiện, giữ đúng
   USB0, `publish_odom_tf=false`, `require_command_arbiter=true` và overrides
   hiện hành. Không mở serial cạnh owner, không tạo Bridge thứ hai.
3. Default approval paths: `~/.config/totet/ultrasonic_commissioning/operator.key`,
   `commissioning_approval.json`, `motion_approval.json`. Path không phải grant;
   file vắng/không private/chữ ký sai phải reject. Không dùng MUX key cho bước này.
4. Kiểm tra GET guard/status, sole MUX publisher, STOP ACK và zero-only source
   switching sau đăng nhập thật. Chưa gọi acknowledge/commissioning/ARM/motion.
5. Rollback từ `before.json`/backup và SHA/diff: restore đúng affected files,
   reload đúng API/Bridge owner khi cần. Giữ sole MUX, strict boundary, key/PIN/
   thresholds/config motion disabled; không đổi maps hoặc xóa evidence. Approval
   source SHA thay đổi phải vô hiệu hóa receipt cũ; không tái cấp tự động.

## Điều kiện vật lý còn thiếu

Tái dùng evidence ngày12–15/10 khi cùng phần cứng/firmware và được operator xác
nhận tính liên tục. VALID mới không chứng minh góc lắp hoặc commissioning.
Chỉ bổ sung phần chưa có proof: CENTER pitch/height và coverage vật thấp phía
trước, release đúng cửa sổ mới; provenance firmware hiện tại và approval hợp lệ
cho boot/connection/source SHA. Không tự kết luận mọi GPIO cần kiểm lại.
Chưa được phép teleop lấy map; cần nghiệm thu thật và approval motion riêng.
