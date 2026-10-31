# API contract TOTE AGV V2

Nguồn chuẩn: `mobile_app/backend/agv_mobile_api.py` hiện tại, các request model
ở dòng 1554–1597, route trong `create_app()` ở dòng 2035–2400. Không sửa backend.
Base: `http://HOST:PORT`, mặc định `http://tote-pi.local:8765`.

## Transport và xác thực

- JSON UTF-8; `Content-Type: application/json` cho POST.
- Điều khiển live dùng header `X-AGV-Token` nhận từ session API.
- Native WebRead/WebNav/WebMotion/WebStop tách kênh. URL thêm `_aia=epoch_id`
  để gắn callback với request; FastAPI bỏ qua query phụ này.
- HTTP motion timeout native 600 ms, timeout phía UI 650 ms; đọc/nav/stop native
  2200 ms và UI 2500 ms. Một request outstanding trên mỗi kênh ở phía UI.
- Native STOP fallback không yêu cầu token; server cũng cho STOP/cancel không
  auth. Live vẫn chịu `control.commands_enabled` trên server.
- `/api/v1/control/session`: `{ "pin": "PIN_DO_OPERATOR_NHAP" }` →
  `{ "ok": true, "auth_enabled": true, "token": "..." }`.
  App không coi mật khẩu local `1234` là server PIN.
- Lỗi dạng `{ "detail": { "code": "...", "message": "..." } }` hoặc
  `detail` string/list; app hiện lỗi và ngừng heartbeat khi HTTP lỗi.

## Endpoint thật được app sử dụng

| Method | Path | Payload / kết quả |
|---|---|---|
| GET | `/api/v1/status` | Snapshot đầy đủ bên dưới |
| GET | `/api/v1/map/meta` | Metadata map; 404 khi không có map |
| GET | `/api/v1/map/image.png?r=REV&e=BACKEND_ID` | PNG cùng revision; 409 khi đổi revision/backend |
| POST | `/api/v1/control/session` | `pin` → session token |
| POST | `/api/v1/teleop` | `linear`, `angular`, `ttl_ms=300`, `takeover=false` |
| POST | `/api/v1/stop` | `{}` → STOP/cancel; có `command_state=STOPPED` |
| POST | `/api/v1/control/preview` | `kind=goal/initial_pose`, `points` |
| GET | `/api/v1/nav/readiness` | `ready`, `reasons`, `gate` |
| POST | `/api/v1/nav/goal` | `x`, `y`, `yaw_deg`, `preview_id`; 202 khi chấp nhận |
| POST | `/api/v1/nav/cancel` | `{}` → cancel trạng thái hiện tại |
| POST | `/api/v1/localization/initial_pose` | `x`, `y`, `yaw_deg`, `preview_id` |
| POST | `/api/v1/mode/mapping` | Hiện 503 NOT_READY |
| POST | `/api/v1/mapping/save` | Hiện 503 NOT_READY |
| POST | `/api/v1/lidar/on` | Hiện 503 NOT_READY |
| POST | `/api/v1/lidar/off` | Hiện 503 NOT_READY |
| WS | `/ws/realtime` | Chỉ nhận telemetry/visual layers; app không gửi motion qua WS |

Các route khác có thật nhưng app không tạo API duplicate: health, capabilities,
nav/status, pose, battery, events, mode, mode/navigation, control sequence.

## Các trường status đang dùng

```text
connected, mock, ros_ready, mode, backend_id, map_revision
pose: {available, frame, x, y, yaw_deg, ...}
nav_state, nav_feedback: {distance_remaining, navigation_time_sec, message}
navigation_ready, localization_state, map_loaded, selected_map: {valid, yaml, ...}
control: {commands_enabled, live_locked, ...}
command_state, safety_available, safety_stop
health: {esp32,lidar,imu,odometry,ekf,map,amcl,nav2,safety,battery,...}
rates: {odom_hz,scan_hz,scan_filtered_hz,imu_hz,filtered_odom_hz,map_hz}
esp32.telemetry.KEY: {available,value,timestamp,age_sec}
  KEY = encoder_left, encoder_right, rpm_left, rpm_right, pwm_left, pwm_right
imu: {available, angular_velocity:[x,y,z], linear_acceleration:[x,y,z], ...}
odom, filtered_odom, tf_health, lifecycle_states, system
battery: {available,voltage,percent,current,power,detail,...}
```

Không có endpoint ESP32 uptime/sequence riêng trong mobile backend hiện tại;
app không bịa uptime encoder hoặc suy diễn orientation IMU không được expose.
Heading lấy pose map, gyro lấy `imu.angular_velocity` theo rad/s. Battery live
chỉ hiển thị khi `available=true`; percent là estimate từ điện áp INA219.

## Map và realtime

Metadata thật: `width`, `height`, `resolution`, `origin_x`, `origin_y`,
`origin_yaw` (radian), `revision`, `source`, `timestamp`, `backend_id`.
Ảnh dùng top-left; ROS origin dùng map coordinates. Shared math giữ pixel-center
offset 0.5 và origin yaw, không hardcode resolution/origin trong live.

WebSocket packet: `type=telemetry`, `status`, `visual`, `server_time_ms`,
`backend_id`, `map_revision`. `visual.scan/global_path/local_path` có `frame`,
`points`, `age_sec`; chỉ vẽ khi frame phù hợp. Path/scan TF conversion do backend
thực hiện. Browser không nhận uptime làm ground truth hoặc fake obstacle sensor.

## Preview / navigation

Preview payload:

```json
{"kind":"goal","points":[{"x":1.25,"y":-0.4,"yaw_deg":90,"wait_sec":0}]}
```

Đây chỉ là ví dụ contract, không phải goal đã gửi. Preview trả `valid`, `errors`,
`points`, `preview_id`, `expires_sec=60`, `live_locked`. ID gắn với token, kind,
map revision, points và bị consume một lần; app gửi token cả lúc preview.

Navigation phải có selected map hợp lệ, mode navigation, map loaded, AMCL pose
frame map, action server, lifecycle active, ROS và command enable. GO kiểm tra
`nav/readiness` ngay trước submit; không tự chuyển mode để đạt gate.
Initial pose chỉ được chấp nhận khi localization stack có map/AMCL active;
response `converged=false` không được UI biến thành AMCL convergence.

## STOP và giới hạn thực tế

Heartbeat chỉ tiếp tục khi giữ nút, app foreground, telemetry còn fresh, safety
available, ROS ready, server enable và có token. Server clamp vẫn linear <=0.30,
angular <=0.80; app mặc định 0.10/0.30. Safety STOP báo trong lúc giữ ngừng lệnh.
STOP ưu tiên với kênh riêng; in-flight motion acknowledgment cũ nối tiếp STOP.
Mất mạng thì UI không thể đảm bảo giao gói STOP; deadman TTL 300 ms sẽ hết hạn.

Mapping remote/save/LiDAR route hiện bị khóa dù có UI. App không thay thế bằng
shell command, tự selected map hoặc giả tránh vật cản. Avoidance live thuộc Nav2.
