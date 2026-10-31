# Kiểm kê lưu trữ AGV lên GitHub — 31/10/2026 UTC+7

**Kết quả: FAIL — chưa commit/push, chưa có bản sao AGV được xác minh trên GitHub.**
Đã dừng tại cổng bảo mật theo yêu cầu của totet. Không thay source điều khiển,
firmware, GPIO, service, nguồn điện; không chạy ROS, flash hay lệnh chuyển động.

## Kết quả bắt buộc

| Hạng mục | Trạng thái | Bằng chứng / giới hạn |
|---|---|---|
| Repository URL | UNKNOWN | Dự kiến `https://github.com/tote278/agv-ros2-pi5`; chưa tạo. Connector GET trả 404: chưa tồn tại **hoặc** chưa có quyền truy cập. |
| Branch / SHA AGV | UNKNOWN | `~/robot_ws` chưa là Git repository; không có branch/commit AGV để đối chiếu. |
| Kiểm kê thành phần | PASS | Đã kiểm tra nhiều thư mục, Git/worktree, firmware, Web, `.aia`, ROS, AI và dependency; xem bảng dưới và inventory JSON. |
| Thành phần đã lưu trên GitHub trong phiên | FAIL | Không có. Chưa staging, commit, tạo repository hoặc push. |
| Bảo mật | FAIL | PIN verifier đang dùng trong Web; mật khẩu Wi-Fi literal trong source và HEAD của ba nhánh MIT. Chưa đủ điều kiện xuất bản. |
| Push | FAIL | Không thực hiện vì blocker bảo mật. Pi thiếu `gh`, token/credential helper và SSH private key đăng nhập GitHub chưa có trong `~/.ssh`. |
| Đồng bộ local/GitHub | UNKNOWN | Chưa có SHA AGV local/remote để so sánh; không tuyên bố đồng bộ. |

Connector GitHub nhận diện tài khoản `tote278`; danh sách repo truy cập được rỗng.
Điều này không chứng minh tài khoản không có repo, cũng không chứng minh có quyền
tạo/push. Các tool GitHub hiện có không cung cấp thao tác tạo repository.
Không cài công cụ hệ thống, không tạo key/token, không đổi Git identity.

## Thành phần phát hiện và phạm vi cần lưu

Tất cả các thành phần dưới đây **chưa được đưa lên GitHub trong phiên này**.

| Thành phần | Nguồn hiện có | Hướng lưu / lý do chưa lưu |
|---|---|---|
| ROS 2 custom source | `robot_ws/src/pi_esp32_bridge`, `totet_command_arbiter`, `totet_hybrid_ai` | Cần lưu source/package/launch/tests/URDF/config; đang bị chặn push. |
| Bringup, SLAM/Nav2, vận hành | Script ở root, `tools/`, `config/`, `maps/`, `src/*/config` | Giữ cả map PGM/YAML cần thiết; không thay interface. Source hiện dùng **Jazzy**, không ép chuyển Humble. |
| Web GUI / API | `robot_ws/mobile_app/` | Giữ backend, Web, requirements, installer/unit mẫu và tài liệu; loại `config/control_pin.json` và runtime captures. |
| MIT App Inventor AGV | `mobile_app/mit_app/`, `mobile_app/mit_tote_agv_v2/` | Đã tìm thấy và mở kiểm tra nội dung 17 archive `.aia` trong workspace; giữ nguồn ứng dụng cần thiết sau review. |
| Firmware robot chính | `~/esp32_robot/` | Có `.ino`, `robot_config.h`, `bno055_uart.h`; source trên disk không chứng minh firmware đã flash. Chưa sao chép/sửa. |
| Firmware candidate | `robot_ws/firmware_candidates/totet_mapping020/` | Giữ nhãn candidate và tài liệu, không gọi là firmware đang chạy. |
| Firmware thử nghiệm / chẩn đoán | `~/esp32_test/`, `~/right_encoder_diagnostic/` | Có source, phải ghi rõ diagnostic, không thay thế firmware chính. |
| MIT RC standalone | `~/totet_mit_esp32_rc_v4`, `v5`, `v5_1` | Một Git repository và hai linked worktree; cần giữ lịch sử/nhánh. Mật khẩu nằm trong HEAD, không thể xử lý bằng `.gitignore`. |
| AI source/dashboard | `robot_ws/ai_research/`, `~/totet_ai_lab/totet_nav_ai_v1/` | Giữ source/tests/config/docs; model/bag không đưa tự động. `robot_ws/totet_nav_ai_v1` là symlink tuyệt đối, không phải bản sao nguồn portable. |
| AI bản lưu khác | `~/totet_ai/` | Có `ai_research/` và archive nguồn; chưa đối chiếu đầy đủ với bản hiện hành, tránh nhập bản trùng/cũ. |
| YOLO | `~/totet_yolo/` | Có app/camera/inference/config/deploy/tests; dependency Hailo, weights, installer và ảnh dữ liệu lớn không sao chép tự động. Chưa xác minh mức dùng trong AGV hiện hành. |
| Source đóng băng dưới `logs/` | Launcher tham chiếu `logs/mit_web_authority_20261020/speed020_completion_073550Z`, `local_expiry_fix`, `logs/mapping_static_20261020/one_stop_handshake.py` | Phải giữ source, scripts, build metadata và hướng dẫn tái build overlay; không đưa `build/install` lên Git. Chưa thực hiện diễn tập restore. |
| SLLIDAR | `~/sllidar_ws/src/sllidar_ros2/` | Git clean tại SHA `34300099fadfc772965962dec837bf436706188f`, remote `https://github.com/Slamtec/sllidar_ros2.git`. Chỉ cần manifest URL/SHA và hướng dẫn build, không vendor thư viện. Đây là upstream, không phải remote chính thức AGV. |
| Tài liệu kỹ thuật | Root Markdown, `docs/`, `mobile_app/docs`, checkpoint trong `logs/`, `reports/` | Giữ tài liệu cần thiết, nhưng đọc toàn bộ EOF và review bí mật còn chưa hoàn tất. File JSON inventory ghi hash/mtime, không được coi là đã đọc. |
| File AGV ngoài workspace | `~/ROBOT_USB_SERIAL.md`, `~/cyclonedds.xml`, `~/cyclonedds_wsl.xml`, `~/start_lidar.sh`, `~/start_totet_nav2_safe.sh` | Đã phát hiện, chưa nhập vào repository; cần phân biệt cấu hình Pi và WSL. |
| Unit đang cài | `/etc/systemd/system/agv-mobile-api.service`, `agv-encoder-diag.service`, `agv-oled.service` | Đã đọc allowlist directive đường dẫn để kiểm kê; có unit nguồn trong workspace cho API/OLED. Chưa export đầy đủ bản đang cài, không sửa/restart service. |
| Backup lịch sử | `~/robot_ws_backup_before_raw_encoder_topics_20260924`, `~/esp32_robot_backup_before_nav_runtime_20260924`, các backup trong dự án | Ghi nhận tên; chưa đọc/so sánh đầy đủ, không coi là nguồn hiện hành hoặc nhập trùng. |

## Git hiện có: giữ nguyên

| Worktree | Branch | HEAD | Thay đổi chưa commit |
|---|---|---|---|
| `~/totet_mit_esp32_rc_v4` | `feature/totet-mit-esp32-standalone-v4` | `373d238361fb54a983633d2b4639b23ba008edaf` | Clean |
| `~/totet_mit_esp32_rc_v5` | `feature/totet-mit-rc-v5-camera` | `81417f0054c1abfc0ec94410a515c451cc9e7f6f` | `?? backups/` |
| `~/totet_mit_esp32_rc_v5_1` | `feature/totet-mit-rc-v5-1-stability` | `ce48cc148da3d209f51559e498f2b2cfccd84223` | Clean |

Ba worktree dùng chung Git metadata của v4, đều chưa có remote. Không git-init
đè, không commit riêng lại source MIT, không reset/rebase/rewrite/force-push.
Repo thứ ba khác được phát hiện: Hailo driver, Arena-Rosnav/rosnav-rl và
MickyasTA/DRL_robot_navigation_ros2. URL/SHA/trạng thái nằm trong inventory JSON;
không dùng các remote upstream này làm nơi push AGV.

## Bằng chứng bảo mật: không chứa giá trị bí mật

1. `robot_ws/mobile_app/config/control_pin.json`: có hai trường `salt`, `digest`
   đều populated. Backend đọc file tại `agv_mobile_api.py:125` và kiểm tra
   PBKDF2-HMAC-SHA256 tại dòng142. Đây là verifier xác thực cần giữ riêng;
   không thử đoán PIN, không in salt/digest. `.gitignore` mới loại file này.
2. `~/totet_mit_esp32_rc_v4/esp32_rc_firmware/totet_rc_v4/totet_rc_v4.ino:12`,
   cùng file ở v5/v5.1 dòng13: khai báo `SSID` và `PASSWORD` literal, password
   không rỗng và đủ độ dài Wi-Fi. `WiFi.softAP(SSID,PASSWORD,...)` dùng các giá
   trị này trong source. `git show HEAD:<path>` xác nhận literal `PASSWORD`
   đã nằm trong commit của từng nhánh. Trạng thái flash/sử dụng thật UNKNOWN.
   Không sửa firmware, không viết lại lịch sử, không tự kết luận là fixture.
3. Scan pattern cục bộ đã đọc1.800 file dưới các root liên quan và mở29 archive
   `.aia` (bao gồm các bản baseline). Có22 vị trí pattern cần phân loại, phần
   lớn trong tests; không coi toàn bộ là bí mật thật. Không thấy mẫu private-key,
   token có prefix đã định nghĩa hoặc Authorization header trong phạm vi scan.
   **Đây không phải chứng nhận sạch bí mật**: regex không bao phủ mọi định dạng,
   file có NUL không quét text,17 file >4MiB bỏ text, chưa scan mọi log/history.
4. `~/.ssh` chỉ thấy `authorized_keys`, `known_hosts`, `known_hosts.old`;
   không chép các file này. Không có `gh`, `~/.config/gh/hosts.yml`, `.netrc`,
   `.git-credentials`, `GH_TOKEN` hay `GITHUB_TOKEN`; Git credential helper và
   global identity chưa cấu hình. Không đọc nội dung credential ngoài dự án.

Không thể đồng thời công bố nguyên lịch sử MIT chứa password và khẳng định
không đưa credentials lên GitHub. Cần quyết định xử lý credentials/history
phù hợp ràng buộc giữ lịch sử và không sửa firmware trước khi tiếp tục.

## `.gitignore` và xác minh

Đã thêm ignore ROS2/Python/cache/venv/log capture/bag/model weights/binary/
installer và file PIN. Giữ `.aia`, map PGM/YAML, source/doc dưới `logs/`.
Các mẫu source được giữ để **review**, không có nghĩa đã được duyệt an toàn.
Không dùng `.gitignore` để che vấn đề password đã có trong lịch sử.

Kiểm tra ignore bằng Git thật với Git directory tạm ngoài workspace: **66/66
PASS**, không tạo `.git` trong workspace. Kết quả ghi inventory JSON. Lần đầu
fixture đi qua symlink `log/latest` nên Git từ chối; sửa đường dẫn kiểm tra,
không phải sửa robot. Sau khi bổ sung các đuôi Web/firmware, chạy lại đủ66 case.
Chỉ sửa metadata/tài liệu, không sửa ROS package hay Python runtime, nên không
build hoặc chạy legacy tests có thể chạm ROS production. Không diễn tập bringup.

## Context và checkpoint

Ngày làm việc31/10 UTC+7. `agv_context_audit.py check` đã chạy và trả exit2:
snapshot ban đầu514 Markdown,380 bắt buộc đọc lại,134 exclusions,120 directory
aliases. Các danh sách và lý do/hash/mtime nằm trong inventory JSON.
**Audit EOF toàn dự án PARTIAL, không PASS**: AGENTS và hai checkpoint27/10
liên quan đã đọc đầy đủ; master/daily chỉ đọc các đoạn, có lần output bị cắt.
Không ACK những file chưa đọc EOF; scan bytes bảo mật không thay thế đọc hiểu.

Checkpoint mới27/10 về inflation khẳng định candidate0.135 không được chấp nhận,
không deployed; baseline0.15 giữ nguyên. Checkpoint provisioning map23 vẫn đợi
operator xác nhận Terminal. Không lấy master26/10 ghi đè bằng chứng27/10;
không chạy lại nhiệm vụ robot hoặc suy luận runtime hiện tại từ checkpoint cũ.

## Điều kiện tiếp tục

- Xử lý an toàn verifier và credentials trong source/history MIT theo quyết
  định của totet; không tự rewrite lịch sử hay sửa source điều khiển.
- Hoàn tất audit tài liệu/security cho đúng tập file sẽ stage và mọi commit
  sẽ push; phân biệt test fixtures, source hiện hành, candidate, backup.
- Có repo private và quyền ghi đã kiểm tra; ưu tiên tên `agv-ros2-pi5`, hoặc
  repo chính thức nếu được xác nhận. Không đổi remote upstream bên thứ ba.
- Lưu source ngoài workspace và lịch sử MIT bằng phương án được review, có
  dependency manifest/rebuild overlay; tránh absolute symlink và vendoring.
- Commit rõ ràng, push bình thường; đối chiếu `git rev-parse HEAD` với SHA
  branch GitHub rồi kiểm tra trạng thái đồng bộ. Chưa đạt bước này.
