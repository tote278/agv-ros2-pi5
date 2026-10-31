#!/usr/bin/env bash
set +u

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
source "$HOME/robot_ws/install/setup.bash"

deactivate_if_active() {
    local node="$1"

    if ! ros2 node list 2>/dev/null | grep -qx "$node"; then
        return 0
    fi

    local state
    state="$(timeout 3 ros2 lifecycle get "$node" 2>/dev/null | awk 'NR==1 {print $1}')"

    if [ "$state" = "active" ]; then
        echo "[STOP] deactivating $node"
        ros2 lifecycle set "$node" deactivate || true
    else
        echo "[OK] $node state=$state"
    fi
}

echo "======================================"
echo " TOTE AGV STOP"
echo "======================================"

# Ngăn Nav2 tiếp tục phát lệnh mới
deactivate_if_active /bt_navigator
deactivate_if_active /controller_server
deactivate_if_active /velocity_smoother
deactivate_if_active /behavior_server

echo "[STOP] Sending repeated zero velocity..."

timeout 2 ros2 topic pub -r 20 \
    /cmd_vel \
    geometry_msgs/msg/Twist \
    "{linear: {x: 0.0, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" \
    >/dev/null 2>&1 || true

# Nếu hệ thống có output smoothed thì ép nó về 0 luôn.
if ros2 topic list 2>/dev/null | grep -qx '/cmd_vel_smoothed'; then
    timeout 2 ros2 topic pub -r 20 \
        /cmd_vel_smoothed \
        geometry_msgs/msg/Twist \
        "{linear: {x: 0.0, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}" \
        >/dev/null 2>&1 || true
fi

echo "[STOPPED] Navigation command output disabled."
