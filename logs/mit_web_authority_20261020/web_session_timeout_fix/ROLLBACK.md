# Rollback WEB session timeout patch — NOT_EXECUTED

1. Require disarmed/noowner/nolease/outputZERO and fresh current STOP/ACK through existing MUX; never use agv_stop.sh/direct cmd_vel or infer physical power from ROS. Resolve current API PID; do not reuse snapshots.
2. Compare the three currentfiles to after_sha.json. If newer edits exist, reconcile; do not overwrite them.
3. Restore exactly backup/mobile_app/backend/mit_sessions.py, backup/mobile_app/backend/agv_mobile_api.py and backup/mobile_app/web_control/app.js to matching workspace-relative paths. Verify before_sha.json, PythonAST and Node syntax.
4. Restart only `sudo systemctl restart agv-mobile-api.service` once after the safety gates. No Bridge/MUX/core/Nav2 restart or ROS build. Do not change overlays. API reload invalidates in-memory PIN sessions; browser must explicitly log in again, never autoARM.
5. Verify ROSready/mockfalse, oneAPIcommand/control, soleMUXcmdvel/oneBridgeUART owner, disarmed/noowner/PWM00/currentSTOP proof. Do not sign/replay receipts or clear latch.

This exact rollback preserves the earlier LOCAL_KEYBOARD expiry patch and manual-vs-Nav2 source gating. It reintroduces the known30s combined reason / lost browser-binding / render-dependent heartbeat problems, so use only for a proven new regression. No map/key/firmware restore, no workspace-wide rollback.
