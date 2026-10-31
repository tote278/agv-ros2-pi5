# Blockers — đúng nguồn và đúng gate

## 1. Hiện trạng, không phải lỗi runtime
ROSREADY, AMCLLOCALIZED, Nav2active, noGoal, MUXSTOPPED/disarmed/noowner/leaseNone/outputZERO. Không khởi động/restart stack đang khỏe. Không có SOURCE_BUSY/zombieGoal trong snapshot. Đây không tự cấp quyền motion.

## 2. Chặn issuer / chặn chọn nguồn
- `tools/commissioning_operator_approval.py:88-94`, `navigation_review_payload`: mọi6check thật và từng evidencefile/SHA. Dry validation bản drafthiện tại từ chối **Navigation physical/odometry checks PENDING** trước tạo payload/chữ ký. Missingchecks hiệnfalse gồm odometry,STOPunderload,cutoff,costmap,supervision. Maptrue. Cutoff false trongNAVdraft không có nghĩa “chưa bao giờ kiểm tra”: nguồn17/18 đã tìm thấy, chờ operator tiếp nhận/continuity khi reviewNAV, không bắt đo lại chỉ vì timestamp.
- `mobile_app/backend/mit_sessions.py:430-451`, context yêu cầu PIN hợp lệ, đúngmột liveWebSocket, corefresh và mapidentity. Agent không có PIN/session đó; GETreviewanonymous401AUTH_REQUIRED là đúng, không lỗiAPI.
- `mit_sessions.py:510-537`, `begin_navigation` kiểm chữký,scopeNAVIGATION_SUPERVISED, NAV2session/client/map/context/expiry. Diskreceipt hiệnWEB_MANUAL_SESSION/WEB_MAPPING_010_V1/allowedWEB, expired, wrongcontext, khôngnavigation_session_id; kết quả kiểm này là **NAVIGATION_REVIEW_REQUIRED**, không thể ký lại hay nâng quyền receiptmanual cũ. Chưa gửi actualPINselect trongturn, không giả live409.
- `mit_sessions.py:453-508` officialreviewPOST cần explicitoperatorconfirmation, idle/noowner/disarmed/zero, currentcontext, NAV2_EXISTING_V1, actualfileSHA. Không cóphêduyệtphysicalthật thì không callsign/install. Không tạoissuer/scope/policy mới.

## 3. STOP ACK lifecycle / thứ tự handshake
SnapshotACK latency19.740919ms là transactioncũ, ACKage~4814.8s, khôngfresh<=5. Đây là idle START_PROOF_REQUIRED, không PIN/sessionexpiry hoặc faultwatchdog. Chưa có receiptNAV2 vì thế chưa bắt đầu current handshake; không chứng minh timeout/race mới. Không gọi prioritySTOP chỉ để làmxanh bằngchứng khi user chưa nghiệmthu. Khi cóvalidreview/receipt: beginNavigation phátSTOP→freshACK; WAIT_STOP/WAIT_NAV_CONFIG áp exact.10; WAIT_AUTH gọi existingauthorize, chờACK sauauthorizeservice (khôngACKcũ); WAIT_SELECT đợi scope+session+source+freshnavigationstartready; operatorARM riêng. Original5sdeadline/≤300sTTL/bindings giữ nguyên. Source-ready trướcARM, noGoalreplay. Các regressionSTOP/preflightorder đãPASS trước vàSHAunchanged, khôngchạylại để đốt token.

## 4. Phần còn thiếu tối thiểu
Khôngđoencoder/CPR/firmware. Dùng DUYNHẤT `../nav2_acceptance/CHECKLIST.md` và `capture.sh` đã có:
- Independentdistance/yaw đối chiếuodom/TF (gyroEKF input không groundtruth).
- PhysicalSTOPtime/distance/tải/clearance ởNAVexisting.10m/s.
- Labeledscan/costmap mark/clear +operator chấpnhận khoảng trống soquãngdừng; obstacleavoidanceGoalphysicalverify saugrant, không lấyGoalcompletedlàm điều kiệnđầu vào.
- Operator nhận lại nguồncutoff17/18nếukhôngđổi vàconfirmcurrentNAVsupervision. Khôngđòi lặp hardwaretestđãđạt.

Softwareapproval hiệnkhôngphảiphysicalapproval. Chưa issuedNAVreceipt, sourceBLOCKED/STOPPED, GoalphysicalNOT_VERIFIED trongV3.2. No softwarebugproven requiringpatch. Chưa có realPINselected/ARM/Goal bằngchứng mới, khônginsecret hoặc tự tạoidentity.
