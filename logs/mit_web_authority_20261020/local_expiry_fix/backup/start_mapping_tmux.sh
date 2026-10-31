#!/usr/bin/env bash
set -eo pipefail

WS="$HOME/robot_ws"
LIDAR_WS="$HOME/sllidar_ws"
# Frozen V3.2 deployment: refuse legacy fallback after reboot.
MUX_OVERLAY="$WS/logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash"
BRIDGE_OVERLAY="$WS/logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash"
MUX_KEY="$HOME/.config/totet/command_arbiter.key"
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
for overlay in "$BRIDGE_OVERLAY" "$MUX_OVERLAY"; do
    if [ ! -f "$overlay" ]; then
        echo "[ERROR] Deployed overlay missing: $overlay; refusing legacy fallback." >&2
        exit 1
    fi
    source "$overlay"
done
set -u

FULL_ENV="source /opt/ros/jazzy/setup.bash; \
export ROS_DOMAIN_ID=7; \
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp; \
export CYCLONEDDS_URI=file://$HOME/cyclonedds_wsl.xml; \
export ROS2CLI_NO_DAEMON=1; \
source $LIDAR_WS/install/setup.bash; \
source $WS/install/setup.bash; \
source $BRIDGE_OVERLAY; source $MUX_OVERLAY"

echo "======================================"
echo " MAPPING MODE"
echo " MODE: $MODE"
echo " SCAN TOPIC: $SCAN_TOPIC"
if [ "$EKF_PROMOTED" = true ]; then
    echo " ODOM TOPIC: bridge /odom"
    echo " ODOM TF OWNER: EKF ONLY"
else
    echo " ODOM SOURCE: bridge /odom + bridge TF"
fi
echo " SLAM CONFIG: $SLAM_PARAMS"
echo " NAV2 OFF"
echo " AMCL OFF"
echo " SLAM ON"
if [ "$START_EKF" = true ]; then
    if [ "$EKF_PROMOTED" = true ]; then
        echo " EKF: PROMOTED TEST (publish_tf=true)"
        echo " BRIDGE TF: OFF (publish_odom_tf=false)"
        echo " TF OWNER: EKF ONLY"
    else
        echo " EKF: SHADOW ONLY (publish_tf=false)"
        echo " TF OWNER: ORIGINAL ODOM"
    fi
fi
if [ "$REQUIRE_IMU" = true ]; then
    echo " BNO055: ON"
    echo " IMU ROS: /imu/data_raw"
fi
echo " ROBOT MOVEMENT: MANUAL ONLY"
echo "======================================"

tmux_session_exists_exactly() {
    tmux list-sessions -F '#{session_name}' 2>/dev/null | grep -Fqx -- "$1"
}

if tmux_session_exists_exactly "$SESSION"; then
    echo "[OK] Session '$SESSION' already exists; no duplicate nodes started."
    if [ "$EKF_PROMOTED" = true ]; then
        echo "[CHECK] Running passive EKF mapping preflight on existing session."
        if ! "$MAPPING_PREFLIGHT"; then
            echo "[ERROR] Mapping preflight failed. Do not teleop or map."
            exit 1
        fi
    fi
    [ "${AGV_NO_ATTACH:-0}" = 1 ] && exit 0
    if [ -n "${TMUX:-}" ]; then
        tmux switch-client -t "$SESSION"
    else
        tmux attach -t "$SESSION"
    fi
    exit 0
fi

for conflicting in agv agv-nav agv-map agv-map-filtered agv-map-tuned agv-map-ekf-test agv-map-imu-tuned agv-map-ekf agv-ekf-test; do
    [ "$conflicting" = "$SESSION" ] && continue
    if tmux_session_exists_exactly "$conflicting"; then
        echo "[ERROR] Conflicting session '$conflicting' exists."
        echo "Stop that stack cleanly before starting mapping mode."
        exit 2
    fi
done

if [ ! -f "$SLAM_PARAMS" ]; then
    echo "[ERROR] Missing SLAM params: $SLAM_PARAMS"
    exit 1
fi
if [ "$START_FILTER" = true ] && [ ! -f "$FILTER_CONFIG" ]; then
    echo "[ERROR] Missing laser filter config: $FILTER_CONFIG"
    exit 1
fi
if [ "$START_EKF" = true ] && [ ! -f "$EKF_CONFIG" ]; then
    echo "[ERROR] Missing EKF test config: $EKF_CONFIG"
    exit 1
fi
if [ "$REQUIRE_IMU" = true ] && [ "$EKF_PROMOTED" = false ] && \
        [ ! -x "$EKF_SHADOW_HELPER" ]; then
    echo "[ERROR] Missing executable EKF shadow helper: $EKF_SHADOW_HELPER"
    exit 1
fi
if [ "$EKF_PROMOTED" = true ] && [ ! -x "$EKF_PROMOTED_HELPER" ]; then
    echo "[ERROR] Missing executable EKF promoted helper: $EKF_PROMOTED_HELPER"
    exit 1
fi
if [ "$EKF_PROMOTED" = true ] && [ ! -x "$HEADING_DISPLAY" ]; then
    echo "[ERROR] Missing executable RViz heading display: $HEADING_DISPLAY"
    exit 1
fi
if [ "$EKF_PROMOTED" = true ] && [ ! -x "$MAPPING_PREFLIGHT" ]; then
    echo "[ERROR] Missing executable mapping preflight: $MAPPING_PREFLIGHT"
    exit 1
fi

find_usb_by_path() {
    local wanted="$1"
    local device
    local path

    for device in /dev/ttyUSB*; do
        [ -e "$device" ] || continue
        path="$(
            udevadm info -q property -n "$device" 2>/dev/null |
            awk -F= '$1=="ID_PATH"{print $2}'
        )"
        if [[ "$path" == *"$wanted"* ]]; then
            echo "$device"
            return 0
        fi
    done
    return 1
}

ESP32_PORT="$(find_usb_by_path 'usb-0:1:1.0' || true)"
LIDAR_PORT="$(find_usb_by_path 'usb-0:2:1.0' || true)"

if [ -z "$ESP32_PORT" ] || [ ! -e "$ESP32_PORT" ]; then
    echo "[ERROR] ESP32 not found at physical USB path usb-0:1:1.0"
    exit 1
fi
if [ -z "$LIDAR_PORT" ] || [ ! -e "$LIDAR_PORT" ]; then
    echo "[ERROR] C1 not found at physical USB path usb-0:2:1.0"
    exit 1
fi

echo "[OK] ESP32: $ESP32_PORT"
echo "[OK] C1:    $LIDAR_PORT"
echo "[OK] SLAM:  $SLAM_PARAMS"
echo "[OK] Scan:  $SCAN_TOPIC"

# Cold startup must not replace an existing command or USB owner.
if tmux_session_exists_exactly agv-command || \
   pgrep -f '/lib/(pi_esp32_bridge/cmd_vel_usb|totet_command_arbiter/(command_arbiter|nav2_command_input))' >/dev/null || \
   fuser "$ESP32_PORT" "$LIDAR_PORT" >/dev/null 2>&1; then
    echo '[ERROR] Existing command session/process or USB owner; refusing duplicate cold start.' >&2
    exit 1
fi
if ros2 topic info /cmd_vel 2>/dev/null | grep -Eq 'Publisher count: [1-9]'; then
    echo '[ERROR] Existing /cmd_vel publisher; refusing duplicate MUX.' >&2
    exit 1
fi
if [ ! -r "$MUX_KEY" ]; then
    echo '[ERROR] Existing private MUX key unavailable; refusing startup.' >&2
    exit 1
fi
tmux new-session -d -s agv-command -n mux -c "$WS"
tmux send-keys -t agv-command:0 \
"$FULL_ENV; cd $WS; ros2 launch totet_command_arbiter command_arbiter.launch.py operator_key_path:=$MUX_KEY" C-m
MUX_READY=false
for _ in $(seq 1 15); do
    mux_graph="$(ros2 topic info /cmd_vel --verbose 2>/dev/null || true)"
    if grep -Fq 'Publisher count: 1' <<<"$mux_graph" && \
       grep -Fq 'Node name: totet_command_arbiter' <<<"$mux_graph"; then
        MUX_READY=true
        break
    fi
    sleep 1
done
if [ "$MUX_READY" != true ]; then
    echo '[ERROR] Sole MUX publisher not ready; Bridge was not started.' >&2
    exit 1
fi
echo '[OK] Deployed V2 MUX + adapter started; no source selected or ARM requested.'

tmux new-session -d -s "$SESSION" -n shell -c "$WS"
tmux new-window -d -t "$SESSION:1" -n odom -c "$WS"
tmux new-window -d -t "$SESSION:2" -n lidar -c "$WS"
tmux new-window -d -t "$SESSION:3" -n nav2 -c "$WS"
tmux new-window -d -t "$SESSION:4" -n monitor -c "$WS"
tmux new-window -d -t "$SESSION:5" -n tf -c "$WS"
tmux new-window -d -t "$SESSION:6" -n safety -c "$WS"
tmux new-window -d -t "$SESSION:7" -n chassis -c "$WS"
tmux new-window -d -t "$SESSION:8" -n filter -c "$WS"
tmux new-window -d -t "$SESSION:9" -n slam_demo -c "$WS"
tmux new-window -d -t "$SESSION:10" -n teleop -c "$WS"
if [ "$START_EKF" = true ]; then
    tmux new-window -d -t "$SESSION:11" -n ekf_test -c "$WS"
fi
tmux set-option -t "$SESSION" mouse on
tmux set-option -t "$SESSION" remain-on-exit on

# Start the IMU EKF sidecar immediately so it survives later startup health-gate
# failures. The helper waits for live /odom and /imu/data_raw before exec'ing EKF.
if [ "$REQUIRE_IMU" = true ]; then
    if [ "$EKF_PROMOTED" = true ]; then
        tmux send-keys -t "$SESSION:11" \
        "cd $WS; $EKF_PROMOTED_HELPER" C-m
    else
        tmux send-keys -t "$SESSION:11" \
        "cd $WS; $EKF_SHADOW_HELPER" C-m
    fi
fi

tmux send-keys -t "$SESSION:0" \
"$FULL_ENV; cd $WS; clear; \
echo 'MAPPING MODE: $MODE'; echo 'SCAN TOPIC: $SCAN_TOPIC'; \
echo 'BRIDGE /odom: ON'; echo 'BRIDGE publish_odom_tf: $BRIDGE_PUBLISH_TF'; \
echo 'ODOM TF OWNER: $([ "$EKF_PROMOTED" = true ] && echo EKF || echo ORIGINAL_BRIDGE)'; \
echo 'SLAM CONFIG: $SLAM_PARAMS'; \
echo 'NAV2 OFF'; echo 'AMCL OFF'; echo 'SLAM ON'" C-m

tmux send-keys -t "$SESSION:3" \
"$FULL_ENV; cd $WS; clear; echo '[NAV2 OFF - MAPPING MODE]'; exec bash" C-m
tmux send-keys -t "$SESSION:6" \
"$FULL_ENV; cd $WS; clear; echo '[SAFETY SHELL - ROBOT STARTS STOPPED]'; exec bash" C-m
if [ "$START_FILTER" = false ]; then
    tmux send-keys -t "$SESSION:8" \
    "$FULL_ENV; cd $WS; clear; echo '[FILTER OFF - RAW /scan]'; exec bash" C-m
fi
tmux send-keys -t "$SESSION:10" \
"$FULL_ENV; cd $WS; clear; \
echo '[MANUAL TELEOP SHELL - NOT STARTED AUTOMATICALLY]'; \
echo 'After the stationary gate passes, the USER may run:'; \
echo 'bash ~/robot_ws/tools/manual_teleop.sh'; \
exec bash" C-m

start_odom() {
    tmux send-keys -t "$SESSION:1" \
    "$FULL_ENV; cd $WS; echo '[ODOM] ESP32=$ESP32_PORT'; \
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py \
esp32_port:=$ESP32_PORT publish_odom_tf:=$BRIDGE_PUBLISH_TF \
require_command_arbiter:=true ultrasonic_role:=OPTIONAL_TELEMETRY" C-m
}

odom_healthy() {
    timeout 5 ros2 topic echo /odom --once >/dev/null 2>&1
}

wait_for_odom() {
    local deadline=$((SECONDS + 30))
    while (( SECONDS < deadline )); do
        odom_healthy && return 0
        sleep 1
    done
    return 1
}

start_odom
if ! wait_for_odom; then
    echo "[WARN] No /odom sample after first bridge start; restarting bridge once."
    tmux send-keys -t "$SESSION:1" C-c
    # Let launch/source and the USB serial device settle before reopening.
    sleep 6
    start_odom
fi
if ! wait_for_odom; then
    echo "[ERROR] /odom health gate failed after one clean bridge restart."
    echo "SLAM was NOT started. Inspect window 1 for serial/R1 telemetry errors."
    exit 1
fi
echo "[OK] /odom health gate passed before SLAM."

if [ "$REQUIRE_IMU" = true ]; then
    if ! timeout 5 ros2 topic echo /imu/data_raw --once >/dev/null 2>&1; then
        echo "[ERROR] /imu/data_raw health gate failed. SLAM was NOT started."
        exit 1
    fi
    echo "[OK] /imu/data_raw health gate passed."
fi

if [ "$START_EKF" = true ]; then
    if [ "$REQUIRE_IMU" = false ]; then
        tmux send-keys -t "$SESSION:11" \
        "$FULL_ENV; cd $WS; echo '[EKF SHADOW ONLY] publish_tf=false; SLAM still uses bridge TF'; \
ros2 run robot_localization ekf_node --ros-args --params-file $EKF_CONFIG" C-m
    fi
    EKF_HEALTHY=false
    for _ in $(seq 1 20); do
        if timeout 3 ros2 topic echo /odometry/filtered --once >/dev/null 2>&1; then
            EKF_HEALTHY=true
            break
        fi
        sleep 1
    done
    if [ "$EKF_HEALTHY" != true ]; then
        echo "[ERROR] EKF test output /odometry/filtered health gate failed."
        echo "Inspect window 11 for the bounded input-gate error."
        exit 1
    fi
    if [ "$EKF_PROMOTED" = true ]; then
        if ! ros2 param get /cmd_vel_usb publish_odom_tf 2>/dev/null | \
                grep -Fq 'False'; then
            echo "[ERROR] Bridge publish_odom_tf is not false. STOP before SLAM."
            exit 1
        fi
        if ! ros2 param get /ekf_filter_node publish_tf 2>/dev/null | \
                grep -Fq 'True'; then
            echo "[ERROR] EKF publish_tf is not true. STOP before SLAM."
            exit 1
        fi
        TF_PUBLISHERS="$(ros2 topic info /tf --verbose 2>/dev/null || true)"
        if printf '%s\n' "$TF_PUBLISHERS" | grep -Fq 'Node name: cmd_vel_usb'; then
            echo "[ERROR] Bridge still has a /tf publisher. Duplicate risk; STOP."
            exit 1
        fi
        if ! printf '%s\n' "$TF_PUBLISHERS" | grep -Fq 'Node name: ekf_filter_node'; then
            echo "[ERROR] EKF /tf publisher not found. STOP before SLAM."
            exit 1
        fi
        echo "[OK] TF ownership gate: bridge OFF, EKF ON, no duplicate."
    else
        echo "[OK] EKF sidecar output exists; it does not publish TF."
    fi
fi

tmux send-keys -t "$SESSION:2" \
"$FULL_ENV; cd $WS; echo '[LIDAR] C1=$LIDAR_PORT'; \
ros2 launch sllidar_ros2 sllidar_c1_launch.py serial_port:=$LIDAR_PORT" C-m
sleep 7
if ! timeout 5 ros2 topic echo /scan --once >/dev/null 2>&1; then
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
    if ! timeout 5 ros2 topic echo "$SCAN_TOPIC" --once >/dev/null 2>&1; then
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
timeout 5 ros2 run tf2_ros tf2_echo odom base_link -r 1 >"$TF_CHECK" 2>&1 || true
if ! grep -q -- '- Translation:' "$TF_CHECK"; then
    echo "[ERROR] TF odom -> base_link health gate failed. SLAM was NOT started."
    rm -f "$TF_CHECK"
    exit 1
fi
timeout 5 ros2 run tf2_ros tf2_echo base_link laser -r 1 >"$TF_CHECK" 2>&1 || true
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
    if timeout 3 ros2 lifecycle get /slam_toolbox 2>/dev/null | grep -q 'active'; then
        SLAM_ACTIVE=true
        break
    fi
    sleep 1
done
if [ "$SLAM_ACTIVE" != true ]; then
    echo "[ERROR] slam_toolbox did not become active. Inspect window 9."
    exit 1
fi

if ! timeout 20 ros2 topic echo --no-daemon \
    --qos-profile services_default --qos-depth 1 \
    --qos-reliability reliable --qos-durability transient_local \
    --once /map nav_msgs/msg/OccupancyGrid >/dev/null 2>&1; then
    echo "[ERROR] No OccupancyGrid received from /map within 20 seconds."
    echo "Inspect windows 1 and 9; do not teleop yet."
    exit 1
fi
echo "[OK] slam_toolbox is active and /map delivered an OccupancyGrid."

if [ "$EKF_PROMOTED" = true ]; then
    if ! timeout 8 ros2 topic echo /agv_heading_markers --once \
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

if [ "$EKF_PROMOTED" = true ]; then
    echo "[CHECK] Running final passive EKF mapping preflight."
    if ! "$MAPPING_PREFLIGHT"; then
        echo "[ERROR] Mapping preflight failed. Do not teleop or map."
        echo "Fix the reported physical/runtime condition, then run agv-preflight."
        exit 1
    fi
fi

echo
echo "[READY] Mapping stack is healthy and robot has not been moved."
echo "The user may now start conservative teleop manually in window 10."
tmux list-windows -t "$SESSION"

[ "${AGV_NO_ATTACH:-0}" = 1 ] && exit 0

if [ -n "${TMUX:-}" ]; then
    tmux switch-client -t "$SESSION"
else
    tmux attach -t "$SESSION"
fi
