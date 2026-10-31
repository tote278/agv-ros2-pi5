# TOTET — Command Arbiter, Web/Keyboard/Nav2

Ngày: 16/10/2026 UTC+7. Scope: OFFLINE_ONLY. Kết quả SOFTWARE_OFFLINE_VERIFIED;
**MOTION_NO_GO, COMMISSIONING_PENDING, ENCODER_DEFERRED / NOT_VERIFIED.**
Không restart production, mở serial, ARM, motion, Goal, flash hoặc cấp commissioning.
Quyền startup tĩnh trước đây còn lưu nhưng không sử dụng trong nhiệm vụ này.

## Nguyên nhân và kiến trúc đã chuẩn bị

API cũ luôn tạo publisher `/cmd_vel` dù chỉ giám sát. Keyboard cũ cũng phát vào
đó; preflight yêu cầu zero publisher khi idle. Vì vậy giám sát Web và teleop
không thể cùng tồn tại. Không sửa preflight thành PASS bằng cách bỏ check.

```mermaid
flowchart LR
    WEB[Web API + PIN] -->|String /command/input/web| MUX[Command arbiter]
    KEY[Keyboard + deadman] -->|String /command/input/keyboard| MUX
    DWB[Nav2 DWB /cmd_vel_nav] --> SMOOTH[Velocity smoother]
    SMOOTH -->|Twist /command/nav2_raw| ADAPT[Passive Nav2 adapter]
    ADAPT -->|String /command/input/nav2| MUX
    WEB -->|HMAC /command/control| MUX
    WEB -->|Bool /command/stop| MUX
    KEY -->|Bool /command/stop| MUX
    MUX -->|sole Twist /cmd_vel| BRIDGE[Existing USB Bridge / UART R1]
    BRIDGE -->|readonly /ultrasonic/status| MUX
    MUX -->|/command/status| WEB
    MAP[map + scan_filtered + timestamped TF] -->|readonly| WEB
```

| Interface | Owner/ý nghĩa |
|---|---|
| `/cmd_vel` Twist | Một publisher root `totet_command_arbiter`; một Bridge subscriber `cmd_vel_usb`; monitor subscribers được phép |
| `/command/input/web` String | Publisher `agv_mobile_api`; arbiter subscriber |
| `/command/input/keyboard` String | Publisher `agv_safe_keyboard`; arbiter subscriber |
| `/command/input/nav2` String | Publisher `totet_nav2_command_input`; arbiter subscriber |
| `/command/control` String | API duy nhất, HMAC-SHA256 bằng key 32 byte; select/renew |
| `/command/stop` Bool | `true` ưu tiên, revoke lease + generation, zero; không cấp ARM |
| `/command/status` String | Arbiter telemetry; giám sát không cấp lease |
| `/command/nav2_raw` Twist / TwistStamped | Chỉ `velocity_smoother` root; adapter xác minh timestamp xuất bản |

Input JSON v1 gồm source, lease_id 32hex, sequence, issued_at Unix, linear và
angular SI. Signed control thêm action, armed, commissioning context và arbiter
generation. Context khóa vào host_boot_id/source_sha256/epoch_nonce/connection_epoch_nonce.
Key phải regular file thuộc UID hiện tại, private permissions, đúng 32 byte;
đọc một lần lúc startup, không key thì không cấp authority. Không tạo key thật.
Đây là phân quyền ứng dụng trên local UID/DDS tin cậy, **không phải SROS2**;
node name allowlist không xác thực một process thù địch trên cùng DDS domain.

Chỉ một nguồn SELECTED. Lease heartbeat 0.30s; command deadman 0.25s sau frame
đầu; skew tối đa 0.05s. Idle ARM chưa có frame luôn zero, không tự chạy. Frame
cũ trước ARM/source switch bị loại; mất frame sau khi bắt đầu, mất lease, mất
health hoặc STOP thu hồi quyền. Sau STOP/restart phải chọn lại nguồn explicit;
Web không ký lại pending intent bằng generation mới. Bộ nhớ lịch sử lease bounded
128 id/arbiter process: hết giới hạn từ chối chọn mới, phải restart có kiểm soát.

Đổi nguồn xóa cache và ARM, xuất zero, chờ STOP ACK mới sau switch + fresh
stationary telemetry từ Bridge. Transition timeout 1s; authority cũng phải được
renew trong 0.30s. Không dùng ACK cũ để hoàn tất switch. Nonzero chỉ qua khi ARM
signed, commissioning/motion_authorized/hardware_verified, measurement age,
latch/blocked, Bridge strict-boundary và graph đều hợp lệ; guard poll async,
service deadline 0.5s. Giới hạn giữ +0.10/-0.08 m/s và ±0.30 rad/s.

Bridge opt-in readonly `require_command_arbiter=true` xác minh sole output owner;
owner fault gọi khóa transport/latch/revoke và STOP hiện hữu. Không tự CLEAR sau
khôi phục graph. UART encoding/STOP/watchdog/firmware/safety thresholds không đổi.
Thêm STOP sent/ACK monotonic và stationary_verified vào `/ultrasonic/status`.
Không can thiệp encoder; những check encoder hiện hữu vẫn giữ nguyên.

## Web và preflight

Web chỉ giám sát khi chưa chọn nguồn. PIN hợp lệ + current command_epoch mới
cho phép POST `/api/v1/control/source` với WEB/KEYBOARD/NAV2 hoặc null (STOP/monitor).
Chọn nguồn luôn disarm; ARM là bước riêng qua các gate hiện hữu. API/keyboard
không còn publisher Twist `/cmd_vel`. Nav2 adapter không có Goal/ARM client.

Canvas 2D hiện hữu giữ `/map`, robot state, TF tại timestamp, layer freshness và
mobile layout. `/scan_filtered` BEST_EFFORT depth1 được ưu tiên; nếu không mới
0.7s thì raw `/scan` fallback có source_topic rõ. Downsampling bounded và TF
unavailable không giả định các frame đồng nhất. Không thay SLAM/EKF/TF/LiDAR/RViz.

Mapping/Nav preflight mới kiểm tra sole arbiter, private input ownership và
subscriptions, fresh status/Bridge strict boundary, ARM=false và output zero.
**Runtime legacy chưa migrate sẽ FAIL đúng nguyên nhân**. Check này không chứng
minh commissioning, encoder hoặc robot được phép chạy.

## File và evidence

Package mới `src/totet_command_arbiter`: core, protocol, client, ROS node,
Nav2 adapter, launch/setup/package metadata và tests. Files sửa:
- `mobile_app/backend/agv_mobile_api.py`; thêm `command_mux_client.py`.
- `mobile_app/web_control/app.js`, `index.html`.
- `tools/safe_keyboard_teleop.py`, `mapping_preflight.py`, `nav_preflight.py`;
  thêm `command_topology.py` và targeted tests.
- `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py`.
- Bridge launch thêm strict-boundary opt-in (default false).
- `nav2_conservative.launch.py` thêm `command_output` (default `/cmd_vel`);
  khi migrate đổi **chỉ** smoother output sang `/command/nav2_raw`.

Danh sách/hash/diff đầy đủ: `logs/command_arbiter_20261016/after.json`, `changes.diff`,
`before.json`, `backup/`. Không có Git metadata trong workspace; không tạo Git
receipt giả. Old 192 UART/41 commissioning receipts là lịch sử, không rerun.

| Verification | Kết quả và receipt |
|---|---|
| New targeted tests | 50 unique PASS: aggregate49 `targeted_final.log`; sau sửa Web generation, 4 client tests PASS (3 đã thuộc49 +1 mới), `generation_intent_green.log` |
| ROS integration | 3 PASS domain181 + localhost/CycloneDDS loopback; fake Bridge/guard, SYNTHETIC_TEST_ONLY; không serial/live ARM |
| ROS integration coverage | Default commissioning reject, bounded fixture output, STOP/replay, duplicate output detection, output remap reject |
| Core/protocol/clients | Bounds, timestamp/NaN/huge integer, malformed guard, lease/deadman/source switch, selected-owner graph, generation |
| Bridge regression | 3 PASS actual methods + FakeSerial: matching STOP ACK metadata, strict owner failure, default legacy compatibility |
| Web/API/preflight | PIN/current epoch, disarm-before-select, monitor release, no legacy fallback, private limits, filtered/raw scan, graph faults |
| Browser | Chromium 1366×768 +390×844 PASS; no overflow, map canvas≥250px, source choices, PIN then KEYBOARD selection, monitor release; no ARM/teleop/Goal HTTP requests, zero JS exceptions; mock-only |
| Build | Colcon symlink-install 2 packages PASS, 9.51s, staged build/install/log; production install không rebuild |
| Syntax/overlay | 25 Python files PASS; staged imports point to patched modules |
| Independent review | R1/R2/R3 CLOSED_IN_OFFLINE_REVIEW; `review.json`, `review.txt`, closure probe receipts |

Review sửa lỗi thật: queued select sau STOP (generation), pending Web intent tái
ký sau STOP (bind generation), idle ARM chưa input bị timeout. Regression còn
phát hiện huge-int timestamp/malformed guard gây exception, Web NaN clamp và
nút source gọi hàm không tồn tại; đã sửa với evidence RED→GREEN. AnyIO deprecation
warning trong API test không là FAIL. Browser/ROS fixtures không là bằng chứng
commissioning hoặc physical motion. CPU/thermal/Nav2 jitter chưa benchmark, không
claim real-time. Keyboard encoder gate không nghiệm thu; không có encoder test mới.

## Migration có kiểm soát — CHƯA THỰC HIỆN

1. Operator review bundle, motor OFF, ARM=false, ghi owner/PID/port hiện hành và
   STOP ACK; giữ commissioning khóa. Migrate dưới approval riêng, không dùng quyền
   startup cũ để triển khai task này. Không mở serial cạnh Bridge.
2. Dừng/reload đúng command producers theo kế hoạch owner; không để API cũ đang
   publish `/cmd_vel` cùng arbiter. Giữ EKF/SLAM/LiDAR/TF nếu owner boundary cho phép.
   Kiểm tra static assets Web mới có thể được phục vụ ngay khi refresh, trong khi
   backend ROS process cũ vẫn giữ code RAM cũ; không xem refresh là migration.
3. Provision operator key ngoài repo, 32 byte/mode0600/current UID; API config
   `command_arbiter: {operator_key_path: ABS_PRIVATE_PATH}` và arbiter dùng cùng path.
   Không bật `live_commands_enabled`, không cấp commissioning chỉ để MUX PASS.
4. Khi được phép deploy: source staged overlay; reload API đúng owner; chạy một
   arbiter+adapter; restart đúng Bridge với giữ nguyên port/TF/approval paths và
   thêm `require_command_arbiter:=true`. Existing start_mapping_tmux.sh chưa tự
   truyền flag/chạy arbiter; cần đưa các args này vào đúng pane lúc migration,
   không chạy wrapper legacy rồi bỏ qua FAIL preflight. Không tạo Bridge thứ hai.
5. Mapping không cần Nav2 để quan sát. Khi dùng navigation, launch hiện hữu giữ
   DWB/params/map và thêm `command_output:=/command/nav2_raw`; upstream
   controller/behavior vẫn `/cmd_vel_nav`. Xác minh publisher type thật trước
   chọn adapter Twist (default) hoặc TwistStamped (`stamped=true` trên adapter).
   Không remap input arbiter/output `/cmd_vel`; constructor từ chối remap.
6. Kiểm tra graph/status/STOP ACK/driver boundary theo preflight. Giám sát Web
   không chọn nguồn; operator chọn KEYBOARD/WEB/NAV2 để stationary test đổi nguồn,
   output phải zero và không ARM. RUNTIME_VALIDATED_STATIONARY vẫn NOT_TESTED.
7. Commissioning, encoder blocker, firmware/mounting và motion approval riêng
   phải được operator giải quyết theo runbook hiện hữu. Web ARM gate Nav2 READY
   cũ vẫn giữ: chưa nới gate cho manual mapping. Không báo mapping/motion GO.

Commands sau approval, chỉ là mẫu từng thành phần; **không chạy đồng thời với
owner cũ**, không thay args TF/approval/port hiện hành:

```bash
source /opt/ros/jazzy/setup.bash
source /home/nhomtote/robot_ws/logs/command_arbiter_20261016/staging/install/setup.bash
# Arbiter key path thật do operator provision; không echo key ra log.
ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=ABS_PRIVATE_PATH
# Bridge đúng pane, bổ sung các approval paths hiện có khi triển khai:
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true
# Nav2 giữ params/map hiện hữu; bổ sung command_output:=/command/nav2_raw.
python3 tools/mapping_preflight.py --duration 12
# Chưa chạy keyboard lúc này; motion approval là bước riêng.
```

Rollback: trước tiên STOP/disarm/motor OFF và xác minh zero/ACK; dừng đúng arbiter,
API/keyboard producers được migrate. Restore từng file từ `before.json` + backup
SHA đã kiểm tra (nav launch backup cùng thư mục), trả output/default boundary/config
về bản cũ theo owner plan; reload đúng affected owners. Không giữ legacy producer
và arbiter cùng `/cmd_vel`. Không xóa maps/evidence/firmware/checkpoints. Rollback
khôi phục xung đột legacy đã biết, không là phương án cấp quyền chạy.

## Blocker còn lại

Deployment/runtime graph chưa migrate/validated; commissioning và firmware/mounting
CENTER evidence cần hoàn tất theo checkpoint. ENCODER_DEFERRED / NOT_VERIFIED,
không che fault. API ARM gate mapping còn như cũ. Hệ thống vẫn MOTION_NO_GO.
