# Map23 trusted-local provisioning implementation plan

**Goal:** chuẩn bị một lệnh operator chạy ở Terminal để chấp thuận lại đúng map23,
cập nhật duy nhất record đó bằng writer hiện hữu, giữ lịch sử và rollback.
**Architecture:** CLI độc lập trong thư mục báo cáo, chỉ GET loopback. Không đổi
API/Web/ROS. Xác nhận trực tiếp foreground TTY là điều kiện bắt buộc trước commit.
**Tech stack:** Python3, PyYAML có sẵn, navigation_evidence.write_registry hiện hữu.
**Spec:** yêu cầu TOTET “HOÀN TẤT MAP 23/10 EVIDENCE PROVISIONING”, phiên27/10/2026.

## Giới hạn

- Map cố định2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106.
- Source application/evidence cũ bất biến. Không POST/sign/ARM/Goal/restart.
- Lệnh --check chỉ đọc production; --apply chỉ ghi sau câu xác nhận Terminal.
- Dừng phiên Codex trước prompt operator; không tự nhập xác nhận bằng PTY.

## Thực hiện và kiểm chứng

- [x] Viết tests trước cho non-TTY/wrong phrase/denial, map hoặc runtime đổi,
      chứng cứ saiSHA, commit chỉ một record, atomic failure và rollback byte-exact.
- [x] Thực thi tests RED trước implementation.
- [x] Tạo provision_map23.py: check→prompt→recheck→backup→evidence mới→writer→GETverify.
- [x] Lưu timestamp thực lúc operator trả lời, câu xác nhận, terminal/UID, source
      yêu cầu hiện tại, mapSHA, liên kết recordPARTIAL/backup và giới hạn bằng chứng.
- [x] Không ghi đè khi chạy lại; run directory unique, snapshot hash chặn stale registry.
- [x] Rollback yêu cầu Terminal riêng, chỉ khi registry còn đúng SHA sau commit;
      restore atomically bytes backup và giữ tất cả evidence/run lịch sử.
- [x] GREEN trong temporary workspace; --check thật; đóng băng source/hash trước/sau.
- [x] Bàn giao lệnh --apply; WAITING_FOR_OPERATOR_TERMINAL_CONFIRMATION.

## Điểm review

Registry bị chỉnh trong lúc operator đọc prompt phải từ chối; lỗi fsync sau replace
phải báo trạng thái ghi chưa chắc chắn, không gọi PASS; mất API sau commit không
được tự ký/khôi phục quyền; backup/evidence path không symlink; rollback không ghi
đè thay đổi mới của người khác. TTY là bằng chứng tương tác local, không phải chữ ký
điện tử hoặc chứng minh danh tính bằng PIN. Bản ghi này chỉ cho phép operator review.
