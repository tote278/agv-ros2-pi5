# Bước tiếp theo — không chạy lại phép thử, không đổi map

## Blocker đầu tiên

Không phải thiếu một lần bấm ARM. `map_environment_verified` đang PARTIAL trong
catalog Pi; checkbox phiên không thể gỡ trạng thái đó. **Web hiện không có nút
"chấp thuận lại hồ sơ bị loại"**, nên chỉ bấm F5/LẤY CONTEXT/KÝ REVIEW sẽ vẫn bị chặn.
Không có chuỗi nút nào hiện tại tự hoàn tất việc provision catalog.

## Quy trình hợp lệ còn thiếu

Người có quyền provision evidence trên Pi cần lưu riêng xác nhận cập nhật của
operator rằng map23/10 áp dụng cho khu vực/vị trí hiện tại, đối chiếu đúng map SHA
2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106,
nêu xác nhận đó thay thế quyết định loại ở vị trí trước. Giữ nguyên hồ sơ cũ và
giới hạn bằng chứng; không lấy hồ sơ map10/10 thay thế, không tạo chữ ký thay totet.

Sau khi hồ sơ mới được xem xét hợp lệ, cập nhật **chỉ record map23/10** bằng cơ chế
trusted-local `navigation_evidence.write_registry()` sẵn có (atomic, kiểm file/hash).
Đây là bước provision hồ sơ, không phải cấp motion authority, ký receipt hoặc ARM.
Codex chưa thực hiện bước này vì yêu cầu hiện tại cấm tự nâng evidence PASS.
Không chạy provision.py lịch sử: nó dựng lại catalog cũ và giữ map23 PARTIAL.

Không cần đổi source, deploy hay restart API để đọc catalog đã được provision đúng:
manifest đọc file mỗi GET; Web tải lại khi mở panel/LẤY CONTEXT và mỗi10s.

## Những nút hiện hữu sau khi catalog đã hợp lệ

1. Đăng nhập PIN nếu phiên đã hết; mở **NGHIỆM THU NAV2** → **LẤY CONTEXT NAV2**.
2. Xác minh cả sáu dòng VALID và mục map là map23/10 đúng SHA. Operator tự tích sáu
   xác nhận, gồm "Map hiện tại khớp môi trường và pose/hướng thực".
3. Operator tự tích "Tôi xác nhận evidence trên là thật/còn hiệu lực…" rồi bấm
   **KÝ REVIEW & NHẬN QUYỀN NAV2**.
4. Chờ backend thực sự SELECTED/STOP ACK hợp lệ. Chỉ sau đó operator mới dùng
   **MỞ KHÓA ĐIỀU KHIỂN**, theo gate hiện hữu; không coi VALID/GET200 là đã có lease.

Đây là hướng dẫn có điều kiện, chưa có receipt/SELECTED/ARM được kiểm chứng trong
lượt read-only này. Không cần thử lại STOP, LiDAR, odometry, encoder hoặc map.

## Kiểm tra read-only có thể tự chạy

```bash
curl -fsS http://127.0.0.1:8765/api/v1/navigation/evidence | python3 -m json.tool
```

Không cung cấp POST trực tiếp để lách chặn của form. Không tự động ký/ARM/Goal.
