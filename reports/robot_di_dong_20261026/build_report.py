from pathlib import Path
import sys,json,hashlib,math,re,zipfile,datetime
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image
from content import PAGES,t,e,f
ROOT=Path('/home/nhomtote/robot_ws');OUT=Path(__file__).parent.resolve();FIG=OUT/'SO_DO_HE_THONG'
SOURCES={
'S1':('src/pi_esp32_bridge/config/robot.yaml','Hình học, CPR, dấu, serial và LiDAR'),
'S2':('src/pi_esp32_bridge/config/nav2_conservative.yaml','Navfn/DWB/costmap/AMCL/smoother'),
'S3':('/home/nhomtote/esp32_robot/robot_config.h','Firmware trên đĩa; chân và tham số, không xác nhận binary flash'),
'S4':('/home/nhomtote/esp32_robot/esp32_robot.ino','ISR x2; mapping PWM vòng hở; watchdog'),
'S5':('src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_uart.py','Tích phân điểm giữa, count/dt, publisher odom'),
'S6':('src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py','Bridge USB R1, admission và STOP ACK'),
'S7':('src/pi_esp32_bridge/config/ekf_wheel_imu_promoted.yaml','EKF chỉ chọn vx encoder và yaw-rate gyro'),
'S8':('src/pi_esp32_bridge/urdf/tote_robot.urdf','URDF placeholder không dùng làm kích thước thực'),
'S9':('start_mapping_tmux.sh','Launcher TF laser và EKF ownership'),
'S10':('logs/room_mapping_20261023/CHECKPOINT.md','Xác nhận CPR10vòng và LiDAR150mm đã chốt'),
'S11':('AGV_PROGRESS_2026-10-06.md','BNO UART16/17, OLED/battery, lịch sử tích hợp'),
'S12':('src/pi_esp32_bridge/config/oled_battery.yaml','INA2190x41; pin3S; ước lượng dung lượng'),
'S13':('firmware_candidates/totet_mapping020/esp32_robot/robot_config.h','Candidate siêu âm khác firmware trên đĩa'),
'S14':('logs/web_rviz_dual_20261025/CHECKPOINT.md','Mode WEB/RVIZ, gate Goal/InitialPose và log lịch sử'),
'S15':('src/pi_esp32_bridge/config/slam_tuned.yaml','SLAM Toolbox/Ceres/profile mapping tuned từ launcher'),
'S16':('maps/totet_20261010_102243.yaml','Map đã được ghép với lịch sử GoalSUCCESS'),
'S17':('maps/final_navigation/totet_ekf_test_20261023_081441.yaml','Map23/10, không thay cho map10/10'),
'S18':('logs/nav2_restore_old_map_20261024/CHECKPOINT.md','Ghép lịch sử map_server với BT11/10'),
'S19':('logs/mit_web_authority_20261020/nav2_final_recovery/historical/bt_navigator_33786_1791725627092.log','Raw log Goal succeeded11/10'),
'S20':('logs/rviz_session_zero_20261024/CHECKPOINT.md','MUX ZERO và command deadman250ms'),
'S21':('src/pi_esp32_bridge/config/totet_nav_direct.xml','BT replanning1Hz, không có RecoveryNode'),
'S22':('logs/nav2_follow_path_abort_20261024/CHECKPOINT.md','FAILED_TO_MAKE_PROGRESS105, quyền chặn motor'),
'S23':('logs/nav2_acceptance_20261024/FINAL_REVIEW_TABLE.md','Phân đoạn quãng đường, giới hạn đồng bộ, lịch sử superseded'),
'S24':('logs/nav2_odom_acceptance_20261024/CHECKPOINT.md','Góc thực xấp xỉ, EKF/gyro/wheel;6evidenceVALID'),
'S25':('logs/nav2_acceptance_20261024/space_stop/CHECKPOINT.md','Video/bag STOP và telemetry73/313ms'),
'S26':('logs/totet_ai_classroom_20261026/benchmark_v1/summary.json','50scenario AI V1 và A*tracker'),
'S27':('totet_nav_ai_v1/checkpoints/classroom_reward_v2/20261025T173447_218112Z/validation_390000_20261025T174638_548360Z.json','V2validation390k'),
'S28':('totet_nav_ai_v1/checkpoints/classroom_reward_v2/20261025T173447_218112Z/validation_340000_20261025T173644_495516Z.json','V2validation340k'),
'S29':('src/pi_esp32_bridge/launch/nav2_conservative.launch.py','Remap Goal và vận tốc qua gate/MUX'),
'S30':('logs/web_rviz_dual_20261025/historical_bt_navigator_73634_1792865439547.log','Raw log Goal succeeded24/10UTC'),
'S31':('logs/nav2_functional_stop_policy_20261024/CHECKPOINT.md','Chính sách STOPchức năng0,10m/s; bản cập nhật triển khai'),
'S32':('logs/web_rviz_dual_20261025/ros_baseline.json','Snapshot node/topic/tham số trước dualdeploy'),
'S33':('src/pi_esp32_bridge/pi_esp32_bridge/protocol.py','Cấu trúc R1 và parser'),
'S34':('/home/nhomtote/esp32_robot/bno055_uart.h','UART BNO, IMUPLUS và đơn vị gyro'),
'S35':('src/pi_esp32_bridge/tools/oled_status.py','OLED bus/address'),
'S36':('logs/post_reboot_validation/20261009_110958/final_snapshot.txt','Snapshot ROS ngày09/10, trước điều chỉnh TFyaw vềπ'),
'S37':('logs/manual_policy_20261019/input_smooth_024631Z/CHECKPOINT.md','Keyboard ZERO và giữ quyền; heartbeat tách vòng đọc'),
'S38':('src/pi_esp32_bridge/config/laser_filter_mapping.yaml','Bộ lọc /scan thành /scan_filtered cho SLAM'),
'S39':('reports/robot_di_dong_20261026/roster_verified.json','Đối chiếu nhóm6/MSSV từ bảng lớp Google Sheets, tênThủy được operator xác nhận'),
}
manifest={}
for sid,(name,note) in SOURCES.items():
 path=Path(name) if name.startswith('/') else ROOT/name
 b=path.read_bytes();manifest[sid]={'path':str(path),'canonical':str(path.resolve()),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'note':note,'lines':len(b.splitlines())}
(OUT/'sources.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
REFS=[('R1','Foote, T.; Purvis, M. REP103: Standard Units of Measure and Coordinate Conventions.','https://raw.githubusercontent.com/ros-infrastructure/rep/master/rep-0103.rst'),('R2','Meeussen, W. REP105: Coordinate Frames for Mobile Platforms.','https://raw.githubusercontent.com/ros-infrastructure/rep/master/rep-0105.rst'),('R3','ROS Navigation. NavfnPlanner, nhánh Jazzy, README chính thức.','https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_navfn_planner/README.md'),('R4','ROS Navigation. DWB Controller, nhánh Jazzy, README chính thức.','https://raw.githubusercontent.com/ros-navigation/navigation2/jazzy/nav2_dwb_controller/README.md'),('R5','robot_localization. State Estimation Nodes, tài liệu source chính thức.','https://raw.githubusercontent.com/cra-ros-pkg/robot_localization/ros2/doc/state_estimation_nodes.rst'),('R6','Macenski, S.; Jambrecic, I. SLAM Toolbox: SLAM for the dynamic world. JOSS6(61),2783,2021; README dự án.','https://raw.githubusercontent.com/SteveMacenski/slam_toolbox/ros2/README.md')]
# Source report includes line-level evidence; no credentials/private receipts copied.
lines=['# Nguồn kỹ thuật báo cáo TOTET','', 'Ngày tổng hợp26/10/2026 UTC+7. Chỉ đọc source/log; không thử chuyển động.','',
'## Phạm vi và nguồn operator','U1: yêu cầu operator trong cuộc trò chuyện: HUTECH, lớp23DRTA1, nhóm6, ba họ tên, GVThS.Phạm Quốc Phương; thông số GA25 từ ảnh sản phẩm được operator chép lại. Ảnh catalogue và rubric gốc chưa định vị. MSSV đã được đối chiếu bảng Robot di động - 23DRTA1, Trang tính1!B19:E21, xemS39. Không dùng ngày ghi báo cáo làm ngày đo.',
'U2: operator xác nhận Nav2 chạy thật Web/RViz, đổi pose thành công; va chân bàn/gá đã xảy ra; khung ngang; LiDAR150mm; gá nhô khoảng20mmước lượng. Đây là xác nhận trực tiếp, không phải metricgroundtruth có chuẩn đo.',
'## Bảng nguồn code/log có SHA256','| Mã | File tuyệt đối | Nội dung | SHA256 |','|---|---|---|---|']
for sid,m in manifest.items():lines.append(f"|{sid}|{m['path']}|{m['note']}|{m['sha256']}|")
lines+=['','## Đoạn source đối chiếu theo số dòng']
patterns={'S1':'wheel_radius|wheel_separation|cpr_|left_sign|right_sign|baudrate','S2':'max_vel_x|max_vel_theta|inflation_radius|use_astar|footprint|goal_tolerance|critics|BaseObstacle|frequency','S3':'PIN|COUNTS|ENABLE_ULTRASONIC|TIMEOUT|PWM_FREQUENCY|MAPPING_MAX','S4':'attachInterrupt|void updateMotorControl|mappingPwmForWheel|appliedLeftPwm =|pidOutput','S5':'def integrate_diff_drive|delta_theta =|heading_midpoint|distance_left =|distance_right =','S7':'frequency|sensor_timeout|odom0|imu0|publish_tf','S9':'--x 0 --y 0 --z 0.15|--roll 0 --pitch 0 --yaw|publish_odom_tf','S29':'remappings|rviz_goal_admitted|cmd_vel_smoothed','S19':'Goal succeeded','S30':'Goal succeeded'}
for sid,pattern in patterns.items():
 lines+=['',f'### {sid}: {manifest[sid]["path"]}','```text']
 for n,line in enumerate(Path(manifest[sid]['path']).read_text().splitlines(),1):
  if re.search(pattern,line):lines.append(f'{n}: {line}')
 lines+=['```']
lines+=['','## Phân loại dữ liệu','| Đại lượng | Giá trị | Nhãn | Giới hạn |','|---|---|---|---|',
'|CPRx2|747,8 /749,2|THỰC ĐO được hồ sơ/operator xác nhận|10vòng; không suy độ chính xác tuyệt đối|',
'|r /s|0,034 /0,218m|CẤU HÌNH và dữ liệu hình học đã chốt|Chưa có phiếu đo gốc trong tập nguồn|',
'|Footprint|X±0,07;Y±0,13m|CẤU HÌNH|Không phải bao ngoài đo thực|',
'|LiDAR150mm so sàn|0,15m|Xác nhận operator|Không tự đồng nhất TFz so base_link|',
'|GA25|12V;35,5:1;11xung;170/131rpm;21mm|CATALOGUE qua operator|Ảnh gốc chưa định vị; mô-men chưa xác minh|',
'|Khối lượng bảng1–5kg|m=1,2,3,4,5kg|GIẢ ĐỊNH|Không dùng làm khối lượng TOTET|',
'|Crr;η;K|0,02;0,70;1,5|GIẢ ĐỊNH|Chỉ bảng độ nhạy mô-men|',
'|rpm28,086;count-distance|Từr/CPR|TÍNH TOÁN|Không là phép đo tốc độ|',
'|58/65cm;46/52cm|Hai lượt khác nhau|THỰC ĐO operator|Tổng hành trình; không phải quãng phanh|',
'|Góc≈90°|Mốc ngoài ROS|THỰC ĐO xấp xỉ/quan sát|Không biết độ phân giải|',
'|73/313ms|ZERO→PWM0/odom0|LOG TELEMETRY|Không phải latency bàn phím hay phanh vật lý|',
'|39/50;11/50AI|Frozen classroom|MÔ PHỎNG|Không là Nav2thật|',
'','## Bảng mâu thuẫn và quyết định','| Nguồn cũ/khác | Source/evidence chọn | Quyết định |','|---|---|---|',
'|SLAMonline_async.yaml .5s/.10rad|Launcherpromoted dùngslam_tuned.yaml .2s/.05rad,/scan_filtered|Chọntuned, giữbaselinecũlàlịch sử|',
'|URDF bánhY±0,070|robot.yaml s=0,218|Dùngs=0,218; URDFghi placeholder|',
'|robot.launch mặc định laserz/yaw0|Launcher mapping/nav: z0,15 yawπ|Giữlauncher, không thay hướng thân|',
'|Chú thích EKF experimental-only|Launcherpromoted +checkpointdual|EKF được dùng ởcore tái sử dụng; không bậtBridgeTFtrùng|',
'|Header max0,60m/s /5rad/s|Mapping/Nav2 .10/.30|Không lấytrầnheader làmvận tốcNav2|',
'|Có hàmPID|updateMotorControl gọi mappingPwmForWheel|Không ghi điều khiển kínPIDđangchạy|',
'|Siêu âm candidateenable1/pin13,21,22|Firmwarediskenable0/pinkhác|GiữUNKNOWNflash/wiring; hai bảng riêng|',
'|Map23/10lớn hơn|Mapserver/BT11/10ghépmap10/10|Không dùngmapmới làmminh chứngGoal cũ|',
'|MDSTOPcũyêucầu số phanh|PolicyfunctionalSTOPđãdeploy|Ghi thayđổi policy, không bịa0ms/0cm|',
'|MDodomPARTIALcũ|Operatorxấp xỉ90°/checkpointchốt|VALIDcho reviewgiám sát; metricchính xác vẫn thiếu|',
'|Snapshot25/10READY|GETread-onlylúcviết ros_ready=false/Navinactive|READYlà lịch sử; không tự khởi động hệ thống|',
'','## Còn thiếu để chốt bản nộp','- MSSV ba thành viên đã đối chiếu theoS39; phiếu rubric/mẫu bìa chính thức chưa có.','- Ảnh catalogue GA25 gốc, định nghĩa0,6kg/3,3kg và mô-men đúng đơn vị.','- Khối lượng/trọng tâm, hình bao đầy đủ, ảnh trên xuống có nhãn module.','- Ảnh wiring thật, mức điện áp encoder/ECHO và mạch chuyển mức; identitybinaryfirmware đangflash.','- Ảnh RViz đúng phiên Goal nếu muốn minh họa; không thay bằng fixture.','- Không yêu cầu chạy/đo lại trong lượt này. Báo cáo đã dùng dữ liệu có sẵn và đánh dấu giới hạn.','', '## Tài liệu tham khảo ngoài dự án']
for rid,title,url in REFS:lines.append(f'- [{rid}] {title} {url} — truy cập26/10/2026UTC+7; sourcechính thức, không dùng thông sốtutorial thayYAML.')
(OUT/'BAO_CAO_NGUON_KY_THUAT.md').write_text('\n'.join(lines),encoding='utf8')
# All report equations and exact independent recomputation.
calc=['# Bảng tính toán kỹ thuật TOTET','', 'Các phép thay số là tính toán thiết kế; không phải lần đo/chạy mới.']
for title,blocks in PAGES:
 for b in blocks:
  if isinstance(b,tuple) and b[0]=='eq':calc += [f'## Công thức ({b[1]})',b[2],b[3],'']
r=.034;s=.218;C=2*math.pi*r
calc+=['## Thay số chi tiết và kiểm tra đơn vị',f'- C=2×π×0,034={C:.10f}m/vòng. D=2r=0,068m.',f'- n=60×0,10/C={60*.1/C:.6f}vòng/phút. Ω=v/r={.1/r:.6f}rad/s.',f'- v131=C×131/60={C*131/60:.6f}m/s; v170={C*170/60:.6f}m/s.',f'- n_yêu_cầu/131={60*.1/C/131*100:.4f}%. Không chứng minh mô-men.',f'- Quayv.10/ω.30: sω/2=.0327m/s; vL=.0673;vR=.1327; nL={60*.0673/C:.6f};nR={60*.1327/C:.6f}rpm.',f'- Quaytại chỗ: nL={-60*.0327/C:.6f};nR={60*.0327/C:.6f}rpm; R=v/ω=0.',f'- Cungv.10/ω.30: R=.333333m;Δt.2s→Δθ=.06rad;Δx=.02cos(.03)={.02*math.cos(.03):.9f}m;Δy={.02*math.sin(.03):.9f}m.', '- Encoder:11×35,5=390,5chu kỳ/kênh/vòngbánh; x2=781;x4=1562. Nếu11đã làcounttheoquyước khác thìphảiđọc lại catalogue, không nhântùy tiện.']
for n in [747.8,749.2]:calc.append(f'- CPR={n}: lệch({n}−781)/781×100={(n-781)/781*100:.6f}%; k=C/{n}={C/n:.12f}m/count={1000*C/n:.9f}mm/count.')
dl=35*C/747.8;dr=35*C/749.2
calc +=[f'- Mẫu35count đãchuẩn hóa trong.10s:ΔlL={dl:.10f}m;ΔlR={dr:.10f}m;v={(dl+dr)/.2:.9f}m/s;Δθ={(dr-dl)/s:.10f}rad. Đây là ví dụ giả định, không mẫu bag.', '- Mô-men: N=mg;F=m(a+Crrg);τwheel=Fr/2;τdesign=KFr/(2η). Gắn rõ điểm đặt mô-men trước/sau hộp số.', '- Bộgiảđịnh:Crr=.02;a=.25m/s²;K=1.5;η=.70;r=.034m;g=9.81m/s²;Fphụ=0.', '- F/m=.25+.02×9.81=.4462N/kg;τdesign/m=1.5×.4462×.034/(2×.70)=.01625443N·m/kg.', '|m GIẢ ĐỊNH kg|F N|τwheel N·m|τdesign N·m|','|---|---|---|---|']
for m in range(1,6):calc.append(f'|{m}|{m*.4462:.5f}|{m*.4462*.034/2:.6f}|{1.5*m*.4462*.034/1.4:.6f}|')
calc+=['- Nếu sau này có0,6kgf·cm thì0,6×9,80665×.01=.0588399N·m; CHỈ MINH HỌA ĐỔI ĐƠN VỊ, không gán giá trịnày choGA25hiện tại. Nếu0,6kgf làlực, cần bánkính/cánh tayđòn riêng.', '- Chốnglật:yawquayđều→ay=vω=.03m/s²; cầnm,hG,b vàphân bốđiểmđỡ; chưa có dữ liệu để kiểm tra số.', '- Footprint:140×260mm;circumscribedr=sqrt(.07²+.13²)=.147648m; padding20mm giảthiết cộngnửa biên→sqrt(.09²+.15²)=.174929m.', '- Map10/10:104×.05=5.20m;105×.05=5.25m. Map23/10:464×.05=23.20m;259×.05=12.95m. Miềnlưới không phải toàn diện tíchđãquan sát.', '- Dungsaigoalθ=.70rad×180/π=40.107°. Không gọiGoalSUCCESSlà sai sốgóc0°.', '- EKF:Q,R,P không có sốđo xácđịnhđầyđủ; khôngthay sốma trận giả thànhthựcđo. Navfn/DWBcostlà nguyêntắctổngquát; giátrịthựcđọctừYAML.', '- STOP:không suy phanhvật lý từτtelemetry;khôngtính0ms hoặc0cm;46/52cm là tổnghànhtrình.']
(OUT/'BANG_TINH_TOAN_KY_THUAT.md').write_text('\n'.join(calc),encoding='utf8')
QA=[
('Vì sao đây là robot vi sai?','Hai bánh chủ động có tốc độ độc lập; chênh lệch tốc độ sinh yaw. Không có bánh lái kiểu ô tô.'),
('Khung ngang có nghĩa gì?','Phương trái–phải rộng hơn hướng tiến trong footprint cấu hình:260mm theoY so140mm theoX; đây chưa phải kích thước bao đo thực.'),
('Vì sao chọn GA25 có hộp giảm tốc?','Giảm rpm, tăng mô-men theo hiệu suất và có encoder; yêu cầu28,09rpm thấp hơn131rpm catalogue. Chưa đủ dữ liệu kết luận tải.'),
('Tính rpm tại0,10m/s thế nào?','Chu vi2π×.034=.213628m; n=60v/C=28,086rpm mỗi bánh khi đi thẳng.'),
('0,6kg có phải0,6N·m không?','Không. kg là khối lượng; kgf là lực; mô-men cần lực nhân cánh tayđòn. Phải xác minh đơn vị catalogue.'),
('Nếu chưa cân xe thì tính mô-men ra sao?','Giữm:τ≥K·m(a+Crrg)r/(2η). Bảngm1–5kg chỉ là độnhạy giảđịnh.'),
('Động học nghịch khi quay trái?','vL=v−sω/2;vR=v+sω/2;ωdương nên bánh phải nhanh hơn.'),
('Ràng buộc không trượt ngang là gì?','−ẋsinθ+ẏcosθ=0. Không có vận tốc ngang tức thời trong thân; robot đổi vị trí ngang bằng quay rồi tiến.'),
('Encoder11xung có phải11count mỗi vòng bánh?','Không; đó là mô tảtrục motor. Cầnnhântỷsố35,5 và quyướcx1/x2/x4.'),
('Vì sao x2 lý thuyết781 nhưng dùng747,8/749,2?','Dùng kếtquảhiệu chuẩn10vòng của đúng hệ và cáchđếm; catalogue là dựbáo. Sai lệch không tựchứngminhmấtxung.'),
('Một count bằng bao nhiêu?','Trái0,285676mm/phải0,285142mm theo r. Đây là độphângiải quãngđường tính, không là độchínhxáctuyệtđối.'),
('Bridge tích phân bằng phương pháp nào?','Điểmgiữa:Δdcos(θ+Δθ/2),Δdsin(θ+Δθ/2),yawchuẩnhóa. Không phải Eulerthuần.'),
('Firmware có đang dùng PID kín không?','Source trênđĩa có hàmPID nhưng nhánhmappingđang gọi PWMvònghở. Chưa xácnhậnbinaryflash; không khẳngđịnhPIDđangchạy.'),
('EKF thực sự hợp nhất gì?','Configpromoted chọnvx từ/odom vàyaw-rate từ/imu/gyro_ekf,20Hz,two_d_mode; khôngchọn toàn bộpose/gia tốc.'),
('Map và odom khác nhau thế nào?','Odom liên tục nhưngtrôi;map làthamchiếutoàncục cóhiệuchỉnh. AMCL/SLAMđặtmap→odom;EKFđặtodom→base_link.'),
('Vì sao không sửa laser yawπ thành0?','Yaw làhướngframecảm biếnso thân, khôngphải hướngtiếnxe. Cần bằngchứnglắp/scan; giữcấu hìnhđãkiểmchứng.'),
('SLAM khác AMCL thế nào?','SLAM ướclượngđườngđivàbảnđồ;AMCL địnhvịtrênbảnđồđãcó. Khôngchạyhai chủthểmap→odomcùnglúc.'),
('TOTET dùng A* hay Dijkstra?','Navfn use_astar=false nên nhánhDijkstra. A*tracker trongbenchmarkAI là chươngtrìnhthamchiếukhác,khôngphảiNav2.'),
('DWB làm gì?','Sinhquỹđạoứngviên,chấmcriticpath/goal/obstacle/oscillation, chọnlệnhhợplệ; khôngphải PIDmotor.'),
('Inflation0,15m có bảo đảm không va chạm không?','Không. Phụthuộcfootprint,phầnnhô,critic,scan,TF,timing;đãcó va chân bàn. Khôngtuyênbốtránhtuyệtđối.'),
('BT có tự recovery không?','BT hiện córeplan1Hz+FollowPath,khôngcóRecoveryNode. CópluginbehaviorserverkhôngnghĩaBTluôndùng.'),
('READY có nghĩa được chạy không?','Không; cònreceipt,lease,MUXSELECTED,STOPACK,ARMvàGoalhợplệ. HTTP200cũngkhôngđồngnghĩamotorchạy.'),
('Vì sao FollowPath từng abort sau15s?','Goalđếncontroller nhưngMUXchặnvìchưaquyền/ARM; robotkhôngtiến nênprogresschecker105. Khôngtăngtimeoutđểche.'),
('STOP73ms có phải thời gian phanh?','Không; đó làZERO→PWM0 trongtelemetry. Odom0≈313ms;operatorquan sát dừngngay,khôngcósốphanhvậtlýchínhxác.'),
('Có thể công bố tỷ lệ Nav2thật100% không?','Không cóprotocolđếmđầytấtcảGoal. ChỉlogSUCCESSvàoperatorxácnhậnkhôngđủđểtínhtỷlệchung.'),
('AI đã tốt hơn Nav2 chưa?','Chưa. BESTPPO39/50success,11collision so A*tracker50/50; đókhôngphảisoNav2. V2suygiảm;chưađiềukhiểnmotor.'),
('Sau khi nhấc robot cần làm gì?','STOP/hủyGoal,DISARM,xácminhđứngyên;đặtInitialPoseđúngthực,trởlạilocalizationrồicấpquyềnhợplệ. Khôngtinposecũ.'),
]
(OUT/'CAU_HOI_VAN_DAP.md').write_text('# Câu hỏi vấn đáp Robot di động — TOTET\n\n'+'\n\n'.join(f'## {i}. {q}\n{a}' for i,(q,a) in enumerate(QA,1)),encoding='utf8')

# DOCX generation, real Office Math objects and embedded images.
doc=Document();sec=doc.sections[0];sec.page_height=Cm(29.7);sec.page_width=Cm(21);sec.top_margin=Cm(2);sec.bottom_margin=Cm(2);sec.left_margin=Cm(3);sec.right_margin=Cm(2);sec.header_distance=Cm(.8);sec.footer_distance=Cm(.8)
for name in ['Normal','Body Text','Caption','Heading 1','Heading 2','Heading 3','Title','Subtitle']:
 st=doc.styles[name];st.font.name='Times New Roman';st.font.size=Pt(13);st.paragraph_format.line_spacing=1.5;st.paragraph_format.space_after=Pt(3)
 st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Times New Roman')
for n,size in [('Heading 1',16),('Heading 2',14),('Title',18)]:doc.styles[n].font.size=Pt(size);doc.styles[n].font.bold=True;doc.styles[n].font.color.rgb=RGBColor.from_string('17365D')
doc.styles['Caption'].font.italic=True;doc.styles['Caption'].font.size=Pt(11)
doc.styles['Caption'].paragraph_format.line_spacing=1.15
# Captions and headings keep with their content, never chain whole sections.
for h in ['Heading 1','Heading 2','Heading 3']:
 doc.styles[h].paragraph_format.keep_with_next=True
 doc.styles[h].paragraph_format.space_before=Pt(10)
 doc.styles[h].paragraph_format.space_after=Pt(5)
doc.styles['Heading 2'].paragraph_format.page_break_before=False
# Header/footer fields.
head=sec.header.paragraphs[0];head.text='HUTECH  •  ROBOT DI ĐỘNG  •  NHÓM 6 — TOTET';head.runs[0].font.size=Pt(9)
foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.CENTER
foot.add_run('Trang ')
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');foot._p.append(fld)
settings=doc.settings.element;upd=OxmlElement('w:updateFields');upd.set(qn('w:val'),'true');settings.append(upd)
def typography(text):
 # Normalize prose spacing only; preserve paths, URLs, identifiers and source names.
 protected={}
 for i,key in enumerate(['23DRTA1','Nav2','atan2','ROS2','Pi5','LiDAR2D','BNO055','GA25','ESP32','I²C1','L298N','HC-SR04','SSD1306','INA219','CP2102','0x3C','0x41','x1','x2','x4']):
  marker='ZXQ'+chr(65+i)+'QXZ';protected[marker]={'ROS2':'ROS 2','Pi5':'Pi 5','I²C1':'I²C 1'}.get(key,key);text=str(text).replace(key,marker)
 parts=re.split(r'(\s+)',str(text));out=[]
 for token in parts:
  if '/' in token or '_' in token or '://' in token:
   out.append(token);continue
  if token in ['23DRTA1','Nav2','atan2','ROS2','Pi5','LiDAR2D','BNO055','GA25','ESP32','I²C1','L298N','HC-SR04','SSD1306','INA219','CP2102','HUTECH','DWB','IMUPLUS']:
   out.append({'ROS2':'ROS 2','Pi5':'Pi 5','I²C1':'I²C 1'}.get(token,token));continue
  token=re.sub(r'(?<=\d)(?=[A-Za-zÀ-ỹ])',' ',token)
  token=re.sub(r'(?<=[a-zà-ỹ])(?=\d)',' ',token)
  token=token.replace('0x 3 C','0x3C').replace('0x 41','0x41')
  out.append(token)
 result=''.join(out)
 for marker,value in protected.items():result=result.replace(marker,value)
 return result

def para(text,style=None,center=False):
 p=doc.add_paragraph(typography(text),style);p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
 p.paragraph_format.widow_control=True
 return p
for caption_style in ['Figure Caption','Table Caption']:
 if caption_style not in doc.styles:
  from docx.enum.style import WD_STYLE_TYPE
  st=doc.styles.add_style(caption_style,WD_STYLE_TYPE.PARAGRAPH);st.base_style=doc.styles['Caption'];st.paragraph_format.keep_with_next=False
figcaps=[];tablecaps=[];equations=[]
def table(caption,headers,rows):
 tablecaps.append(caption);p=para(caption,'Table Caption');p.paragraph_format.keep_with_next=True
 tab=doc.add_table(rows=1, cols=len(headers));tab.style='Table Grid';tab.autofit=False
 weights=([1,1.15] if len(headers)==2 else [1,1.5,1.4] if len(headers)==3 else [1,1.5,1.5,1.5])
 for col,w in zip(tab.columns,weights):col.width=Cm(16*w/sum(weights))
 for c,v in zip(tab.rows[0].cells,headers):c.text=typography(v)
 repeat=OxmlElement('w:tblHeader');tab.rows[0]._tr.get_or_add_trPr().append(repeat)
 for row in rows:
  for c,v in zip(tab.add_row().cells,row):c.text=typography(v)
 for ri,row in enumerate(tab.rows):
  cant=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(cant)
  for ci,c in enumerate(row.cells):
   c.width=Cm(16*weights[ci]/sum(weights))
   for p in c.paragraphs:
    p.paragraph_format.space_after=Pt(1);p.paragraph_format.line_spacing=1.05;p.paragraph_format.keep_with_next=False
    for run in p.runs:run.font.name='Times New Roman';run.font.size=Pt(12);run.bold=ri==0
   if ri==0:
    sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E6EEF5');c._tc.get_or_add_tcPr().append(sh)
def equation(num,text,expl):
 from equations_native import native_math
 p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
 p.paragraph_format.line_spacing=1.15;p.paragraph_format.space_before=Pt(4);p.paragraph_format.space_after=Pt(4)
 node=native_math(num)
 # Real OMML fractions/subscripts/matrices, no Unicode-subscript emulation.
 for mr in node.xpath('.//m:r',namespaces={'m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}):
  wr=OxmlElement('w:rPr');fonts=OxmlElement('w:rFonts');fonts.set(qn('w:ascii'),'Cambria Math');fonts.set(qn('w:hAnsi'),'Cambria Math');wr.append(fonts);mr.insert(1 if len(mr) and mr[0].tag==qn('m:rPr') else 0,wr)
 p._p.append(node);p.add_run(f'    ({num})')
 p.paragraph_format.keep_with_next=True;equations.append(num)
 para(expl)
def figure(name,caption,width):
 path=FIG/name;im=Image.open(path);height=width*im.height/im.width
 if name=='08_video_stop_that.jpg':width=3.8
 p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run().add_picture(str(path),width=Cm(width));p.paragraph_format.keep_with_next=True
 parts=re.split(r'(?<=\.) ',caption,maxsplit=2)
 short=' '.join(parts[:2]);notes=parts[2] if len(parts)>2 else ''
 para(short,'Figure Caption',center=True)
 if notes:para('Nguồn/chú thích: '+notes,'Caption')
 figcaps.append(caption)
def title(text):
 if text.startswith('CHƯƠNG'):
  p=doc.add_heading(text,1);p.paragraph_format.page_break_before=True
 elif text.startswith('PHỤ LỤC'):
  p=doc.add_heading(text,1)
 else:
  p=doc.add_heading(text,2) if re.match(r'^\d+\.',text) else doc.add_paragraph(text,'Title')
 return p

def field(instruction,placeholder=''):
 p=doc.add_paragraph();p.paragraph_format.line_spacing=1.1
 for typ in ['begin','instruction','separate','text','end']:
  run=p.add_run()
  if typ=='instruction':
   n=OxmlElement('w:instrText');n.set(qn('xml:space'),'preserve');n.text=' '+instruction+' ';run._r.append(n)
  elif typ=='text':run.text=placeholder
  else:
   n=OxmlElement('w:fldChar');n.set(qn('w:fldCharType'),typ);run._r.append(n)
 return p

def block(b):
 if isinstance(b,str):para(b)
 elif b[0]=='table':table(*b[1:])
 elif b[0]=='eq':equation(*b[1:])
 elif b[0]=='fig':figure(*b[1:])
# Cover, no fictitious seal/logo.
para('BỘ GIÁO DỤC VÀ ĐÀO TẠO',center=True);para('TRƯỜNG ĐẠI HỌC CÔNG NGHỆ TP.HCM\nHUTECH',center=True)
para('\nBÁO CÁO MÔN HỌC\nROBOT DI ĐỘNG','Title',True)
para('NGHIÊN CỨU, THIẾT KẾ VÀ TRIỂN KHAI\nROBOT VI SAI TỰ HÀNH TRÁNH VẬT CẢN\nTRÊN NỀN TẢNG ROS 2','Title',True)
para('Giảng viên hướng dẫn: ThS. Phạm Quốc Phương\nLớp: 23DRTA1  •  Nhóm: 6',center=True)
table('Thành viên nhóm theo danh sách operator',['Họ và tên','MSSV'],[[m['name'],m['student_id']] for m in json.loads((OUT/'roster_verified.json').read_text())['members']])
para('TP. Hồ Chí Minh, tháng 10 năm 2026',center=True)
doc.add_page_break();title('NHẬN XÉT CỦA GIẢNG VIÊN')
for _ in range(12):para('......................................................................................................')
para('Điểm: .............................................\nNgày ........ tháng ........ năm ........\nGiảng viên ký tên',center=True)
doc.add_page_break();title('LỜI CẢM ƠN')
para('Nhóm6 trân trọng cảm ơn ThS. Phạm Quốc Phương đã hướng dẫn môn Robot di động, tạo cơ sở để nhóm kết nối lý thuyết động học, cảm biến, lập bản đồ và điều hướng với một hệ thống robot thực tế. Nhóm cũng cảm ơn Trường Đại học Công nghệ TP.HCM đã cung cấp môi trường học tập và các nền tảng kiến thức phục vụ đề tài.')
para('Trong quá trình thực hiện TOTET, nhóm nhận thấy việc triển khai robot đòi hỏi kiểm chứng từng tầng từ phần cứng tới phần mềm. Báo cáo giữ nguyên những giới hạn và kết quả chưa đầy đủ để làm cơ sở cải tiến, thay vì chỉ trình bày các lần vận hành thành công.')
title('TÓM TẮT')
para('Báo cáo trình bày robot vi sai TOTET với hai động cơ GA25 giảm tốc có encoder, Raspberry Pi5, ESP32, LiDAR và IMU BNO055 trên ROS2 Jazzy. Từ bán kính bánh0,034m và khoảng cách bánh0,218m, nhóm xây dựng động học, tính rpm, quy đổi encoder và phân tích lực kéo/mô-men theo các giả định được công khai. Kiến trúc triển khai gồm wheel odometry, EKF, SLAM Toolbox, AMCL và Nav2 Navfn+DWB, có MUX và cơ chế STOP/quyền điều khiển.')
para('Nguồn chứng cứ gồm code, YAML, nhật ký và dữ liệu thực nghiệm đã có. Log ghi nhận Goal succeeded; operator xác nhận điều hướng qua Web/RViz và đặt lại vị trí robot thành công. Tuy nhiên còn va chạm chân bàn/gá cảm biến và thiếu một số số đo cơ khí/động lực học. Nghiên cứu PPO được trình bày riêng như định hướng mô phỏng, chưa điều khiển robot. Báo cáo không thực hiện thêm chuyển động hoặc thay đổi production.')
para('Từ khóa: robot vi sai; encoder; ROS2 Jazzy; EKF; SLAM; AMCL; Nav2; điều hướng có giám sát.')
doc.add_page_break();title('MỤC LỤC')
field(r'TOC \o "1-2" \h \z \u','Mục lục sẽ được cập nhật bởi bộ render.')
doc.add_page_break();title('DANH MỤC HÌNH')
field(r'TOC \t "Figure Caption,1" \h \z','Danh mục hình sẽ được cập nhật.')
title('DANH MỤC BẢNG')
field(r'TOC \t "Table Caption,1" \h \z','Danh mục bảng sẽ được cập nhật.')
doc.add_page_break()
title('DANH MỤC TỪ VIẾT TẮT')
table('Các từ viết tắt chính',['Từ','Ý nghĩa'],[['AGV','Automated Guided Vehicle; tên dự án, không hàm ý chỉ chạy theo vạch'],['ROS2 /TF','Robot Operating System2 / hệ biến đổi tọa độ'],['EKF /IMU','Bộ lọc Kalman mở rộng / đơn vị đo quán tính'],['SLAM /AMCL','Định vị và lập bản đồ đồng thời / định vị Monte Carlo thích nghi'],['DWB /BT','Dynamic Window Based controller / Behavior Tree'],['PWM /CPR','Điều chế độ rộng xung / số đếm trên vòng'],['MUX /ACK','Bộ điều phối nguồn lệnh / xác nhận nhận lệnh'],['PPO /RL','Proximal Policy Optimization / học tăng cường']])
for heading,blocks in PAGES:
 title(heading)
 for b in blocks:block(b)
# Appendices, succinct with sources rather than fabricated details.
doc.add_page_break();title('PHỤ LỤC A. BẢNG ĐỐI CHIẾU CẤU HÌNH')
table('Bảng A.1. Mâu thuẫn được giữ rõ trong báo cáo',['Điểm đối chiếu','Nguồn được chọn / giới hạn'],[['URDF bánh±70mm vs khoảng bánh218mm','Dùngs=218mm robot.yaml; URDF làplaceholder.'],['Laserlaunchdefault0 vs launcherz.15,yawπ','Dùnglauncher tường minh; không tự đổiTF.'],['HàmPID vs mappingPWM','Source đang gọi mapping vònghở; chưa xác minhflash.'],['Siêu âm disk vs candidate','Hai bảngpin riêng; không vẽmạchchuyểnmứcgiả.'],['Map23/10 vs map10/10','Map10/10 gắnlogGoal11/10; map23/10 là phiênkhác.'],['STOPnumericcũ vs functional010','Policyđãsửa; giữ giới hạn sốđo, khônggán0ms/0cm.'],['READYlịch sử vs lúc viết','GETread-only lúc lập báo cáo:ros_ready=false,Nav2inactive; khôngtựkhởiđộng.']])
table('Bảng A.2. Các mốc phát triển có nguồn',['Mốc','Bằng chứng / kết quả'],[['09/10','Snapshot EKF/SLAM/LiDAR; TF laser yaw0 lịch sử, không thay launcher mới [S36].'],['10–11/10','Map10/10; haiGoalSUCCESS11/10 được log gốc xác nhận [S18,S19].'],['17–20/10','Cutoff/authority và keyboardZERO được chốt; không lấy receiptmanual cấp NAV2 [S20,S24,S37].'],['23/10','Map phòng mới và Nav2READY được ghi nhận, thuộc phiên khác [S17].'],['24–25/10','STOP73/313ms telemetry; góc xấp xỉ; map10/10; GoalSUCCESS; dualWeb/RViz [S14,S24,S25,S30].'],['26/10','BenchmarkAIclassroom và V2 suy giảm: nghiên cứu mô phỏng [S26–S28].']])
para('File BAO_CAO_NGUON_KY_THUAT.md kèm theo chứa đường dẫn tuyệt đối, SHA256 và trích dòng code. Bảng chân3.1/3.2 là pin theo firmware, không thay cho ảnh dây thực. MSSV đã đối chiếu bảng lớp [S39]. Khối lượng, mô-men định mức, ảnh trên xuống có nhãn và phiếu rubric gốc còn thiếu nguồn.')
title('PHỤ LỤC B. CHỨNG CỨ VÀ NGUỒN DỰ ÁN')
for sid in ['S1','S2','S3','S4','S5','S6','S7','S9','S14','S15','S18','S19','S20','S21','S22','S23','S24','S25','S26','S27','S28','S30','S31']:
 m=manifest[sid];p=para(f"[{sid}] {m['note']}. {m['path'].replace(str(ROOT)+'/','')}")
 for run in p.runs:run.font.size=Pt(11)
 p.paragraph_format.line_spacing=1.15
para('Các mãS8,S10–S13,S16–S17,S29,S32–S38 và toàn bộ SHA được liệt kê trong sources.json/BAO_CAO_NGUON_KY_THUAT.md. U1/U2 là dữ liệu operator cung cấp trong cuộc trò chuyện, không phải nguồn catalogue đã được tải hoặc phép đo mới. Không sao chép PIN/token/key vào báo cáo.')
title('PHỤ LỤC C. TÀI LIỆU THAM KHẢO')
for rid,name,url in REFS:
 p=para(f'[{rid}] {name}\n{url}\nTruy cập:26/10/2026(UTC+7).')
 p.paragraph_format.line_spacing=1.15
 for run in p.runs:run.font.size=Pt(11)
para('Tài liệu ROS trực tuyến một số trang chặn truy cập hoặc đổi đường dẫn; báo cáo đối chiếu bản source chính thức trên GitHub. Thông số triển khai lấy từ file dự án, không lấy giá trị mặc định trên tài liệu mới để thay cấu hình TOTET. Công thức động học và lực kéo được suy diễn trong chương2 từ giả thiết đã ghi.')
para('Các file tính toán và câu hỏi vấn đáp đi kèm là phần hỗ trợ học thuật. MSSV đã đối chiếu bảng lớp. Bản xuất kèm PDF dùng để đối chiếu bố cục; Word có thể phân trang khác khi thay font hoặc máy in. Không cần chạy lại bất kỳ bài thử robot nào để hoàn thiện phần trình bày này.')
path=OUT/'BAO_CAO_ROBOT_DI_DONG_TOTET_DA_SUA.docx';doc.core_properties.title='Nghiên cứu, thiết kế và triển khai robot vi sai tự hành tránh vật cản trên nền tảng ROS 2';doc.core_properties.author='Nhóm 6 — Trần Công Bách; Võ Thiện Nhân; Nguyễn Thị Thủy Tiên';doc.core_properties.subject='HUTECH — Robot di động — 23DRTA1';doc.save(path)
# Read back package and embedded assets; report exact structural counts, not fake page count.
r=Document(path)
with zipfile.ZipFile(path) as z:
 bad=z.testzip();xml=z.read('word/document.xml').decode();media=[n for n in z.namelist() if n.startswith('word/media/')]
 validation={'zip_crc_ok':bad is None,'docx_reopened':True,'paragraphs':len(r.paragraphs),'tables':len(r.tables),'math_objects':xml.count('<m:oMath>'),'expected_math_objects':len(equations),'numbered_equations':len(set(equations)),'embedded_images':len(media),'expected_images':len(figcaps),'content_sections':len(PAGES),'explicit_page_breaks':xml.count('w:type="page"'),'a4':True,'body_font':'Times New Roman13','body_spacing':1.5,'rendered_docx':False,'limitation':'Native generator structural check only; run render_document.py then verify_revision.py for actual pagination and index caches.'}
 assert validation['math_objects']==len(equations) and len(media)==len(figcaps) and bad is None
 (OUT/'DOCX_VALIDATION.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2))
# Full readable content export helps source review and artifact recovery.
md=['# Báo cáo Robot di động TOTET — nội dung Word']
for heading,blocks in PAGES:
 md+=['\n## '+heading]
 for b in blocks:
  if isinstance(b,str):md+=[b,'']
  elif b[0]=='eq':md+=[f'({b[1]}) {b[2]}',b[3],'']
  elif b[0]=='fig':md+=[f'![{b[2]}](SO_DO_HE_THONG/{b[1]})','']
  elif b[0]=='table':md+=[b[1],'|'+'|'.join(b[2])+'|','|'+'|'.join(['---']*len(b[2]))+'|']+['|'+'|'.join(map(str,row))+'|' for row in b[3]]+['']
(OUT/'NOI_DUNG_BAO_CAO.md').write_text('\n'.join(md),encoding='utf8')
print(json.dumps(validation,ensure_ascii=False,indent=2));print(path)
