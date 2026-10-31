# Map review bị chặn — kết luận từ dữ liệu thật, 27/10/2026

**CASE A: chưa phát hiện bug source gây chặn sai. Không tạo application hotfix.**
Trạng thái STAGED_DIAGNOSTICS_ONLY / BLOCKED_BY_EXPLICIT_CATALOG_PARTIAL.

## Điều kiện đầu tiên chặn quy trình

GET `/api/v1/navigation/evidence` lúc 04:54:57 UTC trả đúng map hiện tại:

- Map YAML: `/home/nhomtote/robot_ws/maps/final_navigation/totet_ekf_test_20261023_081441.yaml`.
- Combined SHA256 (bytes YAML rồi bytes PGM):
  `2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106`.
- Kích thước live 464 × 259, YAML resolution 0,05 m; live float32 hiển thị
  0.05000000074505806, không phải map khác.
- Năm mục còn lại VALID; riêng `map_environment_verified` là **PARTIAL**.
- Registry thật `config/nav2_evidence_registry.json`, maps[SHA trên] có
  `ready_for_operator_attestation: false` và lý do operator đã loại map ở vị trí cũ.
- Evidence gốc đúng map23/10 có thật, SHA khớp
  `0a5d69a6750fbb1882fda3bc90a4d47ee804cb71d56e0a5d438b3cb5b085988e`.
  File này ghi chấp thuận ngày23/10; nó không tự hủy quyết định loại được provision sau đó.

Chuỗi thực tế trong source:

1. `navigation_evidence.manifest()` lấy đúng record bằng map SHA hiện tại, kiểm
   file/hash, rồi tính VALID chỉ nếu `ready_for_operator_attestation is True`.
2. `app.js::loadNavigationEvidence()` nhận PARTIAL và thực hiện
   `if(record.status!=='VALID')check.checked=false`.
3. Hàm này chạy khi mở trang/panel, mỗi10s và từ `loadNavigationContext()` ngay
   trong `issueNavigationReview()`. Vì vậy tích map rồi bấm ký vẫn bị bỏ tích.
4. `issueNavigationReview()` còn kiểm tra `evidenceFilled.get(key)?.status!=='VALID'`
   và dừng với `Evidence còn PARTIAL/MISSING: map_environment_verified`, trước POST.

Đây là **hai lớp có chủ đích**: eligibility của hồ sơ được provision trên Pi và
attestation trực tiếp của operator trong phiên. Checkbox không ghi registry,
không hủy quyết định loại trước đó, không phải chữ ký hay quyền chuyển động.

Nguồn chứng minh chủ đích: `logs/nav2_evidence_registry_20261024/CHECKPOINT.md`
và `provision.py`, trong đó map23/10 được gán false có lý do; checkpoint còn nêu
PARTIAL/MISSING bị chặn trong form và chỉ provision tin cậy tại Pi, không HTTP write.
Không chạy lại provision.py cũ: script đó ghi lại hồ sơ lịch sử và vẫn gán map23 PARTIAL.

## Phân biệt các giả thuyết

| Giả thuyết | Bằng chứng | Kết luận |
|---|---|---|
| Nav2/AMCL chưa sẵn sàng | GET status: navigation_ready=true, LOCALIZED, nav2_active=true,8 ACTIVE, IDLE, active_goal=null, vận tốc0 | Không phải chỗ chặn đã tái hiện |
| Sai map/fingerprint | final_map_path, bytes YAML+PGM và manifest cùng SHA2a95…; live464×259 | Không phát hiện mismatch |
| Dùng approval map10/10 | Catalog chọn map23 riêng, record10/10 không được fallback | Không xảy ra trong snapshot |
| JS/API cache cũ | GET /control no-store; served app.js SHA b9d44b99… khớp disk; manifest no-store, lý do khớp registry | Không có bằng chứng stale asset; cache trình duyệt operator chưa trực tiếp xem |
| Callback cũ đè state mới | Request sequence guard có sẵn; offline đảo thứ tự response vẫn giữ bản mới | Không tái hiện |
| PIN/session/epoch gây lỗi này | PARTIAL xuất hiện từ GET không phụ thuộc PIN; frontend chặn trước POST ký | Không phải nguyên nhân của PARTIAL; quyền sau ký chưa thử |
| Checkbox đơn lẻ cập nhật hồ sơ bị loại | Không có handler/write API làm việc đó; form cố ý từ chối PARTIAL | Không phải chức năng đang có |

Journal API từ00:00UTC tới lần đọc khoảng04:58UTC:149 GET evidence200,
22 GET review200, **0 POST review được quan sát trong cửa sổ đó**. GET review200
chứng minh các request đó được xử lý; không chứng minh receipt/authority đã cấp.
Đoạn journal chỉ lưu route/status, không ghi PIN/token/body. Không có capture thao
tác DOM của operator nên không suy ra chính xác lúc click từ journal. Kết quả
offline với manifest thật tái hiện việc bỏ tích/chặn POST đúng code.

## Kết luận phạm vi sửa

Không sửa code để PARTIAL tự thành VALID khi operator tích ô: việc đó trái yêu cầu
"checkbox đơn lẻ không bypass hồ sơ bị loại có chủ đích". Cũng không đổi registry,
evidence cũ, SHA, receipt, authority hoặc map. Không có lỗi source đã chứng minh
cần application patch trong lượt này.

Lời operator báo map hiện tại khớp được ghi nhận là thông tin của yêu cầu hiện tại;
không được Codex chuyển thành hồ sơ PASS hoặc chữ ký thay operator. Bước thiếu
là ghi nhận việc thu hồi quyết định loại cũ bằng hồ sơ chấp thuận **đúng map23/10**
và provision catalog qua workflow cục bộ có thẩm quyền. Web hiện không có nút
thực hiện bước quản trị này. Xem OPERATOR_STEPS.md; không cần thử lại robot.
