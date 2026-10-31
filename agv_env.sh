#!/usr/bin/env bash

# ===== TOTE AGV ROS2 ENV =====
source /opt/ros/jazzy/setup.bash

export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI=file://$HOME/cyclonedds_wsl.xml
export ROS2CLI_NO_DAEMON=1

[ -f "$HOME/sllidar_ws/install/setup.bash" ] && \
    source "$HOME/sllidar_ws/install/setup.bash"

[ -f "$HOME/robot_ws/install/setup.bash" ] && \
    source "$HOME/robot_ws/install/setup.bash"
