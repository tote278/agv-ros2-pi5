#!/usr/bin/env bash
set -eo pipefail

WS="$HOME/robot_ws"
LIDAR_WS="$HOME/sllidar_ws"
MODE="${1:-raw}"
FILTER_CONFIG="$WS/src/pi_esp32_bridge/config/laser_filter_mapping.yaml"
EKF_CONFIG="$WS/src/pi_esp32_bridge/config/ekf_wheel_test.yaml"
EKF_SHADOW_HELPER="$WS/tools/start_ekf_shadow.sh"
EKF_PROMOTED_HELPER="$WS/tools/start_ekf_promoted.sh"
HEADING_DISPLAY="$WS/tools/rviz_heading_display.py"
MAPPING_PREFLIGHT="$WS/tools/mapping_preflight.sh"
REQUIRE_IMU=false
EKF_PROMOTED=false
BRIDGE_PUBLISH_TF=true

case "$MODE" in
    raw)
        SESSION="agv-map"
        SLAM_PARAMS="$WS/src/pi_esp32_bridge/config/slam_baseline.yaml"
        SCAN_TOPIC="/scan"
        START_FILTER=false
        START_EKF=false
        ;;
    filtered)
        SESSION="agv-map-filtered"
        SLAM_PARAMS="$WS/src/pi_esp32_bridge/config/slam_filtered.yaml"
        SCAN_TOPIC="/scan_filtered"
        START_FILTER=true
        START_EKF=false
        ;;
    tuned)
        SESSION="agv-map-tuned"
        SLAM_PARAMS="$WS/src/pi_esp32_bridge/config/slam_tuned.yaml"
        SCAN_TOPIC="/scan_filtered"
        START_FILTER=true
        START_EKF=false
        ;;
    ekf_test)
        SESSION="agv-map-ekf-test"
        SLAM_PARAMS="$WS/src/pi_esp32_bridge/config/slam_filtered.yaml"
        SCAN_TOPIC="/scan_filtered"
        START_FILTER=true
        START_EKF=true
        ;;
    imu_tuned)
        SESSION="agv-map-imu-tuned"
        SLAM_PARAMS="$WS/src/pi_esp32_bridge/config/slam_tuned.yaml"
        SCAN_TOPIC="/scan_filtered"
        START_FILTER=true
        START_EKF=true
        REQUIRE_IMU=true
        EKF_CONFIG="$WS/src/pi_esp32_bridge/config/ekf_wheel_imu.yaml"
        ;;
    ekf_promoted)
        SESSION="agv-map-ekf"
        SLAM_PARAMS="$WS/src/pi_esp32_bridge/config/slam_tuned.yaml"
        SCAN_TOPIC="/scan_filtered"
        START_FILTER=true
        START_EKF=true
        REQUIRE_IMU=true
        EKF_PROMOTED=true
        BRIDGE_PUBLISH_TF=false
        EKF_CONFIG="$WS/src/pi_esp32_bridge/config/ekf_wheel_imu_promoted.yaml"
        ;;
    *)
        echo "Usage: $0 {raw|filtered|tuned|ekf_test|imu_tuned|ekf_promoted}"
        exit 2
        ;;
esac

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="file://$HOME/cyclonedds_wsl.xml"
export ROS2CLI_NO_DAEMON=1
source "$LIDAR_WS/install/setup.bash"
source "$WS/install/setup.bash"
source "$WS/logs/command_arbiter_20261016/staging/install/setup.bash"
set -u

FULL_ENV="source /opt/ros/jazzy/setup.bash; \
export ROS_DOMAIN_ID=7; \
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp; \
export CYCLONEDDS_URI=file://$HOME/cyclonedds_wsl.xml; \
export ROS2CLI_NO_DAEMON=1; \
source $LIDAR_WS/install/setup.bash; \
source $WS/install/setup.bash; source $WS/logs/command_arbiter_20261016/staging/install/setup.bash"


set -u
[ "$MODE" = ekf_promoted ] || exit 2
tmux has-session -t "$SESSION" || exit 2
if fuser /dev/ttyUSB1 >/dev/null 2>&1; then echo "Lidar port already owned; abort duplicate startup";exit 2;fi
LIDAR_PORT=/dev/ttyUSB1
timeout -k 2s 5s ros2 topic echo /odometry/filtered --once >/dev/null || exit 1
tmux send-keys -t "$SESSION:2" \
"$FULL_ENV; cd $WS; echo '[LIDAR] C1=$LIDAR_PORT'; \
ros2 launch sllidar_ros2 sllidar_c1_launch.py serial_port:=$LIDAR_PORT" C-m
sleep 7
if ! timeout -k 2s 5s ros2 topic echo /scan --once >/dev/null 2>&1; then
    echo "[ERROR] /scan health gate failed. SLAM was NOT started."
    exit 1
fi
echo "[OK] /scan health gate passed."

if [ "$START_FILTER" = true ]; then
    tmux send-keys -t "$SESSION:8" \
    "$FULL_ENV; cd $WS; echo '[FILTER] /scan -> /scan_filtered (light range + speckle)'; \
ros2 run laser_filters scan_to_scan_filter_chain --ros-args \
--params-file $FILTER_CONFIG -r scan:=/scan -r scan_filtered:=/scan_filtered" C-m
    sleep 4
    if ! timeout -k 2s 5s ros2 topic echo "$SCAN_TOPIC" --once >/dev/null 2>&1; then
        echo "[ERROR] Selected scan topic $SCAN_TOPIC health gate failed."
        exit 1
    fi
    echo "[OK] Selected scan topic $SCAN_TOPIC is delivering samples."
fi

tmux send-keys -t "$SESSION:5" \
"$FULL_ENV; cd $WS; echo '[TF] base_link -> laser z=0.15'; \
ros2 run tf2_ros static_transform_publisher \
--x 0 --y 0 --z 0.15 --roll 0 --pitch 0 --yaw 3.141592653589793 \
--frame-id base_link --child-frame-id laser" C-m
sleep 4

TF_CHECK="$(mktemp)"
timeout -k 2s 5s ros2 run tf2_ros tf2_echo odom base_link -r 1 >"$TF_CHECK" 2>&1 || true
if ! grep -q -- '- Translation:' "$TF_CHECK"; then
    echo "[ERROR] TF odom -> base_link health gate failed. SLAM was NOT started."
    rm -f "$TF_CHECK"
    exit 1
fi
timeout -k 2s 5s ros2 run tf2_ros tf2_echo base_link laser -r 1 >"$TF_CHECK" 2>&1 || true
if ! grep -q -- '- Translation: \[0.000, 0.000, 0.150\]' "$TF_CHECK"; then
    echo "[ERROR] TF base_link -> laser z=0.15 health gate failed."
    rm -f "$TF_CHECK"
    exit 1
fi
rm -f "$TF_CHECK"
echo "[OK] TF odom -> base_link -> laser health gate passed."

tmux send-keys -t "$SESSION:7" \
"$FULL_ENV; cd $WS; echo '[CHASSIS] /chassis_outline'; \
python3 $WS/chassis_outline_pub.py" C-m

if [ "$EKF_PROMOTED" = true ]; then
    # Reuse window 7 with a second pane; established window indices stay intact.
    tmux split-window -d -v -t "$SESSION:7" -c "$WS"
    tmux select-pane -t "$SESSION:7.0" -T chassis
    tmux select-pane -t "$SESSION:7.1" -T heading
    tmux send-keys -t "$SESSION:7.1" \
    "$FULL_ENV; cd $WS; echo '[RVIZ HEADING] map -> base_link; no TF published'; \
python3 $HEADING_DISPLAY" C-m
fi

tmux send-keys -t "$SESSION:9" \
"$FULL_ENV; cd $WS; echo '[SLAM] absolute params path'; \
ros2 launch slam_toolbox online_async_launch.py \
use_sim_time:=false slam_params_file:=$SLAM_PARAMS" C-m

SLAM_ACTIVE=false
for _ in $(seq 1 20); do
    if timeout -k 2s 3s ros2 lifecycle get /slam_toolbox 2>/dev/null | grep -q 'active'; then
        SLAM_ACTIVE=true
        break
    fi
    sleep 1
done
if [ "$SLAM_ACTIVE" != true ]; then
    echo "[ERROR] slam_toolbox did not become active. Inspect window 9."
    exit 1
fi

if ! timeout -k 2s 20s ros2 topic echo --no-daemon \
    --qos-profile services_default --qos-depth 1 \
    --qos-reliability reliable --qos-durability transient_local \
    --once /map nav_msgs/msg/OccupancyGrid >/dev/null 2>&1; then
    echo "[ERROR] No OccupancyGrid received from /map within 20 seconds."
    echo "Inspect windows 1 and 9; do not teleop yet."
    exit 1
fi
echo "[OK] slam_toolbox is active and /map delivered an OccupancyGrid."

if [ "$EKF_PROMOTED" = true ]; then
    if ! timeout -k 2s 8s ros2 topic echo /agv_heading_markers --once \
            >/dev/null 2>&1; then
        echo "[ERROR] /agv_heading_markers health gate failed."
        echo "Inspect heading pane in window 7; no TF was modified."
        exit 1
    fi
    echo "[OK] RViz heading/body-axis markers are live."
fi

if [ "$EKF_PROMOTED" = true ]; then
    TF_PUBLISHERS="$(ros2 topic info /tf --verbose 2>/dev/null || true)"
    if printf '%s\n' "$TF_PUBLISHERS" | grep -Fq 'Node name: cmd_vel_usb'; then
        echo "[ERROR] Bridge /tf publisher appeared after SLAM startup. STOP."
        exit 1
    fi
    for expected_tf_node in ekf_filter_node slam_toolbox; do
        if ! printf '%s\n' "$TF_PUBLISHERS" | \
                grep -Fq "Node name: $expected_tf_node"; then
            echo "[ERROR] Missing /tf publisher: $expected_tf_node"
            exit 1
        fi
    done
    echo "[OK] Final TF publishers: EKF odom TF + SLAM map TF; bridge absent."
fi

tmux send-keys -t "$SESSION:4" \
"$FULL_ENV; cd $WS; clear; \
echo 'MAPPING MODE: $MODE | $SCAN_TOPIC | NAV2 OFF | AMCL OFF | SLAM ON'; \
echo 'Stationary health gate passed. No motion command was sent.'; echo; \
ros2 node list | sort; echo; \
ros2 topic list | grep -E '^/(chassis_outline|map|odom|scan|tf|tf_static)$' | sort; \
exec bash" C-m

echo "STATIC_SENSOR_STACK_STARTED; MOTION_NO_GO; no ARM or motion approval"
