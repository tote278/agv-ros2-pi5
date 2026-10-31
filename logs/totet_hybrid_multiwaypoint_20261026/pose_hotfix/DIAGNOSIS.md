# HOME_TF_AMCL_FRESH_CONFIDENCE_REQUIRED — bằng chứng thực

Chỉ GET /api/v1/status và4 ROS parameter GET; không POST/ARM/Goal/restart.
Dữ liệu ngày26/10/2026 tại status_fixture.json; không dựng pose hoặc covariance.

| Điều kiện gốc | Dữ liệu thực | Kết quả |
|---|---|---|
| localization_state == LOCALIZED | LOCALIZED (LOCALIZED_READY là nhãn UI, không phải chuỗi trường này) | PASS |
| pose available/frame/source | true / map / TF map->base_link | PASS |
| pose x/y/yaw/timestamp hữu hạn | đúng schema số | PASS |
| TF age0..0,5s | 0.050187s theo timestamp status cuối | PASS |
| amcl_pose.available | false, topic age781.038s | **FAIL — nhánh đầu tiên gây409** |
| covariance trong amcl_pose | không có vì _topic_value ẩn giá trị khi stale | **FAIL tiếp theo, không phải covariance vật lý sai** |
| covariance thực trong amcl_diagnostics | x=0.037057527, y=0.022126270, yaw=0.048648050 | hữu hạn/không âm/≤0,25 |
| amcl_observed/localization_required | true / false | đã quan sát AMCL hợp lệ |
| localization_confirmation | CONFIRMED, AMCL/TF causal timestamps có thật | đã xác nhận sau Initial Pose |
| lifecycle AMCL và TF chain | ACTIVE; map→odom/odom→base_link OK | PASS |
| velocity |0 /0, available true | đang đứng yên theo telemetry |

Nguyên nhân: RuntimePorts.pose đọc view topic-fresh amcl_pose làm confidence bắt buộc.
Bridge._topic_value chỉ xuất available + age khi topic quá1s; trong khi Runtime.status
và navigation_motion_ready dùng amcl_observed + localization_requiredFalse + TF còn mới.
Bridge giữ sample hợp lệ/covariance tại amcl_diagnostics. Hai contract bị trộn.

_amcl_callback chỉ export3 variance đường chéo, không export cross terms ở status thật.
Vì vậy từ chối cross-covariance âm KHÔNG là first failure của lượt này. Tuy nhiên kiểm
v<0 trên tất cả cov.values là lỗi schema tiềm ẩn; hotfix chỉ ép không âm cho3 variance,
vẫn bắt buộc toàn bộ giá trị covariance hữu hạn. Không suy ra covariance matrix đầy đủ.

ROS parameter GET thực: /agv_mobile_api use_sim_timeFalse, /amcl update_min_d0,05m,
update_min_a0,10rad, transform_tolerance0,5s; source YAML khớp. Không param set.
Clock ROS ở mode system time; topic age_sec dùng monotonic từ callback, stamp age dùng
ROS acquisition timestamp nên chênh nhỏ là bình thường, không trộn hai số đó làm TTL.
Map→odom có future stamp do transform_tolerance, đây là contract sẵn có của Bridge.

TF so AMCL gần nhất: dịch 0.000908827m, góc 0.374839°; nằm trong ngưỡng cập nhật
0,05m /0,10rad đã kiểm. TF map→base_link lấy hiện tại, KHÔNG đổi HOME thành pose AMCL cũ.
Bản cũ replay trả đúng409; bản staging replay giữ nguyên x/y/yaw/timestampTF và dùng
covariance có thật. Ghi modeCONFIRMED_CACHED cùng timestamp/age thật của mẫu AMCL, không
đổi available hay timestamp thành mới. Mẫu này có tuổi ROS stamp781.145s.

## Các hàng rào còn nguyên/tăng chặt

- TF bắt buộc map/source đúng, hữu hạn, age0..0,5s giữ nguyên.
- AMCL sample bắt buộc frame map/source /amcl_pose, available của raw sample thật,
  coords/stamp hữu hạn, variance mỗi trục0..0,25 không đổi.
- Fresh topic: kiểm thêm ROS stamp age−0,25..1s đúng contract producer.
- Cached chỉ khi observedTrue, requiredFalse, CONFIRMED có timestamps causal, AMCLactive;
  sample thuộc sau confirmation hiện tại, không future/clock rewind.
- TF chain timestamps được tính lại với ROS clock; lỗi/stale đều chặn.
- Cache pose neighborhood≤0,05m/0,10rad; ngoài đó phải có AMCL sample mới. Đây là
  giới hạn cache bổ sung, không tăng timeout AMCL hay thay cấu hình Nav2.
- Các guard binding/map/epoch/ARM/lease/STOP/covariance vẫn áp dụng. Không phải bypass
  localization readiness. Nếu params AMCL sau này đổi phải review lại giới hạn cache.
