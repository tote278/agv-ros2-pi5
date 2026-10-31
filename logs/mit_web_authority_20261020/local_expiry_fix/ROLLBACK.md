# Rollback LOCAL expiry patch — NOT_EXECUTED

Only for proven new regression. Require current MOTOR OFF confirmation per operator-managed power, disarmed/noowner/outputZERO and fresh current STOP/ACK. Do not infer physical power from telemetry. Resolve live process PIDs/PTYs; never reuse PID snapshots.

1. Compare current3files against after_sha.json; if newer changes exist, reconcile before replacing. Backups contain prior manual-source gate/Web010 fix, not an older V2 rollback.
2. Use existing one_stop_handshake.py through soleMUX, freshACK<=5s, no publisher/serial duplicates. Stop ONLY agv-mobile-api.service and Bridge launch in agv-core:1; retain MUX+adapter/EKF/LiDAR/Nav2. Wait child exits/USB0 free; if necessary terminate only resolved old Bridge child after bounded graceful timeout.
3. Restore exactly3files from backup/<relativepath>: mobile_app/backend/agv_mobile_api.py; src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py; start_mapping_tmux.sh. Verify before_sha.json; PythonAST/bashsyntax. Do not restore maps/keys/other source/checkpoints.
4. Existing known-good previous Bridge overlay is logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash. In the existing Bridge pane run (motorOFF/current safety first):
   cd /home/nhomtote/robot_ws; source ./agv_env.sh; source ./logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash; ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY
5. Start only API service. Verify ROSready/corefresh, oneUARTowner, oneMUXcmdvel publisher/Bridge subscriber and oneAPIcommand/control publisher. Obtain current STOP/ACK noowner/ZERO. New context invalidates old receipts; use fresh official terminal capability, never replay/forceARM. No firmware build/flash or hardware procedure.

Rollback reintroduces stale authorization rejection reporting; preserve evidence and use only if this patch itself regresses. No full workspace restore. Old overlay untouched; no build necessary for rollback.
