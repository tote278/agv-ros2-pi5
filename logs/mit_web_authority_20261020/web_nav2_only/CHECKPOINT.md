# Web chuyên NAV2 — 2026-10-20T14:17:51.420949+00:00

## Kết luận
- WEB NAV2 SOFTWARE READY: static UI đã deploy, API phục vụ đúng SHA. Không còn thao tác lái tay trên Web. 8 nhóm regression UI PASS; HTML guards/syntax/anonymous WebSocket và topology thật PASS.
- NAV2 AUTHORIZATION BLOCKED: chưa có receipt NAVIGATION_SUPERVISED hợp lệ. Bridge hiện authorized=false, scope MANUAL_SUPERVISED, reason OPERATOR_REVOKE. Metadata receipt trên disk là WEB_MAPPING_010_V1/sourceWEB, hết hạn/sai context và sai scope; không dùng lại. Chưa có thao tác chọn NAV2 bằng PIN của operator trong phiên kiểm chứng này: REAL_PIN_NOT_VERIFIED. GET /nav/readiness không PIN từ chối đúng `Control PIN/session is required`; không khai là live409 NAVIGATION_REVIEW_REQUIRED. Source begin_navigation:510-537 trả NAVIGATION_REVIEW_REQUIRED khi thiếu receipt đúng scope/map/client/session/context/expiry. Chưa gửi POST cấp quyền/ký receipt.
- NAV2 PHYSICAL GOAL NOT_VERIFIED. Operator xác nhận manual KEYBOARD và Web đã chạy thật trước phiên này; đó không phải nghiệm thu tự hành, odometry accuracy hay STOP dưới tải.

## Thay đổi tối thiểu
Chỉ2file production, +44/-19 dòng, changes.diff/diff_summary.json:
- mobile_app/web_control/index.html: ẩn manual card/nguồn WEB-KEYBOARD, NHẬN QUYỀN NAV2 trực tiếp, thứ tự AMCL→preview→authority→ARM→confirm, giữ Cancel/STOP/map/path/costmap/ETA/review hiện có. Không thiết kế lại UI.
- mobile_app/web_control/app.js: chặn đường pointer/WASD/manual input trên Web; giữ SpaceSTOP. NAV2-specific display/ARM gate yêu cầu native signedNAVscope, NAV2SELECTED, authenticatedowner và freshROS; không suy quyền Nav2 từ manualreceipt. Chọn NAV2 đi thẳng workflow cũ, giữ barrier trả owner khác. Preview phân biệt tọa độ/map với khả năng planner/lifecycle; không hứa đã tính đường trước Goal.
API/MUX/Bridge/issuer/KEYBOARD/map guardedSHA không đổi. MIT AIA/source/API không sửa. MUX ZERO/lease fix trước giữ nguyên. Không firmware/encoder/ultrasonic/Nav2config/EKF/SLAM/TF/LiDAR/geometry/limits thay đổi.

## Runtime thật sau áp dụng
UTC2026-10-20T14:17:51.420949+00:00, boot như runtime_before. ros_ready=true/mock=false; NAVIGATION, map10/10, AMCL LOCALIZED, navigation_ready=true, toàn bộ8lifecycleactive. Không chạy Mapping chồng Nav2. Một /totet_command_arbiter publisher/cmd_vel, một /cmd_vel_usb subscriber; /command/control chỉ/agv_mobile_api. USB0Bridge57125, USB1LiDAR8856; API104724 giữ nguyên. MUX STOPPED/noowner/nolease/armedfalse/last_output[0,0], graph_errors[]. healthyfalse khi chưa có signedmotiongrant không bị sửa thànhPASS.
Không reload/rebuild/restart bất kỳ service/node nào; static API đọc2file trực tiếp. Không có commandpublisher mới, không mở UART, không prioritySTOP request/ARM/nonzero/Goal/initialpose từ Codex. ACK cũ không gọi là fresh; freshACK chỉ yêu cầu ở workflow cấp quyền/khởi động thật. Không ký physicalreview.
ServedJS SHA a93ec890340a71c7b36c2b091e7c1184e143d869e10c9e6acbf18b9a44a38fae. HTML SHA 73e9636faf526fb034288c398729531a7bc98f2f248ea7768e519bf03f62c4ec. API/control trả hash-versionedJS; GET response bytes khớp. Ctrl+F5 để browser cũ lấy bản mới. Device UI/realPINowner/realGoal chưa kiểm chứng.

## Test/evidence
- ui_tests.log:8nhóm mới, actual extracted JS functions với fakeAPI; nativeNAV vs manualscope, PIN/freshness, owner conflict, release→NONE→currentepoch→NAV2, missingreview→checklist/noARM, previewonly, manualinputguard/SpaceSTOP. Không chạy historicalsuites.
- readonly_tests.log/runtime_final.json/runtime_summary.json: actualHTTP/WebSocketpong+telemetry, DesignerIDs/hiddenpanels, native8lifecycleactive, servedSHA và guardedproductionSHA.
- topology.json/owners.json: actualROSgraph4s/serialowners. Không outputpublisher từ observer.
- nav_readiness.json: authenticatedreadiness không được giả kiểm chứng khi thiếuPIN.
Không fullROSbuild vì chỉ staticfrontend thay đổi. Pythonprobe ban đầu dùng systempython thiếuwebsockets; dùng venv hiện hữu đãPASS, không cài thư viện.

## Gate vật lý thực sự còn thiếu
DRAFT hiện có: odometry_validated, stop_under_load_verified, physical_cutoff_verified, costmap_obstacle_verified, supervised_navigation_trial cònfalse. Mapenvironmenttrue giữ nguyên với file/SHA gốc. Không bắt auditencoder hoặc đo lạiCPR. OPERATOR_FLOW.md là checklist ngắn theo workflowreview hiện hữu; chưatick/signedthayoperator.
ValidNAVreceipt phải có trướcMUXSELECTED; STOP/ACK→authorize→SELECTED→operatorARM→confirmedGoal; không manualWebbước trung gian. NAV2_EXISTING_V1 .10m/s không tự nâng; KEYBOARD .20/WEBMIT limits giữ nguyên. Actualplannedroute/avoidance/ETAunderGoal chưatestvật lý. Cancel/STOP/expiry/lease bảo vệ cũ giữ nguyên bởi SHAguard và regressionreceipt cũ, không rerunsuite.

## Tiếp tục / rollback
Bướcoperator duy nhất: hoàn thiện bằng chứng nghiệm thu NAV2 còn thiếu trong checklistWeb (manualmeasurement dùng MIT/Pi), rồi issuer hiện hữu mới ký được receipt đúngphiên. Không ARMNav2 trước đủgate. Chi tiết OPERATOR_FLOW.md; backup2file/before_sha.json/after_sha.json/ROLLBACK.md; rollbackNOT_EXECUTED.
Daily broadMarkdownaudit remains INCOMPLETE; focuseduser scope followed. Không tạo auditPASS từ đọc từng đoạn; context_check.log giữ nguyên lỗi/chưađọc hiện hành.
