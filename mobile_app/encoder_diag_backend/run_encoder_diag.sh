#!/usr/bin/env bash
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
export ROS_AUTOMATIC_DISCOVERY_RANGE=SYSTEM_DEFAULT
exec mobile_app/.venv/bin/python -m mobile_app.encoder_diag_backend.server --host 0.0.0.0 --port 8770
