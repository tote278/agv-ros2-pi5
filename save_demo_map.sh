#!/usr/bin/env bash
set -eo pipefail

WS="$HOME/robot_ws"
MAP_DIR="$WS/maps/demo_home"
MAP_NAME="${1:-home_demo_baseline}"

case "$MAP_NAME" in
    home_demo_baseline|home_demo_raw|home_demo_filtered|home_demo_tuned|home_demo_ekf_test|home_demo_imu_tuned)
        ;;
    *)
        echo "Usage: $0 {home_demo_baseline|home_demo_raw|home_demo_filtered|home_demo_tuned|home_demo_ekf_test|home_demo_imu_tuned}"
        exit 2
        ;;
esac

MAP_BASE="$MAP_DIR/$MAP_NAME"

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
    echo "[ERROR] Refusing to overwrite existing demo map:"
    echo "  $MAP_BASE.yaml"
    echo "  $MAP_BASE.pgm"
    exit 1
fi

TOPIC_INFO="$(timeout 10 ros2 topic info /map 2>&1 || true)"
PUBLISHERS="$(printf '%s\n' "$TOPIC_INFO" | awk '/Publisher count:/ {print $3}')"
if ! [[ "$PUBLISHERS" =~ ^[1-9][0-9]*$ ]]; then
    echo "[ERROR] /map has no publisher. Map was not saved."
    exit 1
fi
echo "[OK] /map publisher count: $PUBLISHERS"

echo "[CHECK] Waiting up to 20 seconds for one transient-local OccupancyGrid..."
if ! timeout 20 ros2 topic echo --no-daemon \
    --qos-profile services_default --qos-depth 1 \
    --qos-reliability reliable --qos-durability transient_local \
    --once /map nav_msgs/msg/OccupancyGrid >/dev/null 2>&1; then
    echo "[ERROR] /map publisher exists but no OccupancyGrid was received."
    echo "Map was not saved."
    exit 1
fi
echo "[OK] Received a valid OccupancyGrid sample."

echo "[SAVE] $MAP_BASE"
timeout 60 ros2 run nav2_map_server map_saver_cli -f "$MAP_BASE"

if [ ! -s "$MAP_BASE.yaml" ] || [ ! -s "$MAP_BASE.pgm" ]; then
    echo "[ERROR] map_saver_cli returned without both non-empty output files."
    exit 1
fi

echo "[OK] Demo map saved without touching totet_nav_map or totet_test_map:"
ls -lh "$MAP_BASE.yaml" "$MAP_BASE.pgm"
