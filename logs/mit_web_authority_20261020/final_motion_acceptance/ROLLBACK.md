# Rollback — final manual source gate

Only if this patch causes a proven regression. Operator software deployment authorization applies; require current disarmed/no-owner/ZERO and valid STOP proof, motor power managed by operator. Never infer physical power from ROS.

1. Compare current four production files with after_sha.json. If they changed since this checkpoint, stop and reconcile; do not overwrite newer fixes.
2. Restore exactly these files from `logs/mit_web_authority_20261020/final_motion_acceptance/backup/` to the matching workspace-relative path:
   - mobile_app/backend/agv_mobile_api.py
   - mobile_app/web_control/app.js
   - mobile_app/web_control/index.html
   - mobile_app/mit_tote_agv_v2/build_native_v33.py
3. Verify before_sha.json, Python AST and `node --check mobile_app/web_control/app.js`.
4. With current safety gates satisfied, restart ONLY `sudo systemctl restart agv-mobile-api.service` once. Browser refresh for static assets. Do not restart MUX/Bridge/EKF/LiDAR/Nav2 or replace their speed020 overlay. No ROS build needed.
5. If reverting MIT artifacts, restore their matching files from backup/mit_v3_3/; do not replace V3/V3.1/V3.2 baselines. Reinstall on Android only via operator.
6. Verify ROS API ready, topology, fresh priority STOP/ACK through MUX, no owner/lease/output00. Rollback cannot authorize motion or certify physical acceptance.

Rollback NOT_EXECUTED. This rollback reintroduces known source/stack dispatch and forced020 bugs; use only to handle a real new regression, preserving prior safety/UART/keyboard patches.
