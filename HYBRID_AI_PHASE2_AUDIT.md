# TOTET Hybrid AI — kiểm toán Phase 2

Chốt ngày 15/10/2026 UTC+7. Trạng thái: **SOFTWARE_SHADOW_HARDENED**;
DL_MODEL_BLOCKED / RL_MODEL_BLOCKED; chất lượng navigation thật NOT_TESTED.
Phạm vi chỉ package `src/totet_hybrid_ai`, không đổi kiến trúc production.

## Review độc lập và sửa lỗi

Reviewer `/root/phase2_independent_review` đọc source, launch, config, scripts,
dashboard và tests; thực hiện các reproduction offline nhỏ. Trạng thái
**INDEPENDENT_REVIEW_COMPLETED_WITH_FINDINGS**. Bản gốc và review bổ sung giữ tại
`logs/hybrid_ai_phase2_20261014/independent_review.txt`.

| Finding | Nguyên nhân / bản sửa | Bằng chứng |
|---|---|---|
| F1 P1 — external ONNX bypass SHA | Sparse tensors và protobuf lồng nhau chưa được duyệt. Duyệt mọi populated message; cấm external data. Worker nhận bytes đã kiểm SHA, không mở lại path để ORT đọc file có thể bị thay. | Sparse external tensor bị từ chối; thay file sau manifest bị phát hiện; ORT dùng immutable bytes. |
| F2 P2 — worker không có memory boundary | Artifact nhỏ vẫn có thể tạo activation lớn. Áp hard RLIMIT_AS trước import/load ORT, mặc định 768 MiB/worker, tối đa hai worker. | Child giới hạn 128 MiB từ chối allocation 256 MiB bằng MemoryError; không thử host OOM. |
| F3 P2 — reordered stamp hạ watermark | Packet bị loại vẫn thay latest sample dùng để so thứ tự. Thêm accepted stamp high-watermark và kiểm future stamp trước cập nhật. | Chuỗi 100 → 99.8 → 99.9 không trở lại FRESH. |
| F5 P2 — clock race trong tick | Reply hoàn tất sau lúc tick bắt đầu bị coi là tương lai. Lấy monotonic clock sau results, cập nhật age, rồi gate mọi input trước supervisor. | Reply trong tick được chấp nhận khi còn mới; optional IMU hết hạn trong tick buộc withhold cached result. |
| F6 P2 — fallback còn proposal | MODEL_BLOCKED vẫn giữ output và disagreement. Mọi trạng thái khác READY_SHADOW xóa operative output/valid; giữ runtime_valid để chẩn đoán. | Model blocked không có proposal/disagreement hợp lệ. |
| F7 P2 — Path chứa pose khác frame | Chỉ dùng Path header, bỏ qua PoseStamped header. Kiểm frame/timestamp từng pose. | Pose frame khác Path bị loại trước tạo RL subgoal. Empty pose frame/zero stamp được hiểu là kế thừa Path. |
| F8 P2 — HTTP client sống sau close | Chỉ đóng listener, không quản lý accepted sockets. Theo dõi sockets/threads; shutdown, close, bounded join khi dừng. | Client đang gửi header dở không trả status sau Dashboard.close. |

**F4 đã RETRACTED, không tính là lỗi.** Reviewer ban đầu tin docstring rằng
get_publishers_info_by_topic không remap và dùng fake graph. Installed Jazzy helper
thực tế gọi rclpy_remap_topic_name; regression DDS domain 181 đã PASS trên source
cũ trước sửa. Giữ query original topic để tránh remap lần hai. Bản review lưu cả
nhận định cũ và đính chính, không xóa lịch sử. Tổng đúng: **1 P1 + 6 P2 = 7 finding**.

Review bổ sung phát hiện gate optional sensors chạy trước age cuối tick. Root
chuyển gate sau age update. Khi chốt báo cáo, reader độc lập phát hiện log mang
tên red thực tế PASS: fixture cũ bị UNSYNCHRONIZED trước khi tới age gate. Root
sửa fixture scan/odom age.300 và IMU.499 (trong syncwindow.2), thêm assertion
MODEL_INPUT_NOT_FRESH: imu. Tái tạo bản source copy chỉ đảo vị trí gate: FAIL
READY_SHADOW; source cuối PASS. Không sửa logic module sau lần hardening này. Reviewer không chạy
lại một vòng full review sau sửa cuối này; regression và full suite là bằng chứng
cho bản cuối, không gọi đây là chứng nhận độc lập toàn bộ robot.

## Thread, ROS và safety boundaries

- Main dùng serial ROS executor/callbacks; inference tách process và runner thread,
  latest job, tối đa một request in-flight/worker. Sensor callbacks không chạy ORT.
- Publishers bị kiểm tên resolved và message type: bảy DiagnosticArray, một
  MarkerArray trong `/ai`; remap ngoài allowlist bị từ chối. Không có velocity,
  motor, ARM publisher hoặc navigation ActionClient. Sonar Trigger chỉ đọc status.
- Header age và receive age được kiểm riêng; TF lookup có timeout; scan validation,
  invalid masks, nearest-return reduction và conservative missing/stale fallback
  được giữ. Không ép thiếu sensor thành free space.
- RL schema cũ giữ nguyên, action SI và bounds +0.10/-0.08 m/s, ±0.30 rad/s.
  Bounds là validator, không làm một model khác dynamics trở nên tương thích.
- Dashboard bind localhost, GET-only, snapshots có provenance và expiry; desktop,
  mobile, stale và disconnect đều đã kiểm. Socket timeout 2 s là inactivity
  timeout, **không phải absolute deadline cho slow-drip request**. Close xử lý
  accepted connections; long-run adversarial request soak chưa thử.
- Wrapper stop kiểm ownership/boot/start ticks/token/PID trước signal; không kill
  process khác. Parent SIGKILL với worker treo và long-run memory leak soak chưa
  được nghiệm thu. RLIMIT_AS là virtual address-space limit, không phải RSS cap
  hoặc cgroup; real model có thể fail-closed nếu vượt budget, cần đo riêng.

## Tests và evidence

`audit_red.log`: 8 FAIL / 1 PASS trước sửa (PASS là remap characterization).
`final_tick_gate_red.log` và hai attempts tái tạo bằng fixture cũ chứa PASS,
không là evidence RED. Giữ chúng để audit. Evidence đúng mới: `tick_gate_corrected_fixture_red.log`
(FAIL trên reconstructed source copy), `tick_gate_corrected_fixture_green.log`
(PASS trên final source), `final_tick_gate_reproduction.json` (SHA/provenance).
`audit_green.log` ghi10PASS trước cải thiện fixture. Final `suite_final.log` /
`tests_final.xml`: **116 PASS**, 0 fail/error/skip,12.73s sau sửa regression ngày15/10
UTC+7. Python syntax và colcon symlink `build_final.log` PASS,1package/4.49s,
install prefix kiểm lại. Suite/build cũ116PASS/12.20s/3.47s vẫn được giữ.
Chromium1440×1000 và390×844 PASS trước reboot, JS errors0; UI source không đổi.

Tests có actual isolated DDS domain 181: remapping, TF/QoS/timestamps, missing
sensors, allowlist, model/fallback, shutdown; không publish fixture vào domain 7.
Fixture inference là TEST_ONLY, không phải pretrained. Source Python có mtime
trước final test suite. Suite/build chỉ chạy lại vì regression thay đổi; không lặp
benchmark/browser hoặc oldrobot PASS khi implementation không đổi.

**Giới hạn evidence:** invocation browser đầu Phase 2 dùng output default và cập
nhật screenshots/report trong folder Phase 1. Invocation sau lưu đúng folder
Phase 2. Không tuyên bố các bytes ảnh Phase 1 ban đầu còn nguyên; tests/build và
production SHA evidence vẫn còn. Không có model/history bị xóa.

## Runtime và tài liệu

Trong khi tiếp tục có reboot ngoài Codex, boot14/10 22:53:29UTC; API PID993/OLED985 start22:55:57UTC, thay snapshot cũ986/978. Read-only post-reboot: `/scan`, `/odom`,
`/imu/data_raw` publisher count 0, ARM=false, active_goal=null, hybrid stopped,
dashboard8787 stopped. Motor OFF là xác nhận operator, không có phép đo điện.
Không restart Bridge/LiDAR/Nav2 để vượt blocker, không mở serial.

14 production files có SHA256 khớp baseline; `production_final.log` ghi từng file.
Workspace không có Git repository: không có git diff/status hợp lệ. Thay thế bằng
archive `source_before.tar.gz`, source diff/SHA ledger và backup tài liệu trước sửa.
5 module đổi: models.py, sensors.py, supervisor.py, node.py, dashboard.py;
thêm `test/test_phase2_audit.py` gồm 10 tests. Không sửa package production.

Audit ngày mới15/10: đọc EOF68 tài liệu dự án trước viết báo cáo; 28 dependency/
generated Markdown liệt kê trong daily audit. Reader proofs, lossless mappings và
SHA receipts nằm trong folder Phase 2. Tài liệu lịch sử được đọc nhưng thông tin
PIN/sonar/TF/inflation/PID cũ không ghi đè source và runtime mới.

## Phần chưa đạt

Model pretrained accepted=0; real model latency/parity/quality=NOT_TESTED;
Nav2 deadline under AI load và physical avoidance=NOT_TESTED. Xem
[model research](HYBRID_AI_PRETRAINED_MODEL_RESEARCH.md),
[artifact verification](HYBRID_AI_ARTIFACT_VERIFICATION.md),
[benchmark](HYBRID_AI_PHASE2_BENCHMARK.md), [next steps](HYBRID_AI_PHASE2_NEXT_STEPS.md).
