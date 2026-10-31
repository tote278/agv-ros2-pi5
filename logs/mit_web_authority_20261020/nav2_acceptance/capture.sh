#!/usr/bin/env bash
# Existing rosbag2 only; observer, not a controller.
set -eo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
exec python3 logs/mit_web_authority_20261020/nav2_acceptance/capture_ros.py "$@"
