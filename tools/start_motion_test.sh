#!/usr/bin/env bash
# Passive recorder only. This script never publishes /cmd_vel or starts teleop.
set -eo pipefail

if [ "$#" -ne 1 ] || ! [[ "$1" =~ ^[A-Za-z0-9_-]+$ ]]; then
    echo "Usage: $0 TEST_NAME"
    echo "Examples: short_straight | turn_90 | turn_180 | turn_360"
    exit 2
fi

TEST_NAME="$1"
WS="$HOME/robot_ws"
LOG_ROOT="$WS/logs/motion_tests"

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="file://$HOME/cyclonedds_wsl.xml"
export ROS2CLI_NO_DAEMON=1
source "$WS/install/setup.bash"
set -u

TOPICS=(
    /odom /odometry/filtered /imu/data_raw /cmd_vel /tf /tf_static
    /encoder_left_raw /encoder_right_raw
    /wheel_rpm_left /wheel_rpm_right
    /motor_pwm_left /motor_pwm_right /esp32_safety
)
for topic in "${TOPICS[@]}"; do
    if [ -z "$(ros2 topic type "$topic" 2>/dev/null)" ]; then
        echo "[ERROR] Topic type is unavailable: $topic"
        exit 1
    fi
done
if ros2 node list 2>/dev/null | grep -Fqx /rosbag2_recorder; then
    echo "[ERROR] A rosbag2 recorder is already running."
    exit 1
fi

mkdir -p "$LOG_ROOT"
STAMP="$(date -u +%Y%m%d_%H%M%S)"
OUTPUT="$LOG_ROOT/${STAMP}_${TEST_NAME}"
for suffix in $(seq -w 1 99); do
    [ ! -e "$OUTPUT" ] && break
    OUTPUT="$LOG_ROOT/${STAMP}_${TEST_NAME}_$suffix"
done
if [ -e "$OUTPUT" ]; then
    echo "[ERROR] Could not allocate a unique output directory."
    exit 1
fi

echo "======================================"
echo " PASSIVE MOTION TEST RECORDER"
echo " TEST: $TEST_NAME"
echo " OUTPUT: $OUTPUT"
echo " ROBOT MOVEMENT: USER MANUAL ONLY"
echo " CMD_VEL PUBLISHING: NONE"
echo " Stop recording with Ctrl-C after the user reports DONE."
echo "======================================"

exec ros2 bag record --storage mcap --output "$OUTPUT" \
    --custom-data "test_name=$TEST_NAME" \
    --topics "${TOPICS[@]}"
