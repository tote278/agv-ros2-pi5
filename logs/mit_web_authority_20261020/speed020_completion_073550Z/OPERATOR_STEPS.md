# Bàn giao speed020 — chưa cấp quyền chuyển động

## Tình trạng hiện tại
Navigation/AMCL/map10-10 đã sẵn sàng tĩnh; không có owner, lease hoặc ARM. 0.20 là trần lệnh, KHÔNG chứng minh tốc độ vật lý. Không có receipt WEB020/NAV020 thật được ký/nạp trong phiên này.

| Nguồn | Profile cũ | Profile đích | Tiến | Lùi / quay giữ nguyên |
|---|---|---|---|---|
| Pi keyboard | MAPPING_020_V2 | không đổi | .20 | -.03 / ±.15 |
| WEB/MIT | WEB_MAPPING_010_V1 (.10) | WEB_MAPPING_020_V1 | .20 khi review mới hợp lệ | -.03 / ±.15 |
| Nav2 | NAV2_EXISTING_V1 (.10) | NAV2_020_V2 | .20 khi review mới hợp lệ | -.08 / ±.30 |

Receipt cũ giữ đúng trần cũ; không upgrade bằng UI. API capabilities `limits` là trần hỗ trợ, `authorized_limits` chỉ có khi Bridge báo authorization fresh/valid; hiện null. API/MUX/Bridge kiểm tra exact profile và bound, không chỉ clamp số giao diện.

## Bước duy nhất còn cần operator thực hiện
Hoàn tất bằng chứng tốc độ/quãng dừng dưới tải ở lệnh .20 qua đường KEYBOARD hiện hữu, cùng cutoff/vùng trống/giám sát thật; nếu Nav2 thì thêm odometry-distance/yaw và costmap nghiệm thu như tài liệu nav2_completion/NAVIGATION_OPERATOR_ACCEPTANCE.md. Không kiểm tra lại encoder hardware/CPR/PWM. Đo độc lập bằng quãng đường/thời gian, không lấy command speed hoặc topicHz làm tốc độ đo. Dừng nếu bất thường. Chưa có các kết quả này thì không ký hoặc đánh dấu checks=true. Việc operator giữ nguyên encoder không chứng minh odometry accurate.

KEYBOARD có thể xin phiên khi NAVIGATION đang idle và không có owner/Goal; không cần đổi sang SLAM chỉ để lái tay. Authentication/TTL/deadman/timing/phím cũ giữ nguyên. Không tự ARM lúc mở chương trình.

```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.15
```

## Quyền WEB020 / NAV020 sau nghiệm thu
- WEB/MIT đăng nhập PIN riêng, chủ động NHẬN QUYỀN. Client mới yêu cầu WEB_MAPPING_020_V1; server trả SPEED020_REVIEW_REQUIRED nếu chưa có receipt và trả đường context để issuer dùng. Không reserve owner nếu từ chối. WEB010 client cũ vẫn có thể dùng profile010; không được cấp .20.
- Endpoint context read-only qua phiên PIN đã xác thực: `/api/v1/navigation/review?source=WEB` hoặc `?source=NAV2`. Một live connection, đúng boot/UART/source/map/session; không in PIN/token.
- Draft bằng issuer chính thức nằm cạnh tài liệu: WEB020_REVIEW_DRAFT_NOT_APPROVED.json / NAV020_REVIEW_DRAFT_NOT_APPROVED.json. Mọi check false, số đo null; KHÔNG ký draft. Chỉ điền bằng chứng có thật và file+SHA tương ứng. New020 yêu cầu `speed_020_verified`, actual tested_forward_m_s≥.20, stop_time_s>0, 0<stop_distance_m<free_clearance_m. Khoảng trống còn phải được operator đánh giá với sai số/độ trễ; công thức này không là chứng nhận an toàn. Gia tốc/giảm tốc giữ nguyên vì chưa có bằng chứng cho giá trị khác.
- Sau đủ evidence và operator tự xác nhận: issuer cũ `tools/commissioning_operator_approval.py --scope WEB_MANUAL_SESSION|NAVIGATION_SUPERVISED --issue --review REVIEW --context CURRENT_CONTEXT --key ~/.config/totet/ultrasonic_commissioning/operator.key --output NEW_RECEIPT --operator-name totet --operator-approval-confirmed`. Source agv_env và staging install theo CHECKPOINT trước; PYTHONPATH thêm tools và src/pi_esp32_bridge. Không dùng MUX key. File mới0600, không ghi đè receipt cũ. Bảo toàn motion_approval cũ rồi operator nạp vào file chính thức cùng quyền0600/không symlink; API gọi authorize service hiện hữu khi chọn lại source. Không tái dùng receipt hết hạn/revoke/reconnect.
- WEB020 vẫn scope WEB_MANUAL_SESSION, sourceWEB, session/client/map binding. NAV020 scopeNAVIGATION_SUPERVISED, sourceNAV2, không dùng receiptMapping. TTL mặc định120s/tối đa300s, admission trong60s, revoke khiSTOP/fault/reconnect/mapchange; không tự ký physical evidence.
- Với NAV2 grant mới, API trong trạng thái disarmed kiểm tra STOP rồi set/get lại FollowPath.max_vel_x/max_speed_xy và velocity_smoother.max_velocity theo chính profile đã ký. Không thành công thì release/failclosed trước authorize/ARM. Profile cũ set .10, mới set .20. Tất cả acceleration/deceleration/reverse/angular không đổi. Hiện các tham số active vẫn .10 vì chưa có receipt mới.
- Chỉ sau Bridge ACCEPTED, leaseSELECTED, freshACK/safety PASS, operator mới chủ động ARM và xác nhận Goal/nút lái. Không coi HTTP200 hoặc UI_READY là motion grant.
- Mỗi lúc chỉ một client. WEB/MIT release/expiry/heartbeatloss: ZERO/STOP → ACK mới → revoke → giải phóng owner; owner không bị xóa sớm khi thiếu proof. Goal active vẫn bị TTL/session/lease, không autoreplay khi reconnect. Local KEYBOARD/MIT/Web không cướp nhau.

## MIT
AIA native V3.3 Coursework/Public được tạo từ V3.2; import vào MIT App Inventor chính thức và build/cài APK bằng toolchain đó. Không có adb/Android buildserver độc lập trong môi trường này; chưa có official import/APK/physical PASS. V3.2 baseline nguyên vẹn. Tài khoản coursework chỉ mở UI; PIN không đồng nghĩa authority. V3.3 tăng/giảm .02, cap .20, chỉ gửi khi server xác nhận owner/ARM; TouchUp ZERO, lifecycle/lease như V3.2.

## Recovery / Goal
Global/local costmap thật đã có mẫu, planner/controller/behavior/BT active. Cây gốc totet_nav_direct.xml giữ nguyên. API chọn totet_nav_wait_recovery.xml cho Goal được cấp quyền: nếu mã lỗi Nav2 cho phép recovery thì Wait1 giây và thử lại đúng1 lần; thất bại tiếp thì kết thúc. Không tự quay/lùi hoặc clear costmap. Native BT control plugins đã kiểm tra offline với fake actions; chưa có recovery vật lý. Behavior plugins có sẵn không đồng nghĩa đã thử recovery thật. ETA lấy estimated_time_remaining của action feedback, thiếu thì N/A; test fake không thay Goal vật lý.
