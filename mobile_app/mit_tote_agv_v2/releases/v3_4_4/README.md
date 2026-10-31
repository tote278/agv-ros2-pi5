# TOTET AGV MIT V3.4.4

Sửa cadence gửi motion sau HTTP callback; giữ nguyên giao diện và safety policy.
Android và xe thật: **NOT VERIFIED**. API/MUX production không sửa/deploy.

File: TOTET_AGV_MIT_V3_4_4.aia  
SHA256: `9340191d11090df90768d17c1c8475a94b2fb8ff29aee8b0effeb705cd3e977d`

MIT App Inventor: Projects -> Import project (.aia) from my computer -> chọn file
V3.4.4. Kiểm Designer/Blocks, thử Companion hoặc Build APK chính thức. APK chưa build.
Không ghi đè V3.4.3 để rollback. TinyDB theme/API vẫn dùng namespace hiện hữu;
không lưu PIN/token. Sau khi operator launch mapping, kiểm lại runtime overlay.

Chi tiết bằng chứng production, RED/GREEN, giới hạn và thử Android tiếp theo:
[CHECKPOINT.md](CHECKPOINT.md). Evidence chính từ workspace:
`logs/mit_lease_p0_20261021/`; không biến fixture thành physical PASS.
