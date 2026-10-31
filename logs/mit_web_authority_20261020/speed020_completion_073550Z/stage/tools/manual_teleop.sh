#!/usr/bin/env bash
set -eo pipefail
source /home/nhomtote/robot_ws/agv_env.sh
exec python3 /home/nhomtote/robot_ws/tools/safe_keyboard_teleop.py "$@"
