# Báo cáo Robot di động TOTET — nội dung Word

## CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI VÀ YÊU CẦU HỆ THỐNG
1.1. Đặt vấn đề. Robot di động trong nhà cần ước lượng vị trí, xây dựng hoặc sử dụng bản đồ, tìm đường tới mục tiêu và điều chỉnh chuyển động trước vật cản. Các chức năng này chỉ có ý nghĩa khi đường lệnh từ phần mềm tới động cơ hoạt động ổn định. Đề tài TOTET kết hợp robot vi sai hai bánh chủ động với Raspberry Pi 5, ESP32, LiDAR và ROS 2 Jazzy để nghiên cứu đầy đủ chuỗi chức năng đó trên phần cứng có thật.

Phạm vi thực nghiệm là vận hành trong nhà có giám sát, tốc độ lệnh tối đa 0,10 m/s. Đề tài không xây dựng một phương tiện được chứng nhận an toàn công nghiệp. Những lần đến đích thành công là kết quả vận hành thực tế, nhưng chưa chứng minh khả năng tránh mọi vật cản hoặc độ tin cậy trong mọi điều kiện sàn, nguồn điện và mạng.

1.2. Mục tiêu. Báo cáo giải thích lựa chọn cơ cấu vi sai, động cơ GA25, hiệu chuẩn hệ số đếm encoder, tính toán động học và lực kéo; đồng thời mô tả nguồn, truyền thông, odometry, IMU, EKF, SLAM và Nav2. Hai giao diện Web và RViz phục vụ người vận hành, cùng đi qua cơ chế điều phối quyền điều khiển hiện hữu.

1.3. Phương pháp. Nghiên cứu được thực hiện bằng đối chiếu source code, YAML, nhật ký, rosbag và xác nhận trực tiếp của người vận hành. Bản báo cáo này chỉ xử lý dữ liệu đã có, không thực hiện thêm chuyển động, không thay firmware và không thay cấu hình robot. Các giá trị tính toán được suy ra minh bạch từ thông số đầu vào đã phân loại.

Bảng 1.1. Yêu cầu và phạm vi kiểm chứng
|Yêu cầu|Cách đáp ứng / giới hạn|
|---|---|
|Robot đúng cơ cấu thực|Hai bánh trái/phải; khung ngang, +X tiến, +Y trái.|
|Điều hướng thực|Có log Goal succeeded; có xác nhận vận hành Web/RViz.|
|Tốc độ giới hạn|Nav2 đặt 0,10 m/s; không đồng nhất với tốc độ bánh thực.|
|Bảo vệ chuyển động|MUX, ARM, lease, STOP ACK, watchdog và cutoff.|
|AI|Chỉ nghiên cứu mô phỏng, không điều khiển motor.|


## 1.4. Phân loại bằng chứng và tiêu chí môn học
Mỗi thông số quan trọng được gắn một trong năm nhóm: THỰC ĐO là kết quả đo hoặc quan sát vật lý có mô tả nguồn; CẤU HÌNH là giá trị trong phần mềm; CATALOGUE là mô tả nhà cung cấp; TÍNH TOÁN là kết quả công thức; GIẢ ĐỊNH là tham số đặt để phân tích khi chưa có phép đo. Log trạng thái phần mềm được ghi riêng, không tự nâng thành đo vật lý.

Độ tin cậy không được quyết định chỉ bởi ngày sửa file. Một firmware candidate mới hơn chưa chắc đã được nạp vào ESP32. Tương tự, tham số mặc định của một launch không thể thay cho tham số được launcher đang dùng truyền vào. Báo cáo nêu rõ đường dẫn và phân biệt source trên đĩa với trạng thái được kiểm chứng trong nhật ký.

Bảng 1.2. Ma trận nội dung theo tiêu chí operator cung cấp
|Tiêu chí|Tỷ trọng|Nội dung đáp ứng|
|---|---|---|
|Mô hình toán, sơ đồ động học|15%|Chương 2: tọa độ, ràng buộc, động học thuận/nghịch.|
|Quan hệ vận tốc và trạng thái|15%|Chương 2: rpm, v–ω, tích phân trạng thái.|
|Cảm biến, encoder, định vị|15%|Chương 2–4: CPR, IMU, EKF, TF, AMCL.|
|SLAM|15%|Chương 4: occupancy grid, scan matching, bản đồ.|
|Hoạch định toàn cục|20%|Chương 5: Navfn, chi phí, đường toàn cục.|
|Điều hướng, tránh vật cản|20%|Chương 5: DWB, costmap, thực nghiệm và giới hạn.|

Chưa tìm thấy phiếu rubric gốc trong các hồ sơ đã khảo sát. Bảng 1.2 sử dụng đúng tỷ trọng được operator cung cấp, không khẳng định đây là bản sao biểu mẫu chấm điểm của giảng viên. Các minh chứng được tổ chức để giảng viên có thể truy về file gốc thay vì chỉ đọc kết luận PASS.

Báo cáo lấy mốc tổng hợp ngày 26/10/2026 (UTC+7). Các log dùng Unix timestamp hoặc UTC được ghi rõ múi giờ; ví dụ 19:07 UTC ngày 24/10 tương ứng 02:07 ngày 25/10 tại Việt Nam. Không đổi ngày của thí nghiệm chỉ theo tên thư mục.


## CHƯƠNG 2. CƠ KHÍ VÀ MÔ HÌNH ROBOT VI SAI
2.1. Cơ cấu và quy ước tọa độ. TOTET sử dụng hai bánh chủ động ở hai bên trái và phải. Trục +X hướng tiến, +Y sang trái, +Z lên trên; quay trái tương ứng yaw dương. Gốc base_link được dùng tại tâm trục hai bánh trong mô hình odometry. Quy ước này nhất quán với quy ước hệ tọa độ ROS [R1].

![Hình 2.1. Mô hình nhìn từ trên của khung ngang. Hình do báo cáo dựng từ hình học cấu hình và xác nhận operator; không phải bản vẽ đo khung hoặc xác nhận tọa độ từng module.](SO_DO_HE_THONG/01_khung_ngang.png)

Bán kính bánh dùng trong Bridge là 0,034 m; khoảng cách tâm bánh 0,218 m [S1]. Footprint Nav2 có biên X ±0,07 m, Y ±0,13 m [S2]. Vì vậy hình bao phần mềm dài 140 mm theo hướng tiến và rộng 260 mm theo phương trái–phải. Đây không phải số đo kích thước bao ngoài của khung, dây, gá và cảm biến.

LiDAR nằm trên thân, mặt quét cách sàn khoảng 150 mm theo xác nhận operator. Hình 2.1 chỉ mô tả đúng cơ cấu và chiều ngang; vị trí cụ thể của Pi, ESP32, driver, nguồn và các đầu siêu âm chưa được xác nhận bằng ảnh nhìn từ trên có chú giải. Không tự gán tọa độ lắp đặt cho các module này.


## 2.2. Khung ngang, tải trọng và độ ổn định
![Hình 2.2. TOTET thực tế, cắt vùng ảnh từ contact sheet video STOP24/10 [S25]. Ảnh dùng minh họa thân ngang và phần cứng nhìn thấy; không suy kích thước hay vị trí module bị che.](SO_DO_HE_THONG/11_xe_thuc_te.png)

Khung ngang tạo không gian bố trí hai cụm truyền động ở hai bên, vùng giữa cho bộ xử lý, nguồn và cảm biến. Khi hai bánh quay ngược chiều với cùng tốc độ, tâm trục bánh có thể đứng yên trong mô hình lý tưởng. Lợi thế quay tại chỗ không có nghĩa mọi phần nhô ra luôn nằm trong vùng trống: khi quay, gá cảm biến quét một cung tròn quanh tâm xe.

Phân bố nguồn và module nặng gần mặt đỡ làm giảm chiều cao trọng tâm. Việc bố trí khối lượng cân bằng trái–phải giúp giảm chênh tải bánh, nhưng báo cáo không có phép đo tải từng bánh để khẳng định xe đang cân bằng. Cần phân biệt hai bánh chủ động với toàn bộ các điểm tiếp xúc đỡ xe; vị trí bánh phụ/điểm đỡ chưa đủ dữ liệu để lập đa giác chống lật chính xác.

(2.1) a_y = v·ω;  M_lật = m·a_y·h_G;  M_phục_hồi ≈ m·g·b
a_y [m/s²] là gia tốc ngang khi quay ổn định; h_G [m] là độ cao trọng tâm; b [m] là khoảng cách từ hình chiếu trọng tâm tới mép đa giác đỡ. Điều kiện gần đúng M_lật < M_phục_hồi chỉ dùng khi biết hình học đỡ và bỏ qua xóc.

Với v = 0,10 m/s và ω = 0,30 rad/s, a_y = 0,030 m/s² theo tính toán. Giá trị nhỏ không đủ để kết luận không lật vì h_G, b, gờ sàn, dây vướng và thay đổi tải chưa được đo. Không dùng nửa khoảng cách bánh 0,109 m thay cho mọi mép chống lật của xe.

Bảng 2.1. Hình học có bằng chứng và phần còn thiếu
|Thông số|Giá trị / trạng thái|Phân loại|
|---|---|---|
|r; s|0,034 m; 0,218 m trong robot.yaml|CẤU HÌNH, dữ liệu hình học đã chốt|
|Footprint|X±70 mm; Y±130 mm; padding20 mm|CẤU HÌNH|
|Mặt quét LiDAR|150 mm so với sàn|Xác nhận operator|
|Gá/cảm biến nhô|Khoảng20 mm theo hướng chéo|Ước lượng operator, chưa phải hình bao|
|Khối lượng, trọng tâm, bao ngoài|Chưa xác minh|UNKNOWN; không ghi số đo giả|

Dây tín hiệu nên được quản lý theo vùng chuyển động của bánh và vùng quét cảm biến. Phần nguồn cần tiếp cận được cutoff. Đây là cơ sở thiết kế/bảo trì, không phải xác nhận đã kiểm tra từng dây hoặc đã nghiệm thu cơ khí toàn diện.


## 2.3. Động cơ GA25 và yêu cầu vận tốc
Robot có hai động cơ DC giảm tốc GA25 kèm encoder. Operator cung cấp thông số từ ảnh sản phẩm: 12 V, hộp số 35,5:1, encoder 11 xung/kênh/vòng trục motor, không tải 170 rpm, có tải 131 rpm, chiều dài hộp số 21 mm. Ảnh catalogue gốc chưa được định vị trong filesystem; các giá trị này được ghi là CATALOGUE theo bản chép operator, không phải kết quả đo trên robot [U1].

(2.2) C = 2πr = 2π·0,034 = 0,2136283 m/vòng
C là chu vi bánh. Tính toán giả sử bán kính lăn hiệu dụng bằng bán kính cấu hình; biến dạng lốp và trượt chưa được lượng hóa.

(2.3) v_bánh = C·n/60;   n = 60·v_bánh/C
n [rpm] là vòng/phút tại đầu ra hộp số/bánh, không phải tốc độ trục motor trước hộp số.

(2.4) n(v=0,10) = 60·0,10/0,2136283 = 28,086 rpm
Khi đi thẳng lý tưởng, cả hai bánh cần khoảng28,09 rpm.

Bảng 2.2. So sánh tốc độ theo catalogue và yêu cầu
|Trường hợp|RPM đầu ra|Vận tốc bánh tính toán|
|---|---|---|
|Yêu cầu đi thẳng Nav2|28,086|0,100 m/s|
|Catalogue có tải|131|0,4664 m/s|
|Catalogue không tải|170|0,6053 m/s|

RPM yêu cầu bằng khoảng21,44% giá trị131 rpm được công bố. So sánh này cho thấy yêu cầu tốc độ thấp hơn tốc độ catalogue, nhưng không chứng minh đủ mô-men, điều khiển ổn định ở tốc độ thấp hay hiệu suất thực. Điện áp, tải thử và phương pháp xác định “có tải” của người bán chưa rõ.

Hộp giảm tốc đổi tốc độ cao của motor thành tốc độ đầu ra thấp hơn và tăng mô-men theo hiệu suất truyền động. GA25 phù hợp về loại cơ cấu và mức tốc độ yêu cầu; khả năng tải chỉ có thể kết luận khi có mô-men định mức đúng đơn vị và khối lượng/lực cản thực.


## 2.4. Động học thuận và động học nghịch
Gọi v_L, v_R [m/s] là vận tốc tiếp tuyến hai bánh; Ω_L, Ω_R [rad/s] là tốc độ quay bánh; r [m] là bán kính; s [m] là khoảng cách tâm bánh. Hai bánh được giả thiết lăn không trượt theo phương tiếp tuyến trên sàn phẳng, cùng bán kính hiệu dụng. Mô hình không bao gồm độ rơ hộp số, biến dạng lốp và trượt ngang.

(2.5) v_L = rΩ_L;   v_R = rΩ_R
Đổi tốc độ góc đầu ra hộp số thành vận tốc tiếp tuyến bánh.

(2.6) v = (v_R + v_L)/2;   ω = (v_R − v_L)/s
Động học thuận: tốc độ tâm trục bánh và tốc độ quay thân. v_R > v_L cho ω > 0, tức quay trái.

(2.7) v_L = v − sω/2;   v_R = v + sω/2
Động học nghịch: từ lệnh thân xe suy ra vận tốc bánh cần đạt.

(2.8) Ω_L = (v − sω/2)/r;   Ω_R = (v + sω/2)/r
Dùng để thiết kế điều khiển tốc độ bánh hoặc kiểm tra tính nhất quán đơn vị; không khẳng định firmware mapping hiện tại thực hiện kín các mục tiêu này.

Ví dụ v = 0,10 m/s, ω = 0,30 rad/s: sω/2 = 0,218×0,30/2 = 0,0327 m/s. Vì vậy v_L = 0,0673 m/s, v_R = 0,1327 m/s; tương ứng n_L = 18,902 rpm và n_R = 37,270 rpm. Bánh ngoài chạy nhanh hơn tốc độ tiến của tâm xe là điều bình thường khi quay.

Ví dụ quay tại chỗ: v = 0, ω = 0,30 rad/s cho v_L = −0,0327 m/s, v_R = +0,0327 m/s và n_L/R = ∓9,184 rpm. Đây là yêu cầu động học lý tưởng, không phải kết quả thử quay mới.

Các giới hạn Nav2 0,10 m/s và 0,30 rad/s là trần từng thành phần trong YAML. DWB, gia tốc, costmap, MUX và Bridge còn ràng buộc lựa chọn lệnh. Ví dụ thay đồng thời hai trần chỉ là phép tính minh họa, không chứng minh controller sẽ chọn hoặc robot sẽ đạt đúng tổ hợp đó.


## 2.5. Ràng buộc vi sai và mô hình trạng thái
Đặt trạng thái phẳng q = [x, y, θ]ᵀ, trong đó x,y là tọa độ tâm trục bánh trong hệ tham chiếu cố định và θ là yaw. Hướng tiến của robot là vectơ [cosθ, sinθ]ᵀ. Không có cơ cấu chủ động sinh vận tốc ngang ở thân; điều này tạo ràng buộc phi holonomic.

(2.9) −ẋ·sinθ + ẏ·cosθ = 0
Thành phần vận tốc ngang bằng0 trong giả thiết không trượt. Robot vẫn có thể đổi y toàn cục bằng quay rồi tiến, không cần vận tốc ngang tức thời.

(2.10) ẋ = v cosθ;   ẏ = v sinθ;   θ̇ = ω
Phương trình trạng thái với đầu vào u = [v, ω]ᵀ.

(2.11) q̇ = [(r/2)(Ω_R+Ω_L)cosθ, (r/2)(Ω_R+Ω_L)sinθ, (r/s)(Ω_R−Ω_L)]ᵀ
Kết hợp động học thuận với biểu diễn trong hệ cố định.

(2.12) xₖ₊₁ = xₖ + vₖΔt cosθₖ; yₖ₊₁ = yₖ + vₖΔt sinθₖ; θₖ₊₁ = wrap(θₖ + ωₖΔt)
Euler tiến là cách xấp xỉ đơn giản. wrap đưa góc về khoảng tương đương quanh[−π,π].

Khi ω khác0 và v,ω không đổi trên chu kỳ, quỹ đạo tâm xe là cung tròn bán kính R = v/ω. Nếu ω tiến tới0, mô hình chuyển về đường thẳng. Cần tránh chia cho ω rất nhỏ trong triển khai số; tích phân điểm giữa là lựa chọn gọn, ổn định cho các bước lấy mẫu ngắn.

Ví dụ từ x=y=θ=0, v=0,10 m/s, ω=0,30 rad/s trong Δt=0,20 s: Δθ=0,06 rad; tích phân điểm giữa cho Δx≈0,019991 m, Δy≈0,000600 m. Euler dùng θ đầu kỳ cho Δy=0 trong bước đầu, thể hiện sai khác bậc cao của xấp xỉ. Source Bridge dùng điểm giữa, không phải Euler tiến thuần túy [S5].


## 2.6. Encoder: lý thuyết catalogue và hệ số hiệu chuẩn
Encoder gắn với trục motor trước hộp số. Theo mô tả11xung/kênh/vòng motor và tỷ số35,5:1, số chu kỳ tín hiệu một kênh trên một vòng đầu ra lý tưởng là390,5. Xung theo mô tả người bán cần phân biệt với số cạnh được chương trình đếm.

(2.13) N_x1 = 11×35,5 = 390,5;  N_x2 = 2×11×35,5 = 781;  N_x4 = 4×11×35,5 = 1562
x1: một cạnh trên một kênh; x2: cả hai cạnh của một kênh; x4: cả hai cạnh của hai kênh. Đây là quy ước lý thuyết khi11là chu kỳ/kênh.

Firmware dùng interrupt CHANGE trên kênhA, đọc trạng tháiB để quyết định chiều. Đây là x2, không phải x4. Hệ số đã hiệu chuẩn bằng thao tác10vòng bánh là C_L=747,8 và C_R=749,2 count/vòng; được lưu trong robot.yaml và firmware [S1,S3,S4,S10]. Không cần và không thực hiện lại hiệu chuẩn.

(2.14) ε_L = (747,8−781)/781×100% = −4,251%; ε_R = (749,2−781)/781×100% = −4,072%
Sai lệch so với dự báo catalogue, không tự quy thành mất xung: tỷ số hộp số danh định, định nghĩa xung và thao tác đo đều có thể đóng góp.

(2.15) k_L = 2πr/C_L = 0,000285676 m/count; k_R = 2πr/C_R = 0,000285142 m/count
Tương ứng0,285676 và0,285142mm/count theo bán kính cấu hình.

Hệ số thực nghiệm được dùng vì nó gắn với đúng chuỗi encoder–hộp số–bánh và cách đếm trong source. Catalogue chỉ cho dự báo ban đầu. Tuy nhiên, độ phân giải một count không phải độ chính xác tuyệt đối của quãng đường: sai số bán kính lăn, trượt và mặt sàn vẫn tồn tại.

Các tham số left_sign=+1 và right_sign=−1 trong ROS chuẩn hóa chiều telemetry thành chiều tiến vật lý. Dấu trong ISR/driver có vai trò ở tầng khác; không cộng hoặc đảo các dấu một cách máy móc khi trình bày thuật toán.


## 2.7. Từ số đếm tới odometry
(2.16) Δl_L = k_L·σ_L·Δc_L;  Δl_R = k_R·σ_R·Δc_R
Δc là chênh lệch count đã xử lý vòng số nguyên; σ chuẩn hóa dấu theo cấu hình. Δl [m] là quãng đường có dấu từng bánh.

(2.17) v_L = Δl_L/Δt;  v_R = Δl_R/Δt;  n_i = 60·Δc_i/(C_i·Δt)
Tốc độ phải dùng Δt thực, không giả định mọi gói serial đến đúng chu kỳ. Công thức rpm cần cùng quy ước dấu đã chuẩn hóa.

(2.18) Δd = (Δl_R+Δl_L)/2;   Δθ = (Δl_R−Δl_L)/s
Biến đổi quãng đường bánh thành chuyển dời tâm và góc quay trong một mẫu.

(2.19) xₖ₊₁=xₖ+Δd cos(θₖ+Δθ/2); yₖ₊₁=yₖ+Δd sin(θₖ+Δθ/2)
Tích phân điểm giữa khớp hàm integrate_diff_drive; yaw mới được chuẩn hóa bằng atan2(sin,cos) [S5].

Ví dụ minh họa Δc_L=35 và Δc_R=35 count đã chuẩn hóa trong0,10s: Δl_L≈9,999mm, Δl_R≈9,980mm; v≈0,099893m/s, Δθ≈−0,0000857rad. Cùng số count nhưng hai hệ số CPR khác nhau tạo chênh lệch nhỏ; đó là lý do không dùng một hệ số chung tùy tiện.

Source kiểm tra timestamp/uptime, xử lý vòng int32 và loại bước nhảy count lớn hơn max_tick_jump=100. Loại mẫu bất thường nhằm tránh làm hỏng pose/TF; đây không phải phép chứng minh cảm biến hoàn hảo. Các mẫu bỏ cần được quan sát trong log nếu đánh giá chất lượng odometry.

Odometry tích lũy sai số vì mỗi Δl và Δθ đều không tuyệt đối chính xác. Sai số góc nhỏ có thể biến thành sai số ngang lớn trên quãng đường dài. Hợp nhất IMU/EKF giúp ước lượng chuyển động cục bộ, còn AMCL dùng bản đồ và LiDAR để hiệu chỉnh tham chiếu toàn cục. Không coi EKF và gyro là hai phép đo độc lập khi gyro chính là đầu vào EKF.


## 2.8. Động lực học và mô-men yêu cầu
Để đánh giá lựa chọn động cơ, xét robot trên sàn phẳng, không kéo tải ngoài và gia tốc thẳng a. Khối lượng toàn xe m chưa được xác minh trong hồ sơ; vì vậy giữ m là tham số. Phản lực tổng gần mg khi bỏ qua gia tốc thẳng đứng. Không mặc định toàn bộ tải phân đều lên hai bánh nếu còn điểm đỡ khác.

(2.20) W = mg;  N_tổng ≈ mg;  F_rr = C_rr·mg
W,N [N]; g=9,81m/s² dùng cho tính toán; C_rr là hệ số cản lăn không thứ nguyên, chưa đo trên xe.

(2.21) F_yêu_cầu = ma + C_rr·mg + F_phụ
F_phụ gồm lực cản dây, điểm đỡ, độ dốc nếu có; trong bảng độ nhạy minh họa đặt F_phụ=0 và ghi rõ giả định.

(2.22) τ_bánh = F_yêu_cầu·r/2;  τ_chọn ≥ K·F_yêu_cầu·r/(2η)
Chia2 chỉ đúng khi hai bánh chia đều lực kéo. η là hiệu suất đoạn truyền động từ điểm định mức mô-men tới bánh; K là hệ số dự trữ.

(2.23) τ_motor,trước_hộp_số ≥ τ_đầu_ra/(i·η_hộp_số)
Nếu catalogue đã cho mô-men tại đầu ra hộp số thì không chia35,5 lần nữa để so sánh. Không tính tổn hao hộp số hai lần trong η.

Ở trạng thái đều trên sàn phẳng, thành phần ma mất đi nhưng cản lăn và lực phụ vẫn còn. Khi khởi động, tăng a làm tăng mô-men theo quan hệ tuyến tính. Khi quay tại chỗ, cản trượt tại tiếp xúc và phân bố tải khác mô hình chạy thẳng; báo cáo không lấy bảng mô-men thẳng làm chứng nhận đủ mô-men quay.

Điều kiện bám xấp xỉ F_kéo ≤ μN_chủ_động. Nếu một phần trọng lượng đặt lên bánh phụ, N_chủ_động < mg. Hệ số bám μ, tải bánh và mô-men quán tính yaw chưa biết nên không thể kết luận lực kéo tối đa hoặc tải trọng an toàn chỉ từ tốc độ catalogue.


## 2.9. Độ nhạy mô-men và giới hạn lựa chọn GA25
Bảng dưới chỉ là TÍNH TOÁN với GIẢ ĐỊNH: C_rr=0,02; a=0,25m/s² (lấy mức gia tốc cấu hình làm tình huống phân tích, không phải gia tốc đã đo); η=0,70 là hiệu suất tương đương bảo thủ chưa đo; K=1,5; r=0,034m. Nếu dùng mô-men định mức ở đầu ra hộp số, η cần được định nghĩa lại chỉ cho đoạn từ đầu ra tới bánh, tránh trừ tổn hao hộp số hai lần.

(2.24) τ_chọn = [1,5·m·(0,25+0,02·9,81)·0,034]/(2·0,70) = 0,0162544m N·m
m nhập bằngkg. Đây là mô-men yêu cầu cho mỗi bánh theo giả định chia đều lực.

Bảng 2.3. Độ nhạy theo khối lượng giả định, không phải khối lượng TOTET
|m giả định (kg)|F tổng (N)|τ chọn mỗi bánh (N·m)|
|---|---|---|
|1|0.4462|0.01625|
|2|0.8924|0.03251|
|3|1.3386|0.04876|
|4|1.7848|0.06502|
|5|2.2310|0.08127|

Với m giả định3kg, tăng a từ0 lên0,25 rồi0,50m/s² làm τ_chọn tăng từ khoảng0,02144 lên0,04876 rồi0,07608N·m mỗi bánh. Không được sử dụng mức0,50m/s² này để thay giới hạn robot; nó chỉ minh họa độ nhạy thiết kế.

Người bán ghi “lực kéo định mức0,6kg” và “tối đa3,3kg”. Đơn vịkg là khối lượng, không phải mô-men. Nếu thực sự là kgf thì đó vẫn là lực, muốn tính mô-men cần cánh tay đòn. Chỉ khi có đơn vịkgf·cm mới dùng1kgf·cm=0,0980665N·m. Báo cáo không chuyển0,6kg thành0,6N·m và không tự coi thông số tối đa là định mức liên tục.

Kết luận lựa chọn: GA25 có dạng cơ khí giảm tốc và dải rpm phù hợp cho yêu cầu vận tốc thấp, có encoder để quan sát bánh. Khả năng tải, nhiệt, dòng khởi động và mô-men liên tục CHƯA ĐƯỢC XÁC NHẬN. Không thể tuyên bố “động cơ dư tải” khi thiếu khối lượng xe và dữ liệu mô-men đúng đơn vị.


## CHƯƠNG 3. ĐIỆN–ĐIỆN TỬ VÀ CẤP NGUỒN
3.1. Phân chia chức năng. Raspberry Pi 5 chạy Ubuntu24.04 và ROS2 Jazzy, thực hiện xử lý cảm biến, định vị, lập đường và giao diện. ESP32 đọc encoder, tiếp nhận lệnh có kiểm tra, xuất tín hiệu driver và trả telemetry. Pi giao tiếp với ESP32 qua USB–serial CP2102; UART GPIO16/17 trên ESP32 được dành cho BNO055, không phải đường Pi–ESP32 đang mô tả [S3,S4,S11].

![Hình 3.1. Sơ đồ khối phần cứng từ source và nhật ký. Đây là kết nối chức năng, không thay cho sơ đồ dây vật lý.](SO_DO_HE_THONG/02_khoi_phan_cung.png)

Driver được chú thích là L298N trong robot_config.h. Báo cáo ghi “L298N theo firmware/chú thích wiring”, chưa khẳng định mã bo, phiên bản hoặc số module qua ảnh mạch rõ nét. Việc có hằng số chân không chứng minh firmware đó đang được flash; trạng thái firmware trên đĩa được ghi độc lập.

OLED SSD1306 và cảm biến dòng/áp INA219 của UPS sử dụng I²C1 trên Pi, địa chỉ lần lượt0x3C và0x41 theo nhật ký kiểm tra và cấu hình. Đây là kênh hiển thị/telemetry, không được suy ra thành cơ chế phanh hoặc bảo vệ nguồn đã chứng nhận [S12].


## 3.2. Kiến trúc nguồn và mức logic
![Hình 3.2. Hai nhánh nguồn logic và động cơ. Theo xác nhận cấu hình UPS và nguồn motor riêng; không thể hiện màu dây hoặc bộ chuyển mức chưa có bằng chứng.](SO_DO_HE_THONG/03_nguon.png)

Pi sử dụng Waveshare UPS Module3S, đầu ra hệ thống được mô tả5V/5A; nguồn động cơ riêng. Các mức12,6V và9,0V trong oled_battery.yaml là mốc cấu hình ước lượng mức pin3cell, không phải điện áp đã đo trong phiên báo cáo. Phần trăm pin suy từ điện áp không tương đương đo dung lượng hoặc tình trạng từng cell.

Nguồn động cơ danh định12V phù hợp catalogue GA25, nhưng chưa có số đo điện áp nguồn motor dưới tải, dòng khởi động hoặc nhiệt driver. Nhật ký từng ghi undervoltage trên Pi và lỗi USB; cần phân biệt lỗi nguồn với lỗi điều khiển. Báo cáo không gán nguyên nhân mọi lần mất quyền cho sụt áp, cũng không che sự cố nguồn bằng tăng timeout.

GPIO ESP32 làm việc ở logic3,3V. Firmware có chú thích yêu cầu hạ mức ECHO của HC-SR04 xuống3,3V. Chưa có ảnh/sơ đồ xác minh bộ chia áp hoặc chuyển mức đang lắp, vì thế bảng kết nối đánh dấu cần xác minh, không vẽ thêm mạch giả. Tương tự, không cấp trực tiếp nguồn12V motor lên chân logic.

Mass chung là điều kiện tham chiếu cho các tín hiệu giữa bộ điều khiển và driver không cách ly, nhưng đường mass thực tế, cầu chì, dây nguồn và BMS cần được xác nhận bằng hồ sơ phần cứng. Báo cáo không hướng dẫn mở mạch pin đang cấp điện hoặc bypass bảo vệ UPS. Cutoff vật lý do operator quản lý và đã có xác nhận nghiệm thu trước đây.


## 3.3. Bảng chân động cơ, encoder và IMU
Bảng 3.1. Chân theo firmware trên đĩa /home/nhomtote/esp32_robot
|Thiết bị/chân|ESP32/Pi|Mức/giao thức|Căn cứ|
|---|---|---|---|
|Driver trái PWM; IN1; IN2|GPIO14;18;19|PWM1kHz/8bit; logic3,3V|S3 dòng44–46|
|Driver phải PWM; IN1; IN2|GPIO25;26;27|PWM và chiều|S3 dòng41–43|
|Encoder trái A; B|GPIO34;35|Đếm CHANGE trênA; B lấy chiều|S3 dòng49–50; S4 ISR|
|Encoder phải A; B|GPIO32;33|x2; điện áp đầu ra chưa xác minh|S3 dòng51–52; S4 ISR|
|BNO SDA/TX → RX|GPIO16|UART115200,8N1; module3V3|S3 dòng15; S11|
|BNO SCL/RX ← TX|GPIO17|UART, không phải I²C đang dùng|S3 dòng16; S11|
|ESP32 ↔ Pi|USB CP2102|Serial115200; đường thiết bị do preflight|S1; S11|
|LiDAR C1 ↔ Pi|USB serial|460800baud; LaserScan|S1 sllidar_node|
|OLED/UPS|Pi I²C bus1|0x3C /0x41; chân dây chưa có ảnh|S12|

GPIO34–39 của ESP32 cổ điển không có pull-up nội; source có ghi chú điều này. Không tự vẽ điện trở kéo lên khi chưa có bằng chứng phần cứng. Điện áp cấp encoder và mức A/B phải được phân biệt với mức logic đầu vào ESP32; catalogue motor12V không có nghĩa encoder cũng xuất12V.

Các chân OLED/I²C được mô tả theo bus phần mềm. Ánh xạ chân vật lý Pi chỉ nên ghi sau khi đối chiếu wiring thực; báo cáo không dùng sơ đồ header mặc định để khẳng định dây đang cắm ở đâu. Những điểm chưa biết được giữ nguyên trong phụ lục nguồn.

Dấu motor−1 trong firmware và dấu encoder phải−1 tại ROS không có nghĩa phải đảo dây ngay. Chúng thể hiện các lớp chuẩn hóa hướng đã được kiểm chứng của dự án. Bản báo cáo không thay bất kỳ chân, dấu hay hệ số nào.


## 3.4. Siêu âm và sơ đồ tín hiệu có điều kiện
Bảng 3.2. Xung đột pin siêu âm giữa source và candidate
|Kênh|Firmware trên đĩa S3|Candidate S13|Kết luận|
|---|---|---|---|
|Bật siêu âm|ROBOT_ENABLE_ULTRASONIC=0|=1|Không suy firmware đang flash từ file|
|Trái TRIG/ECHO|−1 /36|13 /36|Không khẳng định dây13 hiện tại|
|Giữa TRIG/ECHO|23 /39|21 /39|Có xung đột pin TRIG|
|Phải TRIG/ECHO|−1 /−1|22 /23|Candidate không là wiring đã xác nhận|

![Hình 3.3. Kết nối tín hiệu có nguồn đối chiếu. Chân motor/encoder/BNO theo S3; bus OLED ở Pi. Các chân siêu âm chưa đồng nhất được giữ ở trạng thái chưa xác minh.](SO_DO_HE_THONG/04_tin_hieu.png)

Robot thực có các cụm siêu âm và gá lắp theo operator. Trong baseline Nav2 hiện hành, chúng là telemetry tùy chọn, không phải điều kiện bắt buộc để mở điều hướng. Báo cáo không mô tả ba siêu âm như lớp tránh vật cản đang hoạt động ổn định khi bằng chứng chưa cho phép.

Điều này cũng giải thích giới hạn hình học: phần gá vẫn là vật thể có thể va chạm ngay cả khi cảm biến chưa tham gia safety pipeline. Footprint chỉ mô tả vùng chiếm chỗ phần mềm; không tự bao hết gá nhô ra. Việc thiết kế lớp bảo vệ bổ sung là định hướng, không phải thay đổi đã triển khai.


## 3.5. Giao thức R1 và điều khiển thấp
Bridge là tiến trình duy nhất sở hữu serial ESP32. Gói R1 mang loại bản tin, trường dữ liệu, sequence và checksum; parser từ chối dữ liệu hỏng thay vì đưa trực tiếp vào odometry hoặc điều khiển. Các luồng TEL và IMU tách biệt về cấu trúc. UART của BNO055 dùng giao thức riêng qua Serial2, sau đó firmware đóng gói IMU vào R1 để đưa về Pi [S4,S6].

Theo cấu hình firmware trên đĩa, chu kỳ điều khiển20ms và telemetry50ms tương ứng mục tiêu50Hz và20Hz; đó là chu kỳ lập lịch, không bảo đảm jitter bằng0. Watchdog lệnh500ms đưa PWM về0 khi chưa có lệnh hoặc lệnh quá cũ. Các lớp phía Pi bổ sung kiểm soát nguồn và proof, không thay thế watchdog độc lập ở ESP32.

Điểm quan trọng khi đánh giá điều khiển: pidOutput() tồn tại với Kp=0,90, Ki=0,35, Kd=0; nhưng updateMotorControl() đang chuẩn hóa targetLinear và targetAngular, trộn trái/phải, rồi gọi mappingPwmForWheel(). Đây là nhánh mapping vòng hở. Encoder vẫn được đo và trả RPM, nhưng không đủ căn cứ viết rằng robot đang điều khiển tốc độ kín PID [S4].

(3.1) u_L = v/v_max − ω/ω_max;  u_R = v/v_max + ω/ω_max
Đây là dạng trộn chuẩn hóa trong source mapping, sau đó chuẩn hóa theo trị tuyệt đối lớn nhất và ánh xạ PWM. Không đồng nhất với quan hệ vận tốc bánh vật lý(2.7).

Hằng số MAX_LINEAR_MPS=0,60 và MAX_ANGULAR_RADPS=5,0 trong header không phải giới hạn vận hành Nav2. MAPPING_MAX_LINEAR_MPS=0,10 và Nav2 max_vel_x=0,10 có vai trò khác; hệ thống còn được chặn bởi policy/MUX/Bridge. Không lấy hằng số lớn nhất tìm thấy để mô tả tốc độ xe hiện tại.

Vì PWM tối thiểu hoạt động110 và ánh xạ mapping có tính phi tuyến theo tải, tốc độ lệnh thấp chưa chắc tạo tốc độ vật lý tương ứng. Đây là giới hạn cần nêu khi giải thích sai số odometry/vận tốc và là lý do phải giữ riêng kết quả đo với giá trị đặt.


## CHƯƠNG 4. ƯỚC LƯỢNG TRẠNG THÁI VÀ ROS 2
4.1. Kiến trúc xử lý. ROS2 Jazzy vận hành trên Ubuntu24.04 của Raspberry Pi5; cấu hình dự án dùng CycloneDDS và ROS_DOMAIN_ID=7. Sensor topics đi vào ước lượng trạng thái và costmap; đường điều khiển đi từ Nav2 qua adapter/MUX rồi Bridge. Web/RViz là giao diện operator, không phải nguồn phát PWM trực tiếp.

![Hình 4.1. Luồng dữ liệu ROS2 và đường lệnh motor. Tổng hợp từ launcher, Bridge, Nav2 và checkpoint Web/RViz25/10 [S1,S2,S7,S14].](SO_DO_HE_THONG/05_ros_data_flow.png)

Bridge cung cấp /odom, raw encoder, RPM, trạng thái an toàn và IMU. LiDAR cung cấp /scan. EKF hợp nhất vận tốc bánh và gyro để tạo /odometry/filtered cùng TF odom→base_link trong chế độ promoted. SLAM hoặc AMCL đảm nhiệm map→odom tùy chế độ; không chạy hai chủ thể này đồng thời cho cùng phép biến đổi.

Topic /cmd_vel là đầu ra điều khiển cuối của MUX. Controller/behavior Nav2 được remap sang cmd_vel_nav, qua smoother và adapter trước khi admission. Một topic có dữ liệu vận tốc không tự chứng minh Bridge đã chấp nhận lệnh hoặc motor đã có PWM; cần xem cả authority, ARM, ACK và telemetry.


## 4.2. TF và quyền sở hữu hệ tọa độ
![Hình 4.2. Chuỗi TF hoạt động theo chế độ: map→odom→base_link→laser. Không tạo thêm world frame trong triển khai chỉ để giống hình lý thuyết.](SO_DO_HE_THONG/06_tf_tree.png)

Theo ý nghĩa frame ROS [R2], odom là tham chiếu liên tục cục bộ nhưng có thể trôi; map là tham chiếu toàn cục có thể được hiệu chỉnh khi định vị. base_link gắn với thân xe. world được dùng như tên khái niệm trong mô hình toán, không có bằng chứng cần một node phát world→map riêng trong TOTET.

Bản URDF trên đĩa còn chứa wheel placeholder tạiY±0,070m và laser_link gốc0. Nếu lấy các giá trị này làm kích thước thật sẽ mâu thuẫn với s=0,218m và launcher laser. Báo cáo chọn r,s trong robot.yaml cho tính toán; chọn phép biến đổi laser được launcher truyền tường minh, không dùng placeholder làm bằng chứng hình học [S1,S8,S9].

Launcher đang lưu z=0,15m và yaw=π cho base_link→laser. Operator cũng xác nhận mặt quét cao150mm so với đất. Hai phát biểu có hệ quy chiếu khác nhau: z trong TF tính từ gốc base_link, trong khi150mm vật lý tính từ sàn. Chưa có cao độ gốc được đo để chứng minh hai giá trị đồng nhất. Báo cáo giữ nguyên cấu hình và ghi rõ giới hạn, không tự sửa yaw hoặc z.

Yaw laserπ không có nghĩa thân xe hướng lùi. Nó mô tả hướng frame cảm biến so với base_link; cần đối chiếu hướng lắp thật và góc scan trước khi thay. Robot vẫn định nghĩa hướng tiến là+X. TF hợp lệ về thời gian và duy nhất về chủ thể là điều kiện quan trọng để LiDAR không bị đặt sai trên bản đồ.


## 4.3. IMU BNO055 và EKF
BNO055 được giao tiếp UART115200 qua GPIO16/17; driver dùng IMUPLUS, không sử dụng heading từ từ kế trong chế độ này. Source giải mã gyro, gia tốc, quaternion và trạng thái hợp lệ, đồng thời theo dõi tuổi dữ liệu. Trạng thái quaternion hợp lệ không tự chứng minh hướng từ tuyệt đối chính xác trong phòng có motor và nguồn [S11].

Cấu hình EKF promoted dùng two_d_mode=true, frequency20Hz, sensor_timeout0,25s. Vector chọn odom0 chỉ bật vận tốc tiến vx từ /odom; vector chọn imu0 chỉ bật vận tốc góc yaw từ /imu/gyro_ekf. Vì vậy không viết EKF đang hợp nhất toàn bộ pose encoder, gia tốc và quaternion nếu các phần tử đó không được bật [S7].

(4.1) x̂ₖ⁻ = f(x̂ₖ₋₁,uₖ);  Pₖ⁻ = FₖPₖ₋₁Fₖᵀ + Qₖ
Bước dự đoán EKF: F là Jacobian của mô hình, Q là nhiễu quá trình. Đây là ký hiệu nguyên lý, không thu gọn toàn bộ state15biến của robot_localization thành chỉ3biến.

(4.2) Kₖ=Pₖ⁻Hₖᵀ(HₖPₖ⁻Hₖᵀ+Rₖ)⁻¹; x̂ₖ=x̂ₖ⁻+Kₖ(zₖ−h(x̂ₖ⁻))
Bước hiệu chỉnh dùng đo z, mô hình h và covarianceR; K cân bằng tin cậy giữa dự báo và cảm biến.

EKF cải thiện tính liên tục và tận dụng gyro khi encoder yaw không ổn định. Nó không tạo ra thông tin độc lập về vị trí toàn cục, không loại bỏ trượt bánh tuyệt đối và không thay cho AMCL. Covariance trong cấu hình gồm những giá trị bảo thủ/tạm thời; không gọi là ma trận nhiễu đã nhận dạng đầy đủ từ thực nghiệm.

Kết quả quay24/10 có wheel yaw56,36°, EKF95,23° và gyro94,81°. EKF gần gyro vì gyro là đầu vào trực tiếp; không được lấy hai kết quả gần nhau làm hai xác nhận độc lập. Góc vật lý do operator đối chiếu mốc ngoài ROS chỉ xấp xỉ90°, không phải chuẩn đo góc có độ phân giải đã biết.


## 4.4. SLAM và lưới chiếm chỗ
Occupancy Grid chia mặt phẳng thành các ô; mỗi ô biểu diễn mức tin cậy có vật cản hoặc chưa biết. Tia LiDAR cung cấp bằng chứng đường tia đi qua và điểm phản xạ. Bản đồ2D là lát biểu diễn của môi trường, không mô tả đầy đủ mặt bàn, vật cản thấp hoặc vật thể nằm ngoài mặt quét.

(4.3) lₖ(c)=lₖ₋₁(c)+log[p(c|zₖ)/(1−p(c|zₖ))]−l₀(c)
Dạng log-odds minh họa nguyên lý cập nhật occupancy cho ôc; không khẳng định đây là toàn bộ thuật toán nội bộ SLAM Toolbox.

SLAM đồng thời ước lượng quỹ đạo và bản đồ. Wheel odom/IMU cung cấp dự đoán cục bộ; scan matching so khớp các quan sát LiDAR; đóng vòng giúp giảm sai lệch tích lũy khi quay lại vùng đã đi qua. Trong TOTET, launcher mapping promoted chọn slam_tuned.yaml: CeresSolver, mode=mapping và /scan_filtered làm đầu vào. Bản slam_online_async.yaml còn trên đĩa là cấu hình khác, không được dùng thay tham số tuned [S9,S15]. Bộ lọc range/speckle tạo /scan_filtered; ngưỡng range0,15–10m là cấu hình xử lý và khác với chiều cao quét150mm [S38].

Bảng 4.1. Tham số SLAM từ YAML dự án
|Tham số|Giá trị cấu hình|Ý nghĩa|
|---|---|---|
|resolution|0,05m/ô|Kích thước ô lưới|
|map_update_interval|2,0s|Chu kỳ cập nhật bản đồ đặt|
|minimum_travel_distance / heading|0,10m /0,05rad|Ngưỡng chuyển động dùng cho cập nhật|
|minimum_time_interval|0,2s|Ngưỡng thời gian giữa xử lý scan|
|max_laser_range|16,0m|Giới hạn xử lý cấu hình, không phải tầm đo thực chứng minh|
|do_loop_closing|true|Bật tìm đóng vòng|
|loop_search_maximum_distance|3,0m|Vùng tìm tương quan đóng vòng|

Không diễn giải resolution5cm thành độ chính xác vị trí5cm. Sai số đồng bộ, TF, phản xạ kính, chuyển động vật thể, trượt bánh và nhiễu đều ảnh hưởng chất lượng bản đồ. Việc lưu được YAML/PGM không tự chứng minh map phù hợp với vị trí robot đang đứng; operator phải chọn đúng môi trường.


## 4.5. Bản đồ đã lưu và định vị AMCL
![Hình 4.3. Hai bản đồ thật đọc từ PGM trong workspace; trái là map10/10, phải là map23/10. Không dùng hình mô phỏng thay dữ liệu SLAM.](SO_DO_HE_THONG/07_ban_do_that.png)

Map totet_20261010_102243 có104×105ô, resolution0,05m/ô, origin[−1,457;−3,192;0]; kích thước miền lưới5,20×5,25m. Map totet_ekf_test_20261023_081441 có464×259ô, origin[−13,670;−6,605;0], miền23,20×12,95m. Kích thước miền không phải diện tích sàn hoàn toàn đã quan sát [S16,S17].

Log map_server lịch sử và BT navigator ngày11/10 gắn Goal SUCCESS với map10/10. Map23/10 được lưu và operator duyệt trong phiên khác, nhưng không được dùng tên “map lớn” để thay bằng chứng thành công của map10/10. Ngày24/10 hệ thống đổi lại map10/10 phù hợp vị trí xe; các Goal thành công tiếp theo giữ map này [S18,S19].

AMCL dùng bộ lọc hạt để ước lượng pose trên bản đồ tĩnh dựa trên scan và chuyển động. Cấu hình là DifferentialMotionModel, likelihood_field,300–1200hạt, max_beams60, update_min_d0,05m và update_min_a0,10rad. Initial Pose do operator đặt là giả thuyết khởi tạo, không phải phép đo tự động đã chính xác.

Khi nhấc robot sang vị trí khác, odometry không thể tự nhận ra chuyển dời đó. Quy trình đã xây dựng là STOP/hủy Goal, DISARM, đặt Initial Pose mới qua Web hoặc RViz, chờ AMCL/TF hợp lệ rồi khôi phục quyền. Không cần lập bản đồ lại chỉ để đổi vị trí xuất phát trong cùng môi trường.


## CHƯƠNG 5. NAV2 VÀ HOẠCH ĐỊNH TOÀN CỤC
5.1. Vai trò của Nav2. Nav2 tổ chức planner, controller, behavior, smoother, map server, AMCL và BT navigator theo lifecycle. Tám thành phần ACTIVE và navigation_ready=true là điều kiện sẵn sàng phần mềm được ghi trong checkpoint, không tự đồng nghĩa robot đã ARM hoặc có quyền chuyển động [S14,S20].

Planner GridBased dùng nav2_navfn_planner::NavfnPlanner với use_astar=false, tolerance0,10m và allow_unknown=true. Vì use_astar=false, cấu hình chọn nhánh mở rộng Dijkstra của Navfn; không mô tả robot đang chạy A* toàn cục chỉ vì benchmark AI có một tracker A* [S2,R3].

(5.1) J(π)=Σ c(i,j);  g(j)=min[g(j),g(i)+c(i,j)]
Nguyên lý đường chi phí nhỏ trên lưới và phép nới lỏng Dijkstra. Chi phí cạnh phản ánh khoảng cách/chi phí ô, không chỉ khoảng cách Euclid tới đích.

Planner xây dựng trường chi phí/potential trên global costmap rồi trích đường tới Goal. Dijkstra không dùng heuristic tới đích như A*; ưu điểm là phương pháp ổn định, nhưng bản đồ chi tiết và lớn làm tăng số ô cần xử lý. Navfn thiết kế chủ yếu cho robot xấp xỉ tròn trong quy hoạch toàn cục, nên footprint không tròn và phần nhô ra vẫn cần xem xét ở kiểm tra cục bộ [R3].

allow_unknown=true cho phép planner xét vùng chưa biết theo cơ chế của plugin; không có nghĩa vùng đó đã an toàn. Preview đường chỉ chứng minh planner tìm được một đường trên costmap tại thời điểm đó, không chứng minh robot sẽ hoàn thành hoặc vật cản ngoài mặt quét không tồn tại.

Khi đầu vào Goal bị đổi, bản đồ hoặc source hết quyền, hệ thống cần quản lý trạng thái và hủy/khóa phù hợp. Không tự gửi lại Goal cũ sau reconnect. Điều này là yêu cầu điều khiển hệ thống, khác với tối ưu thuật toán tìm đường.


## 5.2. Costmap, ObstacleLayer và InflationLayer
Bảng 5.1. Cấu hình costmap thực tế [S2]
|Thành phần|Local|Global|
|---|---|---|
|Frame / vùng|odom; rolling2×2m|map; toàn bản đồ|
|Resolution|0,05m|0,05m|
|Update / publish|5Hz /2Hz|1Hz /1Hz|
|Lớp|Obstacle + Inflation|Static + Obstacle + Inflation|
|Nguồn quan sát|/scan LaserScan|/scan LaserScan|
|Obstacle / raytrace max|2,5m /3,0m|2,5m /3,0m|
|Marking / clearing|true /true|true /true|
|Inflation / scaling|0,15m /4,0|0,15m /4,0|
|Footprint / padding|X±0,07;Y±0,13m /0,02m|Giống local|

ObstacleLayer đánh dấu điểm phản xạ và dùng raytracing để xóa vật cản khi có quan sát phù hợp. Người vận hành đã thử đặt/bỏ vật cản, quan sát LiDAR/costmap cập nhật. Đây là chứng cứ chức năng cập nhật dữ liệu; không tương đương nghiệm thu mọi quỹ đạo tránh vật cản khi xe đang chạy.

InflationLayer mở rộng trường chi phí quanh ô vật cản để planner/controller tránh đi sát. Giá trị0,15m không phải khoảng hở đảm bảo cho mọi điểm của robot. Footprint có bán kính bao danh định√(0,07²+0,13²)≈0,14765m; nếu cộng padding vào nửa kích thước, bán kính bao≈√(0,09²+0,15²)=0,17493m. Không lấy0,15m làm bằng chứng bao phủ mọi gá cảm biến.

Mặt bàn có thể nằm trên mặt quét, còn chân bàn xuất hiện dưới dạng các cụm phản xạ nhỏ. Đường giữa chân bàn hợp lệ trong costmap vẫn có thể va phần thân/gá ở độ cao khác. Có vật cản trên costmap không đảm bảo mọi trajectory được kiểm tra đúng toàn bộ hình bao thực; cần xem độ phân giải, timing, critic và hình học.

Báo cáo giữ nguyên inflation0,15m và các cấu hình đã chạy; không tự tăng tham số để làm đẹp kết quả. Keepout toàn vùng bàn hoặc lớp kiểm tra va chạm độc lập là hướng nâng cấp có kiểm chứng, không phải chức năng được tuyên bố đã triển khai.


## 5.3. DWB và lựa chọn quỹ đạo cục bộ
DWB sinh các ứng viên vận tốc/quỹ đạo rồi chấm điểm bằng các critic. Cấu hình TOTET dùng FollowPath = dwb_core::DWBLocalPlanner, controller_frequency10Hz, vx_samples12, vy_samples1, vtheta_samples16 và sim_time1,2s. Không gọi toàn bộ thuật toán là PID bám đường; DWB là bộ chọn hành động cục bộ dựa trên quỹ đạo và chi phí [S2,R4].

(5.2) J_local(τ)=Σ w_k·C_k(τ), với τ thuộc tập quỹ đạo hợp lệ
Ký hiệu tổng quát cho chấm điểm critic; quỹ đạo không hợp lệ bị loại. w_k là trọng số, không phải xác suất an toàn.

Bảng 5.2. Critic và giới hạn DWB được cấu hình
|Mục|Giá trị|Ý nghĩa thực tế|
|---|---|---|
|BaseObstacle.scale|0,02|Điểm chi phí vật cản; không tự chứng minh kiểm tra toàn polygon|
|PathAlign /PathDist|24 /24|Ưu tiên hướng và khoảng cách tới đường|
|GoalAlign /GoalDist|18 /18|Ưu tiên tiếp cận Goal|
|RotateToGoal.scale /slowing|24 /4|Hành vi xoay khi gần Goal|
|Oscillation|Có trong danh sách|Giảm dao động lệnh theo critic|
|v_x /ω tối đa|0,10m/s /0,30rad/s|Trần lệnh, không là số đo|
|a_x /a_θ|0,25m/s² /0,50rad/s²|Gia tốc cấu hình|
|decel_x /decel_θ|−0,30 /−0,60|Giảm tốc cấu hình|

Danh sách critic có BaseObstacle, không có ObstacleFootprint được khai báo tường minh. Vì vậy không khẳng định mọi quỹ đạo đã được đánh giá va chạm đa giác đầy đủ chỉ vì costmap có footprint. Cần phân biệt các lớp sinh costmap và các critic cụ thể đang chấm quỹ đạo.

Với tốc độ0,10m/s, khoảng nhìn trước danh định1,2s tương ứng0,12m dịch chuyển thẳng, chưa kể động học quay. Lựa chọn giới hạn thấp hỗ trợ vận hành có giám sát, nhưng vẫn không đủ nếu phần nhô ra chưa được mô hình hóa hoặc dữ liệu scan/TF bị trễ.


## 5.4. Behavior Tree, replanning và trạng thái Goal
BT totet_nav_direct.xml sử dụng PipelineSequence, ControllerSelector, PlannerSelector, RateController1Hz bao ComputePathToPose và FollowPath. Đường có thể được tính lại trong khi controller bám đường. expected_planner_frequency5Hz trong YAML là tham số kỳ vọng của planner server, không phải tần số replanning do BT thực tế yêu cầu [S2,S21].

BT này không chứa RecoveryNode hoặc chuỗi phục hồi Spin/BackUp được gọi tự động. behavior_server có plugin spin, backup, drive_on_heading và wait không đồng nghĩa các hành vi đó luôn được BT kích hoạt khi mắc kẹt. Đây là khác biệt quan trọng với các hình minh họa Nav2 tiêu chuẩn trên mạng.

Progress checker yêu cầu dịch chuyển ít nhất0,05m trong15s. Goal checker dùng xy_goal_tolerance0,10m và yaw_goal_tolerance0,70rad (~40,1°), stateful=true. Vì dung sai hướng khá rộng, Goal SUCCEEDED không chứng minh thân xe đạt góc đích chính xác cao.

Ngày24/10 có lỗi FAILED_TO_MAKE_PROGRESS(105): controller nhận path nhưng MUX không xuất vận tốc do chưa có quyền/ARM. Sau15s không tiến, FollowPath abort; API chuyển trạng thái điều hướng FAILED và command FAULT. Đây không phải bằng chứng planner hoặc encoder hỏng. Chẩn đoán đúng cần đối chiếu Nav2→MUX→Bridge→PWM thay vì chỉ thấy “đã nhận Goal” [S22].

Sau khi khắc phục cơ chế phiên và đường quyền, operator xác nhận RViz chạy được nhiều Goal. Bản sửa ZERO/250ms giữ owner/ARM khi nhận ZERO hợp lệ; lệnh nonzero quá cũ vẫn bị deadman thu hồi. ZERO kết thúc thao tác khác với heartbeat chết hoặc authority hết hạn [S20].

Những kết quả này cho thấy state machine và bảo vệ lệnh là một phần của triển khai robot di động, không phải phần phụ sau planner. Báo cáo giữ cả lỗi đã phát hiện và giới hạn còn lại để kết quả có thể tái kiểm chứng.


## 5.5. Web, RViz và quy trình vận hành có bảo vệ
Web hiển thị map, pose, scan/trạng thái, cho chọn Goal và preview đường; operator xác nhận trước khi gửi NavigateToPose. RViz dùng 2D Goal Pose để chọn vị trí/hướng. Trong bản dual25/10, /goal_pose được API gate kiểm tra rồi mới forward sang /navigation/rviz_goal_admitted tới BT; đường này không tạo nguồn /cmd_vel thứ hai [S14].

Chỉ một mode WEB hoặc RVIZ sở hữu phiên NAV2 tại một thời điểm. Grant gắn với signed review, map, session và epoch; MUX phải SELECTED, STOP proof mới và ARM hợp lệ trước chuyển động. HTTP200, Nav2 READY và WebSocket CONNECTED là những trạng thái khác nhau, không dùng thay cho motion authority.

Khi chuyển mode hoặc đặt robot lại bằng tay, hệ thống chặn Goal mới, hủy Goal nếu có, STOP/DISARM và xác minh ZERO trước khi cập nhật Initial Pose hoặc cấp phiên mới. Không giữ ARM cũ tự động qua chuyển nguồn. Operator đã xác nhận thao tác đổi vị trí và tiếp tục định vị/Goal hoạt động trên xe; báo cáo ghi đây là xác nhận vận hành, chưa có phép đo độ chính xác tái định vị độc lập.

![Hình 5.1. Ảnh Web lịch sử lấy từ live_1366x768.png ngày11/10. Minh họa giao diện có trong hồ sơ; không dùng ảnh này làm bằng chứng phiên hiện tại hoặc một Goal mới.](SO_DO_HE_THONG/09_web_historical.png)

Các bản frontend sau11/10 có thay đổi; hình5.1 không được chú thích là giao diện mới nhất26/10. Nếu cần ảnh bìa/ảnh RViz đúng phiên nộp bài, chèn ảnh gốc đã có hoặc ảnh operator cung cấp, không dựng trạng thái READY/SUCCEEDED giả.


## 5.6. Kết quả encoder, vận tốc và quay góc
Bảng 5.3. Thực nghiệm có nguồn và giới hạn diễn giải
|Thử nghiệm|Phương pháp / điều kiện|Kết quả|Giới hạn|
|---|---|---|---|
|CPR encoder|Quay tay10vòng; đếm x2|Trái747,8; phải749,2count/vòng|Không suy ra độ chính xác vị trí toàn cục|
|Chạy thẳng24/10 07:34bag|Lệnh0,10m/s; đo hành trình hai bên|Operator58cm/65cm|Chưa khớp endpoint thời gian với bag|
|Ba cửa sổ nonzero|Phân đoạn timestamp lệnh trong bag|Odom19,788;2,158;7,155cm|Không coi là3lần nhấn phím đã xác minh|
|Cửa sổ đầu→ZERO cuối|Gồm2ZERO gaps giữa các đoạn|Odom31,534cm;EKF31,333cm|Không so trực tiếp với58/65cm|
|Quay24/10 10:10:52bag|So hướng ngoài ROS≈90°|Wheel56,36°;EKF95,23°;gyro94,81°|Góc thực xấp xỉ, không chuẩn đo chính xác|

Mục tiêu các thử nghiệm là kiểm tra khả năng quan sát chuyển động, hướng quay và độ phù hợp cho vận hành có giám sát. Dữ liệu cho thấy encoder và IMU có thông tin chuyển động, đồng thời bộc lộ chênh lệch giữa yaw bánh và yaw gyro/EKF. Việc chấp nhận tương đối của operator không xóa chênh lệch này khỏi báo cáo.

Sai khác5,23° và4,81° so với mốc danh định90° chỉ có ý nghĩa tham khảo. Không báo sai số quay chính xác5,23° khi góc ngoài ROS chỉ được ước lượng. Tương tự, không tính phần trăm sai số quãng đường bằng cách chia31,534cm cho trung bình58/65cm vì các đoạn đo chưa đồng bộ.

Các số liệu được lấy từ FINAL_REVIEW_TABLE.md và checkpoint odometry đã chốt [S23,S24]. Hồ sơ PARTIAL cũ được giữ như lịch sử, nhưng trạng thái nghiệm thu hiện hành đã hoàn tất theo xác nhận operator. Đủ bằng chứng cho quy trình giám sát không đồng nghĩa đã có mọi phép đo độ chính xác định lượng.


## 5.7. STOP dưới tải và quan sát thực tế
Mục tiêu: kiểm tra phản ứng dừng sau thao tác Space tại tốc độ lệnh0,10m/s. Operator cho biết bánh trái đi tổng46cm, bánh phải52cm, nhấn Space thì xe dừng ngay và không trôi thấy được. Đây là tổng hành trình trước/during thử, không phải quãng phanh. Bag đúng phiên là20261024T082058_675954Z_straight [S25].

Bảng 5.4. Timeline STOP từ dữ liệu đã có
|Mốc|Thời gian / độ trễ|Cách diễn giải|
|---|---|---|
|ZERO cuối|08:22:05,892690 UTC|Timestamp ghi nhận bag|
|MUX Priority STOP|08:22:05,919018 UTC|DISARM, ownerNone trong trace|
|Hai PWM bằng0|~72,73ms sauZERO|Telemetry phản hồi, không phải thời gian phanh vật lý|
|Odom linear/angular0|~313,03ms sauZERO|Vận tốc suy từ dữ liệu và sampling|
|Quan sát operator|Dừng ngay, không trôi thấy được|Định tính, không gán0ms/0cm|

![Hình 5.2. Contact sheet từ video STOP thật24/10 đã lưu. Các mốc giây là thời gian video, không mặc định đồng bộ với ROS bag.](SO_DO_HE_THONG/08_video_stop_that.jpg)

Video186khung hình, thời lượng6,233s theo hồ sơ; tiếng Space do operator xác nhận. Phân tích có điều kiện gợi khoảng0,15–0,35s nếu peak âm thanh đầu là Space, nhưng thiếu đồng bộ và thang đo để chứng nhận thời gian/quãng phanh. Báo cáo không đưa khoảng này thành giới hạn an toàn bảo đảm. Chính sách0,10m/s sau sửa dùng STOP chức năng có evidence, không yêu cầu bịa số phanh.


## 5.8. Goal thành công, lỗi và giới hạn tránh vật cản
Bảng 5.5. Chứng cứ điều hướng và mức kết luận
|Sự kiện|Bằng chứng|Kết luận được phép|
|---|---|---|
|11/10:2Goal thành công|BT log:13:40:53,376 và13:55:42,337UTC|Nav2 báo Goal succeeded; map10/10 theo map_server|
|24/10UTC:3Goal thành công|BT log:19:07:40,563;19:07:54,355;19:08:42,559|Thành công thật được operator xác nhận; không tự suy tỷ lệ toàn bộ phiên|
|25–26/10:Web/RViz +đổi pose|Xác nhận trực tiếp operator; source dualworkflow|Đã vận hành được trên xe; thiếu thống kê lặp định lượng|
|Đặt/bỏ vật cản|Operator quan sát LiDAR/costmap; evidence23–24/10|Chức năng marking/clearing được kiểm tra|
|Va chân bàn/gá cảm biến|Operator báo đã xảy ra|Tránh vật cản chưa tuyệt đối; cần mô hình bao đầy đủ|

Tỷ lệ thành công tổng thể của Nav2 chưa được tính vì chưa có bộ đếm đầy đủ mọi Goal, điều kiện bắt đầu và các lần lỗi/hủy trong cùng protocol. Chỉ đếm ba dòng SUCCEEDED rồi tuyên bố100% là sai phương pháp. Unit tests PASS cũng không thay số lần chạy vật lý.

Có thể xảy ra va chạm dù scan thấy chân bàn: footprint chưa bao hết phần nhô, critic/costmap chưa phản ánh toàn bộ hình chiếm chỗ, độ phân giải làm mất chi tiết, TF hoặc đo bị trễ, và vận tốc thực khác lệnh. Đây là các cơ chế cần kiểm tra; chưa có log đồng bộ thời điểm va chạm để quy một nguyên nhân duy nhất.

Giới hạn mặt quét0,15m làm hệ thống không quan sát đầy đủ vật cản thấp hoặc mặt bàn cao. Một bản đồ2D đúng tại mặt quét không bảo đảm an toàn3D. Cần giữ kết luận vừa đủ: robot đã tự hành tới Goal trong các phiên đã ghi, nhưng vẫn tồn tại tình huống va chạm và phạm vi kiểm chứng có giới hạn.


## CHƯƠNG 6. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN
6.1. Kết quả đạt được. Dự án đã tích hợp robot vi sai thực với Pi5, ESP32, GA25 có encoder, LiDAR, BNO055 và ROS2 Jazzy; thiết lập chuỗi odometry–EKF–TF, SLAM, AMCL và Nav2. Operator đã điều khiển nhiều Goal qua RViz và Web, đồng thời đặt lại vị trí xuất phát trong cùng bản đồ. Log gốc lưu các lần Goal succeeded, không chỉ trạng thái READY.

Đóng góp kỹ thuật nằm ở việc kết nối đầy đủ các tầng: chuẩn hóa chiều encoder, dùng hệ số x2 hiệu chuẩn, phân quyền TF, chọn đúng map, điều phối nguồn lệnh và kiểm tra STOP/ACK. Các lỗi deadman sauZERO, Goal nhận nhưng motor không chạy, stale callback và sai trạng thái phiên đã cho thấy tính đúng đắn của planner phải đi cùng tính đúng đắn của đường chấp hành.

6.2. Hạn chế. Chưa có khối lượng, trọng tâm, mô-men GA25 định mức đúng đơn vị và hình bao đầy đủ. Source firmware trên đĩa có nhánh mapping vòng hở và khác candidate siêu âm; chưa xác minh binary đang flash trong phiên lập báo cáo. Dữ liệu quãng đường/góc/STOP có giới hạn đồng bộ hoặc độ chính xác, không được lấp bằng giả định không ghi nhãn.

6.3. Ưu tiên phát triển. Bảo vệ baseline đã chạy, trước tiên hoàn thiện hồ sơ hình bao và quan hệ lệnh–vận tốc thực trong một kế hoạch thử được phê duyệt riêng. Tách nghiệm thu phần mềm khỏi nghiệm thu va chạm vật lý. Các đề xuất keepout, kiểm tra collision độc lập hoặc điều khiển bánh kín phải được kiểm chứng offline rồi mới xem xét triển khai; báo cáo này không thực hiện các thay đổi đó.

Chương AI sau đây chỉ là định hướng nghiên cứu độc lập. Không dùng AI để che thiếu thông tin hình học hoặc bỏ watchdog. Khi phương án mới chưa chứng minh tốt hơn hệ thống tham chiếu trong phạm vi phù hợp, tiếp tục giữ Nav2 làm nền tảng điều khiển thực.


## 6.4. Kiến trúc nghiên cứu Deep Reinforcement Learning
Dự án TOTET Navigation AI V1 nằm tại robot_ws/totet_nav_ai_v1, là symlink tới môi trường nghiên cứu riêng. Policy PPO được huấn luyện từ đầu trong mô phỏng vi sai; không dùng mô hình này để điều khiển PWM, MUX hoặc motor. Ý tưởng hybrid để Nav2 phụ trách global path, còn AI học bám local waypoint và phản ứng theo LiDAR.

Observation85D gồm36giá trị khoảng cách LiDAR,36cờ valid và13đặc trưng đích cục bộ, vận tốc, hành động trước, lookahead đường. Actor/critic dùng MLP128–128. Action gồm vận tốc tiến và quay, bị giới hạn0,10m/s và trần góc/gia tốc của cấu hình. Input cần được chuẩn hóa nhất quán giữa mô phỏng và dữ liệu thật.

Curriculum đi từ không gian mở tới vật cản, hành lang, nhiều phòng và đường dài. Horizon được tính theo chiều dài đường và tốc độ hợp lệ để tránh bài toán bất khả thi do episode quá ngắn. Auto-training có ngân sách bước/thời gian, validation riêng, checkpoint BEST/LATEST, optimizer/RNG và dừng có kiểm soát; không gọi dịch vụ AI trực tuyến trong vòng lặp.

Phạm vi classroom mới chỉ xét vật cản cao, tĩnh, giao với mặt quét0,15m. Loại vật cản thấp ra khỏi benchmark là xác định phạm vi nghiên cứu, không phải nâng năng lực cảm nhận của policy. Vẫn có vấn đề góc tia rời rạc, che khuất, nhiễu và khác biệt giữa chân bàn mô phỏng với vật thật.

Benchmark dùng A* để tạo đường tham chiếu và tracker đơn giản; đây KHÔNG phải Nav2 Navfn+DWB. Bởi vậy kết quả so sánh trong chương này không được trình bày thành “PPO tốt hơn/kém hơn Nav2 thật” nếu chưa có mô phỏng Nav2 độc lập cùng scenario.


## 6.5. Kết quả mô phỏng và suy giảm V2
Bảng 6.1. Kết quả AI độc lập với thí nghiệm robot thật
|Mô hình / tập|Thành công|Va chạm|Timeout|
|---|---|---|---|
|V1 BEST330k;50classroom test|39/50 (78%)|11/50 (22%)|0/50|
|A* tracker; cùng50scenario|50/50 (100%)|0/50|0/50|
|V2 BEST340k;20validation|16/20 (80%)|4/20 (20%)|0/20|
|V2 390k;20validation|0/20|8/20 (40%)|12/20 (60%)|

![Hình 6.1. Benchmark mô phỏng50phòng học, không phải kết quả Nav2 thật. Nguồn chương trình và traces tại logs/totet_ai_classroom_20261026.](SO_DO_HE_THONG/10_ai_simulation.png)

V1 có11va chạm tường, trong đó9gầnGoal và2khi xoay hướng ban đầu;16–19tia đầu vào mỗi trường hợp có khoảng cách phù hợp với tường. Vì vậy thiếu vật cản thấp trong LiDAR không giải thích các lỗi này. PPO thường vẫn tiến gần0,10m/s khi đang cần điều chỉnh hướng.

V2 là nhánh thay reward/phân bố môi trường có version riêng, không resume tương đương. File validation thực tế xác nhận BEST340k và suy giảm390k như bảng6.1 [S27]. Ngưỡng collision≤5% không đạt ở cảhai. Không chọn checkpoint chỉ vì nhiều bước hơn hoặc mean reward cao; không dùng finaltest để chọn hyperparameter.

Các tỷ lệ trên có cỡ mẫu hữu hạn và điều kiện tổng hợp. Không dùng chúng dự đoán tỷ lệ tránh vật cản trong phòng học thật; baseline Nav2 không bị thay bởi các checkpoint này.


## 6.6. Shadow Mode và lộ trình kiểm chứng
Shadow Mode được chuẩn bị như một observer ROS2: đọc /scan, odometry, TF và đường Nav2; tính gợi ý rồi xuất diagnostic/debug. Payload có quỹ đạo dự kiến ngắn, không publish /cmd_vel hoặc /cmd_vel_nav, không gửi Goal và không ARM. Mô hình lỗi phải không ảnh hưởng đường Nav2 đang vận hành.

BEST330k đã xuất ONNX và kiểm tra parity với policy gốc; sai lệch tối đa trên bộ input kiểm tra khoảng2,98×10⁻⁷. Độ trễ model-only đo offline trên Pi5 nhỏ không chứng minh hệ thống thời gian thực đã đạt yêu cầu: cần tính cả scan, TF, path freshness và cơ chế ngắt inference bị treo.

Các blocker hiện tại là chất lượng benchmark chưa ổn định, hành vi quay gần tường/Goal, hợp đồng dữ liệu scan rời rạc so với sensor thật, freshness của đường và lớp kiểm tra va chạm độc lập. Shadow live chưa được chạy trong phiên này. Chỉ khi đánh giá độc lập đủ tốt mới xem xét observer trên robot; vẫn chưa cho policy quyền điều khiển motor.

Camera, perception3D hoặc sensor fusion có thể bổ sung trong tương lai để quan sát phần môi trường ngoài mặt quét. Việc thêm cảm biến phải đi kèm calibration, đồng bộ thời gian, mô hình nhiễu và kiểm chứng; không chỉ nối thêm dữ liệu vào mạng rồi mặc định tăng an toàn.

Kết luận chung: TOTET đã có nền tảng Nav2 hoạt động thật và bài học kỹ thuật có thể kiểm chứng. Hướng AI có giá trị nghiên cứu nhưng chưa đủ thay thế local controller. Nâng cấp nên được đánh giá bằng đến đích, va chạm, khoảng hở, độ trễ và độ ổn định trên tập độc lập, đồng thời giữ đầy đủ cơ chế dừng và quyền vận hành.
