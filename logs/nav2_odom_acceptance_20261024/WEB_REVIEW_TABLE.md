# NAV2 — hồ sơ đủ6mục cho operator ký,24/10/2026

Map hiện tại: maps/totet_20261010_102243.yaml; combinedSHA 023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec.

Backend registry là nguồn chính; F5 hoặc mở drawer để cập nhật. Không cần copy/paste. VALID là evidence đủ để operator review, không phải đã ký hay có lease.

| Mục | Trạng thái | Path | SHA256 |
|---|---|---|---|
| odometry_validated | VALID | `/home/nhomtote/robot_ws/logs/nav2_odom_acceptance_20261024/odometry_accepted_evidence.json` | `ac359854ce2120112757fbf90a08079ae93f130598eb0377faf4058ac5a244e2` |
| stop_under_load_verified | VALID | `/home/nhomtote/robot_ws/logs/nav2_functional_stop_policy_20261024/functional_stop_evidence.json` | `d8dc134d537722d3e99d9e0888c1ad14c16bbf5159b6aa8f9f01eb1e1c87840f` |
| physical_cutoff_verified | VALID | `/home/nhomtote/robot_ws/logs/manual_policy_20261018/local_keyboard_113555Z/approved_operator_review/review.json` | `fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a` |
| costmap_obstacle_verified | VALID | `/home/nhomtote/robot_ws/logs/nav2_functional_stop_policy_20261024/costmap_review_evidence.json` | `e6f78a5cdd66735a8fb3d417ab2577ccdc9aa2249a582db09857f30828a280cb` |
| map_environment_verified | VALID | `/home/nhomtote/robot_ws/logs/nav2_evidence_registry_20261024/current_map_evidence.json` | `d2b804823e7140fec4150d0420c70a904bba452928e25a97a8e58b867d61a2eb` |
| supervised_navigation_trial | VALID | `/home/nhomtote/robot_ws/logs/nav2_review_evidence_20261023/operator_readiness_confirmation.json` | `0718532c6ed0b88049ef02b85252785eafca25d8f51cde24116516e7d47b4e73` |

Totet: đăng nhập PIN → LẤY CONTEXT NAV2 → đọc6evidence tựđiền, tựtích6checkbox và xácnhận ký → KÝ REVIEW & NHẬN QUYỀN NAV2 → chờ freshSTOPACK và NAV2SELECTED. Sauđó tựxácnhận STOP/khuvực rồi MỞ KHÓA ĐIỀU KHIỂN → chọnGoalngắn → xempreview → XÁC NHẬN HÀNH TRÌNH → xácnhậnan toàn → XÁC NHẬN THỰC HIỆN. Agentkhôngbấmbấtkỳthao tácquyềnnào.

ODOM: operator đối chiếu thânxe với mốc thực tế khoảng90°, độchínhxácxấp xỉ/khôngcósai sốdụngcụ; chấpnhậnaccuracytươngđối. EKF95.23°/IMU94.81°, chênh5.23/4.81chỉthamkhảo; wheel56.36° giữminhbạch.58/65cm giữgiớihạn timestamp/mốcđo; khôngtính sai sốđộchínhxác tuyệtđối.
