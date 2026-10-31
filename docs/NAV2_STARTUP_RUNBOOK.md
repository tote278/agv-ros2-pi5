# TOTET — Mapping → Web Nav2, runbook hiện hành

Cập nhật 23/10/2026. Nguồn hiện hành:
`logs/web_nav2_readiness_20261023/CHECKPOINT.md`.
Totet đã xác nhận map10/10 không khớp khu vực hôm nay: phải lấy/lưu/duyệt map mới.
Không dùng lựa chọn cũ chỉ vì YAML/PGM còn hợp lệ.

Context đã chốt: Nav2/Web từng LOCALIZED/READY và hoàn thành Goal thật11/10.
Hiện lấy map cả phòng bằng keyboard; xem `logs/room_mapping_20261023/CHECKPOINT.md`.
FootprintX±70/Y±130mm, LiDAR150mm so đất, CPRx2~747.8/749.2 đã có; không hỏi đo
lại. Giữ laserTFyawπ, +Xtiến/+Ytrái vàinflation.15m. Chỉ nêu sai khác hình bao
khi có bằng chứng. ReviewNav2 không là điều kiện mở LOCAL_KEYBOARD manualhiện hữu.

## 1. Kiểm tra chỉ đọc khi Mapping đang PASS

```bash
cd /home/nhomtote/robot_ws
hostname -I
tmux list-sessions
curl -fsS http://127.0.0.1:8765/api/v1/health
curl -fsS http://127.0.0.1:8765/api/v1/nav/status
curl -fsS http://127.0.0.1:8765/api/v1/localization/readiness
python3 tools/map_selection.py show
vcgencmd get_throttled
```

Web: `http://<IP-LAN-hiện-tại>:8765/control`. Giám sát không cần PIN;
PIN/quyền/ARM/Goal là các bước riêng. Web hiện là Nav2-only; manual dùng đường
Pi đã có khi được operator cấp quyền hợp lệ. Không tự bật lại manual Web.
Mapping PASS không phải Nav2 READY. AMCL/lifecycle/costmaps không chạy trong
Mapping là trạng thái đúng. Không gọi launcher để làm các cờ đó xanh.

## 2. Hoàn thiện và lưu map mới — operator quyết định thời điểm

Không tự lái, reset SLAM, di chuyển robot bằng tay khi SLAM đang theo dõi, hoặc
ghi đè map cũ. Totet hoàn thiện map qua manual hợp lệ, kiểm tường không chồng,
scan khớp cấu trúc thật, vùng chạy đủ và hình bao robot phù hợp khoảng hở.
Khi robot đã dừng và totet chọn lưu, dùng helper sẵn có:

```bash
cd /home/nhomtote/robot_ws
bash ./save_ekf_map.sh
```

Helper tạo tên UTC mới trong `maps/final_navigation/`, từ chối overwrite, kiểm
đúng một `/map` publisher và mẫu OccupancyGrid, rồi lưu YAML/PGM. Không tự chọn
map cho Nav2. Lấy đúng đường dẫn in ra, kiểm metadata/ảnh và chất lượng:

```bash
python3 tools/map_selection.py validate /ABS/PATH/NEW_MAP.yaml
python3 tools/map_quality_report.py /ABS/PATH/NEW_MAP.yaml
```

Lệnh có placeholder không chạy nguyên văn. File valid hoặc báo cáo ảnh không
tự chứng minh khu vực còn khớp; operator phải duyệt map thực tế. Không promote
map demo/test chỉ vì tên có chữ final_navigation.

## 3. Phương án chuyển chế độ — CHỜ OPERATOR CHO PHÉP

Trước chuyển: map mới đã duyệt, không owner/lease/Goal, ARM=false, outputZERO,
core ROS/Bridge/MUX khỏe; operator đã quyết định thời điểm chuyển.

`start_nav2_tmux.sh --reuse-core MAP.yaml` hiện làm đúng các bước:

1. Kiểm idle/disarmed/noowner/nolease/zero và core telemetry mới.
2. Gửi một priority STOP qua MUX hiện hữu và đợi ACK mới.
3. Chỉ dừng SLAM Toolbox ở cửa sổ9 của `agv-map-ekf`, đợi node thực sự thoát;
   đổi tên session còn lại thành `agv-core`.
4. Giữ Bridge/UART, MUX+adapter, EKF, IMU relay, LiDAR/filter, static laser TF,
   chassis và Mobile API. Không dựng lại driver hay TF publisher.
5. Chọn map được chỉ định; tạo `agv-nav`, khởi động map_server+AMCL và các node
   controller, smoother, planner, behavior, bt_navigator, velocity_smoother cùng
   hai lifecycle managers. Navigation activation đợi initial pose thật.
6. Đầu ra velocity_smoother là `/command/nav2_raw` → adapter hiện hữu → MUX.
   Chỉ MUX publish `/cmd_vel`; Bridge hiện hữu vẫn là chủ UART duy nhất.

Chỉ thực thi sau khi totet duyệt đúng map và phương án trên:

```bash
AGV_NO_ATTACH=1 bash ./start_nav2_tmux.sh --reuse-core /ABS/PATH/NEW_MAP.yaml
```

Không chạy `agv-nav` không tham số khi selection còn trỏ map10/10 đã bị loại.
Không chạy full startup/legacy `--test-map` cạnh core đang tồn tại. Không chạy
Mapping và AMCL/Nav2 chồng nhau. Nếu chuyển thất bại, giữ STOP/noowner/disarmed,
thu log và đối chiếu owners trước; không kill toàn session hay restart tùy tiện.

## 4. TF và initial pose sau chuyển

TF đúng của core V3.2 hiện hành:

- AMCL: `map → odom` sau khi SLAM đã dừng.
- EKF: `odom → base_link`; Bridge `publish_odom_tf=false`.
- Static publisher hiện hữu: `base_link → laser`, [0,0,0.15]m, yawπ.

Không dùng hướng dẫn cũ tắt EKF và bật Bridge TF. Không tạo static TF mới khi
reuse-core. Trên Web hoặc RViz hiện hữu, operator đặt vị trí/hướng thật trên map
mới; preview không gửi pose. Xác nhận initial pose là thao tác riêng, không ARM.
Chờ AMCL/scan khớp map, TF liên tục và lifecycle active; sau đó mới chạy:

```bash
bash tools/nav_preflight.sh --require-localized
```

`LOCALIZED_READY` hoặc `agv-goal-ready` chỉ là kết quả phần mềm/preflight;
không thay signed review/receipt, owner/ARM hay nghiệm thu vật lý.

## 5. Quyền và Goal trên Web

Giữ DWB/Navfn và giới hạn NAV2_EXISTING_V1: tiến0.10m/s, angular0.30rad/s;
không nâng giới hạn. Inflation0.15m và footprint hiện có không phải chứng nhận
khoảng hở hay quãng dừng an toàn.

Dùng bộ nghiệm thu duy nhất đã có:
`logs/mit_web_authority_20261020/nav2_acceptance/CHECKLIST.md` và MEASUREMENTS.csv.
Còn cần bằng chứng độc lập quãng đường/góc odometry, STOP dưới tải, vật cản với
scan/costmap/clearance, map mới và sự sẵn sàng giám sát. Không audit/calibrate
encoder. Cutoff lịch sử chỉ tái dùng nếu thiết bị không đổi và operator tiếp
nhận bằng chứng trong review mới. Phép thử chạy xe cần approval manual riêng.

Sau đủ bằng chứng thật: PIN/WebSocket hiện hành → review NAV2 với file/SHA và
context boot/UART/map/session mới → issuer chính thức → STOP/ACK mới → Bridge
authorize → MUX NAV2 SELECTED → operator ARM → preview → xác nhận Goal riêng.
ACK idle cũ không là bằng chứng bắt đầu mới. Không tự ký/tick review, ARM, Goal,
resume sau fault hoặc replay lệnh cũ. Cancel/STOP qua đường ưu tiên hiện hữu;
nghiệm thu vật lý của chúng phải quan sát trong lần thử được duyệt.
