#!/usr/bin/env bash
set -eo pipefail

WS="$HOME/robot_ws"
SESSION="agv-ekf-test"
CONFIG="$WS/src/pi_esp32_bridge/config/ekf_wheel_imu.yaml"

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="file://$HOME/cyclonedds_wsl.xml"
export ROS2CLI_NO_DAEMON=1
source "$WS/install/setup.bash"
set -u

echo "======================================"
echo " EKF SHADOW MODE"
echo " INPUTS: /odom vx + /imu/data_raw wz"
echo " OUTPUT: /odometry/filtered"
echo " TF OWNER: ORIGINAL ODOM"
echo " publish_tf: false"
echo " ROBOT MOVEMENT: MANUAL ONLY"
echo "======================================"

for topic in /odom /imu/data_raw; do
    if ! timeout 5 ros2 topic echo "$topic" --once >/dev/null 2>&1; then
        echo "[ERROR] Required topic has no sample: $topic"
        exit 1
    fi
done

if tmux has-session -t "=$SESSION" 2>/dev/null; then
    echo "[OK] Session already exists; no duplicate EKF started."
    tmux list-windows -t "$SESSION"
    exit 0
fi

tmux new-session -d -s "$SESSION" -n ekf_shadow -c "$WS"
tmux set-option -t "$SESSION" remain-on-exit on
tmux send-keys -t "$SESSION:0" \
"source /opt/ros/jazzy/setup.bash; export ROS_DOMAIN_ID=7; export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp; export CYCLONEDDS_URI=file://$HOME/cyclonedds_wsl.xml; export ROS2CLI_NO_DAEMON=1; source $WS/install/setup.bash; ros2 run robot_localization ekf_node --ros-args --params-file $CONFIG" C-m
sleep 4
if ! timeout 5 ros2 topic echo /odometry/filtered --once >/dev/null 2>&1; then
    echo "[ERROR] EKF started but /odometry/filtered has no sample."
    tmux kill-session -t "=$SESSION"
    exit 1
fi
echo "[OK] /odometry/filtered is active; no TF ownership changed."
