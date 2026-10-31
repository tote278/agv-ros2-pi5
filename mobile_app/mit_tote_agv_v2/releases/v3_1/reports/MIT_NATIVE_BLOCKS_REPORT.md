# Native Blocks

V3.1 chuyển đổi archive V3, không chạy builder V3. Sửa chaining trong builder V3.1 để không sinh hai `<next>` khi nối chuỗi; chuẩn hóa namespace tránh prefixed mutation. Có kiểm tra component/procedure references và ID.

Login Coursework offline, PIN riêng, Connect rõ ràng. Mỗi kết nối có epoch; callback khác URL/epoch bị bỏ qua. Reconnect xóa token trước khi đổi host. Đăng xuất xóa RAM. Không gọi `/app/login`, `/control/connection`, LOCAL_KEYBOARD, ARM hoặc source acquisition.

ReadClock 1 Hz và Web riêng cho status/map; map chỉ tải khi bấm. Manual TouchDown/TouchUp không gửi velocity trong build APP-ONLY. STOP chỉ gửi khi operator bấm; không gửi STOP do lỗi của một client chỉ quan sát. Goal chỉ preview tọa độ, không gửi; Cancel là thao tác explicit qua endpoint hiện có.

Map meta/image dùng revision/backend, lỗi xóa image. Chọn điểm chuyển pixel → resolution/origin/yaw; không đảo heading. `DrawScan(points, frame)` nhận điểm base_link tối đa 180; không có route HTTP scan nên chưa nối nguồn thật. Vòng radar là thước đo, không scan.

15 targeted offline checks PASS; evidence `../evidence/tests.log`. Tests thực thi nhánh Blocks bằng interpreter hạn chế Python, không thay MIT importer/Android/network scheduling validation. Không chạy lại suite ROS/V3.
