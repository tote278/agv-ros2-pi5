# Map23 evidence provisioning — 27/10/2026

**WAITING_FOR_OPERATOR_TERMINAL_CONFIRMATION. Registry thật chưa ghi.**

## Đã hoàn tất

- Đọc writer/schema thực: version1, common5 + maps theo combinedSHA; verified()
  kiểm absolute path/workspace/file ≤2MiB và SHA; manifest VALID khi record đủ
  eligibility. Catalog không ký approval/motion; không có HTTPwrite.
- Đúng map23 SHA2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106;
  live464×259,0.05m; mọi file evidence hiện có được xác minh.
- Read-only check thật lúc05:33:41UTC: READY, LOCALIZED,8ACTIVE, IDLE/noGoal,
  DISARMED, TF/PWM/RPM mới, velocityZERO. Snapshot/backup riêng tại
  `check_20261027T053341Z_3pnydet4/`.
- Registry vẫn5VALID + mapPARTIAL. SHA nguyên bản:
  `8fc61ad2b92cd153e6ca79522110e2530b4310f54a2931a4efeb478ce2088b11`.
- Chuẩn bị `provision_map23.py` và OPERATOR.md. Chỉ khi operator tự nhập câu xác
  nhận trong foreground Terminal mới tạo evidence chấp thuận mới và ghi registry.
- Timestamp xác nhận được tạo ngay khi nhập câu đúng; không đặt trước thời điểm
  hoặc giả chữ ký. TTY/UID là nguồn tương tác local, không phải chứng thực PIN.
- Source application/ROS/safety không sửa. API service vẫn active, PID1204,
  usernhomtote; không restart hoặc gọi POST/motion/sign.

## Kiểm thử

RED:13 tests fail vì implementation chưa tồn tại. GREEN:16 tests PASS trong
TemporaryDirectory, không HTTP/ROS thật. Gồm inspect không ghi, thiếu/sai xác
nhận/nonTTY, nhập đúng foregroundTTY mô phỏng, stale confirmation/newGoal,
mapSHA sai, evidenceSHA sai, registry đổi, chỉ sửa một record, backup/lịch sử,
failure trước atomicreplace, fsync lỗi saureplace, API lỗi saucommit, rollback
byte-exact và từ chối rollback khi có thay đổi mới. Python syntax PASS.

Test API dùng manifest đọc từ workspace tạm; không lấy6VALID giả ghi lên Pi.
Kết quả6/6 trong tests là simulation, **6/6 live sau provisioning chưa xác minh**.
26 protected SHA trước/sau giữ nguyên, kể cả registry; kết quả trong verification.json.

## Ghi vào đâu sau khi operator xác nhận

1. Tạo `apply_<actual UTC>_<unique>/`, không ghi đè lần trước.
2. Backup nguyên bytes catalog, tạo hồ sơ mới liên kết quyết địnhPARTIAL cũ.
3. Recheck runtime/APIepoch/map/registry và thời điểm xác nhận, validate toàn bộ
   records, assert mọi nội dung ngoài map23 bằng nhau.
4. Gọi writer trusted-local hiện hữu; chưa ký receipt/ARM.
5. GET manifest phải đúng revision/map/path/hash và6VALID; ghi result rõ.

Nếu schema/policy/source/runtime đổi, helper từ chối để review lại; không épVALID.
Lock helper và hash guards không thay thế phối hợp với một admin tool khác không
tuân thủ lock; không chạy provisioning song song. Lỗi ghi saureplace được ghi
WRITE_ERROR_VERIFY_DISK cùng SHA quan sát, không kết luận disk chưa đổi.

## Điểm dừng hiện tại

Chưa chạy --apply hoặc --rollback thật, chưa tạo operator_map_reacceptance.json
thật. Chưa sửa registry. Theo yêu cầu mục5 của totet, bước kế tiếp chỉ operator
thực hiện từ Terminal SSH bằng lệnh trong OPERATOR.md. Không hỏi lại phép đo hoặc
nghiệm thu; đây chỉ là xác nhận cho phép ghi hồ sơ map đã đối chiếu.
