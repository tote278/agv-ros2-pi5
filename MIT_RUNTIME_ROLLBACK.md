# Deployment / rollback — NOT EXECUTED

Candidate `logs/mit_web_authority_20261020/staging/`; backup `logs/mit_web_authority_20261020/backup/`; SHA manifest.json; exact diff candidate.diff. Build receipt build.log (Bridge + MUX), frozen candidate install/.

Current final inspection: API service PID989, no tmux server, modeIDLE/ros_readyfalse. No current Bridge/MUX STOP proof. **Deployment blocked now.** No automatic cold-start/reload permitted by this document. Operator must approve runtime restoration/deploy step separately. Do not use yesterday's PID/ACK/context.

Before approved replacement:
```bash
cd /home/nhomtote/robot_ws
python3 logs/mit_web_authority_20261020/verify_deploy.py
```
Read-only check must PASS after mapping is restored and fresh STOP proof obtained. Also snapshot current tmux panes/PIDs, USB owner, /cmd_vel and /command/control graph. Confirm no owner is driving; no source or approval is issued by verifier. Do not equate PWM0 with physical standstill.

Requested reload scope once authorized: API service plus **only** existing MUX process in agv-command:0 and Bridge in agv-map-ekf:1 (verify live names first). EKF/SLAM/LiDAR/TF stay running. Stop exact control owners cleanly, await process/serial exit, replace seven manifest files, start one MUX/Bridge with the new isolated overlay sourced LAST, restart only agv-mobile-api.service. No wholesale tmux kill or duplicate start. API replacement invalidates client sessions; fresh PIN/acquire required.

Existing run arguments to preserve:
```bash
source ./agv_env.sh
source ./logs/mit_web_authority_20261020/install/setup.bash
# In the approved existing MUX pane, after old MUX fully exits:
ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
# In the approved existing Bridge pane, after UART owner fully exits:
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY
# API only, after verified source installation and operator approval:
systemctl restart agv-mobile-api.service
```
Commands above are a runbook, NOT executed. Exact live PIDs must be re-resolved at deployment; none exists now for Bridge/MUX. Source copy must reject any changed pre-task hash and preserve permissions. Do not start two foreground launch commands in one pane.

After deployment: read-only health/ROSready, sole MUX /cmd_vel pub, Bridge sub/UART owner, single API /command/control pub, new STOP ACK, zero/disarmed/noowner, map/scan/EKF/TF continuity. Do NOT grant/ARM to validate software deployment.

Rollback (operator approved, disarmed/zero): stop only newly replaced control owners, restore exactly seven files from backup to corresponding paths after checking candidate SHA, use previous MUX overlay `logs/manual_policy_20261018/teleop_session_150604Z/install/setup.bash` and previous Bridge overlay `logs/manual_policy_20261018/mcu_stop_152537Z/install/setup.bash`, reload API only. No firmware/map/wholeworkspace restore.

Cold-boot launcher still explicitly references previous overlays; it was not edited (out of scope). Until a separate approved launcher binding update, a reboot loads those older Bridge/MUX overlays: WEB scope will fail-closed, not silently remain deployed. Checkpoint records this limitation.
