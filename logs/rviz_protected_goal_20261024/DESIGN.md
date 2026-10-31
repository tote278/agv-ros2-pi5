# RViz đề xuất Goal qua quyền API — thiết kế chờ totet chốt

Mục tiêu: chọn đích/hướng trong RViz2 trên WSL, xem đường dự kiến, operator xác
nhận qua một client terminal dùng API hiện hữu. RViz không trực tiếp ARM/Go.
Thiết kế mới; chưa triển khai và chưa được coi là đạt tests.

## Hiện trạng đã đọc
API36600, Nav2READY/LOCALIZED, nav_stateFAILED/noactiveGoal, ARMfalse,
MUXSTOPPED/noowner/outputZERO. Map10Oct và6evidence giữ nguyên.
RViz /goal_pose hiện nối thẳng BTnavigator; đó là đường cần cách ly trước khi
cho chạy phiên đãARM. MUX cóauthority/ARM không chứng minh GoalđượcAPIxác nhận.
BTnavigatorPID10987 đăng kýtopic khi cấu hình; remapping cố định trongROSargs.
Không có cách đổi remapping của tiến trình hiện tại chỉ bằng sửa file launch.
Không thay subscriber bằng relay/cancel sau sự kiện vì córace trước khi dừng.

## Các phương án
A. RViz đề xuất + terminal client API: đề xuất dùng. Không phát triển WebGoalUI;
chạy terminal trênPi quaSSH từWSL, dùng PIN và signedreview hiện hữu. Cần thêm
client tương tác nhỏ và bộ đệm proposal/planner preview trongAPI.
B. RViz đề xuất + modalWeb hiện hữu: ítcode hơn nhưng vẫn phụ thuộc giao diện
Web mà operator đang muốn tạm dừng. Không chọn mặc định.
C. RViz trực tiếp→BT + bậtleaseARM trước: không đáp ứng yêu cầu xác nhận từngGoal;
loại, vì một clickRViz có thể chạy khiARM còn hợp lệ.
A là đề xuất của Codex, chưa phải lựa chọn đượcoperator phê duyệt.

## Luồng dự kiến của A
RViz /goal_pose → API RosBridge subscription lưu candidate(map frame, tọa độ,
heading, nguồn, tuổi/proposalID, mapSHA/generation). Không NavigateToPose ởcallback.
BTnavigator remap inputgoal_pose sang topic dành riêng không cópublisher; kiểm tra
graph để không còn RViz→BT trực tiếp. Giữ actionNavigateToPose hiện hữu choAPI.
Không tuyên bố remap là bảo mật trước ROSclient độc hại; đây là cô lập đường
RViz vô tình kích hoạtGoal trong miềnROS tin cậy. Không thêm authority/publishercmd_vel.

Terminal nhập PIN bằnggetpass, token chỉRAM, mở đúngmột kết nốiWebSocket xác thực
và duy trìheartbeat theo existingpolicy. Không dùng LOCAL_KEYBOARD receipt choNAV2.
Nhận context/6evidence từregistry; chỉ operator xác nhận review rõràng mới gọi
issuerAPI hiện hữu. Không tự ký khireceipt hết hạn. Nhận NAV2 và chờactualSELECTED.

Operator chọnGoal trongRViz. Terminal hiển thị X/Y/yaw/map/proposalID/tuổi; bước
PREVIEW kiểmtra bounds/costmap và gọi ComputePathToPose để lập đường (chỉplanning,
không motor), publishPath/marker preview đểRViz hiển thị. Pathkhông phải chứng nhận
sẽ tránh được mọi vật cản; actualNav2 vẫn làm controller/collisionchecks.

Operator xác nhận Goalđang xem→readiness read-only trướcARM→freshSTOPACK theo
state machine hiện hữu→operatorARM riêng→operatorGO riêng. POSTnav/goal dùng
previewID/confirmed/context hiện hữu, thêm bindingproposalID/generation nếu cần.
Một proposal chỉ dispatch một lần; proposal mới không preempt Goalđang chạy.
Proposal/preview hết hạn hoặc map/connection/epoch đổi sẽ hủy intent; không resume.

Feedback/path/currentpose/costmap trênRViz dùng các topic Nav2 hiện có. Terminal
hiển thị acceptance/result và lý do reject thật. STOP/thoát/disconnect giữpolicy
STOP/cancel/revoke hiện hữu. Activity chỉ từ thao tác người, không heartbeatgia hạn.

## Cô lập / thay đổi runtime cần chốt
Sửa launch đểBT không nghe /goal_pose trực tiếp. Nạp thay đổi cần re-create
BTnavigator; bond/lifecyclemanager có thể làm gián đoạn ngắn navigationgroup.
Phải kiểm tra chính xác cơ chếbond và chuẩn bị rollback trước khi chạy. Không
được hứa 8/8ACTIVE liên tục khi thay chính thành phần đangACTIVE.
Không stop Bridge/MUX/EKF/LiDAR/AMCL/map_server hoặc khởi động trùngnode. Không
restart toàn bộ ROS. Nếu operator không cho nạp lại BT, chỉ chuẩn bị offline;
không công bố đường /goal_pose đã được cô lập trênruntime hiện tại.
Robot hiệnFAILED dù noGoal/disarmedZERO: agent không tự gửiSTOP để biến thànhIDLE.
Operator cần STOPacknowledgment hợp lệ trước cửa sổdeploy; đây không phải nghiệm thu.

## File dự kiến
mobile_app/backend/agv_mobile_api.py: dùngRosBridge hiện hữu, planner-onlyclient,
proposal/path dữ liệu và read-onlyGET; giữ nguyên admission củanav/goal.
mobile_app/backend/rviz_goal_proposals.py (nếu cần tách phần mới): buffer/lifetime/
map/generation và one-shot binding; không có quyền riêng.
tools/rviz_nav2_supervisor.py: clientterminal tương tác→API hiện hữu, khôngROS
publisherđiều khiển, không tựsign/ARM/GO.
src/pi_esp32_bridge/launch/nav2_conservative.launch.py: remap rawgoal inputBT.
Cấu hìnhRViz path/marker preview hiện hữu (tìm canonicalconfig trước khi sửa).
Tests/checkpoint/SHA/rollback tại logs/rviz_protected_goal_20261024/.

## Bảy test bắt buộc trước deploy
1. RVizproposal không có quyền: khôngdispatch, khôngmotor.
2. Signedlease/SELECTED nhưng chưaARM: khôngdispatch.
3. ARM nhưng chưaGOconfirmed: khôngdispatch.
4. Context/receipt/lease/map/freshACK/ARM/GO hợp lệ: đúng1NavigateToPose.
5. STOP/leaseexpiry/disconnect: dừng/cancel, khôngresume.
6. Duplicate/reordered/newproposal trongpending: khôngdispatch lặp/preempt trái phép.
7. Direct /goal_pose không còn subscriberBT sauisolatingremap; /cmd_vel soleMUX.
Dùng fakeROS/Action/mocktransport cho chuyển động; actualreadonlygraph để xác minh
cô lập saudeploy. Không tự thử motor, ARM, review hoặcGoal thật.

## Bàn giao khi đãđược chốt
Offlinecode/tests trước. DeployAPI và nạpBT chỉ trong cửa sổ IDLE/noowner/
DISARMED/outputZERO/noGoal đã đượcxác minh. Liệt kê nodePIDs vàscope trước thayđổi.
Backupfiles/hash và oldBTargs; rollback riêng client/API/BTremap, không đổi evidence,
STOPpolicy,map,encoder,firmware,geometry,TF hoặc progresschecker.
Operatorworkflow: RVizclick→terminalPREVIEW/path→readiness→operatorARM→operatorGO.
