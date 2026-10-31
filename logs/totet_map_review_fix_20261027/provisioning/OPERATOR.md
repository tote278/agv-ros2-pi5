# Map23 — một lệnh, xác nhận trực tiếp tại Terminal SSH

Chạy trên Pi bằng tài khoản `nhomtote` trong Terminal SSH tương tác:

```bash
python3 /home/nhomtote/robot_ws/logs/totet_map_review_fix_20261027/provisioning/provision_map23.py --apply
```

Chương trình kiểm tra đúng map/SHA, Nav2/AMCL, Goal, TF, DISARMED và ZERO/PWM/RPM
mới; sau đó in nội dung xác nhận và chờ. Totet đọc nội dung rồi tự gõ nguyên văn:

```text
TOTET XAC NHAN MAP 23/10
```

Đây là bước xác nhận ghi registry theo yêu cầu trực tiếp của totet, không phải
chạy lại nghiệm thu. Không dùng `echo`, pipe, here-document, `--yes` hoặc để Codex
nhập thay. Sai câu/EOF/Ctrl+C trước commit thì không cho ghi registry.

Nội dung operator xác nhận:

> Tôi, totet, đã đối chiếu map23/10 với môi trường nơi robot hiện đang đặt và
> pose/hướng thực. Tôi chấp thuận sử dụng lại đúng map có SHA hiển thị, thay thế
> quyết định PARTIAL do vị trí trước không phù hợp, và cho phép cập nhật riêng
> record evidence của map này. Đây không phải ký review NAVIGATION_SUPERVISED,
> cấp quyền chuyển động, ARM hoặc gửi Goal.

Map bắt buộc:
`/home/nhomtote/robot_ws/maps/final_navigation/totet_ekf_test_20261023_081441.yaml`

SHA YAML+PGM:
`2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106`

## Sau khi xác nhận

Chương trình tự kiểm tra lại runtime, registry và source; nếu có thay đổi không
phù hợp thì dừng. Nếu đủ điều kiện, nó tạo thư mục `apply_<UTC>_<unique>/` gồm:

- `registry.before.json`: backup nguyên bytes, có SHA trong transaction.
- `before.json`: snapshot read-only, không PIN/token/key.
- `operator_map_reacceptance.json`: xác nhận mới, thời điểm nhập thật, UID/TTY,
  mapSHA, pose/TF thực và liên kết recordPARTIAL cũ. Không có chữ ký/receipt.
- `transaction.json`: SHA registry trước/sau và đường dẫn evidence mới.
- `manifest.after.json`, `result.json`: kết quả GET sau ghi.
- `protected_after_sha.json`: source/map được giữ nguyên.

Chỉ record map23 trong `maps` đổi path/SHA/eligibility/lý do; năm common records,
record map10 và policy giữ nguyên. File PARTIAL lịch sử không bị sửa/xóa. Chương
trình gọi `navigation_evidence.write_registry()` hiện hữu (fsync+atomic replace).

Kết quả mong đợi: **COMMITTED_VERIFIED_6_OF_6**. Nếu API mất kết nối sau ghi hoặc
fsync lỗi, chương trình báo riêng, giữ backup và transaction; không báo PASS giả,
không tự restart, ký, ARM hoặc rollback đè một thay đổi mới.

Không chạy một công cụ provisioning khác cùng lúc. Lock của helper chặn hai lần
chạy helper; hash được kiểm lại trước commit. Writer hiện hữu không có CAS/lock
chung với các admin tool khác, nên không thể tuyên bố chống mọi external writer.

## Web sau 6/6 VALID

Mở Web → **LẤY CONTEXT NAV2** → kiểm tra map23 và6VALID → totet tự tích các ô xác
nhận → **KÝ REVIEW & NHẬN QUYỀN NAV2**. SELECTED/STOP ACK/ARM vẫn theo quy trình
cũ. Provision evidence không cấp receipt/lease hoặc làm robot chạy.

Không cần deploy hoặc restart API: endpoint đọc registry ở mỗi GET.

## Chỉ kiểm tra, không ghi registry

```bash
python3 /home/nhomtote/robot_ws/logs/totet_map_review_fix_20261027/provisioning/provision_map23.py --check
```

Lệnh này chỉ ghi snapshot/backup vào thư mục báo cáo `check_<UTC>_<unique>/`.

## Rollback độc lập nếu cần

Dùng đúng đường dẫn `apply_...` mà lần provision đã in, không chọn tự động bản cuối:

```bash
python3 /home/nhomtote/robot_ws/logs/totet_map_review_fix_20261027/provisioning/provision_map23.py --rollback /home/nhomtote/robot_ws/logs/totet_map_review_fix_20261027/provisioning/apply_THAY_BANG_THU_MUC_THUC
```

Operator phải đọc prompt và gõ `TOTET KHOI PHUC PARTIAL MAP 23/10`. Rollback chỉ
chấp nhận registry đúng SHA sau commit của lần đó, backup đúng SHA, runtime đang
IDLE/DISARMED/ZERO. Restore atomic nguyên bytes, giữ evidence mới và mọi lịch sử.
Nếu registry đã thay đổi tiếp thì dừng; không ghi đè thay đổi của người khác.

Rollback catalog không thu hồi hay sửa một motion receipt đã được operator ký
sau đó. Công cụ này không quản lý authority; không dùng rollback catalog làm STOP.
