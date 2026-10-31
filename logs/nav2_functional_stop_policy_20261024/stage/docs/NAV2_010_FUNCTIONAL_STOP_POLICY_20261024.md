# NAV2_EXISTING_V1 — thay đổi nghiệm thu có chủ đích, 24/10/2026

Nguồn thẩm quyền: TOTET yêu cầu trực tiếp “ĐÂY LÀ YÊU CẦU THAY ĐỔI CHÍNH SÁCH
CÓ CHỦ ĐÍCH CỦA OPERATOR”, thay nghiệm thu phanh định lượng bằng STOP chức năng
cho NAV2_EXISTING_V1 0,10m/s. ID: NAV2_010_FUNCTIONAL_STOP_20261024.
Đây là thay đổi chính sách, KHÔNG tuyên bố yêu cầu đo cũ đã PASS.

Thay thế riêng yêu cầu STOP định lượng của profile .10 trong
logs/mit_web_authority_20261020/nav2_completion/NAVIGATION_OPERATOR_ACCEPTANCE.md
và các checkpoint/bảng nghiệm thu cũ. Hồ sơ lịch sử giữ nguyên. .20 không đổi.

## STOP chức năng bắt buộc

Operator trực tiếp xác nhận thao tác STOP làm robot dừng, có video gốc và
telemetry đối chiếu; reviewer đọc rõ giới hạn bằng chứng. Từng artifact phải
có file thật và SHA256 đúng, được liên kết trong STOP evidence JSON. Sáu mục
attestation và quyền ký của operator giữ nguyên; không tự tick hoặc tự ký.
Không còn bắt số đo thời gian/quãng phanh vật lý hoặc bắt chạy lại để có số đo.
Không điền0ms/0cm, không gọi telemetry là phép đo phanh ngoài ROS. Hash chỉ bảo
vệ tính toàn vẹn, không tự chứng minh sự thật; operator vẫn phải đọc và ký thật.

Evidence24Oct: TOTET xác nhận Space dừng ngay/không trôi thấy được; videoSHA
b887a965f1b559f7718bae2f1c734c470540434a425edbba6866c293471d46a8; bag08:20:58 có
PrioritySTOP, PWM0~73ms, odom0~313ms.46/52cm là tổng quãng đường; thời gian/quãng
phanh vật lý chưa định lượng, mốc âm thanh còn bất định, không bỏ giới hạn này.

## Không thay đổi

NAV2_020_V2/WEB_MAPPING_020_V1 vẫn yêu cầu numeric speed/STOP/clearance như cũ.
Odometry vẫn cần đối chiếu quãng đường/góc độc lập thật; không suy bag/gyro/Goal
SUCCESS là groundtruth.1m/5cm,90°/5° là ví dụ đề xuất, không bắt chạy lại.
LiDAR/costmap, map và pose, cutoff, supervision vẫn attestation riêng.
Space/STOP/EmergencySTOP, cutoff, STOPACK/MUX/deadman/watchdog, velocitylimits,
obstacleavoidance, ARM/lease/authority/Goalconfirmation giữ nguyên bytecode/source.

## Giao diện/issuer và triển khai

Web gửi acceptance_policy mới trong review .10; không tự nhận quyền/ARM.
Issuer xác minh STOPJSON đúngpolicy/profile/operator/quan sát/giới hạn, kiểm
hash ba artifact operator_confirmation/video/telemetry, rồi giữ nguyên kiểm
sáu attestation, hashes, context/TTL và quy trình ký. Receipt schema không đổi;
evidence hash bao gồm policy ID. Không dùng policy này với .20.

Patch hiện ở stage, chưa deploy. Chỉ deploy đồng bộ frontend/issuer khi robot
IDLE, DISARMED, noowner/noGoal/outputZERO theo yêu cầu operator. API process có
thể đã cache issuer module: không giả định sửa file tự cập nhật backend đang
chạy. Cần kế hoạch reload riêng cho API trong cửa sổ an toàn; không restart ROS/
Nav2 hoặc tự đổi mode chỉ để triển khai. Không ghi deployed/PASS runtime từ test.
