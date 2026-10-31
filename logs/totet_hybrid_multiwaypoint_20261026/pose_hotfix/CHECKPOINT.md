# Multi-Waypoint pose confidence hotfix

**STAGED — CHƯA DEPLOY**, không restart service/ROS, không ARM/Goal/STOP thật.
Root cause CONFIRMED: amcl_pose topic view stale bị dùng nhầm làm cache confidence.
LOCALIZED/frame/sourceTF đều đúng. Covariance3trục trong amcl_diagnostics hợp lệ;
không có cross covariance âm trong sample thật. Chi tiết DIAGNOSIS.md.

Sửa chỉ RuntimePorts.pose trong mission_api.py staging. Dùng fresh AMCL hoặc sample
CONFIRMED có kiểm causal/lifecycle/freshTF/neighborhood, giữ age/timestamp thật;
không bỏ TF/AMCL và không nới covariance/STOP/lease/TTL/speed.

24 regression theo schema ghi từ API thật PASS (RED3FAIL/21PASS, GREEN24PASS).
Full147Python +36JS assertions PASS,1 deprecation warning anyio. Mẫu live được replay
bằng clock quan sát cùng hệ ROS use_sim_timeFalse, không truyền tọa độ lên robot.
Ban đầu test standalone thiếu sys.path: log RED_collection_error.txt giữ lại; sau sửa
fixture, RED.txt tái hiện lỗi409 đúng trước patch, không coi collection error là bằng chứng.

1–30 waypoint/order, HOME atstart, POSITION/POSE, Single Goal/STOP/authority vẫn PASS.
Không train/chạy shadow. Reuse Action integration trước đó, không gửi Goal ROS trong lượt này.

Patchhotfix1file SHA `37de25bc5bb0c0c5cd7dacfc74b0f5c9914c59af112848167d2aaf21eed9f724`.
Full staged7file bundle SHA `aa1ece9497347f9eb766128b9c9eef419bc15a08b0904aaee6e671d213226a1c` chỉ archive/cold baseline, không apply lên runtime.
Byte apply/reverse hotfix temp PASS;21 file production trước/sau giữ SHA. Current live
mission_api khớp bản staging trước sửa, không tự sửa source live để bỏ chặn.
Test fixture cũ bổ sung đúng amcl frame/source/stamp; không bỏ negative regression.

Giới hạn: cached sample không là phép đo mới; motion vượt0,05m/0,10rad phải nhận AMCL mới.
Nếu param AMCL thay đổi, cần đối chiếu lại cache bound. Fresh TF vẫn cần tuổi0..0,5s.
Đây là software replay, chưa xác minh preview/mission trên robot sau deployment.
DEPLOY_ROLLBACK.md là phương án riêng, không phải lệnh được tự thực hiện.
