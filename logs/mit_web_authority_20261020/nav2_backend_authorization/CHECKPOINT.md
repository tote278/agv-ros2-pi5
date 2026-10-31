# NAV2 backend authorization — 20/10/2026, sau deploy 16:01 UTC

## Kiểm tra lại theo yêu cầu P0, 19:18–19:21 UTC

Chưa khôi phục chạy NAV2 vật lý. Lượt này **không sửa production, không reload, không thay giao diện hoặc thêm checklist**. Ba backend file vẫn đúng SHA đã deploy; không chạy lại 14 tests cũ khi source không đổi. Bản vá backend lần trước chỉ giải quyết yêu cầu nhầm profile 0,20 và phần hồ sơ trùng; không được diễn giải thành đã giải quyết nghiệm thu tự hành.

`backend_recheck.json` ghi dữ liệu ROS/API thật: ROS ready, mock=false, NAVIGATION/AMCL LOCALIZED, 8 lifecycle active. `/cmd_vel` vẫn chỉ MUX publish/Bridge subscribe; `/command/control` chỉ API publish; UART USB0 chỉ PID57125. MUX STOPPED/source NONE/no lease/ARMfalse/outputZERO; PWM0/0. Không có request ARM/Goal/nonzero từ agent. ACK idle khoảng11805,7s, **không fresh**, không đem làm proof admission; không phải nguyên nhân hết phiên PIN. Không gửi STOP mới chỉ để tạo kết quả xanh khi chưa có review đủ điều kiện.

Trace từ dữ liệu thực:

- Kho private có **0 navigation_review, 0 navigation_receipt**. `motion_approval.json` là WEB_MANUAL_SESSION/WEB010 đã hết hạn, không phải NAV2. Chưa có grant NAV2 hợp lệ để MUX lựa chọn. Log giới hạn 2000 dòng từ lúc reload chỉ ghi 2 GET review anonymous401 trong các endpoint điều khiển được lọc; không suy rộng thành không có request trong toàn lịch sử. REAL_PIN_NOT_VERIFIED.
- Official issuer production, pure validation không ký: nhận lại map/cutoff đúng SHA; còn `odometry_validated`, `stop_under_load_verified`, `costmap_obstacle_verified`, `supervised_navigation_trial`; từ chối đúng `Navigation physical/odometry checks PENDING` tại `tools/commissioning_operator_approval.py:139`.
- `mit_sessions.py:489` gọi issuer trước `sign_payload():496`; do đó không có chữ ký/receipt mới khi thiếu các điều kiện trên. `begin_navigation():537-542` từ chối receipt sai scope/session/map/context/expiry trước reserve owner và phát STOP. Không có bằng chứng grant NAV2 hợp lệ bị từ chối sai ở bước SELECTED.
- Verifier `commissioning_authorization.py:accept_navigation` xác minh signature/binding/acceptance, không yêu cầu operator nhập lại hồ sơ. MUX `node.py:19-23/:163-168` tiêu thụ signed acceptance và odometry_trusted. Đây là các boundary kiểm tra, không ba quy trình đo độc lập. Không thể sửa duy nhất API thành cho phép khi verifier vẫn đúng mà gọi đó là khôi phục hợp lệ.
- Tra lại các trường đo trong logs/manual_policy_20261017, 18, motion_tests, session_checkpoints và nav2_acceptance: không có số đo mới. MEASUREMENTS.csv vẫn bốn dòng PENDING_OPERATOR_MEASUREMENT. Bằng chứng hai Goal11/10 được giữ nguyên nhưng không chứa khoảng cách/góc tham chiếu độc lập hoặc quãng/thời gian dừng dưới tải; scan/costmap có dữ liệu không chứng minh vật cản thực được đánh dấu/xóa đúng.

Không có bug mới được chứng minh cần thay source. Còn **nghiệm thu tự hành thực tế chưa được xác nhận đủ**: sai số odometry, khả năng dừng dưới tải/clearance và vật cản/costmap, kèm readiness giám sát của operator cho lượt thử hiện tại. Không yêu cầu tính lại CPR/động học/firmware/map hoặc kiểm tra phần cứng. Không tạo bản checklist tiếp theo. Dùng dữ liệu/thao tác đã có trong nav2_acceptance nếu operator bổ sung kết quả thật.

Kết luận hiện thời: **receipt NOT ISSUED; source NAV2 BLOCKED/NONE; ARM/Goal vật lý NOT VERIFIED**. Không đánh dấu P0 hoàn tất. Rollback bản deploy trước vẫn sẵn, lượt kiểm tra lại này diff production=0/không cần rollback. Broad daily audit vẫn INCOMPLETE.

---

**BACKEND DEPLOY PASS; NAV2 AUTHORIZATION BLOCKED; PHYSICAL GOAL NOT VERIFIED.**

Totet xác nhận trực tiếp MOTOR OFF trong lượt này (`operator_motor_off.json`). Chỉ restart `agv-mobile-api.service` một lần: PID 104724 → 141526. Không ARM, Goal, nonzero, ký receipt hoặc thay physical approval. Không sửa UI trong phiên này.

## Root cause và bản vá đã nạp

Chỉ 3 file production, **+67/-9 dòng**; `before_sha.json`, `after_sha.json`, `changes.diff`, `backup/` chứa byte/SHA đầy đủ.

1. `tools/commissioning_operator_approval.py:479`: template NAV2 trước đây mặc định `NAV2_020_V2` và thêm `speed_020_verified` dù mục tiêu hiện tại là 0,10 m/s. Đã sửa thành `NAV2_EXISTING_V1` với đúng 6 checks hiện hữu; không đòi phép đo tốc độ 0,20 cho profile 0,10. Profile 0,20 được yêu cầu tường minh vẫn phải qua nghiệm thu riêng.
2. Cùng issuer `:83/:106`, và `mobile_app/backend/mit_sessions.py:430/:488`: tái dùng bản chấp nhận map 10/10 và cutoff 18/10 đã phê duyệt, kiểm tra file/SHA, đúng map và operator. Bổ sung dữ liệu đã có khi review bỏ trống các mục đó; không ghi đè `false` hoặc bằng chứng do operator cung cấp. API lưu review sau chuẩn hóa để evidence digest đúng bản thực sự được ký. Không tái dùng receipt, boot/session hay signature cũ.
3. `mobile_app/backend/agv_mobile_api.py:2797`: hợp nhất hai dòng báo NAV authority/odometry acceptance trùng thành một. Kiểm tra odometry thực sự vẫn ở `navigation_transport_ready():749`, không được bỏ hoặc giả thành true.

Không đổi verifier, Bridge, MUX, KEYBOARD, MIT, firmware, encoder, ultrasonic, giới hạn vận tốc, TF, map hoặc cấu hình Nav2. Không thêm scope/issuer/token/policy/endpoint. Các lớp xác minh chữ ký tại API/MUX/Bridge được giữ vì mỗi lớp bảo vệ một boundary; chúng không yêu cầu operator đo lại ba lần.

## Sáu điều kiện hiện hữu: xử lý riêng từng điều kiện

| Điều kiện | Kết luận và lý do |
|---|---|
| map_environment_verified | Tái dùng acceptance map 10/10, đúng combined SHA `023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec`. |
| physical_cutoff_verified | Tái dùng review totet đã duyệt ngày 18/10, SHA `fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a`. Không yêu cầu thử lại thiết bị nếu không có thay đổi; lời phủ nhận hiện thời không bị ghi đè. |
| odometry_validated | Chưa có khoảng cách/góc đo độc lập để đánh giá sai số. ROS +0,212 m và hai Goal succeeded không phải ground truth. Bảo vệ độ chính xác định vị khi tự hành; không phải yêu cầu audit encoder. |
| stop_under_load_verified | Chưa có số đo thời gian/quãng dừng ở tải sử dụng và giới hạn NAV2 0,10 m/s. ACK khi motor OFF chỉ chứng minh protocol; không chứng minh quãng dừng. |
| costmap_obstacle_verified | Có dữ liệu scan/costmap/lifecycle nhưng chưa có đối chiếu vật thật, mark/clear và khoảng trống được chấp nhận. Không yêu cầu hoàn thành Goal trước khi cấp receipt. |
| supervised_navigation_trial | Cần operator chấp nhận giám sát lượt thử NAV2 hiện tại. Approval manual 18/10 và Goal cũ không thay xác nhận hiện trường hôm nay. Không yêu cầu nghiệm thu Goal đã hoàn thành trước khi thử. |

Ràng buộc còn lại là nghiệm thu tự hành với bằng chứng thật, **không chỉ một checkbox hành chính**. `navigation_review_payload():139` giữ `Navigation physical/odometry checks PENDING`. API phát `NAVIGATION_EVIDENCE_REJECTED` kèm danh sách checks thiếu; `begin_navigation` vẫn phát `NAVIGATION_REVIEW_REQUIRED` khi chưa có receipt đúng NAV scope/context. Không dùng receipt WEB/KEYBOARD, không tự điền số đo.

## Kiểm chứng

- **14 targeted Python cases PASS** (RED → GREEN), chỉ logic mới; staged SHA bằng production. Test bằng transport giả gồm issuer/signature, normalized audit digest, fresh STOP/SELECTED, explicit ARM/Goal, expiry, stale ACK, sai bằng chứng/operator/map và shape. ARM/Goal trong test là FAKE ONLY. Không chạy suite lịch sử.
- Production CLI hiện tạo đúng template NAV2_EXISTING_V1 (`production_nav010_template.json`). Pure validation production tái dùng đúng 2 hồ sơ thật và từ chối 4 mục còn thiếu (`production_evidence_validation.json`), không ký.
- STOP thật qua `/command/stop` → MUX → Bridge/R1 trước reload: **11,361 ms**; sau reload 16:01:55 UTC: **18,035 ms**, tuổi ACK lúc quan sát **0,556 s**. Cùng UART context; Bridge kiểm tra pending sequence. Số sequence không được public nên không bịa số. Mỗi handshake chỉ 1 STOP. Proof này là bằng chứng tại thời điểm quan sát; không còn được gọi là fresh sau 5 giây.
- `NAV PREFLIGHT: LOCALIZED_READY`, exit 0 sau deploy. 8 lifecycle active, map 10/10 đúng, AMCL LOCALIZED, SLAM OFF, TF đúng owner; không nonzero quan sát được, PWM 0/0.
- API `ros_ready=true`, `mock=false`, anonymous WebSocket telemetry + ping/pong PASS. PIN thật **REAL_PIN_NOT_VERIFIED**, không lấy token/đóng giả phiên operator. Anonymous review 401 đúng thiết kế.
- `/cmd_vel`: duy nhất `totet_command_arbiter` publish, duy nhất `cmd_vel_usb` subscribe. `/command/control`: duy nhất `agv_mobile_api` publish. USB0 owner duy nhất PID 57125. MUX/adapter 102591/102592, Bridge 57125, LiDAR 8856 giữ nguyên. UI served SHA `702652f4974927ccd2790e0a4508a9d4b1924f73691f0f65b4e10e0bb62b20ec` không đổi.
- Live MUX STOPPED, source NONE, owner/lease NONE, ARM=false, output [0,0]. `healthy=false` khi chưa có motion authorization không được suy thành graph/UART hỏng. Không reset latch hoặc giả stationary.

## Trạng thái bàn giao

Receipt NAV2 **NOT ISSUED**; source NAV2 **BLOCKED**, chưa SELECTED. ARM và Goal vật lý **NOT VERIFIED**. Không báo khôi phục chạy thật hoàn tất chỉ từ test phần mềm.

Thao tác vận hành tiếp theo: thực hiện **phần đo còn thiếu trong checklist đã có**, dùng Pi/MIT, logger `../nav2_acceptance/capture.sh` và `../nav2_acceptance/CHECKLIST.md`; không làm lại encoder/cutoff/map. Cần khoảng cách/góc độc lập, STOP dưới tải 0,10 m/s, đối chiếu vật cản/costmap và xác nhận giám sát. Sau bằng chứng và approval thật, workflow PIN hiện có lấy current context → issuer → STOP/ACK mới → NAV2 SELECTED; operator tự ARM/xác nhận Goal. Agent chưa làm các thao tác đó.

Hai Goal 11/10 (13:40:53 và 13:55:42 UTC) được bảo toàn làm bằng chứng lịch sử; đối chiếu launcher/config/đường truyền tại `../nav2_restore_working_baseline/OLD_NEW.md`, nguồn/SHA tại `../nav2_final_recovery/`. Không rollback kiến trúc cũ.

Rollback **NOT EXECUTED**, xem `ROLLBACK.md`. Broad Markdown daily audit vẫn INCOMPLETE; không đổi thành PASS từ lần đọc tập trung này.
