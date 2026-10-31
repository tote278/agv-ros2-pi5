#!/usr/bin/env bash
set -eo pipefail

WS="/home/nhomtote/robot_ws"
BIND="${AGV_GOAL_BIND:-0.0.0.0}"
PORT="${AGV_GOAL_PORT:-8088}"

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="file://$HOME/cyclonedds_wsl.xml"
export ROS2CLI_NO_DAEMON=1
source "$WS/install/setup.bash"

if [ "$#" -ne 0 ]; then
    echo "Usage: agv-goal-ui" >&2
    echo "The UI always follows the explicit agv-set-map selection." >&2
    exit 2
fi
MAP="$(python3 "$WS/tools/map_selection.py" path)" || exit $?

echo "======================================"
echo " TOTE AGV NAV2 GOAL UI"
echo " URL: http://$(hostname -I | awk '{print $1}'):$PORT"
echo " MAP: $MAP"
echo " GOAL: USER ACTION ONLY"
echo " CANCEL: AVAILABLE"
echo "======================================"

exec python3 "$WS/tools/nav_goal_web.py" \
    --map "$MAP" --bind "$BIND" --port "$PORT"
