#!/usr/bin/env bash
set -eo pipefail

WS="/home/nhomtote/robot_ws"
LIDAR_WS="/home/nhomtote/sllidar_ws"
EKF_CONFIG="$WS/src/pi_esp32_bridge/config/ekf_wheel_imu.yaml"
GYRO_RELAY="$WS/tools/imu_gyro_base_relay.py"
WAIT_SECONDS="${EKF_INPUT_WAIT_SEC:-120}"
relay_pid=''

cleanup() {
    if [ -n "$relay_pid" ] && kill -0 "$relay_pid" 2>/dev/null; then
        kill "$relay_pid" 2>/dev/null || true
        wait "$relay_pid" 2>/dev/null || true
    fi
}
trap cleanup EXIT

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="file://$HOME/cyclonedds_wsl.xml"
export ROS2CLI_NO_DAEMON=1
source "$LIDAR_WS/install/setup.bash"
source "$WS/install/setup.bash"
set -u

echo "======================================"
echo " EKF SHADOW MODE"
echo " TF OWNER: ORIGINAL ODOM"
echo " publish_tf: false"
echo " ROBOT MOVEMENT: MANUAL ONLY"
echo "======================================"

if [ ! -f "$EKF_CONFIG" ]; then
    echo "[ERROR] Missing EKF config: $EKF_CONFIG" >&2
    exit 1
fi
if [ ! -x "$GYRO_RELAY" ]; then
    echo "[ERROR] Missing executable gyro relay: $GYRO_RELAY" >&2
    exit 1
fi

ekf_already_live() {
    # A local process check avoids stale DDS graph entries after a clean restart.
    if ps -eo args= | awk '$0 ~ /\/robot_localization\/ekf_node/ {found=1} END {exit !found}'; then
        return 0
    fi
    # Also reject a live EKF from another host/process in the same ROS domain.
    if ros2 node list 2>/dev/null | grep -Fqx '/ekf_filter_node' && \
            timeout 5 ros2 topic echo /odometry/filtered --once >/dev/null 2>&1; then
        return 0
    fi
    return 1
}

if ekf_already_live; then
    echo "[ERROR] A live EKF already exists; refusing to start a duplicate." >&2
    exit 2
fi
if ros2 node list 2>/dev/null | grep -Fqx '/imu_gyro_base_relay'; then
    echo "[ERROR] /imu_gyro_base_relay already exists; refusing duplicate." >&2
    exit 2
fi

topic_ready() {
    local topic="$1"
    local expected_type="$2"
    local actual_type

    actual_type="$(ros2 topic type "$topic" 2>/dev/null || true)"
    [ "$actual_type" = "$expected_type" ] || return 1
    timeout 5 ros2 topic echo "$topic" --once >/dev/null 2>&1
}

deadline=$((SECONDS + WAIT_SECONDS))
last_notice=-5
while true; do
    odom_ok=false
    imu_ok=false
    topic_ready /odom nav_msgs/msg/Odometry && odom_ok=true
    topic_ready /imu/data_raw sensor_msgs/msg/Imu && imu_ok=true

    if [ "$odom_ok" = true ] && [ "$imu_ok" = true ]; then
        break
    fi
    if (( SECONDS >= deadline )); then
        echo "[ERROR] EKF input gate timed out after ${WAIT_SECONDS}s." >&2
        echo "        /odom ready: $odom_ok" >&2
        echo "        /imu/data_raw ready: $imu_ok" >&2
        exit 1
    fi
    if (( SECONDS - last_notice >= 5 )); then
        echo "[WAIT] /odom=$odom_ok /imu/data_raw=$imu_ok; waiting for live samples..."
        last_notice=$SECONDS
    fi
    sleep 1
done

if ekf_already_live; then
    echo "[ERROR] A live EKF appeared while waiting; refusing duplicate." >&2
    exit 2
fi

echo "[OK] EKF inputs are live with expected message types."
python3 "$GYRO_RELAY" &
relay_pid=$!

gyro_ready=false
for _ in $(seq 1 20); do
    if [ "$(ros2 topic type /imu/gyro_ekf 2>/dev/null || true)" = \
            'sensor_msgs/msg/Imu' ] && \
            timeout 5 ros2 topic echo /imu/gyro_ekf --once >/dev/null 2>&1; then
        gyro_ready=true
        break
    fi
    if ! kill -0 "$relay_pid" 2>/dev/null; then
        echo "[ERROR] Gyro relay exited before its output became ready." >&2
        exit 1
    fi
    sleep 1
done
if [ "$gyro_ready" != true ]; then
    echo "[ERROR] /imu/gyro_ekf health gate failed." >&2
    exit 1
fi
echo "[OK] /imu/gyro_ekf is live in base_link; accel/orientation unavailable."
echo "[START] robot_localization ekf_node (shadow; no TF publication)"
ros2 run robot_localization ekf_node \
    --ros-args --params-file "$EKF_CONFIG"
