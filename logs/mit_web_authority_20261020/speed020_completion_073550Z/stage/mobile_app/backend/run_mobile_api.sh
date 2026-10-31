#!/usr/bin/env bash
set -eo pipefail

source /opt/ros/jazzy/setup.bash
[ -f /home/nhomtote/robot_ws/install/setup.bash ] && \
    source /home/nhomtote/robot_ws/install/setup.bash

exec /home/nhomtote/robot_ws/mobile_app/.venv/bin/python \
    /home/nhomtote/robot_ws/mobile_app/backend/agv_mobile_api.py \
    --host 0.0.0.0 --port 8765
