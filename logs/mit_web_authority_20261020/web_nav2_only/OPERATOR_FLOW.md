# Web NAV2 / MIT manual / Pi keyboard — 20/10/2026

1. Ctrl+F5 trang `/control`, đăng nhập PIN hiện hữu. Web không còn cụm lái tay/WASD; Space và nút STOP vẫn dừng. MIT dùng API/source WEB cũ; Pi dùng keyboard cũ. Không mở manual WEB trước NAV2.
2. Map10/10 đã được operator xác nhận khớp và đặt pose; dùng lại bằng chứng đó nếu môi trường/map không đổi. Chỉ đặt AMCL lại khi pose thực cần cập nhật. Click map/nhập X/Y/yaw → xem trước chỉ kiểm tra tọa độ/map. Nút readiness kiểm tra stack/planner/controller; chưa tính một tuyến đường riêng trước Goal.
3. Bấm NHẬN QUYỀN NAV2. Nếu thiếu receipt, hiện NAVIGATION_REVIEW_REQUIRED và mở checklist hiện có. Chưa chiếm owner, chưa ARM. Phiên khác đang giữ nguồn phải STOP/trả quyền; không cướp nguồn.
4. Hoàn thiện các bằng chứng dưới đây bằng robot hiện có qua MIT hoặc Pi manual hợp lệ. Không kiểm tra/calibrate encoder hardware, CPR, firmware. Chỉ tick sau có kết quả thật, lưu file bằng chứng và SHA256:
   - Đo độc lập quãng đường và góc quay thực; đối chiếu odom/TF, ghi số đo/sai số. Tần số20Hz không phải độ chính xác. Tiêu chí tham khảo hiện có1m/5cm và90°/5° cần operator chấp nhận, không tự ghi PASS.
   - Đo thời gian/quãng dừng STOP dưới tải tại giới hạn NAV2 dự định; bảo đảm vùng trống lớn hơn quãng dừng thực.
   - Xác minh cutoff độc lập hoạt động; không suy ra từ PWM0 hoặc ACK đứng yên.
   - Đối chiếu vật cản thật với scan/costmap và nghiệm thu khả năng dừng/vùng chạy; giữ FAIL/PENDING nếu chưa có phép thử.
   - Xác nhận sẵn sàng giám sát Goal ngắn và tiếp cận STOP/cutoff. Đây là readiness thử, không phải Goal đã thành công.
   - Tái dùng map acceptance: `logs/mit_web_authority_20261020/nav2_completion/operator_map_acceptance.txt`, SHA76778620f0cf98c452c92af5ee85e4fb9c19ff1ee67244f4ea59aa8ec5a9bced. Không tái nghiệm thu map chỉ vì đổi UI.
5. Khi đủ bằng chứng: trong checklist Web lấy context hiện tại, nhập đường dẫn/SHA bằng chứng, xác nhận ký review bằng issuer hiện hữu. PIN/boot/UART/source/map/session phải đúng phiên. Review này không cấp ARM/Goal. Giao diện dùng NAV2_EXISTING_V1 (.10m/s tiến), không nâng quyền receipt cũ thành .20.
6. Bấm NHẬN QUYỀN NAV2 lần nữa: receipt đúng scope → priority STOP/ACK mới → Bridge authorize_motion → MUX NAV2 SELECTED. Runtime bắt buộc receipt hợp lệ trước SELECTED; không đổi thứ tự để lách gate. Owner/lease, signedTTL, deadman, watchdog, safety giữ nguyên.
7. Chỉ operator tự xác nhận điều kiện thực, ARM, rồi xác nhận Goal riêng. Nếu chỉ thiếu fresh start proof, luồng hiện hữu làm STOP/ACK và yêu cầu thao tác mới; không replay Goal cũ. Quan sát global/local path, costmap, feedback/ETA thật; Cancel/STOP luôn khả dụng. Thiếu ACK/quyền/TF thì giữ STOP. Không tự retry sau fault.

Bước tiếp theo hiện tại: hoàn thiện bộ bằng chứng nghiệm thu NAV2 còn PENDING trong checklist hiện hữu; chưa có signed NAV2 grant. Không yêu cầu chỉnh phần cứng hay dùng Web manual.
