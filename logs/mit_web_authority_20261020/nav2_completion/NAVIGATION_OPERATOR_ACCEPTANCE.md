# NAVIGATION: triển khai phần mềm, nghiệm thu vật lý còn PENDING

Map 10/10 đã được totet xác nhận khớp và đặt pose thật. Map 07/10 bị operator loại; không dùng receipt/map identity của 07/10. Map files không sửa.

## Bằng chứng đã có / chưa có
- Runtime source/build/TF/topology, map identity, scan và odom freshness: kiểm tra tĩnh PASS.
- 6 giây đứng yên: odom 121 mẫu, filtered 120 mẫu, timestamp tăng, drift XY gần 0. Đây KHÔNG chứng minh tỷ lệ quãng đường, yaw hoặc tốc độ khi chạy.
- `odometry_validated`: PENDING. Không sửa/audit phần cứng encoder. Đối chiếu odom+filtered/TF với quãng đường và góc đo độc lập khi operator thực hiện một bài manual hợp lệ. Đề xuất nghiệm thu ban đầu: đường thẳng đo ≥1 m, sai số ≤5 cm; quay đo ≥90°, sai số ≤5°, đúng chiều, timestamp liên tục. Đây là tiêu chí đề xuất cho khu vực thử, không phải chứng nhận an toàn hay kết quả đã đạt. Nếu encoder/odom không đáp ứng thì giữ khóa tự hành; không đổi CPR/số liệu để đạt.
- `stop_under_load_verified`: PENDING. Operator đo thời gian/quãng dừng thực ở tốc độ giới hạn Nav2 .10m/s và tải sử dụng; ghi quãng trống tối thiểu bảo đảm lớn hơn quãng dừng đo được + sai số/độ trễ, không lấy ACK đứng yên làm bằng chứng. Bất thường thì STOP/cutoff và kết thúc thử.
- `physical_cutoff_verified`: PENDING trong review NAV2. Operator xác nhận cutoff độc lập hoạt động, không suy luận từ PWM/ROS.
- `costmap_obstacle_verified`: PENDING. Quan sát vật cản thật trong local/global costmap và scan đúng frame/mark/clear; dừng trước vật cản cần nghiệm thu operator có cutoff. Không dùng 3 ultrasonic optional hoặc mock thay Nav2 costmap safety.
- `map_environment_verified`: operator đã xác nhận map 10/10 trong phiên này; evidence file kèm SHA trong draft.
- `supervised_navigation_trial`: PENDING; đây là xác nhận sẵn sàng tổ chức lần thử Goal ngắn, KHÔNG khai rằng Goal đã chạy thành công. Physical Goal kết quả ghi riêng sau thử.

## Cấp quyền chính thức (chỉ sau đủ evidence thật)
1. Web đăng nhập PIN, giữ đúng một kết nối có heartbeat; đặt pose thực (đã thực hiện phiên này), chờ NAVIGATION / LOCALIZED / lifecycle active. Không ARM lúc chuẩn bị review.
2. Chuẩn bị bản review từ `navigation_review_DRAFT_NOT_APPROVED.json`. Chỉ chuyển check thành true sau có bằng chứng thực; từng `evidence_files` phải là file có thật và SHA đúng. Issuer sẽ từ chối draft hiện tại.
3. Chọn source NAV2 trên Web khi rảnh/disarmed. Nếu chưa có receipt sẽ nhận `NAVIGATION_REVIEW_REQUIRED` và đường `navigation_context_<session>.json` do API tạo từ boot/UART/source/map/session thật; không chiếm owner lúc bị từ chối. API GET `/api/v1/navigation/review` cũng trả context qua phiên PIN hiện hữu (không dán token vào log).
4. Operator tự ký bằng issuer hiện có, dùng đúng context_file vừa nhận. Ví dụ dưới có đường placeholder, không chạy nguyên văn:

```bash
cd ~/robot_ws
source ./agv_env.sh
source ./logs/mit_web_authority_20261020/nav2_completion/install/setup.bash
PYTHONPATH="$PWD/tools:$PWD/src/pi_esp32_bridge:$PYTHONPATH"   mobile_app/.venv/bin/python tools/commissioning_operator_approval.py   --scope NAVIGATION_SUPERVISED --issue   --review /ABS/PATH/REVIEW_DA_NGHIEM_THU.json   --context /ABS/PATH/navigation_context_CURRENT_SESSION.json   --key "$HOME/.config/totet/ultrasonic_commissioning/operator.key"   --output /ABS/PATH/navigation_receipt_NEW.json   --operator-name totet --operator-approval-confirmed
```

Không thay operator key bằng MUX key. Output mới 0600, không overwrite receipt cũ. Sau khi operator ký thật, bảo toàn motion_approval cũ rồi nạp file mới vào `~/.config/totet/ultrasonic_commissioning/motion_approval.json` bằng thao tác local đúng quyền0600/không symlink. Không in secret. Chọn lại NAV2 trên Web: API dùng service `/robot/authorize_motion`, STOP→ACK→accept→SELECTED; không tự ARM. Issuer không load/ARM/motion.
5. Receipt scope `NAVIGATION_SUPERVISED`, profile `NAV2_EXISTING_V1`, source NAV2; .10 tiến / -.08 lùi / ±.30rad/s là giới hạn Nav2 hiện hữu, không nâng WEB/KEYBOARD. TTL tối đa300s, default120s; nạp trong60s sau ký, đúng session/boot/UART epoch/map. Đổi phiên/reconnect/map/revoke phải làm receipt mới; không reuse receipt cũ.
6. Operator tự ARM trên Web. Luồng ARM chính thức có thể xin fresh STOP cùng owner nếu chỉ thiếu STOP proof; không được ARM khi còn gate khác FAIL. Preview đích khác với gửi Goal. Xác nhận Goal ngắn trong vùng trống chỉ sau các điều kiện trên. Cancel/STOP luôn có hiệu lực. Thử FAIL thì dừng, không tự retry.
7. Session heartbeat/TTL giữ nguyên, mất quyền/TF/localization/transport thì STOP/revoke, không tự resume Goal. Có Goal đang chạy chỉ miễn idle-owner timeout30s; vẫn bị TTL/heartbeat/lease/deadman.

Bước operator tiếp theo là nghiệm thu bằng chứng quãng đường/góc odometry và STOP dưới tải qua đường manual đã có, rồi hoàn thiện review NAV2. Codex chưa ký receipt/ARM/phát Goal/nonzero. Không thể xác nhận độ chính xác odometry chỉ bằng tần số20Hz hoặc robot đứng yên.
