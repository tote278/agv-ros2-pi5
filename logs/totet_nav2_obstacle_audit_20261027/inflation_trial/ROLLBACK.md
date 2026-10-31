# Backup, ứng viên và rollback

**Hiện không có gì cần rollback trên production: chưa apply, chưa param set và chưa restart.** Ứng viên không đạt mục tiêu nên không đề nghị áp dụng thử thật trong lượt này.

Baseline chính xác:

- `src/pi_esp32_bridge/config/nav2_conservative.yaml`
- SHA256: `ee100d45cdd9991e17672e11d676f8131032a7239d6431d4bbf48c5c42a26dee`
- Bản sao: `backup/src/pi_esp32_bridge/config/nav2_conservative.yaml`

Ứng viên review-only:

- `nav2_conservative.CANDIDATE_NOT_APPROVED.yaml`
- SHA256: `b8d5f815d38756ee76a8aede84d1bfc2a73e6c99669cf7818be53189469414e9`
- Chỉ đổi2dòng `inflation_radius: 0.15` thành`0.135`; scaling/footprint/padding và mọi cấu hình khác giữ nguyên.
- `candidate_review_only.diff` không phải patch được duyệt triển khai.

Kiểm tra backup chỉ đọc:

```bash
cd /home/nhomtote/robot_ws
sha256sum src/pi_esp32_bridge/config/nav2_conservative.yaml \
  logs/totet_nav2_obstacle_audit_20261027/inflation_trial/backup/src/pi_esp32_bridge/config/nav2_conservative.yaml
```

Nếu sau này operator duyệt một trial khác và cho phép thay đổi runtime riêng: kiểm tra noGoal/DISARMED/ZERO/noowner, hash cấu hình phải khớp baseline hoặc giải quyết source drift; chỉ thay đúngfile/tham số đã duyệt. Rollback phục hồi đúng bytes YAML từ backup sau kiểm tra hash. File restore không tự khôi phục tham số đang chạy; việc nạp lại tham số cần cửa sổ an toàn và quyền riêng. Không chạy launcher có thể khởi động trùng node, không đổi map hoặc khôi phục BT không liên quan.

Không có script tự áp dụng, tự rollback, tự STOP, ARM hay gửi Goal trong thư mục trial.
