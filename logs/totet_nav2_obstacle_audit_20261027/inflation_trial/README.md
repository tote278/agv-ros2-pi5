# Inflation trial — offline, chưa chấp nhận

Bắt đầu từ `CHECKPOINT.md`; xem `inflation_before_after.png` và `PATH_COMPARISON.md`.

Thử đúng một ứng viên: Global/Local radius0,150→0,135m, scaling4 giữ nguyên. Kết quả native: cùng3ô, không thu hẹp costmap. Không có bản deploy được duyệt.

## Tái hiện chỉ trong bộ nhớ

Các lệnh dưới chỉ compile/run probe và xử lý file staging, không chạy node ROS, không gọi action/service production:

```bash
cd /home/nhomtote/robot_ws
source /opt/ros/jazzy/setup.bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
TRIAL=logs/totet_nav2_obstacle_audit_20261027/inflation_trial
nice -n 19 timeout 60s cmake -S "$TRIAL/native_probe" -B "$TRIAL/native_probe/build"
nice -n 19 timeout 60s cmake --build "$TRIAL/native_probe/build" -j1
nice -n 19 timeout 50s python3 "$TRIAL/compare_offline.py"
nice -n 19 timeout 20s python3 "$TRIAL/test_offline.py"
nice -n 19 timeout 10s python3 "$TRIAL/detour_offline.py"
```

Không chạy lại collector để xem kết quả; dữ liệu live đã lưu. Các script phân tích ghi lại output của trial, không chạm checkpoint/PPO/map hoặc config production.

`native_probe/main.cpp` không có rclcpp::init/Node/executor, publisher hoặc action client. Các thư viện native vẫn có thể ghi log stdout/stderr; đó không phải kết nối motor.

## Kiểm tra tính toàn vẹn

```bash
cd /home/nhomtote/robot_ws/logs/totet_nav2_obstacle_audit_20261027/inflation_trial
sha256sum -c SHA256SUMS
```

Hash manifest là trạng thái bàn giao trước khi tái chạy. Nếu chạy lại chương trình sinh artifact thì cần lưu riêng kết quả và tính manifest tương ứng; không coi mtime/metric thay đổi là production thay đổi.
