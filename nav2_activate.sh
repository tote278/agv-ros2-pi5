#!/usr/bin/env bash
# ROS setup scripts legitimately read optional unset variables. Keep lifecycle
# failures visible without enabling nounset before sourcing the ROS environment.
set -o pipefail

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
source "$HOME/sllidar_ws/install/setup.bash"
source "$HOME/robot_ws/install/setup.bash"

get_state() {
    timeout 3 ros2 lifecycle get "$1" 2>/dev/null | awk 'NR==1 {print $1}'
}

wait_node() {
    local node="$1"

    for _ in $(seq 1 30); do
        if ros2 node list 2>/dev/null | grep -qx "$node"; then
            return 0
        fi
        sleep 1
    done

    echo "[ERROR] Không thấy node $node"
    return 1
}

ensure_active() {
    local node="$1"

    wait_node "$node" || return 1

    local state
    state="$(get_state "$node")"

    case "$state" in
        active)
            echo "[OK] $node already active"
            ;;

        inactive)
            echo "[ACTIVATE] $node"
            ros2 lifecycle set "$node" activate
            ;;

        unconfigured)
            echo "[CONFIGURE] $node"
            ros2 lifecycle set "$node" configure || return 1
            sleep 1

            echo "[ACTIVATE] $node"
            ros2 lifecycle set "$node" activate
            ;;

        *)
            echo "[WARN] $node state='$state'"
            return 1
            ;;
    esac
}

echo "======================================"
echo " TOTE NAV2 LIFECYCLE"
echo "======================================"

# Localization trước
ensure_active /map_server
ensure_active /amcl

echo
echo "[WAITING] Use RViz 2D Pose Estimate at the robot's real pose."
echo "Navigation lifecycle activation will continue only after map -> base_link exists."
while true; do
    transform_output="$(
        timeout 8 stdbuf -oL -eL ros2 run tf2_ros tf2_echo map base_link 2>/dev/null || true
    )"
    if grep -qE '^[[:space:]]*-[[:space:]]*Translation:' <<<"$transform_output"; then
        break
    fi
    sleep 1
done

echo "[OK] AMCL localization TF exists; activating navigation servers."

# Navigation stack, only after localization exists.
ensure_active /planner_server
ensure_active /controller_server
ensure_active /smoother_server
ensure_active /behavior_server
ensure_active /velocity_smoother
ensure_active /bt_navigator

echo
echo "===== FINAL STATES ====="

for node in \
    /map_server \
    /amcl \
    /planner_server \
    /controller_server \
    /smoother_server \
    /behavior_server \
    /velocity_smoother \
    /bt_navigator
do
    printf "%-22s " "$node"
    timeout 3 ros2 lifecycle get "$node" 2>/dev/null || echo "UNKNOWN"
done

echo
echo "[READY] Nav2 lifecycle setup complete."
echo "[NOTE] Robot vẫn chưa chạy cho tới khi có goal."
