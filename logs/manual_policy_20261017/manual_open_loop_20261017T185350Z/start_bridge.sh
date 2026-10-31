#!/usr/bin/env bash
# PREPARED ONLY: runtime deployment requires totet approval. No ARM/nonzero.
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source /home/nhomtote/robot_ws/logs/manual_policy_20261017/manual_open_loop_20261017T185350Z/install/setup.bash
exec ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY
