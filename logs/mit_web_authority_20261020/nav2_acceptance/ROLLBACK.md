# Rollback

Không sửa file production, không đổi service/overlay/policy/profile/receipt. Không có process production nào cần rollback/reload.

Chỉ thêm bộ hỗ trợ trong `logs/mit_web_authority_20261020/nav2_acceptance/` và cập nhật master/checkpoint. Muốn ngừng một lượt ghi: STOP robot bằng Pi/MIT trước; Ctrl+C terminal logger chỉ kết thúc recorder do nó sở hữu và đóng bag. Logger không reset/release/ARM/STOP robot. Không kill tmux, API, MUX, Bridge hoặc recorder không thuộc lượt này.

Giữ nguyên các bag, bảng đo, source/SHA để bảo toàn bằng chứng. Không chạy ros2 bag play. Rollback giao diện Web trước đó vẫn là `../web_nav2_only/ROLLBACK.md`, KHÔNG thực hiện trong phiên nghiệm thu này.
