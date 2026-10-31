# Báo cáo môn Robot di động — TOTET — 26/10/2026 UTC+7

## Đầu ra
- BAO_CAO_ROBOT_DI_DONG_TOTET.docx: bản báo cáo đầy đủ bìa HUTECH, danh sách nhóm, nhận xét giảng viên để trống, lời cảm ơn, tóm tắt, mục lục Word, danh mục, sáu chương và phụ lục/tài liệu tham khảo.
- BAO_CAO_NGUON_KY_THUAT.md +sources.json: 38file nguồn/log với đường dẫn tuyệt đối, SHA256, trích dòng code, phân loại bằng chứng và bảng xử lý mâu thuẫn.
- BANG_TINH_TOAN_KY_THUAT.md: toàn bộ30công thức đánh số, thay số/đơn vị, độ nhạy mô-men và giới hạn.
- SO_DO_HE_THONG/: 7sơ đồ dựng có PNG+SVG, ảnh bản đồ thật, contact sheet videoSTOP thật, ảnhWeb lịch sử và biểu đồAI. Tổng10ảnh nhúng Word.
- CAU_HOI_VAN_DAP.md: 27câu hỏi/trả lời.
- NOI_DUNG_BAO_CAO.md: bản nội dung đọc được và phục hồi độc lập với Word.
- build_report.py/content.py/make_figures.py/verify_document.py: source tái tạo và kiểm tra tài liệu; môi trường .venv riêng, không cài global.

## Những điểm kỹ thuật đã chốt
- Khung ngang; r=.034m,s=.218m; footprint140×260mm là cấu hình, không là bao ngoài đo thực.
- Đi thẳng.10m/s cần28.086rpm/bánh; v.10/ω.30 cho18.902/37.270rpm lý tưởng.
- Encoder catalogue11×35.5=390.5chu kỳ; x2=781; hệ số đo747.8/749.2 lệch−4.251%/−4.072%;0.285676/0.285142mm/count.
- Mô-men giữ m làm biến; Crr=.02,η=.70,K=1.5 là GIẢ ĐỊNH; không chuyển “0.6kg” thànhN·m; chưa đủ dữ liệu kết luận tải.
- Bridge dùng tích phân điểm giữa. Firmware trên đĩa có hàmPID nhưng nhánhmappingđang dùng PWMvònghở; chưa xác minhbinaryflash.
- Pin siêu âm disk/candidate xung đột; điện áp encoder và chuyển mức ECHO chưa đủ ảnh xác nhận. Không dựng dây giả.
- Mapping promoted dùng slam_tuned.yaml,/scan_filtered,.2s/.05rad; không lấy slam_online_async.yaml cũ thay tham số hiện hành.
- Navfn use_astar=false→nhánhDijkstra; DWB/costmap/BT lấy từ YAML/XML thật; BT replan1Hz không cóRecoveryNode.
- Log gốc11/10 có2SUCCESS;24/10UTC có3SUCCESS. Operator xác nhậnWeb/RViz/relocation thật. Không dùng unitPASS làm bằng chứng xe chạy.
- Map10/10 gắn lịch sửGoal; map23/10 là bản đồ phòng khác. Không nhầm bản đồ rộng với map đã chạy Goal.
- STOP73/313ms làtelemetry,46/52cm tổng hành trình; không gánphanh0ms/0cm. Góc thực≈90° có sai sốthamchiếu không xác định.
- AI chỉ3phần cuối, khoảng3trang nội dung thiết kế trước render. V1classroom39/50,11collision; A*50/50 NOTNav2. V2thựcvalidation340k16/20,4collision;390k0/20,8collision,12timeout. Chưađiềukhiểnrobot.

## Kiểm tra đã thực hiện
VERIFICATION_FINAL.json: PASS cấu trúc/evidence:
- ZIPCRC, mở lại bằng python-docx, kiểm traXML/quan hệảnh.
- A4, NormalTimesNewRoman13, line1.5, canhđều; heading/caption nhất quán; bảng có repeatheader/no splitrow.
-18bảng,30đối tượngOfficeMath đánh số,10ảnhnhúng giải mã được;7SVGparse được.
-38SHAfile nguồn còn khớp; tính lại các sốchuvi/rpm/CPR; mãlớp23DRTA1 được giữ nguyên sau chuẩn hóa typography.
- Python syntax scriptPASS; không chạy testsROS/benchmark/train mới.
-8file production được bảo vệ giữ nguyênSHA (PRODUCTION_UNCHANGED.json).

### Giới hạn kiểm tra bố cục
Không cóWord/LibreOffice renderer, TimesNewRoman trên Pi hoặc connectedWord session.
Do đó chưa xác minh mở bằng GUI, sốtrang thực, mục lục pagefield hoặc phân trang cuối.
33mục nội dung chính được chia rõ, không tuyên bố33trang render. DOCX có40pagebreak
chủđích gồm frontmatter/phụlục, có thể phát sinh trang khi bảng/côngthức wrap.
Mục tiêu25–35trang nội dung chưa được chứng nhận bằng render; không kéo dài bằng
đoạn vô nghĩa. MởWord trên máy nộp, Ctrl+A→F9/cập nhậttoànbộmục lục rồi kiểm tra
phân trang vớiTimesNewRoman. Nếu cần rút gọn, bỏ pagebreak giữa mục cùngchương,
không xóa sốliệu/giới hạn. HìnhPNG đã xem kiểm tra riêng, không coi là renderWord.

## Thông tin chưa có để điền
- MSSV ba thành viên: để ô [Chưa có hồ sơ đối chiếu], không đoán.
- Ảnh catalogueGA25 gốc, mô-men định mức đúngđơnvị và khối lượng xe.
- Bao ngoài/cao độ gốc/trọng tâm thực; sơđồbốtrímodule chínhxác từảnh trênxuống.
- Ảnh wiring, điện áp encoder/ECHO, bộchuyểnmức và identityfirmware đangflash.
- Phiếu rubric và mẫu trường gốc; dùng tỷtrọng operator cung cấp có ghi nguồn.
- ẢnhRViz đúngphiênGoal chưa chèn vì chưa xácđịnhđượcảnh đủnguồn; không bịa.
Các thiếu này không ngăn việc cung cấp bản hoàn chỉnh với nhãn rõ ràng; không đề nghị chạy lại robot.

## Bảo vệ hệ thống và runtime
Chỉ tạo tài liệu dưới reports/robot_di_dong_20261026, không sửaROS/Nav2/Web/AI.
Không ARM, Goal, motion, InitialPose, flash, restart, training hoặc simulation.
GEThealth/statusread-only cho thấy APIok/ros_ready=false/Navinactive/noGoal tại lúc
lập báo cáo; đây là trạng thái hiện tại được lưu, không tự khởi động ROS để đổi.
Trainingprocesskhông thấy tại lúc kiểmtra; chỉ đọcV2history/checkpoint, không train.
Môi trườngdocprivate201MB, khôngđưa vào góiZIP; COLCON_IGNORE tránh quét nhầm.
BroadMarkdownauditPARTIAL: chỉ đọc nguồn liên quan, không giảACKtoànbộ441+tài liệu.

## Sử dụng và hoàn tác
Word là bản bàn giao chính. GóiZIP không chứa .venv hoặc checkpointAI.
Mở và cập nhật mục lục/điền MSSV trước nộp. Các file SHA256SUMS dùng kiểm tra gói.
Nếu bỏ tài liệu chỉ xử lý thư mục báo cáo, không có rollbackproduction cần thực hiện.
