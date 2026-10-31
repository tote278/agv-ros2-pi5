#!/usr/bin/env bash
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source logs/ultrasonic_optional_20261016/install/setup.bash
source logs/motion_binding_20261016/install/setup.bash
source logs/manual_policy_20261017/install/setup.bash
exec ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
