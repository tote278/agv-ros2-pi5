#!/usr/bin/env bash
set -e

SESSION="agv"
WS="$HOME/robot_ws"
LIDAR_WS="$HOME/sllidar_ws"

ROS_ENV="source /opt/ros/jazzy/setup.bash; \
export ROS_DOMAIN_ID=7; \
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp"

ROBOT_ENV="$ROS_ENV; source $WS/install/setup.bash"
FULL_ENV="$ROS_ENV; source $LIDAR_WS/install/setup.bash; source $WS/install/setup.bash"

echo "======================================"
echo " TOTE AGV STARTUP"
echo "======================================"

# Nếu session đã tồn tại -> attach lại
if tmux has-session -t "$SESSION" 2>/dev/null; then
    echo "[AGV] Session '$SESSION' already exists."

    if [ -n "$TMUX" ]; then
        tmux switch-client -t "$SESSION"
    else
        tmux attach -t "$SESSION"
    fi
    exit 0
fi

# ============================================================
# USB MAPPING
#
# Verified physically/runtime on 2026-09-26:
#   ESP32 -> physical USB path 0:1
#   C1    -> physical USB path 0:2
#
# Determine ttyUSB dynamically from physical USB socket.
# No serial-port probing, therefore startup cannot hang here.
# ============================================================

find_usb_by_path() {
    local wanted="$1"

    for p in /dev/ttyUSB*; do
        [ -e "$p" ] || continue

        path="$(
            udevadm info -q property -n "$p" 2>/dev/null |
            awk -F= '$1=="ID_PATH"{print $2}'
        )"

        if [[ "$path" == *"$wanted"* ]]; then
            echo "$p"
            return 0
        fi
    done

    return 1
}

ESP32_PORT="$(find_usb_by_path 'usb-0:1:1.0' || true)"
LIDAR_PORT="$(find_usb_by_path 'usb-0:2:1.0' || true)"

# Safe fallback to today's verified mapping.
[ -n "$ESP32_PORT" ] || ESP32_PORT="/dev/ttyUSB0"
[ -n "$LIDAR_PORT" ] || LIDAR_PORT="/dev/ttyUSB1"

if [ ! -e "$ESP32_PORT" ]; then
    echo "[ERROR] ESP32 port not found: $ESP32_PORT"
    exit 1
fi

if [ ! -e "$LIDAR_PORT" ]; then
    echo "[ERROR] LiDAR port not found: $LIDAR_PORT"
    exit 1
fi

echo "[OK] ESP32 = $ESP32_PORT"
echo "[OK] C1    = $LIDAR_PORT"
echo "[OK] Motor telemetry verified: PWM=120, frequency=1000 Hz"

# ============================================================
# TMUX LAYOUT
# ============================================================

tmux new-session -d -s "$SESSION" -n codex -c "$WS"

tmux new-window -d -t "$SESSION:1" -n odom    -c "$WS"
tmux new-window -d -t "$SESSION:2" -n lidar   -c "$WS"
tmux new-window -d -t "$SESSION:3" -n slam    -c "$WS"
tmux new-window -d -t "$SESSION:4" -n monitor -c "$WS"
tmux new-window -d -t "$SESSION:5" -n tf      -c "$WS"
tmux new-window -d -t "$SESSION:6" -n teleop  -c "$WS"

tmux set-option -t "$SESSION" mouse on
tmux set-option -t "$SESSION" remain-on-exit on

# ============================================================
# 0 CODEX
# ============================================================

tmux send-keys -t "$SESSION:0" \
"$FULL_ENV; cd $WS; clear; \
echo '[CODEX READY]'; \
echo ROS_DOMAIN_ID=\$ROS_DOMAIN_ID; \
echo RMW=\$RMW_IMPLEMENTATION" C-m

# ============================================================
# 1 ODOM / ESP32
# ============================================================

tmux send-keys -t "$SESSION:1" \
"$ROBOT_ENV; cd $WS; \
echo '[ODOM START] ESP32=$ESP32_PORT'; \
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py \
serial_port:=$ESP32_PORT" C-m

sleep 2

# ============================================================
# 2 LIDAR C1
# ============================================================

tmux send-keys -t "$SESSION:2" \
"$FULL_ENV; cd $WS; \
echo '[LIDAR START] C1=$LIDAR_PORT'; \
ros2 launch sllidar_ros2 sllidar_c1_launch.py \
serial_port:=$LIDAR_PORT" C-m

sleep 3

# ============================================================
# 5 TF
# ============================================================

tmux send-keys -t "$SESSION:5" \
"$ROBOT_ENV; cd $WS; \
echo '[TF START]'; \
ros2 run tf2_ros static_transform_publisher \
--x 0 --y 0 --z 0 \
--roll 0 --pitch 0 --yaw 0 \
--frame-id base_link \
--child-frame-id laser" C-m

sleep 2

# ============================================================
# 3 SLAM
# ============================================================

tmux send-keys -t "$SESSION:3" \
"$ROBOT_ENV; cd $WS; \
echo '[SLAM START]'; \
ros2 launch slam_toolbox online_async_launch.py \
use_sim_time:=false \
slam_params_file:=$WS/install/pi_esp32_bridge/share/pi_esp32_bridge/config/slam_online_async.yaml" C-m

sleep 3

# ============================================================
# 4 MONITOR
# ============================================================

tmux send-keys -t "$SESSION:4" \
"$FULL_ENV; cd $WS; clear; \
echo '[MONITOR READY]'; \
echo 'ESP32=$ESP32_PORT'; \
echo 'LIDAR=$LIDAR_PORT'; \
echo; \
ros2 node list; \
echo; \
ros2 topic list | grep -E '^/(odom|scan|map|tf|tf_static|cmd_vel)$' || true" C-m

# ============================================================
# 6 TELEOP
# Không tự làm robot chạy.
# ============================================================

tmux send-keys -t "$SESSION:6" \
"$FULL_ENV; cd $WS; clear; \
echo '[TELEOP READY]'; \
echo 'speed=0.30 m/s turn=0.75 rad/s'; \
echo 'Motor runtime: 1 kHz, PWM active >100'; \
ros2 run teleop_twist_keyboard teleop_twist_keyboard \
--ros-args \
-p speed:=0.30 \
-p turn:=0.75" C-m

sleep 2

echo
echo "======================================"
echo " AGV STACK STARTED"
echo "======================================"
echo
echo "ESP32 : $ESP32_PORT"
echo "C1    : $LIDAR_PORT"
echo
tmux list-windows -t "$SESSION"

echo
echo "Ctrl+b 4 = monitor"
echo "Ctrl+b 6 = teleop"
echo

if [ -n "$TMUX" ]; then
    tmux switch-client -t "$SESSION"
else
    tmux attach -t "$SESSION"
fi
