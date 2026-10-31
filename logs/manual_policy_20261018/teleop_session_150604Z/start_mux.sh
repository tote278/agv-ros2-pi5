#!/usr/bin/env bash
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source /home/nhomtote/robot_ws/logs/manual_policy_20261018/teleop_session_150604Z/install/setup.bash
exec ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
