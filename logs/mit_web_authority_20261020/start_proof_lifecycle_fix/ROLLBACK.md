# Rollback start-proof lifecycle — NOT_EXECUTED

Require current disarmed/noowner/nolease/outputZERO, operator-managed motor power and fresh current STOP/ACK through existing MUX. Do not infer physical power from ROS, do not use directcmdvel/agv_stop.sh. Resolve current API PID.

1. Compare exactly3 currentfiles against after_sha.json; reconcile newer edits before restore.
2. Restore these matching relative paths from backup/: mobile_app/backend/agv_mobile_api.py; mobile_app/backend/mit_sessions.py; mobile_app/web_control/app.js. Verify before_sha.json; PythonAST and Node syntax. Prior LOCAL expiry fix and WEB idle/heartbeat/binding fix are already in these backups and must not be rolled back separately.
3. Restart only `sudo systemctl restart agv-mobile-api.service` once after STOP gates. No Bridge/MUX/core/Nav2 restart or ROS build, no overlay change. Refreshbrowser/loginPIN explicitly after APIreload; noautomaticARM.
4. Verify ROSready/mockfalse, oneAPIcommand/control, soleMUXcmdvel/BridgeUART owner, disarmed/outputZERO/noowner and currentSTOPproof. Do not sign/replay a physical receipt, change map or clear latch.

Rollback restores the prior behavior (including missing prepare/start-proof display bugs). Use only for a proven regression, never restore whole workspace or olderV2 runtime. No firmware, maps, keys or calibration touched.
