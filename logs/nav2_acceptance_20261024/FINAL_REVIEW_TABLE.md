# Chốt bảng evidence NAV2 — 24/10/2026

Chỉ offline; không ký review, không yêu cầu thử lại. Ba khoảng dưới là khoảng **lệnh nonzero**, không phải ba lần nhấn phím đã được chứng minh. Thời gian UTC (giờ Việt Nam +7). Pose nội suy tại biên timestamp nhận bag; không coi timestamp này là thời điểm buông phím vật lý. Bracket từng biên lưu trong segmented_straight.json.

| Khoảng | Bắt đầu UTC | Kết thúc UTC | Giây | Odom path cm | EKF path cm |
|---|---|---|---:|---:|---:|
| NONZERO_1 | 07:35:05.519043 | 07:35:07.718762 | 2.199719 | 19.788 | 19.359 |
| ZERO_GAP_1 | 07:35:07.718762 | 07:35:07.869045 | 0.150283 | 1.317 | 1.465 |
| NONZERO_2 | 07:35:07.869045 | 07:35:08.269179 | 0.400134 | 2.158 | 2.137 |
| ZERO_GAP_2 | 07:35:08.269179 | 07:35:08.568928 | 0.299749 | 1.116 | 1.506 |
| NONZERO_3 | 07:35:08.568928 | 07:35:09.568824 | 0.999896 | 7.155 | 6.865 |
| AFTER_FINAL_ZERO_TO_COMMON_BAG_END | 07:35:09.568824 | 07:35:17.486034 | 7.917210 | 1.770 | 3.566 |

Tổng từ nonzero đầu đến ZERO cuối, gồm hai khoảng ZERO giữa: **31,534 cm odom / 31,333 cm EKF**. Không cộng phần sau ZERO vào khoảng này. Tổng ba khoảng nonzero đơn thuần khoảng29,10/28,36cm. Phần sau ZERO cuối đến gần cuối bag là1,770/3,566cm telemetry, không phải quãng phanh vật lý.

**58/65cm:** giữ nguyên số đo hai bên do totet cung cấp. Không có mốc thời gian buông phím hay phương pháp đo trong bag để ánh xạ chắc chắn. Không lấy trung bình61,5cm làm ground truth thân xe, không chia đều cho ba đoạn, không tính phần trăm sai số từ khoảng không khớp.

**STOP:** giữ nguyên “buông phím i, xe dừng ngay”. ZERO→PWM0≈79ms; ZERO→odom0≈317ms. Tất cả là phản hồi telemetry, không phải phép đo phanh vật lý.

**Góc:** hồ sơ06/07Oct có90/180/360 nominal và odom/EKF/gyro; không tìm thấy actualangle/phương pháp ngoàiROS trong các nguồn đã kiểm. Không phủ nhận phép đo operator đã thực hiện; đang thiếu bản ghi để tái sử dụng.

## Bảng nhập Web

Web chỉ có checkbox + đường dẫn evidence + SHA256 cho mỗi mục; không có ô riêng để nhập cm/độ/ms. Bổ sung số liệu vào file evidence trước, tính lại SHA rồi nhập cặp path/hash. Hash file PARTIAL không biến nó thành PASS.

### map_environment_verified

**Trạng thái:** Đủ bằng chứng đã có, operator tự xác nhận.

Đã có: Exact operator new-map approval, actual map SHA and runtime pose/localization events; no physical accuracy claim.

Cần bổ sung: Không yêu cầu đo lại.

Ô đường dẫn `navPath_map_environment_verified`:
`/home/nhomtote/robot_ws/logs/nav2_review_evidence_20261023/map_operator_acceptance.json`

Ô SHA256 `navSha_map_environment_verified`:
`0a5d69a6750fbb1882fda3bc90a4d47ee804cb71d56e0a5d438b3cb5b085988e`

### supervised_navigation_trial

**Trạng thái:** Đủ bằng chứng đã có, operator tự xác nhận.

Đã có: Direct operator readiness only; not permission for Codex motion or completed Goal.

Cần bổ sung: Không yêu cầu đo lại.

Ô đường dẫn `navPath_supervised_navigation_trial`:
`/home/nhomtote/robot_ws/logs/nav2_review_evidence_20261023/operator_readiness_confirmation.json`

Ô SHA256 `navSha_supervised_navigation_trial`:
`0718532c6ed0b88049ef02b85252785eafca25d8f51cde24116516e7d47b4e73`

### physical_cutoff_verified

**Trạng thái:** Đủ bằng chứng đã có, operator tự xác nhận.

Đã có: Original approved18Oct proof + explicit current continuity confirmed; no repeat test needed.

Cần bổ sung: Không yêu cầu đo lại.

Ô đường dẫn `navPath_physical_cutoff_verified`:
`/home/nhomtote/robot_ws/logs/manual_policy_20261018/local_keyboard_113555Z/approved_operator_review/review.json`

Ô SHA256 `navSha_physical_cutoff_verified`:
`fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a`

### odometry_validated

**Trạng thái:** PARTIAL — chưa tick hoàn tất.

Đã có: PARTIAL: three command intervals explicitly segmented; 58/65cm time/reference alignment and independent yaw provenance pending, no accuracy failure inferred.

Cần bổ sung: Cách đo/mốc đo 58/65 cm; xác định khoảng đo bao trùm đoạn nào trong ba đoạn (không yêu cầu chạy lại). Số đo góc thân xe độc lập đã có, phương pháp/mốc ngoài ROS, phiên hoặc bag tương ứng để đối chiếu sai số.

Ô đường dẫn `navPath_odometry_validated`:
`/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/straight_stop_evidence.json`

Ô SHA256 `navSha_odometry_validated`:
`925d1fb0659343deb5a5d997ba319b48eb890c0ad2c12e0c1995c86b94d4a67b`

### stop_under_load_verified

**Trạng thái:** PARTIAL — chưa tick hoàn tất.

Đã có: PARTIAL: observed stop plus ZERO/PWM/odom evidence; physical stop time/distance not measured.

Cần bổ sung: Thời gian và quãng dừng vật lý đã đo (hoặc giới hạn đo có độ phân giải/phương pháp rõ), tải và khoảng trống của lượt thử. Chưa có trong hồ sơ; không thay bằng telemetry.

Ô đường dẫn `navPath_stop_under_load_verified`:
`/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/straight_stop_evidence.json`

Ô SHA256 `navSha_stop_under_load_verified`:
`925d1fb0659343deb5a5d997ba319b48eb890c0ad2c12e0c1995c86b94d4a67b`

### costmap_obstacle_verified

**Trạng thái:** PARTIAL — chưa tick hoàn tất.

Đã có: PARTIAL: placement/removal accepted; complete review requires stopping acceptance.

Cần bổ sung: Không thiếu phép đặt/bỏ vật cản. Trường đầy đủ còn phụ thuộc nghiệm thu hành vi dừng, xem stop_under_load_verified.

Ô đường dẫn `navPath_costmap_obstacle_verified`:
`/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/obstacle_evidence.json`

Ô SHA256 `navSha_costmap_obstacle_verified`:
`ca6f23a899a7c78d04d8848b4d5dc4233b102cef870fd91332a72c3f15432392`

## Kết luận

Chưa đủ sáu attestation để ký. Một bước tiếp theo là bổ sung hồ sơ số đo cũ (cách/mốc đo58/65cm, actualangle/phương pháp/phiên, STOPmetrics nếu đã ghi). Nếu chưa từng có STOPmetrics thì để trống/PENDING; tài liệu này không tạo bài thử mới. Không thay policy để vượt chặn.

## STOP entry superseded by new Space trial
Use the following pair instead of the earlier STOP pair above. Other entries unchanged.

`navPath_stop_under_load_verified`: `/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/space_stop/stop_evidence.json`

`navSha_stop_under_load_verified`: `74336b2caf79cf8cad1138314558d964186476420fae465c8d84797a4551b772`

PARTIAL:46/52cm TOTAL, observed immediateSTOP, telemetry73/313ms. Physical brake time/distance and video synchronization remain unmeasured; see space_stop/CHECKPOINT.md.

## STOP — SHA mới sau xác nhận cuối TOTET
Functional STOP xác nhận; chưa tự tick câu “đã đo thời gian/quãng dừng”. Backend010 không bắt numericfields;020 mới bắt. Không đặt thêm numericthreshold.

`navPath_stop_under_load_verified`: `/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/space_stop/stop_evidence.json`

`navSha_stop_under_load_verified`: `7d651c17fa16169c5a44d03f0617cc36f6e839559eeb8827b7b3c7ea57495c5c`

Evidence manifest là nguồn cặp path/hash hiện hành; các SHA STOP cũ phía trên đã được thay thế. Chưa có timestamps video để tính khoảng dừng. Không thử lại.

## STOP — video gốc đã phân tích, cặp path/hash hiện hành

`navPath_stop_under_load_verified`: `/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/space_stop/stop_evidence.json`

`navSha_stop_under_load_verified`: `91451393a13c4bc72eb6f977cc991b9a3765dfd2e95b8ad09529aefd9c8cf3f6`

MP4/reportSHAverified. Conditional~0.15–0.35s iffirstpeakisSpace; no calibrated physicalcm bound. Partial percurrentcheckbox wording; no repeatedtrial. See video_direct_review.json.

## Superseding review under new010policy
The latest paths/hashes/status are in ../nav2_functional_stop_policy_20261024/WEB_REVIEW_TABLE.md and evidence_for_web.json. Policychange explicitly authorized; stagednotdeployed. Do not apply newattestation to oldliveform.

## Latest turn evidence
Odometry pending actualangle, newbag10:10:52. Path `/home/nhomtote/robot_ws/logs/nav2_turn_20261024/odometry_review_evidence.json`, SHA `e149df7ea58ac9a269be753167ca81f3aedd34b1cab9bff8d88b1c049b2ddf7d`. Other5fields unchanged. See ../nav2_turn_20261024/CHECKPOINT.md.

## Restored11Octmap24Oct — supersedes23Octmapselection
Mapnow maps/totet_20261010_102243.yaml; LoadMap0/mapserverAMCLACTIVE, awaitingoperatorinitialpose. NoROSrestart. Exacthistory/runtime/hash: logs/nav2_restore_old_map_20261024/CHECKPOINT.md. Currentmapevidencepath/SHA in nav2_acceptance_20261024/evidence_for_web.json; noforeignmapapprovalreuse.

## Superseding directoperator acceptance24Oct
All6currentfactsVALID pernewoperatorapproxangle/relativeaccuracyacceptance. Registrylive noinputrequired. Latestpaths/SHA/table: ../nav2_odom_acceptance_20261024/WEB_REVIEW_TABLE.md. Signedreviewstilloperatoronly.
