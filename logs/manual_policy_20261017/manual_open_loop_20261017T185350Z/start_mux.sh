#!/usr/bin/env bash
# PREPARED ONLY: runtime deployment requires totet approval. No ARM/nonzero.
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source /home/nhomtote/robot_ws/logs/manual_policy_20261017/manual_open_loop_20261017T185350Z/install/setup.bash
exec ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
