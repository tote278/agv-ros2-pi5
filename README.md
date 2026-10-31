# TOTET AGV — ROS 2 trên Raspberry Pi 5

![ROS 2 Jazzy](https://img.shields.io/badge/ROS_2-Jazzy-22314E?logo=ros&logoColor=white)
![Ubuntu 24.04](https://img.shields.io/badge/Ubuntu-24.04_LTS-E95420?logo=ubuntu&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Raspberry Pi 5](https://img.shields.io/badge/Raspberry_Pi-5-A22846?logo=raspberrypi&logoColor=white)

**Robot di động vi sai phục vụ nghiên cứu định vị, lập bản đồ và điều hướng trong nhà.**

Raspberry Pi 5 xử lý ROS 2, LiDAR, SLAM, Nav2 và giao diện người vận hành.
ESP32 phụ trách giao tiếp cảm biến, encoder và chấp hành động cơ qua đường
USB–serial có kiểm tra. Web, RViz và ứng dụng Android được tổ chức quanh
cơ chế phân quyền, STOP/ACK, ARM, watchdog và điều phối nguồn lệnh.

Robot đã có các phiên đến đích thật được operator xác nhận. Phạm vi dự án
là thực nghiệm có giám sát; kết quả phần mềm và mô phỏng được ghi riêng với
nghiệm thu trên xe. Chưa có chứng nhận an toàn công nghiệp hoặc bằng chứng
tránh được mọi vật cản.

> **Mốc tài liệu:** 31/10/2026, đối chiếu source và hồ sơ vận hành đến 27/10/2026.
> Đây là bản lưu mã nguồn và bàn giao kỹ thuật, không phải ảnh hệ thống hoàn chỉnh
> hay bản khôi phục tự động. Trạng thái runtime phải được kiểm tra tại thời điểm vận hành.

## Mục lục

- [Mục tiêu và chức năng](#mục-tiêu-và-chức-năng)
- [Phần cứng](#phần-cứng)
- [Công nghệ](#công-nghệ)
- [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
- [Cấu trúc repository](#cấu-trúc-repository)
- [Web GUI, RViz và MIT App](#web-gui-rviz-và-mit-app)
- [Cảm biến, định vị, SLAM và Nav2](#cảm-biến-định-vị-slam-và-nav2)
- [AI và mô phỏng](#ai-và-mô-phỏng)
- [Cài đặt và khởi chạy](#cài-đặt-và-khởi-chạy)
- [Vận hành an toàn](#vận-hành-an-toàn)
- [Trạng thái và hướng phát triển](#trạng-thái-và-hướng-phát-triển)
- [Tài liệu kỹ thuật](#tài-liệu-kỹ-thuật)

## Mục tiêu và chức năng

- Kết nối robot vi sai thực với hệ sinh thái ROS 2 Jazzy.
- Thu nhận LiDAR, encoder, IMU và ba kênh siêu âm; theo dõi tuổi và độ hợp lệ dữ liệu.
- Ước lượng chuyển động cục bộ, quản lý TF, tạo bản đồ và định vị trên bản đồ đã duyệt.
- Điều hướng bằng Nav2, xem trước đường đi và xác nhận đích qua giao diện vận hành.
- Giám sát map, heading, cảm biến, trạng thái quyền điều khiển và telemetry.
- Phát triển ứng dụng MIT App Inventor cùng các pipeline DL/RL độc lập với production.

Trong README này, **đã xác nhận thực tế** nghĩa là có log/xác nhận operator;
**PASS phần mềm** chỉ áp dụng đúng phạm vi kiểm thử đã ghi;
**STAGED** nghĩa là có bản chuẩn bị nhưng chưa triển khai;
**chưa kiểm chứng** không được hiểu là đã sẵn sàng chạy xe.

## Phần cứng

| Thành phần | Thiết bị / thông số có căn cứ | Vai trò và giới hạn bằng chứng |
|---|---|---|
| Máy tính chính | Raspberry Pi 5 | ROS 2, xử lý cảm biến, Web/API và điều hướng |
| Vi điều khiển | ESP32, USB–serial CP2102, 115200 baud | Telemetry và chấp hành; binary đang flash phải có bằng chứng riêng |
| Truyền động | Hai động cơ DC giảm tốc GA25 có encoder; danh định 12 V theo hồ sơ operator | Robot vi sai; tải trọng và mô-men liên tục chưa được xác minh đầy đủ |
| Driver động cơ | L298N theo chú thích firmware/wiring | Chưa dùng ảnh bo mạch để xác nhận phiên bản hoặc số module |
| LiDAR 2D | SLAMTEC RPLIDAR C1, USB serial 460800 baud | `/scan`; mặt quét được operator xác nhận khoảng 150 mm so với sàn |
| IMU | BNO055 qua UART của ESP32 | Gyro/IMU; không mặc định heading từ từ kế là hướng tuyệt đối tin cậy |
| Siêu âm | Ba kênh trái/giữa/phải, HC-SR04 theo source | Bổ sung quan sát gần; có trạng thái invalid/stale, không bảo đảm phủ kín mọi vật cản thấp |
| Hiển thị | OLED SSD1306, I²C bus 1, địa chỉ `0x3C` | Trạng thái robot và nguồn |
| Nguồn logic | Waveshare UPS Module 3S, INA219 tại `0x41` | Telemetry áp/dòng; mức pin suy từ điện áp là ước lượng |
| Nguồn động cơ | Nhánh nguồn riêng do operator quản lý | Không suy vị trí công tắc vật lý từ ROS hoặc Web |

Thông số odometry đang lưu: bán kính bánh **0,034 m**, khoảng cách tâm bánh
**0,218 m**, encoder trái/phải **747,8 / 749,2 count/vòng bánh**.
Footprint Nav2 là **X ±0,07 m, Y ±0,13 m**, padding **0,02 m**.
Đây là cấu hình đã chốt, chưa đại diện cho toàn bộ dây/gá/cảm biến nhô ra.

Nguồn đối chiếu: [robot.yaml](src/pi_esp32_bridge/config/robot.yaml),
[cấu hình UPS](src/pi_esp32_bridge/config/oled_battery.yaml) và
[báo cáo phần cứng, động học và bằng chứng](reports/robot_di_dong_20261026/NOI_DUNG_BAO_CAO.md).
Pinout lịch sử và candidate có khác biệt; không dùng README làm hướng dẫn đấu lại dây.

## Công nghệ

| Tầng | Thành phần |
|---|---|
| Hệ điều hành | Ubuntu 24.04 LTS, ARM64 trên Pi 5 |
| Middleware | ROS 2 Jazzy, `rclpy`, Cyclone DDS; domain dự án `7` |
| ROS build | `ament_python`, `colcon build --symlink-install` |
| Lập bản đồ | SLAM Toolbox, bộ lọc LiDAR `laser_filters` |
| Ước lượng / định vị | Encoder odometry, `robot_localization` EKF, AMCL, TF2 |
| Điều hướng | Nav2, Navfn, DWB, Behavior Tree, costmap và velocity smoother |
| Giao diện | Python 3.12, FastAPI, Uvicorn, WebSocket, HTML/CSS/JavaScript, RViz2 |
| Android | MIT App Inventor: Designer, Blocks, WebViewer và native Web/Clock |
| Firmware | Arduino C/C++ cho ESP32; giao thức serial R1 |
| AI nghiên cứu | PyTorch, Gymnasium, PPO, ONNX/ONNX Runtime; môi trường Python riêng |

Jazzy là nền tảng đang được source/launcher sử dụng. Những tài liệu cũ có cấu hình
ROS domain, TF hoặc trạng thái tính năng khác cần được đọc theo mốc thời gian.

## Kiến trúc hệ thống

```mermaid
flowchart TB
    subgraph Operator["Người vận hành"]
        WEB["Web Control Center"]
        MIT["MIT App Android"]
        RVIZ["RViz2"]
    end

    subgraph Pi["Raspberry Pi 5 · Ubuntu 24.04 · ROS 2 Jazzy"]
        API["FastAPI :8765<br/>PIN, session, preview, xác nhận"]
        NAV["Nav2<br/>Navfn · DWB · Behavior Tree"]
        ADAPTER["Nav2 command adapter"]
        MUX["Command Arbiter<br/>source lease · ARM · fail-closed"]
        BRIDGE["Pi–ESP32 Bridge<br/>serial · parser · STOP/ACK · guard"]
        EKF["EKF<br/>wheel vx + gyro wz"]
        FILTER["LiDAR filters"]
        SLAM["SLAM Toolbox<br/>chế độ mapping"]
        LOCAL["Map server + AMCL<br/>chế độ navigation"]
        TF["TF: map → odom → base_link → laser"]
    end

    subgraph Hardware["Cảm biến và chấp hành"]
        LIDAR["RPLIDAR C1"]
        ESP["ESP32<br/>encoder · BNO055 · ultrasonic"]
        DRIVE["Driver + động cơ"]
    end

    WEB --> API
    MIT --> API
    RVIZ -->|"Goal / pose qua cổng kiểm soát"| API
    API -->|"Goal được chấp nhận"| NAV
    API -->|"quyền và nguồn lệnh"| MUX
    NAV -->|"/command/nav2_raw"| ADAPTER
    ADAPTER --> MUX
    MUX -->|"/cmd_vel"| BRIDGE
    BRIDGE <-->|"USB serial R1"| ESP
    ESP --> DRIVE
    BRIDGE -->|"odom + IMU qua relay"| EKF
    EKF --> TF
    LIDAR -->|"/scan"| FILTER
    FILTER -->|"/scan_filtered"| SLAM
    LIDAR --> NAV
    LIDAR --> LOCAL
    SLAM --> TF
    LOCAL --> TF
    LOCAL --> NAV
    TF --> API

    AI["Hybrid AI tùy chọn<br/>observer / diagnostics :8787"]
    TRAIN["AI research :8785<br/>dataset · SIM · training offline"]
    BRIDGE -.->|"chỉ quan sát khi được duyệt"| AI
    LIDAR -.-> AI
```

Sơ đồ thể hiện luồng chức năng, không phải sơ đồ đấu dây. SLAM và AMCL thay nhau
giữ `map → odom` theo chế độ. AI không có đường cấp quyền/chấp hành vào MUX.
Training Dashboard độc lập với ROS production. Một Bridge sở hữu UART ESP32;
một Command Arbiter là publisher vận tốc cuối trên `/cmd_vel`.

## Cấu trúc repository

```text
agv-ros2-pi5/
├── src/
│   ├── pi_esp32_bridge/       # Serial, telemetry, guard, odom, launch/config/URDF
│   ├── totet_command_arbiter/ # Điều phối nguồn lệnh và Nav2 input adapter
│   └── totet_hybrid_ai/       # Observer AI, diagnostics và dashboard riêng
├── mobile_app/
│   ├── backend/              # FastAPI và tích hợp ROS
│   ├── web_control/          # Web HMI
│   ├── web_map/              # Hiển thị và chuyển đổi tọa độ map
│   ├── mit_app/              # App Inventor đời đầu
│   ├── mit_tote_agv_v2/       # Source, builder, tests và các release .aia
│   └── config/               # Cấu hình ứng dụng; bí mật cấp riêng
├── firmware_candidates/      # Firmware ESP32 candidate, có nhãn trạng thái
├── ai_research/              # Dataset pipeline, DL/RL, dashboard, evaluation
├── config/                   # RViz, lựa chọn map, hồ sơ và unit nguồn
├── maps/                     # Map YAML/PGM đang lưu
├── tools/                    # Preflight, kiểm tra, map và công cụ vận hành
├── docs/                     # Runbook, tích hợp và audit
├── logs/                     # Checkpoint, source đóng băng/staging và bằng chứng
├── reports/                  # Báo cáo, sơ đồ và tính toán kỹ thuật
├── agv_env.sh                # Môi trường ROS/DDS và overlay cơ sở
├── start_mapping_tmux.sh      # Khởi tạo các chế độ mapping
├── start_nav2_tmux.sh         # Chuyển sang Nav2, hỗ trợ --reuse-core
├── save_ekf_map.sh            # Lưu map mới, không tự duyệt map
└── AGV_MASTER_PROGRESS_LATEST.md
```

**Không xóa hoặc bỏ toàn bộ `logs/` khi chuẩn bị triển khai:** launcher hiện tham
chiếu source/overlay đóng băng bên trong. Thư mục này chứa cả lịch sử và staging;
một file có mặt không chứng minh nó đã được deploy.

Các phần nằm ngoài snapshot cần được bàn giao riêng:

- `~/sllidar_ws`: driver bên thứ ba; giữ upstream và revision, không vendor cả workspace.
- `~/esp32_robot`: firmware robot trên Pi; source candidate trong repo không thay thế
  bằng chứng binary đã flash. Các dự án MIT RC standalone cũng có lịch sử Git riêng.
- `~/totet_ai_lab/totet_nav_ai_v1`: dự án Navigation AI V1 độc lập; source/model đầy đủ
  không nằm trong cây này. Repo giữ các checkpoint/báo cáo liên quan.
- YOLO/Hailo tại `~/totet_yolo` là nhánh ngoài repository này, không được mặc định
  là thành phần điều hướng production.
- DDS XML trong thư mục home, secrets/keys, môi trường ảo, build/install và bag/weights
  không được giả định đã có chỉ bằng thao tác clone.
- `mobile_app/install/` có trên Pi gốc nhưng **chưa được track trong snapshot Git**;
  quy tắc ignore `install/` cũng khớp thư mục source này. Installer/API unit cần
  được bổ sung trong một thay đổi riêng đã review, không tự tạo service từ bản clone.

## Web GUI, RViz và MIT App

### Web Control Center

Địa chỉ: **`http://<IP-của-Pi>:8765/control`**; có thể dùng `tote-pi.local` nếu
mạng hỗ trợ phân giải tên này. FastAPI phục vụ HMI và API hiện có, không cần
dựng thêm backend song song.

- Xem map, scan, pose/heading, đường đi, telemetry và trạng thái hệ thống.
- Chọn X/Y/yaw, xem trước đường đi, rồi xác nhận Goal theo quyền phiên.
- Tách thao tác initial pose khỏi Goal; không tự coi AMCL đã hội tụ.
- Quản lý PIN/session, review, nguồn điều khiển, ARM và STOP/Cancel.
- Có các luồng manual trong source/lịch sử; giao diện Web/RViz mới dùng NAV2
  có kiểm soát. Không tự bật lại chế độ Web manual chỉ vì code còn tồn tại.

RViz Goal đi qua cổng admission của API. Theo workflow đã bàn giao, cấu hình
`2D Pose Estimate` gửi vào **`/navigation/initialpose_request`**; RViz còn phát trực
tiếp `/initialpose` có thể khiến nguồn quyền bị chặn đúng thiết kế.
Xem [hướng dẫn Web/RViz](logs/web_rviz_dual_20261025/OPERATOR.md).

### MIT App Inventor

Nguồn Android gồm `.scm`, `.bky`, assets và builder. Bản **V3.4.5** có tại:
[TOTET_AGV_MIT_V3_4_5.aia](mobile_app/mit_tote_agv_v2/releases/v3_4_5/TOTET_AGV_MIT_V3_4_5.aia).

Ứng dụng có các trang điều khiển, map, cảm biến, nhật ký và cài đặt. Giao diện
lai WebViewer dùng native Web component cho HTTP; phiên mới không được tự
khôi phục ARM hoặc replay chuyển động. Nhả nút, mất quyền hoặc dữ liệu cũ phải
khóa đường lệnh theo contract backend.

Import: MIT App Inventor → **Projects → Import project (.aia) from my computer**.
Các release cũ/public/coursework phục vụ những phạm vi khác nhau; kiểm tra credential
cố định trong Blocks trước khi chia sẻ hoặc sử dụng. README không cung cấp PIN/mật khẩu.

V3.4.5 đã có kiểm tra JS, cấu trúc AIA, Blocks interpreter và Chromium theo
[checkpoint](mobile_app/mit_tote_agv_v2/releases/v3_4_5/CHECKPOINT.md).
**Android/AI Companion/APK và ổn định trên xe thật của bản này chưa được nghiệm thu.**
Kiểm tra offline không thay cho official MIT compiler hoặc Android runtime.

### Chức năng đang chuẩn bị

Mission queue nhiều waypoint, HOME và return-home có source/staging và kiểm thử
cách ly. **Chưa deploy, chưa chạy mission thật.** Các module có trong repo không
đồng nghĩa panel/tính năng đã được bật trên Web production.
Xem [checkpoint multi-waypoint](logs/totet_hybrid_multiwaypoint_20261026/CHECKPOINT.md).

## Cảm biến, định vị, SLAM và Nav2

### Chuỗi dữ liệu và TF

| Interface | Vai trò |
|---|---|
| `/scan` → `/scan_filtered` | LiDAR gốc và scan đã lọc cho mapping |
| `/odom` | Wheel odometry từ Bridge; giữ nguyên frame và quy ước encoder |
| `/imu/data_raw` → `/imu/gyro_ekf` | IMU qua relay phục vụ EKF |
| `/odometry/filtered` | Kết quả `robot_localization` trong chế độ EKF |
| `/ultrasonic/status` | Service trạng thái siêu âm, gồm freshness/validity |
| `/command/nav2_raw` | Đầu ra Nav2 trước adapter và admission |
| `/cmd_vel` | Đầu ra cuối của MUX tới Bridge |

Quy ước thân xe: **+X tiến, +Y trái, +Z lên; yaw dương quay trái**.
Với core `ekf_promoted`, EKF hợp nhất **wheel vx** và **gyro wz**, giữ TF
`odom → base_link`; Bridge tắt quyền phát TF này. SLAM giữ `map → odom` khi
mapping; AMCL tiếp quản trong navigation. Các mode không EKF có quyền TF khác,
không được trộn cấu hình giữa chúng.

Launcher đang lưu `base_link → laser` với z `0,15 m`, yaw `π`.
URDF còn các frame/khớp placeholder; không dùng chúng thay cho số đo lắp đặt
hoặc tự sửa TF đã được operator xác nhận.

### Mapping và localization

Mapping promoted sử dụng SLAM Toolbox với
[slam_tuned.yaml](src/pi_esp32_bridge/config/slam_tuned.yaml), scan đã lọc và
[EKF promoted](src/pi_esp32_bridge/config/ekf_wheel_imu_promoted.yaml).
Map được lưu thành YAML/PGM; lưu thành công không tự lựa chọn/duyệt map cho Nav2.

Chuyển navigation cần map đúng khu vực thực tế, initial pose do operator đặt,
AMCL/TF phù hợp và lifecycle sẵn sàng. Không chạy SLAM và AMCL cùng phát
`map → odom`. Các map lưu trong repository có thể thuộc những phiên/khu vực khác nhau.

### Nav2 và phạm vi tránh vật cản

[nav2_conservative.yaml](src/pi_esp32_bridge/config/nav2_conservative.yaml) dùng
Navfn làm planner toàn cục, DWB làm controller cục bộ, Obstacle/Inflation Layer
và velocity smoother. Giới hạn lệnh lưu trong cấu hình: tiến **0,10 m/s**,
quay **0,30 rad/s**; inflation **0,15 m**. Giá trị lệnh không phải phép đo tốc độ thực.

Có log Goal thành công và xác nhận Web/RViz thực tế. Vẫn có báo cáo va chân bàn/gá;
LiDAR 2D không quan sát toàn bộ hình học 3D. Invalid/stale/timeout hoặc siêu âm `-1`
không được suy thành CLEAR. Inflation không phải khoảng hở bảo đảm của toàn thân xe.

Ứng viên inflation `0,135 m` ngày 27/10 chỉ được thử offline, không đạt mục tiêu
thu hẹp costmap và **không được chấp nhận/deploy**. Giữ baseline `0,15 m`.
Xem [kết quả và giới hạn](logs/totet_nav2_obstacle_audit_20261027/inflation_trial/CHECKPOINT.md).

## AI và mô phỏng

| Thành phần | Phạm vi | Trạng thái |
|---|---|---|
| `ai_research/` | Bag audit, dataset, CNN/PPO, Gym simulation, ONNX, Training Dashboard localhost `8785` | Pipeline/technical smoke có bằng chứng; model smoke không phải model chính thức |
| `src/totet_hybrid_ai/` | Quan sát cảm biến/TF/model, diagnostics và dashboard `8787` | Kiến trúc shadow-only; accepted model và live gate còn bị chặn, không tự startup |
| Navigation AI V1 ngoài repo | PPO từ đầu, curriculum, checkpoint BEST/LATEST, đánh giá simulation | Chưa đạt collision gate, chưa triển khai lên robot |

Huấn luyện chính thức do **totet** chọn cấu hình và bắt đầu. Dataset thật và SIM
phải phân biệt; split cần ít nhất **3 phiên độc lập**, weak geometric labels không
phải ground truth va chạm. Không chia frame trong một bag để giả khả năng tổng quát.

Benchmark classroom 26/10 ghi BEST PPO thành công **39/50**, va chạm **11/50**.
Đối chứng là A* tracker, **không phải Nav2**; không dùng số liệu này để kết luận
AI tốt hơn Nav2 hoặc tránh vật cản thật. Reward V2 mới được chuẩn bị và technical
smoke, chưa chứng minh cải thiện chất lượng.

Đọc [AI README](ai_research/README.md),
[tiến độ training](ai_research/AI_TRAINING_PROGRESS.md),
[đánh giá model](ai_research/AI_MODEL_EVALUATION.md) và
[benchmark classroom](logs/totet_ai_classroom_20261026/CHECKPOINT.md).
Training Dashboard, observer và robot Web là ba thành phần khác nhau; AI không
được tự cấp ARM, gửi Goal hay thay Guard/Nav2 trong production.

## Cài đặt và khởi chạy

### 1. Lấy mã nguồn để đọc và review

Repository dùng SSH và cần tài khoản/key có quyền truy cập:

```bash
git clone --branch main git@github.com:tote278/agv-ros2-pi5.git ~/agv_github_export
cd ~/agv_github_export
```

Trên Pi hiện hữu, `~/robot_ws` là workspace vận hành; `~/agv_github_export` là
bản Git xuất lưu trữ. Không sao chép đè hoặc chạy launcher từ bản export để thử.
Các bước build/restore dưới đây dành cho môi trường mới hoặc phiên bảo trì đã duyệt.

### 2. Chuẩn bị dependency và các phần ngoài repo

Cần ROS 2 Jazzy cùng Nav2, SLAM Toolbox, `robot_localization`, `laser_filters`,
RViz2, Cyclone DDS, Python serial và `tmux`. Đối chiếu `package.xml`, launch và
requirements của từng module; một manifest chưa khai báo hết mọi dependency của script.

Driver C1 nằm trong `~/sllidar_ws/src/sllidar_ros2`, upstream
[Slamtec/sllidar_ros2](https://github.com/Slamtec/sllidar_ros2), revision được kiểm kê:
`34300099fadfc772965962dec837bf436706188f`.
Sau khi chuẩn bị đúng source/dependency trong workspace riêng:

```bash
cd ~/sllidar_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

`agv_env.sh` còn tham chiếu `~/cyclonedds_wsl.xml`; file này phải được bàn giao và
kiểm tra theo mạng Pi thực tế, không suy môi trường WSL từ tên file. Keys, PIN
verifier và hồ sơ quyền phải được cấp/quản lý riêng ngoài Git; không chuyển nguyên
approval cũ sang máy hoặc boot mới.

### 3. Build source ROS trong workspace được chuẩn bị

Sau khi bố trí source tại đường dẫn mà script hiện dùng (`~/robot_ws`):

```bash
cd ~/robot_ws
source /opt/ros/jazzy/setup.bash
source ~/sllidar_ws/install/setup.bash
colcon build --symlink-install --base-paths src \
  --packages-select pi_esp32_bridge totet_command_arbiter totet_hybrid_ai
source install/setup.bash
```

`--base-paths src` giới hạn discovery vào ba package gốc, tránh các bản staging
trùng tên dưới `logs/`. Build này **chưa khôi phục các overlay đóng băng** mà
launcher production yêu cầu:

| Overlay được script tham chiếu | Source cần đối chiếu/tái build |
|---|---|
| `logs/mit_web_authority_20261020/speed020_completion_073550Z/install/` | [stage/src](logs/mit_web_authority_20261020/speed020_completion_073550Z/stage/src) |
| `logs/mit_web_authority_20261020/local_expiry_fix/install/` | [stage/pi_esp32_bridge](logs/mit_web_authority_20261020/local_expiry_fix/stage/pi_esp32_bridge) |

`build/` và `install/` không được lưu; cần dựng đúng revision, kiểm SHA/import
và thứ tự source theo checkpoint. **Khôi phục từ clone lên Pi mới chưa được diễn tập.**
Không xóa kiểm tra overlay hay dùng source cũ để vượt lỗi thiếu deployment.

Web dùng venv có `--system-site-packages` và
[requirements backend](mobile_app/backend/requirements.txt).
Installer `mobile_app/install/install_mobile_api.sh` hiện có **trên Pi gốc**, chưa
có trong snapshot Git này. Script tạo venv và dùng `sudo` cài/enable/start
`agv-mobile-api.service`; cần bàn giao source/unit và review trong phiên cài đặt
riêng. Không dùng installer để kiểm tra tài liệu trên production hoặc mở backend/Bridge trùng.

### 4. Kiểm tra chỉ đọc trên Pi đã triển khai

```bash
cd ~/robot_ws
hostname -I
tmux list-sessions
curl -fsS http://127.0.0.1:8765/api/v1/health
curl -fsS http://127.0.0.1:8765/api/v1/nav/status
curl -fsS http://127.0.0.1:8765/api/v1/localization/readiness
python3 tools/map_selection.py show
```

Nếu dịch vụ/core chưa chạy, ghi nhận trạng thái đó; không tự startup stack để
làm các cờ readiness xanh. Health HTTP không chứng minh đủ quyền hoặc an toàn chuyển động.

### 5. Mapping → lưu map → navigation

Đây là trình tự dành cho operator sau khi môi trường và điều kiện triển khai đã
được kiểm tra. Các script dưới đây khởi tạo/chuyển chế độ hoặc lưu dữ liệu thật;
không phải lệnh kiểm thử README.

1. Khi chưa có core/owner trùng và operator quyết định bắt đầu mapping:

   ```bash
   cd ~/robot_ws
   AGV_NO_ATTACH=1 bash ./start_mapping_tmux.sh ekf_promoted
   ```

2. Operator hoàn thiện bản đồ bằng đường điều khiển đã được cấp quyền. Khi đã dừng
   và chọn lưu, dùng `bash ./save_ekf_map.sh`. Helper không tự duyệt/chọn map.
3. Kiểm tra đúng file YAML/PGM vừa lưu và khu vực thực; xác nhận map phù hợp.
4. Khi core còn khỏe, idle/disarmed/noowner và operator cho phép chuyển chế độ:

   ```bash
   AGV_NO_ATTACH=1 bash ./start_nav2_tmux.sh --reuse-core /ABS/PATH/APPROVED_MAP.yaml
   ```

   Thay placeholder bằng map đã duyệt. Script gửi STOP/đợi ACK, dừng SLAM,
   giữ core hiện hữu và khởi tạo AMCL/Nav2; không dùng để chạy cạnh một stack khác.
5. Operator đặt initial pose thật, chờ localization/TF/lifecycle, rồi kiểm tra
   `bash tools/nav_preflight.sh --require-localized`.
6. Trên Web/RViz: PIN và review theo context hiện tại → nhận nguồn → operator ARM
   → preview → xác nhận Goal riêng. Không tự ký review, ARM hoặc gửi Goal bằng CLI.

Chi tiết: [runbook startup](docs/NAV2_STARTUP_RUNBOOK.md) và
[workflow Web/RViz](logs/web_rviz_dual_20261025/OPERATOR.md).
Map cũ hợp lệ về file vẫn có thể không còn khớp nơi chạy; không chọn theo tên hoặc ngày một cách tự động.

## Vận hành an toàn

- **Một nguồn lệnh, một chủ serial:** không publish `/cmd_vel` ngoài MUX, không mở
  serial song song Bridge, không dựng thêm bridge hoặc core trùng.
- **Quyền không đồng nghĩa ARM:** session, source lease, review, firmware/Bridge
  readiness, STOP ACK và ARM là các bước có điều kiện; không bỏ gate để chạy thử.
- **Dữ liệu thiếu phải khóa đúng:** invalid/stale/unknown không thành CLEAR.
  Mất mạng, hết hạn, fault hoặc STOP không được tự replay/ARM/resume.
- **Relocation có quy trình:** STOP/release trước khi di chuyển xe bằng tay;
  đặt lại pose thật, đợi AMCL/TF phù hợp rồi mới nhận quyền và xác nhận đích mới.
- **Nguồn động cơ do totet quản lý.** Phần mềm không suy trạng thái công tắc;
  cutoff và giám sát trực tiếp vẫn cần cho phiên chạy thật.
- Không tự flash firmware, thay GPIO, dấu encoder, geometry, TF, inflation hoặc
  tăng giới hạn vận tốc/deadman để né blocker.
- Giữ keys, PIN, Wi-Fi credentials và token ngoài mã/tài liệu phát hành. Kiểm tra
  cả lịch sử Git, source unpacked và nội dung `.aia`; private repo không thay quản lý bí mật.
- Không chạy nguyên bộ test legacy lên Pi đang vận hành: đã có hồ sơ lỗi cô lập
  test tác động lifecycle production. Chỉ dùng tập test đã kiểm tra isolation.

## Trạng thái và hướng phát triển

| Hạng mục | Bằng chứng / trạng thái bàn giao | Phần còn lại |
|---|---|---|
| ROS, odometry, EKF, TF, SLAM | Đã có các phiên tích hợp/vận hành được ghi nhận | Kiểm tra freshness, owner và đúng mode ở mỗi phiên mới |
| Web/RViz navigation | Có log Goal thật và operator xác nhận vận hành Web/RViz, relocation | Chưa có thống kê thành công toàn bộ phiên; không kết luận tránh va chạm toàn diện |
| Siêu âm / Guard | Có telemetry hợp lệ và logic freshness/fail-closed | Coverage, vật thấp và giới hạn hình bao phải gắn với bằng chứng phù hợp |
| MIT V3.4.5 | PASS phần mềm theo checkpoint | Android thực, official import/build và ổn định trên xe còn chưa kiểm chứng |
| Multi-waypoint / HOME | STAGED, kiểm thử cách ly | Cần duyệt deploy và thử nghiệm riêng trên hệ thống thật |
| Inflation 0,135 m | Thử offline, không được chấp nhận | Giữ baseline 0,15 m; chưa triển khai ứng viên |
| AI | Pipeline/SIM/observer có source; PPO chưa đạt gate | Model/data/benchmark và live deployment cần duyệt riêng |
| Khôi phục môi trường | Có source, cấu hình và tài liệu | Chưa diễn tập cold restore từ clone; còn dependency/overlay/secrets ngoài Git |

Ưu tiên tiếp theo là bảo toàn baseline đã chạy, hoàn thiện hồ sơ hình bao và
coverage, đánh giá định lượng theo protocol, nghiệm thu MIT trên Android và
diễn tập khôi phục trên môi trường riêng. Multi-waypoint và AI chỉ được triển
khai sau review phù hợp; không dùng kết quả smoke hoặc trạng thái READY thay
cho bằng chứng vận hành thực tế.

## Tài liệu kỹ thuật

| Tài liệu | Nội dung |
|---|---|
| [Checkpoint chung](AGV_MASTER_PROGRESS_LATEST.md) | Các mốc bàn giao; đọc cùng checkpoint chuyên đề mới nhất |
| [Báo cáo robot di động](reports/robot_di_dong_20261026/NOI_DUNG_BAO_CAO.md) | Phần cứng, động học, nguồn, TF, SLAM, Nav2 và giới hạn bằng chứng |
| [Runbook Nav2](docs/NAV2_STARTUP_RUNBOOK.md) | Mapping, map, reuse-core, localization và quyền vận hành |
| [Web/RViz](logs/web_rviz_dual_20261025/OPERATOR.md) | Goal, initial pose, relocation và thao tác operator |
| [MIT V3.4.5](mobile_app/mit_tote_agv_v2/releases/v3_4_5/CHECKPOINT.md) | Source AIA, regression và phần Android chưa nghiệm thu |
| [AI architecture](HYBRID_AI_FULL_ARCHITECTURE.md) | Sensor/model gate, observer và ranh giới shadow-only |
| [AI training/evaluation](ai_research/AI_MODEL_EVALUATION.md) | Phân biệt real/SIM, technical smoke và chất lượng model |
| [Multi-waypoint](logs/totet_hybrid_multiwaypoint_20261026/CHECKPOINT.md) | Tính năng đang staging và điều kiện review triển khai |
| [Firmware candidate](firmware_candidates/totet_mapping020/README.md) | Source đề xuất và giới hạn flash/motion approval |

Khi tài liệu cũ khác source hoặc bằng chứng mới, đối chiếu đúng launcher, revision,
chế độ và ngày thử. Không biến một checkpoint lịch sử thành khẳng định về robot hiện tại.
