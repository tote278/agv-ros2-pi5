# Câu hỏi vấn đáp Robot di động — TOTET

## 1. Vì sao đây là robot vi sai?
Hai bánh chủ động có tốc độ độc lập; chênh lệch tốc độ sinh yaw. Không có bánh lái kiểu ô tô.

## 2. Khung ngang có nghĩa gì?
Phương trái–phải rộng hơn hướng tiến trong footprint cấu hình:260mm theoY so140mm theoX; đây chưa phải kích thước bao đo thực.

## 3. Vì sao chọn GA25 có hộp giảm tốc?
Giảm rpm, tăng mô-men theo hiệu suất và có encoder; yêu cầu28,09rpm thấp hơn131rpm catalogue. Chưa đủ dữ liệu kết luận tải.

## 4. Tính rpm tại0,10m/s thế nào?
Chu vi2π×.034=.213628m; n=60v/C=28,086rpm mỗi bánh khi đi thẳng.

## 5. 0,6kg có phải0,6N·m không?
Không. kg là khối lượng; kgf là lực; mô-men cần lực nhân cánh tayđòn. Phải xác minh đơn vị catalogue.

## 6. Nếu chưa cân xe thì tính mô-men ra sao?
Giữm:τ≥K·m(a+Crrg)r/(2η). Bảngm1–5kg chỉ là độnhạy giảđịnh.

## 7. Động học nghịch khi quay trái?
vL=v−sω/2;vR=v+sω/2;ωdương nên bánh phải nhanh hơn.

## 8. Ràng buộc không trượt ngang là gì?
−ẋsinθ+ẏcosθ=0. Không có vận tốc ngang tức thời trong thân; robot đổi vị trí ngang bằng quay rồi tiến.

## 9. Encoder11xung có phải11count mỗi vòng bánh?
Không; đó là mô tảtrục motor. Cầnnhântỷsố35,5 và quyướcx1/x2/x4.

## 10. Vì sao x2 lý thuyết781 nhưng dùng747,8/749,2?
Dùng kếtquảhiệu chuẩn10vòng của đúng hệ và cáchđếm; catalogue là dựbáo. Sai lệch không tựchứngminhmấtxung.

## 11. Một count bằng bao nhiêu?
Trái0,285676mm/phải0,285142mm theo r. Đây là độphângiải quãngđường tính, không là độchínhxáctuyệtđối.

## 12. Bridge tích phân bằng phương pháp nào?
Điểmgiữa:Δdcos(θ+Δθ/2),Δdsin(θ+Δθ/2),yawchuẩnhóa. Không phải Eulerthuần.

## 13. Firmware có đang dùng PID kín không?
Source trênđĩa có hàmPID nhưng nhánhmappingđang gọi PWMvònghở. Chưa xácnhậnbinaryflash; không khẳngđịnhPIDđangchạy.

## 14. EKF thực sự hợp nhất gì?
Configpromoted chọnvx từ/odom vàyaw-rate từ/imu/gyro_ekf,20Hz,two_d_mode; khôngchọn toàn bộpose/gia tốc.

## 15. Map và odom khác nhau thế nào?
Odom liên tục nhưngtrôi;map làthamchiếutoàncục cóhiệuchỉnh. AMCL/SLAMđặtmap→odom;EKFđặtodom→base_link.

## 16. Vì sao không sửa laser yawπ thành0?
Yaw làhướngframecảm biếnso thân, khôngphải hướngtiếnxe. Cần bằngchứnglắp/scan; giữcấu hìnhđãkiểmchứng.

## 17. SLAM khác AMCL thế nào?
SLAM ướclượngđườngđivàbảnđồ;AMCL địnhvịtrênbảnđồđãcó. Khôngchạyhai chủthểmap→odomcùnglúc.

## 18. TOTET dùng A* hay Dijkstra?
Navfn use_astar=false nên nhánhDijkstra. A*tracker trongbenchmarkAI là chươngtrìnhthamchiếukhác,khôngphảiNav2.

## 19. DWB làm gì?
Sinhquỹđạoứngviên,chấmcriticpath/goal/obstacle/oscillation, chọnlệnhhợplệ; khôngphải PIDmotor.

## 20. Inflation0,15m có bảo đảm không va chạm không?
Không. Phụthuộcfootprint,phầnnhô,critic,scan,TF,timing;đãcó va chân bàn. Khôngtuyênbốtránhtuyệtđối.

## 21. BT có tự recovery không?
BT hiện córeplan1Hz+FollowPath,khôngcóRecoveryNode. CópluginbehaviorserverkhôngnghĩaBTluôndùng.

## 22. READY có nghĩa được chạy không?
Không; cònreceipt,lease,MUXSELECTED,STOPACK,ARMvàGoalhợplệ. HTTP200cũngkhôngđồngnghĩamotorchạy.

## 23. Vì sao FollowPath từng abort sau15s?
Goalđếncontroller nhưngMUXchặnvìchưaquyền/ARM; robotkhôngtiến nênprogresschecker105. Khôngtăngtimeoutđểche.

## 24. STOP73ms có phải thời gian phanh?
Không; đó làZERO→PWM0 trongtelemetry. Odom0≈313ms;operatorquan sát dừngngay,khôngcósốphanhvậtlýchínhxác.

## 25. Có thể công bố tỷ lệ Nav2thật100% không?
Không cóprotocolđếmđầytấtcảGoal. ChỉlogSUCCESSvàoperatorxácnhậnkhôngđủđểtínhtỷlệchung.

## 26. AI đã tốt hơn Nav2 chưa?
Chưa. BESTPPO39/50success,11collision so A*tracker50/50; đókhôngphảisoNav2. V2suygiảm;chưađiềukhiểnmotor.

## 27. Sau khi nhấc robot cần làm gì?
STOP/hủyGoal,DISARM,xácminhđứngyên;đặtInitialPoseđúngthực,trởlạilocalizationrồicấpquyềnhợplệ. Khôngtinposecũ.