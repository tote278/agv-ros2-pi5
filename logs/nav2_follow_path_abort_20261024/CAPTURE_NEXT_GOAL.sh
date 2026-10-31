#!/usr/bin/env bash
# Read-only recorder. No source/ARM/Goal/STOP commands are issued.
set -euo pipefail
cd /home/nhomtote/robot_ws
source ./agv_env.sh
trace_out="/home/nhomtote/robot_ws/logs/nav2_follow_path_abort_20261024/capture_$(date -u +%Y%m%dT%H%M%SZ)"
if [[ -e "$trace_out" ]]; then
  echo 'Output exists; refusing overwrite.' >&2
  exit 1
fi
ros2 bag record --storage mcap --output "$trace_out" --topics \
  /goal_pose /initialpose /cmd_vel_nav /command/nav2_raw /command/input/nav2 \
  /command/status /cmd_vel /esp32_safety /motor_pwm_left /motor_pwm_right \
  /wheel_rpm_left /wheel_rpm_right /encoder_left_raw /encoder_right_raw \
  /odom /odometry/filtered /tf /tf_static /rosout \
  /navigate_to_pose/_action/status /navigate_to_pose/_action/feedback \
  /follow_path/_action/status /follow_path/_action/feedback
