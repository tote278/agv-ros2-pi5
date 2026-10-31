# Rollback tối thiểu — chưa cần vì chưa deploy

Hiện production18SHA khớp baseline; không có thay đổi để rollback. Không chạy rollback
trên robot chỉ để test. Baseline copy và SHA giữ tại baseline/ và baseline_sha.json.

Nếu sau này deploy7file được operator cho phép và cần rollback:
1. Robot khôngGoal/noowner/DISARMED/freshZERO/PWM0; STOP/ACK bằng workflow chính thức.
2. Dừng riêng API trong cửa sổ được duyệt; SHA7file phải khớp stagedsha, nếu không dừng
   để bảo toàn edit mới. Không ghi đè code khác hoặc restore toàn workspace.
3. Restore đúng4file cũ từ baseline: backend/agv_mobile_api.py; Webapp.js/index.html/style.css.
   Với mission_core.py/mission_api.py/mission.js, chỉ gỡ nếu byteSHA đúng bản đã deploy.
   Có thể giữ file vô hiệu nếu cần kiểm toán; tắt featureflag mission, không xóa history.
4. Nạp lại riêngAPI cũ bằng service hiện hữu. Không restartROS/Nav2/Bridge/MUX.
5. GET/assetSHA/RVizroute/map/evidence/solepublisher verification; operator tự thử nếu chọn.

Patch reverse dry-run đã test CHỈ trên temporary baseline copy, không production.
verify_staging.py kiểm applypatch byte-equal và reverse dry-run. staged.patch chỉ7file.
AIhybrid_ai/ giữ offline, không cài vào ROSworkspace/package hay ~/.bashrc.
Tất cả checkpoint PPO và model registry giữ nguyên. Không dùng rollback evidence/STOPpolicy
hay MUXZERO fix để giải quyết lỗi UI/mission.


## Safety review revision

Patch sau safety review SHA `8a2b886b3c3ade152656e21b9868330c45b090ba7ec63db850560441069c484d`,7file giữ nguyên. Copy safety_review/before_staged.patch
là bản STAGING trước review, **không phải** production đã được triển khai. Rollback sau này
phải phục hồi4file production baseline và vô hiệu3file mới theo baseline_sha.json;
không apply ngược tới một bản staging vẫn còn lỗi. History giữ nguyên, không resume.
Nếu cần tắt feature trong cửa sổ đã duyệt, OFF flag rồi chỉ nạp lại API theo unit hiện hữu.
Không đợi writer bị treo trên STOP; snapshot history cuối vẫn atomic nhưng có thể chưa mới
nhất sau crash. Không sửa receipt/evidence/map/Nav2/MUX/PPO trong rollback.


## Production compatibility gate revision — chưa deploy

Patch SHA `dc7003d502ad071f0b14a28ad108f6a5e025ef52b38efd8e90c2836ac65554b6`;7file giữ nguyên.123Python +36JS assertions PASS;
flagOFF/ON, capability/auth failure và feature preservation đều PASS trong isolation.
Full safe module import + temp apply/reverse actual7slot rollback PASS. Không production.
Backend health capability additive/API version1; flag snapshot mặc địnhOFF. Frontend chỉ
load module/mode/panel sau capability + authenticated GET; không client authority cache.
Mission preview/start client wait budget35/25s; old Goal/control-preview budgets giữ nguyên,
không đổi watchdog/STOPproof/TTL. No auto retry/resume/ARM. Xem4review docs mới.
Core/API mission và logic Draft/queue/Return Home không bị thay; vẫn30waypoints và order.
Trước deploy tương lai phải kiểm SHA mới, noGoal/noowner/DISARMED/freshZERO/PWM0/ACK;
chỉ nạp riêng API khi có chỉ thị, không ROS restart. Chưa thực hiện bước triển khai nào.
