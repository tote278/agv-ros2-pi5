#!/usr/bin/env bash
set -eo pipefail

WS="/home/nhomtote/robot_ws"
MAP_DIR="$WS/maps/final_navigation"
STAMP="$(date -u +%Y%m%d_%H%M%S)"
MAP_BASE="$MAP_DIR/totet_ekf_test_$STAMP"

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="file://$HOME/cyclonedds_wsl.xml"
export ROS2CLI_NO_DAEMON=1
source "$HOME/sllidar_ws/install/setup.bash"
source "$WS/install/setup.bash"
set -u

mkdir -p "$MAP_DIR"

if [ -e "$MAP_BASE.yaml" ] || [ -e "$MAP_BASE.pgm" ]; then
    echo "[ERROR] Refusing to overwrite: $MAP_BASE.{yaml,pgm}" >&2
    exit 1
fi

PUBLISHERS="$(ros2 topic info /map 2>/dev/null | \
    awk '/Publisher count:/ {print $3}')"
if [ "$PUBLISHERS" != 1 ]; then
    echo "[ERROR] Expected exactly one /map publisher; found ${PUBLISHERS:-0}." >&2
    exit 1
fi

echo "[CHECK] Waiting for one valid transient-local OccupancyGrid..."
if ! timeout 20 ros2 topic echo --no-daemon \
        --qos-profile services_default --qos-depth 1 \
        --qos-reliability reliable --qos-durability transient_local \
        --once /map nav_msgs/msg/OccupancyGrid >/dev/null 2>&1; then
    echo "[ERROR] No valid /map OccupancyGrid received; nothing saved." >&2
    exit 1
fi

echo "[SAVE] $MAP_BASE"
timeout 60 ros2 run nav2_map_server map_saver_cli -f "$MAP_BASE"

if [ ! -s "$MAP_BASE.yaml" ] || [ ! -s "$MAP_BASE.pgm" ]; then
    echo "[ERROR] Missing/non-empty YAML or PGM after map_saver_cli." >&2
    exit 1
fi

echo "[OK] EKF test map saved without overwriting an existing map:"
ls -lh "$MAP_BASE.yaml" "$MAP_BASE.pgm"
echo "[ANALYZE] $WS/tools/map_quality_report.py $MAP_BASE.yaml"
