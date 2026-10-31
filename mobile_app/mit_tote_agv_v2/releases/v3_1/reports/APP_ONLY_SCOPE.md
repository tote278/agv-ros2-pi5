# TOTET MIT V3.1 — APP-ONLY

Toàn bộ file tạo/sửa nằm trong `mobile_app/mit_tote_agv_v2/`. Dùng V3 Coursework/Public làm baseline; không ghi đè V3. Không thay API production, pending backend, ROS, policy, key, firmware hoặc network; không restart, ARM, Goal hay phát velocity.

Builder: `build_native_v31.py`; tests: `tests/test_native_v31.py`; source Designer/Blocks nằm cạnh từng AIA trong `releases/v3_1/{coursework,public}/source/`.

Coursework dùng login cục bộ chỉ khóa giao diện, không bảo mật production. Credential học phần có thể đọc từ AIA và không phải PIN Pi. Public không chứa credential này. PIN Pi gửi endpoint hiện hữu, không giả thành công; token chỉ trong RAM, không TinyDB. HTTP hiện hữu không cung cấp mã hóa đường truyền; không coi login cục bộ là bảo vệ mạng.

Rollback app: dùng lại AIA V3 nguyên vẹn. Không có thay đổi robot để rollback. Master checkpoint ngoài thư mục app được giữ nguyên theo strict scope.
