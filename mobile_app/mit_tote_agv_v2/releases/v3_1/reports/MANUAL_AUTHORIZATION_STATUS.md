# Manual authorization — giữ policy hiện hành

MANUAL_AUTHORITY = BLOCKED_BY_EXISTING_POLICY
PHYSICAL_MANUAL_CONTROL = NOT_VERIFIED

Profile hiện hành allowed_sources KEYBOARD không cấp quyền WEB cho MIT. V3.1 không giả KEYBOARD, không SSH, không ký receipt, không ARM, không tạo command publisher. Login học phần và PIN không đồng nghĩa quyền motion.

Manual app branch hiện cố ý không phát nonzero, kể cả UI state bị gán armed. Không retry ARM/source. TouchUp xóa intent local. STOP explicit dùng API cũ và chờ status, không khẳng định xe dừng chỉ vì HTTP thành công. Không tuyên bố manual control đã hoàn thành trên robot. Luồng motion tương lai chưa được kích hoạt bằng chỉ một flag; app hiện tại không tự tận dụng policy mới ngoài phạm vi.

| Tiêu chí | Trạng thái |
|---|---|
| UI_DONE | SOURCE_IMPLEMENTED; ANDROID_NOT_TESTED |
| COURSEWORK_LOGIN_TEST | PASS_OFFLINE |
| AIA_IMPORT_PASS | NOT_TESTED |
| APK_BUILD_PASS | NOT_BUILT |
| REAL_TELEMETRY_PASS | HTTP_READ_VERIFIED; ROS_LIVE_UNAVAILABLE |
| LIDAR_CANVAS_IMPLEMENTED | YES; LIVE_DATA_MISSING |
| MAP_DISPLAY_PASS | PNG_FETCH_PASS; ANDROID_DISPLAY_NOT_TESTED |
| NAV2_UI_IMPLEMENTED | YES |
| NAV2_COMMAND_PASS | NOT_TESTED / GOAL_DISABLED |
| MANUAL_APP_LOGIC_PASS | FAIL_CLOSED_OFFLINE_PASS; MOTION_NOT_IMPLEMENTED_IN_APP_ONLY_BUILD |
| MANUAL_AUTHORITY | BLOCKED_BY_EXISTING_POLICY |
| PHYSICAL_MANUAL_CONTROL | NOT_VERIFIED |

Dùng Coursework: đăng nhập tài khoản học phần đã chỉ định, vào Cài đặt nhập địa chỉ Pi, bấm Kết nối. PIN Pi là bước riêng nếu muốn xác thực phiên; không lưu PIN/token vào TinyDB. Bản đồ → Tải bản đồ đọc dữ liệu saved/live đúng nhãn. Manual hiển thị chưa cấp quyền. Public bỏ login học phần, vẫn có PIN Pi riêng.
