#!/usr/bin/env bash
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source logs/manual_policy_20261017/source020_20261017T173737Z/install/setup.bash
source logs/manual_policy_20261017/keyboard_adjust_20261017T175829Z/install/setup.bash
exec ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py esp32_port:=/dev/ttyUSB0 publish_odom_tf:=false require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY
