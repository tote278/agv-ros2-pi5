# Hotfix một file — CHƯA ĐƯỢC TRIỂN KHAI

File: mobile_app/backend/mission_api.py, chỉ RuntimePorts.pose().
Patch: mission_pose_hotfix.patch, SHA256 `37de25bc5bb0c0c5cd7dacfc74b0f5c9914c59af112848167d2aaf21eed9f724`.
Preimage live đã đọc: `66161545e22c30bad367039d658d3aa1f34c14c46dc1cac0d0270a8b8cacd682`.
Sau hotfix staging: `9ad9c836c5ae867d93cd3a884497e0864f53062a2ddfaf7bc1a058854373e48a`.

Code production hiện khớp preimage. Không áp dụng patch7file cold-install lên bản đang
chạy. Full staged bundle đã cập nhật để nhất quán lưu trữ nhưng KHÔNG dùng cho hotfix này.

## Triển khai sau khi operator cho phép riêng

1. Xác minh noGoal/noowner/DISARMED/ZERO/PWM0/ACK bằng workflow hiện hữu. Thiếu bằng chứng
   hoặc đang có operator/Goal thì giữ STAGED. Codex không tự STOP/cancel để lấy quyền deploy.
2. Check sha256sum đúng preimage. Nếu file khác thì dừng/rebase, không force/overwrite.
3. Backup file trước, chạy patch dry-run rồi apply chỉ hotfix một file từ root workspace:

```bash
cd /home/nhomtote/robot_ws
sha256sum mobile_app/backend/mission_api.py
patch --dry-run -p1 -i logs/totet_hybrid_multiwaypoint_20261026/pose_hotfix/mission_pose_hotfix.patch
# Chỉ sau cho phép triển khai và gate an toàn:
# patch -p1 -i logs/totet_hybrid_multiwaypoint_20261026/pose_hotfix/mission_pose_hotfix.patch
```

4. Python module đang chạy cần được nạp lại để có hiệu lực. Không có hot-reload an toàn
   tự động; chỉ riêng API reload/restart trong cửa sổ được operator duyệt, KHÔNG ROS/Nav2.
   Lượt này không restart gì. Sau API restart PIN/review/ARM có thể phải operator thao tác
   mới; không tự ký/cấp lease/ARM. Registry evidence vật lý giữ nguyên.
5. GET status kiểm tra vẫn LOCALIZED, TF/covariance thật; operator tự preview trước.
   Chưa được tuyên bố lỗi live đã hết hoặc robot chạy PASS khi chưa nạp/thử bởi operator.

## Rollback riêng

Chỉ khi noGoal/noowner/DISARMED/freshZERO/PWM0/ACK và được phép. Check file đúng postimage,
patch -R --dry-run rồi reverse hotfix một file hoặc restore before_mission_api.py đúng SHA.
Không reverse full7file hoặc chạm map/Nav2/registry/firmware. Chỉ nạp lại API khi được duyệt.
Trạng thái trước rollback sẽ có lại gate409 gốc; Web single Goal không thay đổi.

Verify tự động đã apply+reverse thật CHỈ TemporaryDirectory, byte-equal preimage.
Reproduce offline không cần restart:

```bash
./logs/totet_hybrid_multiwaypoint_20261026/pose_hotfix/run_tests.sh
python3 logs/totet_hybrid_multiwaypoint_20261026/pose_hotfix/verify_hotfix.py
```

Wrapper dùng explicit production_before_sha.json của phiên hotfix. Các SHA baseline
trước lần operator nạp mission vẫn giữ nguyên, không được âm thầm ghi đè cho test xanh.
