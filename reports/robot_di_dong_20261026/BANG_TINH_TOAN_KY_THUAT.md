# Bảng tính toán kỹ thuật TOTET

Các phép thay số là tính toán thiết kế; không phải lần đo/chạy mới.
## Công thức (2.1)
a_y = v·ω;  M_lật = m·a_y·h_G;  M_phục_hồi ≈ m·g·b
a_y [m/s²] là gia tốc ngang khi quay ổn định; h_G [m] là độ cao trọng tâm; b [m] là khoảng cách từ hình chiếu trọng tâm tới mép đa giác đỡ. Điều kiện gần đúng M_lật < M_phục_hồi chỉ dùng khi biết hình học đỡ và bỏ qua xóc.

## Công thức (2.2)
C = 2πr = 2π·0,034 = 0,2136283 m/vòng
C là chu vi bánh. Tính toán giả sử bán kính lăn hiệu dụng bằng bán kính cấu hình; biến dạng lốp và trượt chưa được lượng hóa.

## Công thức (2.3)
v_bánh = C·n/60;   n = 60·v_bánh/C
n [rpm] là vòng/phút tại đầu ra hộp số/bánh, không phải tốc độ trục motor trước hộp số.

## Công thức (2.4)
n(v=0,10) = 60·0,10/0,2136283 = 28,086 rpm
Khi đi thẳng lý tưởng, cả hai bánh cần khoảng28,09 rpm.

## Công thức (2.5)
v_L = rΩ_L;   v_R = rΩ_R
Đổi tốc độ góc đầu ra hộp số thành vận tốc tiếp tuyến bánh.

## Công thức (2.6)
v = (v_R + v_L)/2;   ω = (v_R − v_L)/s
Động học thuận: tốc độ tâm trục bánh và tốc độ quay thân. v_R > v_L cho ω > 0, tức quay trái.

## Công thức (2.7)
v_L = v − sω/2;   v_R = v + sω/2
Động học nghịch: từ lệnh thân xe suy ra vận tốc bánh cần đạt.

## Công thức (2.8)
Ω_L = (v − sω/2)/r;   Ω_R = (v + sω/2)/r
Dùng để thiết kế điều khiển tốc độ bánh hoặc kiểm tra tính nhất quán đơn vị; không khẳng định firmware mapping hiện tại thực hiện kín các mục tiêu này.

## Công thức (2.9)
−ẋ·sinθ + ẏ·cosθ = 0
Thành phần vận tốc ngang bằng0 trong giả thiết không trượt. Robot vẫn có thể đổi y toàn cục bằng quay rồi tiến, không cần vận tốc ngang tức thời.

## Công thức (2.10)
ẋ = v cosθ;   ẏ = v sinθ;   θ̇ = ω
Phương trình trạng thái với đầu vào u = [v, ω]ᵀ.

## Công thức (2.11)
q̇ = [(r/2)(Ω_R+Ω_L)cosθ, (r/2)(Ω_R+Ω_L)sinθ, (r/s)(Ω_R−Ω_L)]ᵀ
Kết hợp động học thuận với biểu diễn trong hệ cố định.

## Công thức (2.12)
xₖ₊₁ = xₖ + vₖΔt cosθₖ; yₖ₊₁ = yₖ + vₖΔt sinθₖ; θₖ₊₁ = wrap(θₖ + ωₖΔt)
Euler tiến là cách xấp xỉ đơn giản. wrap đưa góc về khoảng tương đương quanh[−π,π].

## Công thức (2.13)
N_x1 = 11×35,5 = 390,5;  N_x2 = 2×11×35,5 = 781;  N_x4 = 4×11×35,5 = 1562
x1: một cạnh trên một kênh; x2: cả hai cạnh của một kênh; x4: cả hai cạnh của hai kênh. Đây là quy ước lý thuyết khi11là chu kỳ/kênh.

## Công thức (2.14)
ε_L = (747,8−781)/781×100% = −4,251%; ε_R = (749,2−781)/781×100% = −4,072%
Sai lệch so với dự báo catalogue, không tự quy thành mất xung: tỷ số hộp số danh định, định nghĩa xung và thao tác đo đều có thể đóng góp.

## Công thức (2.15)
k_L = 2πr/C_L = 0,000285676 m/count; k_R = 2πr/C_R = 0,000285142 m/count
Tương ứng0,285676 và0,285142mm/count theo bán kính cấu hình.

## Công thức (2.16)
Δl_L = k_L·σ_L·Δc_L;  Δl_R = k_R·σ_R·Δc_R
Δc là chênh lệch count đã xử lý vòng số nguyên; σ chuẩn hóa dấu theo cấu hình. Δl [m] là quãng đường có dấu từng bánh.

## Công thức (2.17)
v_L = Δl_L/Δt;  v_R = Δl_R/Δt;  n_i = 60·Δc_i/(C_i·Δt)
Tốc độ phải dùng Δt thực, không giả định mọi gói serial đến đúng chu kỳ. Công thức rpm cần cùng quy ước dấu đã chuẩn hóa.

## Công thức (2.18)
Δd = (Δl_R+Δl_L)/2;   Δθ = (Δl_R−Δl_L)/s
Biến đổi quãng đường bánh thành chuyển dời tâm và góc quay trong một mẫu.

## Công thức (2.19)
xₖ₊₁=xₖ+Δd cos(θₖ+Δθ/2); yₖ₊₁=yₖ+Δd sin(θₖ+Δθ/2)
Tích phân điểm giữa khớp hàm integrate_diff_drive; yaw mới được chuẩn hóa bằng atan2(sin,cos) [S5].

## Công thức (2.20)
W = mg;  N_tổng ≈ mg;  F_rr = C_rr·mg
W,N [N]; g=9,81m/s² dùng cho tính toán; C_rr là hệ số cản lăn không thứ nguyên, chưa đo trên xe.

## Công thức (2.21)
F_yêu_cầu = ma + C_rr·mg + F_phụ
F_phụ gồm lực cản dây, điểm đỡ, độ dốc nếu có; trong bảng độ nhạy minh họa đặt F_phụ=0 và ghi rõ giả định.

## Công thức (2.22)
τ_bánh = F_yêu_cầu·r/2;  τ_chọn ≥ K·F_yêu_cầu·r/(2η)
Chia2 chỉ đúng khi hai bánh chia đều lực kéo. η là hiệu suất đoạn truyền động từ điểm định mức mô-men tới bánh; K là hệ số dự trữ.

## Công thức (2.23)
τ_motor,trước_hộp_số ≥ τ_đầu_ra/(i·η_hộp_số)
Nếu catalogue đã cho mô-men tại đầu ra hộp số thì không chia35,5 lần nữa để so sánh. Không tính tổn hao hộp số hai lần trong η.

## Công thức (2.24)
τ_chọn = [1,5·m·(0,25+0,02·9,81)·0,034]/(2·0,70) = 0,0162544m N·m
m nhập bằngkg. Đây là mô-men yêu cầu cho mỗi bánh theo giả định chia đều lực.

## Công thức (3.1)
u_L = v/v_max − ω/ω_max;  u_R = v/v_max + ω/ω_max
Đây là dạng trộn chuẩn hóa trong source mapping, sau đó chuẩn hóa theo trị tuyệt đối lớn nhất và ánh xạ PWM. Không đồng nhất với quan hệ vận tốc bánh vật lý(2.7).

## Công thức (4.1)
x̂ₖ⁻ = f(x̂ₖ₋₁,uₖ);  Pₖ⁻ = FₖPₖ₋₁Fₖᵀ + Qₖ
Bước dự đoán EKF: F là Jacobian của mô hình, Q là nhiễu quá trình. Đây là ký hiệu nguyên lý, không thu gọn toàn bộ state15biến của robot_localization thành chỉ3biến.

## Công thức (4.2)
Kₖ=Pₖ⁻Hₖᵀ(HₖPₖ⁻Hₖᵀ+Rₖ)⁻¹; x̂ₖ=x̂ₖ⁻+Kₖ(zₖ−h(x̂ₖ⁻))
Bước hiệu chỉnh dùng đo z, mô hình h và covarianceR; K cân bằng tin cậy giữa dự báo và cảm biến.

## Công thức (4.3)
lₖ(c)=lₖ₋₁(c)+log[p(c|zₖ)/(1−p(c|zₖ))]−l₀(c)
Dạng log-odds minh họa nguyên lý cập nhật occupancy cho ôc; không khẳng định đây là toàn bộ thuật toán nội bộ SLAM Toolbox.

## Công thức (5.1)
J(π)=Σ c(i,j);  g(j)=min[g(j),g(i)+c(i,j)]
Nguyên lý đường chi phí nhỏ trên lưới và phép nới lỏng Dijkstra. Chi phí cạnh phản ánh khoảng cách/chi phí ô, không chỉ khoảng cách Euclid tới đích.

## Công thức (5.2)
J_local(τ)=Σ w_k·C_k(τ), với τ thuộc tập quỹ đạo hợp lệ
Ký hiệu tổng quát cho chấm điểm critic; quỹ đạo không hợp lệ bị loại. w_k là trọng số, không phải xác suất an toàn.

## Thay số chi tiết và kiểm tra đơn vị
- C=2×π×0,034=0.2136283004m/vòng. D=2r=0,068m.
- n=60×0,10/C=28.086166vòng/phút. Ω=v/r=2.941176rad/s.
- v131=C×131/60=0.466422m/s; v170=0.605280m/s.
- n_yêu_cầu/131=21.4398%. Không chứng minh mô-men.
- Quayv.10/ω.30: sω/2=.0327m/s; vL=.0673;vR=.1327; nL=18.901990;nR=37.270343rpm.
- Quaytại chỗ: nL=-9.184176;nR=9.184176rpm; R=v/ω=0.
- Cungv.10/ω.30: R=.333333m;Δt.2s→Δθ=.06rad;Δx=.02cos(.03)=0.019991001m;Δy=0.000599910m.
- Encoder:11×35,5=390,5chu kỳ/kênh/vòngbánh; x2=781;x4=1562. Nếu11đã làcounttheoquyước khác thìphảiđọc lại catalogue, không nhântùy tiện.
- CPR=747.8: lệch(747.8−781)/781×100=-4.250960%; k=C/747.8=0.000285675716m/count=0.285675716mm/count.
- CPR=749.2: lệch(749.2−781)/781×100=-4.071703%; k=C/749.2=0.000285141885m/count=0.285141885mm/count.
- Mẫu35count đãchuẩn hóa trong.10s:ΔlL=0.0099986501m;ΔlR=0.0099799660m;v=0.099893080m/s;Δθ=-0.0000857068rad. Đây là ví dụ giả định, không mẫu bag.
- Mô-men: N=mg;F=m(a+Crrg);τwheel=Fr/2;τdesign=KFr/(2η). Gắn rõ điểm đặt mô-men trước/sau hộp số.
- Bộgiảđịnh:Crr=.02;a=.25m/s²;K=1.5;η=.70;r=.034m;g=9.81m/s²;Fphụ=0.
- F/m=.25+.02×9.81=.4462N/kg;τdesign/m=1.5×.4462×.034/(2×.70)=.01625443N·m/kg.
|m GIẢ ĐỊNH kg|F N|τwheel N·m|τdesign N·m|
|---|---|---|---|
|1|0.44620|0.007585|0.016254|
|2|0.89240|0.015171|0.032509|
|3|1.33860|0.022756|0.048763|
|4|1.78480|0.030342|0.065018|
|5|2.23100|0.037927|0.081272|
- Nếu sau này có0,6kgf·cm thì0,6×9,80665×.01=.0588399N·m; CHỈ MINH HỌA ĐỔI ĐƠN VỊ, không gán giá trịnày choGA25hiện tại. Nếu0,6kgf làlực, cần bánkính/cánh tayđòn riêng.
- Chốnglật:yawquayđều→ay=vω=.03m/s²; cầnm,hG,b vàphân bốđiểmđỡ; chưa có dữ liệu để kiểm tra số.
- Footprint:140×260mm;circumscribedr=sqrt(.07²+.13²)=.147648m; padding20mm giảthiết cộngnửa biên→sqrt(.09²+.15²)=.174929m.
- Map10/10:104×.05=5.20m;105×.05=5.25m. Map23/10:464×.05=23.20m;259×.05=12.95m. Miềnlưới không phải toàn diện tíchđãquan sát.
- Dungsaigoalθ=.70rad×180/π=40.107°. Không gọiGoalSUCCESSlà sai sốgóc0°.
- EKF:Q,R,P không có sốđo xácđịnhđầyđủ; khôngthay sốma trận giả thànhthựcđo. Navfn/DWBcostlà nguyêntắctổngquát; giátrịthựcđọctừYAML.
- STOP:không suy phanhvật lý từτtelemetry;khôngtính0ms hoặc0cm;46/52cm là tổnghànhtrình.
## Bản xuất OfficeMath đã sửa
30 công thức giữ nguyên nội dung toán và số liệu trên. Word dùng cấu trúc chỉ số,
phân số, ma trận và nhiều dòng; không dùng các ký tự Unicode chỉ số giả.
Trong bản trình bày gọn: v_b là vận tốc bánh, F là F_yêu_cầu, τ_b là mô-men bánh,
τ_chon là mô-men lựa chọn; chỉ số lat/phuc_hoi/tong/phu/hop_so là nhãn mô tả tương
ứng lật/phục hồi/tổng/phụ/hộp số, không phải biến đo mới. Toàn bộ phép thay số vẫn
được giữ ở trên. Dấu “|” trong (4.3) biểu diễn xác suất có điều kiện; dấu mũ trong
(4.1)/(4.2) biểu diễn ước lượng trạng thái. Xem equations_native.py và PDF đã render.
