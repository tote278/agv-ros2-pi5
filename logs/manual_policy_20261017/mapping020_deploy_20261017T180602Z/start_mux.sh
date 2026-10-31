#!/usr/bin/env bash
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source logs/manual_policy_20261017/source020_20261017T173737Z/install/setup.bash
source logs/manual_policy_20261017/keyboard_adjust_20261017T175829Z/install/setup.bash
exec ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
