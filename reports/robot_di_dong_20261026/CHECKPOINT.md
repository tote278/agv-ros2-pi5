# TOTET — Báo cáo Robot di động, bản sửa sau phản hồi render

## Bản bàn giao hiện hành
- **BAO_CAO_ROBOT_DI_DONG_TOTET_DA_SUA.docx**: Word chỉnh sửa được, có mục lục và danh mục đã cập nhật.
- **BAO_CAO_ROBOT_DI_DONG_TOTET_DA_SUA.pdf**: bản render kiểm tra, bố cục cố định **42 trang**.
- **TOTET_BAO_CAO_ROBOT_DI_DONG_DA_SUA.zip**: gói bàn giao mới, loại môi trường Python và bộ LibreOffice riêng khỏi ZIP.
- BAO_CAO_NGUON_KY_THUAT.md, BANG_TINH_TOAN_KY_THUAT.md, CAU_HOI_VAN_DAP.md, NOI_DUNG_BAO_CAO.md, sources.json và SO_DO_HE_THONG/ đi kèm.

Bản Word đầu tiên vẫn nguyên tại BAO_CAO_ROBOT_DI_DONG_TOTET.docx. Thư mục
ORIGINAL_60_TRANG/ giữ Word, source tạo báo cáo, checkpoint và ZIP tài liệu trước sửa.
SHA256 Word gốc: d4dd3149807df78ca8d694bdde731a6ec4d159517760efde414fb38ca9852301.

## Nguyên nhân và thay đổi
1. Đã tái hiện đúng **60 trang** bằng LibreOffice riêng. Các trang 15, 24, 36, 44
   của bản gốc chỉ có header/footer, khớp phản hồi operator.
2. Source cũ chèn 40 ngắt trang cứng, trong đó chèn trước mọi mục nhỏ; nội dung
   tràn trang rồi gặp ngắt cứng tạo trang rất ít chữ/trắng. Bản mới dàn liên tục,
   chỉ mở trang mới ở phần chính và sáu chương. Source có 6 ngắt cứng +6 thuộc tính
   page-break-before của chương; LibreOffice chuẩn hóa thành **12 ngắt** trong Word
   xuất cuối. Không khẳng định chỉ có 6 ngắt trong file cuối.
3. Phần thân giữ Times New Roman 13, giãn dòng 1,5; bảng dùng 12/1,05, danh mục và
   tài liệu tham khảo gọn hơn. Nội dung kỹ thuật trong cả 33 mục cũ được giữ nguyên;
   kiểm tra chương trình so sánh từng block với content.py đã sao lưu.
4. Thay OfficeMath dạng chuỗi ký tự giả chỉ số bằng cấu trúc phân số, chỉ số dưới/
   trên, ma trận và equation array thật. Đối chiếu đủ **30 số phương trình** với
   BANG_TINH_TOAN_KY_THUAT.md; không thay kết quả vật lý. Đã kiểm tra riêng
   (2.16), (2.17), (2.19) và sửa cả dấu mũ EKF/dấu chấm đạo hàm/dấu điều kiện xác suất.
5. Đã cập nhật mục lục, danh mục hình, danh mục bảng bằng UNO; giữ cache số trang
   trong DOCX. So sánh 36 mục outline và **11 hình +18 bảng** với trang PDF thực.
6. Thêm Hình 2.2: ảnh TOTET thật cắt từ contact sheet video STOP24/10, có nguồn.
   Không suy kích thước hoặc tự nhận diện các module bị che.

## Đối chiếu danh sách nhóm 6
Nguồn đã tìm và đọc qua Google Drive/Sheets:
https://docs.google.com/spreadsheets/d/1_jHualy_5llfyCNfTZRahCtqsnHc9pvKjrxmY4sQKWs/edit

Tên tab: Trang tính1; phạm vi nhóm: **B19:E21**. Ô B19 chứa ba tên theo thứ tự;
C19:C21 chứa ba MSSV tương ứng; E19 ghi Nhóm 6, D19 ghi 23DRTA1.

| Thành viên | MSSV |
|---|---|
| Trần Công Bách | 2386300006 |
| Võ Thiện Nhân | 2386300052 |
| Nguyễn Thị Thủy Tiên | 2386300034 |

Tên thứ ba khác “Thùy” trong yêu cầu ban đầu; operator đã xác nhận dùng **Thủy**
theo bảng lớp. Không đoán MSSV. Chỉ lưu trích xuất nhóm cần dùng trong
roster_verified.json, không sao chép dữ liệu lớp không liên quan vào báo cáo.

## Kết quả render và kiểm tra
- Renderer: LibreOffice **24.2.7.2**, tải DEB và giải nén vào .tools/lo; không cài
  package hệ thống, không dùng sudo, không sửa môi trường ROS.
- Bản sửa **42 trang**: 1–6 phần đầu; 7–39 sáu chương (**33 trang nội dung chính**);
  40–42 phụ lục/tài liệu tham khảo.
- Không có trang trắng/header-only; không có trang nội dung dưới ngưỡng kiểm tra
  200 ký tự. Đã xem bốn contact sheet bao đủ 42 trang và ảnh công thức trọng yếu.
- Đủ 30 OfficeMath sau xuất cuối; phân số/chỉ số cho (2.16)/(2.17), hai dòng (2.19)
  và dấu mũ EKF hiển thị đúng trên render cuối. Kiểm tra vị trí render đủ 30 công thức.
- Ba danh mục có số trang; 36 mục outline và 29 mục hình/bảng khớp PDF.
- 18 bảng, 11 ảnh nhúng; không phát hiện text vượt vùng ngang kiểm tra.
- 39 nguồn nội bộ có SHA được đối chiếu; các block kỹ thuật gốc không bị xóa.
- ZIP CRC, mở lại bằng python-docx/XML và giải mã ảnh đạt.
- VERIFICATION_REVISION.json là kết quả chính; RENDER_VERIFICATION.json lưu outline
  và thông tin renderer; render_revision/ có ảnh kiểm tra/overview/crop công thức.

### Giới hạn còn lại
Pi không có font Microsoft Times New Roman/Cambria Math bản gốc. DOCX vẫn yêu cầu
hai font đó; renderer riêng dùng Liberation Serif và TeX Gyre Termes Math thay thế.
Vì vậy **42 trang đã được xác minh bằng LibreOffice**, chưa phải kiểm tra trực tiếp
Microsoft Word trên máy nộp. Word có thể phân trang lại theo font/máy in; PDF kèm
là bản bố cục cố định. Không tuyên bố đã kiểm tra Windows Word.

Những thiếu chứng cứ kỹ thuật cũ (khối lượng, mô-men đúng đơn vị, ảnh wiring và
hình bao đầy đủ) vẫn được đánh dấu trong báo cáo; không lấp bằng số giả và không
đề nghị chạy lại bài thử. MSSV và tên thành viên đã được giải quyết.

## File và lệnh tạo tài liệu
- build_report.py +content.py: nội dung và Word native trước render.
- equations_native.py: 30 công thức có cấu trúc; không dùng Unicode giả chỉ số.
- render_document.py +update_fields_uno.py: renderer riêng/UNO cập nhật index và
  xuất DOCX/PDF; chỉ mở đường dẫn báo cáo này. .tools có tại Pi, không đóng trong ZIP.
- verify_revision.py: kiểm tra phương trình/index/page/source và nội dung gốc.

Tái tạo trên Pi tại thư mục workspace:
```bash
OPENBLAS_NUM_THREADS=1 reports/robot_di_dong_20261026/.venv/bin/python reports/robot_di_dong_20261026/build_report.py
python3 reports/robot_di_dong_20261026/render_document.py
env -u PYTHONPATH OPENBLAS_NUM_THREADS=1 reports/robot_di_dong_20261026/.venv/bin/python reports/robot_di_dong_20261026/verify_revision.py
```

## Bảo vệ production
Chỉ sửa tài liệu/chương trình tài liệu. Không restart ROS/Nav2, không API POST,
không ARM/Goal/InitialPose/motor, không train/simulation, không sửa firmware/Web/
RViz/MUX/Bridge/map/AI. Tám file production được bảo vệ giữ nguyên SHA trong
PRODUCTION_UNCHANGED_REVISION.json. Bộ LibreOffice/fonts/UNO chỉ được dùng trong
process và thư mục riêng. Broad Markdown audit vẫn PARTIAL, không ghi ACK giả.
