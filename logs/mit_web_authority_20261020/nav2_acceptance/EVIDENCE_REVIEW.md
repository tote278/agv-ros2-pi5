# Đối chiếu bằng chứng NAVIGATION_SUPERVISED (09–20/10)

Nguồn có SHA trong evidence_sources.json; inventory tìm kiếm search_inventory.json. Đã tìm1397file duy nhất/166file khớp từ khóa, loại bản build/stage/backup trùng; đây là tìm ứng viên, không phải đọcEOF/auditPASS hoặc khẳng định mọi log đều là phép đo. Drive/video không có trong workspace không được tự xem là đã đọc.

| Điều kiện | Phân loại | Kết luận tái sử dụng |
|---|---|---|
| map_environment_verified | Đã có bằng chứng hợp lệ | Operator map10/10 khớp, pose đã đặt; đúng YAML/PGM hiện chọn, file/SHA gốc giữ nguyên. |
| physical_cutoff_verified | Có xác nhận vật lý lịch sử có nguồn gốc |17/10 totet xác nhận;18/10 review manual approved/cutofftrue, hardwaree2b1… và firmwareMAPPING02001438… có ghi. Tái dùng tham chiếu nếu cutoff không đổi; cần operator áp dụng vào reviewNAV hiện tại, không tự ký thay. Không bắt test lại mặc định. |
| odometry_validated | Có dữ liệu, chưa đủ nghiệm thu accuracy | Bag09/10UTC (10/10UTC+7) và phân tích có ROSmap+.212090m, wheel+.284338m, filtered+.254816m; không đo thước/góc độc lập.19/10 xác nhận xe chạy không có số đo. |
| stop_under_load_verified | Có chuyển động/dừng, chưa có số đo độc lập |20/10 operator xác nhận Web tiến/thảdừng; không thời gian/quãng dừng/tải/vận tốc đo. ACK10–45ms ở idle chỉ protocol, không chuyển thành stop-under-loadPASS. |
| costmap_obstacle_verified | Có dữ liệu cảm biến, thiếu nghiệm thu kết hợp hiện tại |10/10 có đối chứng vật chắn68/68tia/range+.897750m dùng xác nhận orientation, không chứng nhận tránh vật cản hiện tại.20/10 có costmap104x105/40x40 và lifecycle; chưa gắn mốc vật thật và STOP/clearance hiện tại. |
| supervised_navigation_trial | Chưa xác nhận cho phiên NAV hiện tại | Reviewmanual18/10 giám sáttrue không là readinessNAV sessionhiện tại; operator xác nhận trực tiếp qua workflowcũ khi đủevidence, không khai Goal đãPASS. |

## Giới hạn hiệu lực/context

Bằng chứng vật lý không tự hết giá trị chỉ vì reboot; **receipt/lease/context** thì phải tạo mới đúngboot/UART/source/map/session. Cutoff độc lập nguồn có thể tái dùng nếu không đổi; không suy từMOTOROFF/PWM0 thànhstationary/underloadPASS. Số liệu chuyển động09/10 cóSLAMcorrection và trướcTF/firmware mới: hỗ trợ lịch sử chạy, không dùng chứng nhậnaccuracy hiện tại. Snapshot10/10direction_execution có0positivecommand và0displacement: không phải phép thử mới. Không mở lạiTF/firmware/encoder.

Nguồn09–20khác: manualpolicy17–18 có INITIAL_TRIAL checks/physicalcutoff, command_loss_stopfalse; không đủ fullNAV acceptance. Source/testfixtures với checks=true là TEST_ONLY, không dùng evidence. Các ngày không có phép đo độc lập được tìm thấy được giữ NOT_FOUND_IN_LOCAL_EVIDENCE, không suy rằng operator chưa từng thực hiện ngoài workspace.

## Workflow hiện hữu được tái sử dụng

mit_sessions.py navigation_review_context/issue_navigation_review/begin_navigation: PIN, currentcontext, noowner/disarmed/zero, fileSHA, explicitoperatorconfirmation, exactNAV2_EXISTING_V1, officialissuer; sign/install khôngARM. Receiptđúngscope+expiry → STOPnewACK → authorizeservice → SELECTED. APIarm/navgoal vẫn kiểm riêng. Không cần patchAPI/MUX/Bridge/frontend; 2fileWebNav2chuyên dụng giữ nguyên. CURRENT_SCOPE_TEST dùng tempkey/PIN/synthetic evidence táchbiệt, không nạpproduction.
