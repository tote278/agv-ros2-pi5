#!/usr/bin/env bash
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
source /home/nhomtote/robot_ws/logs/manual_policy_20261017/initial_trial_speed005_20261017T161238Z/install/setup.bash
exec ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=/home/nhomtote/.config/totet/command_arbiter.key
