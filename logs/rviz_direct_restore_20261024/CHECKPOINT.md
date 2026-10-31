# RViz direct Goal restoration — DEPLOYED, physical Goal NOT VERIFIED

Operator explicitly replaces the earlier per-goal proposal/preview/ARM/GO design.
No new API, supervisor, authority or motion publisher is authorized or planned.

Evidence: historical bt_navigator_33786 log (11 Oct) records Goal success at
1791726053.376191196 and 1791726942.337314196. The pre-MUX launch backup retained
/goal_pose on BT and smoother output /cmd_vel. This proves old routing plus Goal
success, not which historical client sent each Goal or an old signed NAV2 lease.
Current motor routing must stay smoother -> /command/nav2_raw -> existing adapter
-> existing MUX (sole /cmd_vel publisher) -> Bridge. Do NOT restore old motor route.

Exact later changes: BT remap goal_pose:=/navigation/disabled_direct_goal from
rviz_protected_goal_20261024; API passive proposal storage; terminal required
preview/ARM/GO per goal. Current request supersedes that interaction policy only.
Native BT receives each new RViz Goal and handles preemption; click is operator's
Goal confirmation within a deliberately activated supervised NAV2 session.

Plan:
1. RED tests for direct native launch, one-time operator session activation,
   refused/cancelled activation, no automatic Goal/ARM/reconnect, and RViz click
   counting as bounded operator activity only for an already valid armed owner.
2. Remove only BT topic remap. Reuse existing terminal PIN/review/select/ARM once;
   preserve original receipt/lease/STOP ACK/watchdog/PIN/idle/TTL gates.
3. Offline test actual authority/adapter/MUX gating including STOP, expiry and
   consecutive inputs. No physical motion claims. Do not change MUX policy.
4. Guarded existing BT isolation rollback to restore original BT args; reload only
   navigation lifecycle group/BT + API, protect all core/map/localization PIDs.
5. Read-only graph/status verification, hashes, operator command and rollback.

Pre-change live checks saved: IDLE/noGoal/noowner/DISARMED/outputZERO/PWM0/0 fresh,
Nav2 READY/LOCALIZED/8 ACTIVE. Backups are exact current files. No actor PIN/sign,
lease/ARM/Goal action by Codex is permitted. Broad daily read audit remains PARTIAL;
focused relevant source/history inspected, no false full-EOF acknowledgment.

## Kết quả triển khai — 24/10/2026 18:10 UTC (25/10 UTC+7)

ĐÃ KHÔI PHỤC ĐƯỜNG RVIZ TRỰC TIẾP; chưa có thử Goal vật lý sau thay đổi này.

### Đường điều khiển và thay đổi tối thiểu

- Trước đây: RViz GoalTool → /goal_pose → BT navigator → planner/controller →
  velocity_smoother → /cmd_vel → Bridge. Backup launch trước MUX ngày 16/10 cho
  thấy output trực tiếp này. Log gốc 11/10 chứng minh hai Goal SUCCESS, nhưng
  không lưu định danh client gửi từng Goal; không bịa một signed lease cũ.
- Trước lượt khôi phục: RViz → API proposal; BT bị remap sang topic vô hiệu hóa.
  Đây là cách ly có chủ đích của thiết kế cũ, không phải Nav2 planner hỏng.
  Trước cả cách ly, Goal abort do chưa có MUX lease/ARM là một lỗi quyền riêng.
- Hiện tại: RViz → /goal_pose → BT → cmd_vel_nav → velocity_smoother →
  /command/nav2_raw → adapter NAV2 → MUX duy nhất /cmd_vel → Bridge duy nhất UART.
  API vẫn nghe /goal_pose để ghi trace/hoạt động operator; KHÔNG gửi Goal thứ hai.
- Mỗi click RViz là xác nhận Goal của operator trong phiên NAV2 đã kích hoạt.
  BT hiện hữu xử lý đích mới/preemption. Không thêm API, supervisor hoặc signer.
  Không sử dụng preview/modal/confirm của Web cho đường native RViz này.
- Chỉ bỏ remap BT trong launch. start_nav2_tmux.sh đã dùng launch canonical,
  nên khởi động lần sau cũng giữ route trực tiếp; không sửa helper startup thêm.
- Sửa tools/rviz_nav2_supervisor.py hiện hữu: mặc định PIN → operator REVIEW →
  source handshake SELECTED → operator ARM một lần → chờ MUX xác nhận ARMED thật.
  Không tự retry/sign/renew/ARM hoặc gửi bất kỳ Goal nào. --stepwise giữ cho
  rollback workflow cũ, không phải đường sử dụng mặc định.
- API: xác minh read-only BT có subscribe trực tiếp; chỉ click ROS mới hợp lệ mới
  ghi bounded GOAL_EDIT khi đúng phiên đang ARM. Heartbeat/telemetry không được
  biến thành hoạt động operator. Receipt/PIN/idle TTL không thay đổi.

### Runtime được xác minh sau nạp

Dùng tools/nav2_rviz_isolate.py --apply --rollback, với các guard noowner,
DISARMED/output ZERO, PWM0/0 mới, không Goal/cancel/sequence trước thay đổi.
Lifecycle RESET/STARTUP riêng sáu navigation nodes; thay đúng một process BT.
BT64273 → 73634; API64433 → 73799. Không restart toàn bộ ROS.

PIDs giữ nguyên: MUX7611, adapter7612, Bridge9069, EKF9244, LiDAR9362,
map_server10977, AMCL10978. Graph thực: /goal_pose pub RViz, sub BT + API;
/navigation/disabled_direct_goal không endpoint; /cmd_vel chỉ MUX publish,
Bridge subscribe. API trả direct_route_available=true, isolated=false.

IDLE/command IDLE, no Goal/noowner, DISARMED, output ZERO/PWM0/0; Nav2 READY,
LOCALIZED, 8 ACTIVE. Map totet_20261010_102243.yaml và SHA kết hợp
023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec đúng.
Registry 6/6 VALID; SHA registry/issuer/map YAML+PGM/Nav2 YAML/robot YAML/MUX core
khớp trước sửa. Không đổi BT XML, DWB/Navfn, encoder, firmware, TF hay safety.

### Kiểm thử và giới hạn

84 targeted tests PASS (một warning deprecation Starlette đã có), Python compile
và bash syntax PASS. Build isolated pi_esp32_bridge --symlink-install PASS,
source install/setup và package prefix đã kiểm tra; không thay production overlay.
RED trước sửa:10 ca hỏng vì thiếu kích hoạt phiên, route remap, click activity;
sau sửa GREEN. Thêm RED/GREEN riêng cho HTTP ARM accepted nhưng MUX chưa ARMED.

Có test official issuer/verifier + actual API source/ARM/ACK/Goal handlers bằng
TEMP test keys và fake UART/action; actual NAV2 adapter/MUX core test quyền,
lease/STOP/health/deadman và chuỗi input tươi. Không gọi đó là robot PASS.
Preemption được giữ bằng BT native (historical24Oct có preemption); không có
Goal/preemption mới trên robot trong lượt này. Không tự gửi /goal_pose thử.

GIỚI HẠN ĐÃ CHỨNG MINH, KHÔNG CHE: MUX core hiện hữu lưu cả frame NAV2 ZERO.
Nếu sau ZERO không còn input mới >=250ms, dù renewal còn tươi, tick thu hồi lease
với Command deadman expired (nav2_zero_boundary.json). Test input liên tiếp tươi
PASS không chứng minh giữ owner sau khi smoother ngừng publish cuối Goal.
Không sửa MUX/adapter/smoother hoặc tạo ZERO loop để che giới hạn này. Vì vậy
đã khôi phục click trực tiếp khi phiên hợp lệ, CHƯA chứng minh một phiên giữ ARM
qua khoảng nghỉ giữa nhiều Goal thật. Deadman, STOP, cutoff, watchdog và expiry
vẫn hoạt động. Không tự khôi phục authority khi mất.

Receipt chọn tối đa300s theo policy có sẵn; idle30s khi không NAVIGATING vẫn giữ.
Không có gia hạn vô hạn bằng heartbeat. Fresh STOP ACK vẫn kiểm tra ở activation
ARM và MUX/Bridge motion-start handshake hiện hữu; không giả ACK ở từng Goal.

### Một lệnh cho operator

Từ Terminal SSH trên Pi:

```bash
cd /home/nhomtote/robot_ws && ./mobile_app/.venv/bin/python tools/rviz_nav2_supervisor.py --operator totet --review-ttl 300
```

Nhập PIN; đọc sáu evidence tự điền và xác nhận REVIEW; xác nhận ARM một lần khi
map/pose và STOP/cutoff đúng. Chỉ sau thông báo NAV2 SELECTED / ARM xác nhận mới
click/kéo 2D Goal Pose trên RViz. Click đích mới dùng preemption native; không
nhập target/preview/arm/go cho từng điểm. Giữ terminal mở.

Dùng `status` để đọc reason/authority/feedback; `stop` gọi đúng /api/v1/stop;
`quit`/Ctrl+C đóng socket owner, policy hiện hữu STOP/cancel/revoke. Không tự
reconnect/resume. Nếu quyền hết hạn/fault thật, dừng và mở phiên mới có xác nhận.
Không click trước activation: BT có thể lập kế hoạch khi MUX chặn motor, Goal cũ
đang hoạt động sẽ khiến review/ARM bị từ chối thay vì tự chạy lại.

### Rollback riêng phần sửa

Chỉ trong trạng thái noowner, DISARMED, ZERO/PWM0/0 mới và không Goal/cancel:
khôi phục bốn file tương ứng trong backup/ (API, proposal read-only metadata,
terminal hiện hữu, launch), rồi dùng helper hiện hữu để cách ly BT lại:

```bash
source ./agv_env.sh
python3 tools/nav2_rviz_isolate.py --apply
```

Helper guard lại trạng thái, thay một BT và reload riêng nhóm navigation/API;
không map_server/AMCL/core. Không rollback evidence, map hay STOP policy.
Sau rollback terminal bản cũ lại là workflow từng Goal trước đó.
SHA256SUMS.txt/patch.diff giữ nội dung chính xác; reload journal cũ là file
transaction thay đổi theo helper, bản chụp kết quả ở reload_journal_after.json.
Broad daily context audit PARTIAL, không gán full-read PASS từ output bị cắt.
