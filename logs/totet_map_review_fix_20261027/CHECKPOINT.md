# TOTET map review — 27/10/2026

**CASE A / NO APPLICATION PATCH / STAGED DIAGNOSTICS ONLY.**
Blocker là record map23/10 PARTIAL có chủ đích trong catalog; chưa phải bug source
đã chứng minh. Checkbox phiên không thay thế provision hồ sơ bị loại. Không tự
chuyển VALID, không sửa bất kỳ application/config/evidence lịch sử nào.

## Kết quả

- Runtime read-only xác nhận đúng map23/10,464×259,0,05m; SHA2a95… khớp catalog.
- READY/LOCALIZED/8ACTIVE/IDLE/noGoal/velocity0 tại thời điểm chụp; không dùng làm
  kết luận quyền/ARM đã được cấp hoặc giấy phép deploy.
- Năm evidence VALID, map PARTIAL; file/hash đều thật và khớp. Chặn xảy ra trước
  POST ký do loadNavigationEvidence bỏ tích và issueNavigationReview kiểm status.
- Không có nút Web gỡ quyết định loại trong catalog. Bước thiếu là provision
  hồ sơ operator chấp thuận lại **đúng map23/10**; chưa được Codex thực hiện.
- Không tạo patch/diff application vì không sửa source. Deploy/rollback code
  không áp dụng; không có gì cần restart. Các đầu ra mới chỉ là báo cáo/test/log.

## Kiểm chứng

17 Python cases PASS (11 mới +6 regression đã có),10 JavaScript review cases PASS,
8 baseline Web source-parity assertions +7 mission UI assertions PASS.
Python/JS syntax PASS. 25 SHA production/protected giữ nguyên; source được dùng
trong6 regression cũ được kiểm byte-for-byte khớp production hiện tại.

Các ca mới bao phủ manifest thật PARTIAL; đủ hồ sơ hợp lệ nhưng cần checkbox;
map mismatch; hash/file sai; reload/session mới; callback đảo thứ tự. Review hợp
lệ chỉ được chuẩn bị trong VM với API giả dừng trước issuer, không ký thật.
Single Goal/RViz/STOP/Multi-Waypoint/Return Home giữ source không đổi và reuse
regression offline; không chạy nghiệm thu vật lý hoặc bộ legacy có tác dụng ROS.

## File bàn giao

- DIAGNOSIS.md: dữ liệu thật, source paths/điều kiện, phân loại giả thuyết.
- OPERATOR_STEPS.md: bước provision còn thiếu và các nút Web sau đó.
- TEST_RESULTS.md / TEST_OUTPUT.txt / run_tests.sh: kiểm thử và giới hạn.
- readonly_runtime.json / map_asset_verification.json: snapshot và map/assets.
- review_routes_journal.txt / journal_summary.json: method/route/status, không secret.
- production_before_sha.json / production_after_sha.json: đối chiếu25file.

## Giới hạn và bảo vệ

Không đăng nhập thay totet; không GET context dùng credential của operator;
không POST cấp quyền/review/ARM/Goal/STOP/cancel, không WebSocket điều khiển;
không restart/deploy/ROS thay đổi hoặc inference/train AI. Không chỉnh mission_api.
Không tuyên bố đã mở NAV2 SELECTED hoặc đã sửa lỗi trên robot.

Daily context audit check đã chạy:495Markdown, đầu ngày chưa ACK đọc đầy đủ.
Chỉ đọc tài liệu/source liên quan theo scope hiện tại; không đánh dấu đọc toàn bộ
master/output bị cắt và không sửa checkpoint/evidence lịch sử. Các tài liệu cũ
về map10/10 không ghi đè lựa chọn map23/10 trong yêu cầu hiện tại.
