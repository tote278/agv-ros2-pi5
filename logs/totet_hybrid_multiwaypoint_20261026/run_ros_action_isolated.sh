#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
# Deliberately no workspace overlay; localhost only, isolated domain, unique Action name.
env -u PYTHONPATH -u CYCLONEDDS_URI -u ROS_DISCOVERY_SERVER ROS_DOMAIN_ID=186 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_STATIC_PEERS='' RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ROS_LOG_DIR=/tmp/totet_mission_isolated_logs timeout 25 bash --noprofile --norc -c 'source /opt/ros/jazzy/setup.bash; /usr/bin/python3 logs/totet_hybrid_multiwaypoint_20261026/staging/tests/ros_action_isolated.py'
