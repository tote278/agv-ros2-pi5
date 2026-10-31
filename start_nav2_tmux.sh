#!/usr/bin/env bash
set -euo pipefail

WS="$HOME/robot_ws"
LIDAR_WS="$HOME/sllidar_ws"
MAP_TOOL="$WS/tools/map_selection.py"
SESSION="agv-nav"
MAP_SOURCE="SELECTED FINAL MAP"
UART_ONLY=0

# V3.2: reuse the running EKF/LiDAR/Bridge/MUX core, never reopen its USB ports.
if [ "$#" -eq 0 ] && { tmux has-session -t agv-map-ekf 2>/dev/null || tmux has-session -t agv-core 2>/dev/null; }; then
    set -- --reuse-core "$(python3 "$MAP_TOOL" path)"
fi
if [ "${1:-}" = "--reuse-core" ]; then
    [ "$#" -eq 2 ] || { echo 'Usage: agv-nav --reuse-core /absolute/map.yaml'; exit 2; }
    MAP="$(realpath -e -- "$2")"
    python3 "$MAP_TOOL" validate "$MAP" >/dev/null
    tmux has-session -t agv-nav 2>/dev/null && { echo '[REFUSED] agv-nav already exists; inspect its owner'; exit 2; }
    set +u
    source "$WS/agv_env.sh"
    source "$WS/logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash"
    set -u
    python3 - <<'CHECK'
import json,urllib.request
s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3));c=s['control'];m=c['command_mux']
assert s['ros_ready'] and c['armed'] is False and c.get('source_owner') is None
assert m['available'] and m['armed'] is False and m['last_output']==[0.,0.] and not m['graph_errors']
assert all(m.get(k) is None for k in ('active_source','requested_source','lease_id'))
assert s['robot_safety']['fresh'] and s['robot_safety']['status']['core_telemetry_fresh']
CHECK
    # Explicit STOP through the existing MUX, checked once with no authority grant.
    python3 "$WS/logs/mapping_static_20261020/one_stop_handshake.py" > "$WS/logs/mit_web_authority_20261020/nav2_completion/transition_stop.json"
    python3 - <<'CHECK'
import json,time
r=json.load(open('/home/nhomtote/robot_ws/logs/mapping_static_20261020/one_stop_result.json'))
assert r['result']=='STOP_HANDSHAKE_PASS' and time.monotonic()-r['after']['stop_transaction']['last_stop_ack_mono']<=5
CHECK
    if tmux has-session -t agv-map-ekf 2>/dev/null; then
        tmux send-keys -t agv-map-ekf:9 C-c
        for _ in $(seq 1 30); do
            pgrep -f '/lib/slam_toolbox/async_slam_toolbox_node' >/dev/null || break
            sleep .2
        done
        pgrep -f '/lib/slam_toolbox/async_slam_toolbox_node' >/dev/null && { echo '[REFUSED] SLAM owner still active'; exit 2; }
        tmux rename-session -t agv-map-ekf agv-core
    fi
    tmux has-session -t agv-core
    python3 "$MAP_TOOL" select "$MAP" >/dev/null
    tmux new-session -d -s agv-nav -n shell -c "$WS"
    tmux new-window -d -t agv-nav:3 -n nav2 -c "$WS"
    tmux new-window -d -t agv-nav:4 -n lifecycle -c "$WS"
    NAV_ENV="source $WS/agv_env.sh; source $WS/logs/mit_web_authority_20261020/speed020_completion_073550Z/install/setup.bash"
    tmux send-keys -t agv-nav:3 "$NAV_ENV; ros2 launch $WS/src/pi_esp32_bridge/launch/nav2_conservative.launch.py map:=$MAP use_sim_time:=false params_file:=$WS/src/pi_esp32_bridge/config/nav2_conservative.yaml command_output:=/command/nav2_raw" C-m
    tmux send-keys -t agv-nav:4 "$NAV_ENV; bash $WS/nav2_activate.sh" C-m
    echo '[STATIC NAVIGATION] Existing core kept; SLAM stopped. AMCL requires operator actual initial pose. No ARM/Goal.'
    [ "${AGV_NO_ATTACH:-0}" = 1 ] && exit 0
    tmux attach -t agv-nav
    exit 0
fi
if [ "$#" -eq 0 ] && ! tmux has-session -t agv-nav 2>/dev/null; then
    echo '[REFUSED] V3 requires existing core. Start agv-map-ekf statically with MOTOR OFF, then agv-nav --reuse-core MAP.yaml.'
    exit 2
fi

if [ "$#" -eq 1 ] && [ "$1" = "--uart-check" ]; then
    # Same startup path, stop before LiDAR/TF/AMCL/Nav2 for passive diagnostics.
    UART_ONLY=1
    SESSION="agv-uart-check"
    MAP=""
    MAP_SOURCE="UART ONLY — NO MAP/INITIAL POSE/GOAL"
elif [ "$#" -eq 0 ]; then
    if ! MAP="$(python3 "$MAP_TOOL" path)"; then
        echo
        echo "[REFUSED] agv-nav requires an explicitly selected final map."
        echo "Select one only after accepting its quality:"
        echo "  agv-set-map /absolute/path/to/map.yaml"
        exit 3
    fi
elif [ "$#" -eq 2 ] && [ "$1" = "--test-map" ]; then
    SESSION="agv-nav-test"
    MAP="$(realpath -e -- "$2")"
    python3 "$MAP_TOOL" validate "$MAP" >/dev/null
    MAP_SOURCE="PASSIVE TEST MAP (NOT SELECTED AS FINAL)"
else
    echo "Usage: agv-nav" >&2
    echo "Passive software validation only: $0 --test-map MAP.yaml" >&2
    echo "UART/odom/IMU only, no LiDAR/Nav2: $0 --uart-check" >&2
    exit 2
fi

ROS_ENV="source /opt/ros/jazzy/setup.bash; \
export ROS_DOMAIN_ID=7; \
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp; \
export ROS_AUTOMATIC_DISCOVERY_RANGE=SYSTEM_DEFAULT; \
export CYCLONEDDS_URI=file://$HOME/cyclonedds_wsl.xml; \
export ROS2CLI_NO_DAEMON=1"

ROBOT_ENV="$ROS_ENV; source $WS/install/setup.bash"
FULL_ENV="$ROS_ENV; source $LIDAR_WS/install/setup.bash; source $WS/install/setup.bash"

wait_topic_sample() {
    local topic="$1"
    local attempts="${2:-2}"
    for _ in $(seq 1 "$attempts"); do
        # Give DDS discovery and a possible stale USB receive backlog enough
        # time in one subscriber process; repeated two-second processes can
        # continually restart discovery before the first sample arrives.
        if timeout 12 bash -lc "$ROBOT_ENV; ros2 topic echo '$topic' --once >/dev/null 2>&1"; then
            echo "[OK] $topic is live"
            return 0
        fi
    done
    echo "[ERROR] Timed out waiting for $topic"
    return 1
}

abort_startup() {
    local reason="$1"
    mkdir -p "$WS/logs/nav_startup"
    local stamp
    stamp="$(date -u +%Y%m%d_%H%M%S)"
    tmux capture-pane -p -S -200 -t "$SESSION:1" \
        >"$WS/logs/nav_startup/${stamp}_odom_failure.txt" 2>/dev/null || true
    tmux kill-session -t "$SESSION" 2>/dev/null || true
    echo "[REFUSED] Navigation startup stopped: $reason"
    echo "No initial pose, goal, or motion command was sent."
    exit 4
}

echo "======================================"
echo " TOTE AGV NAVIGATION STARTUP"
echo "======================================"

# Nếu navigation session đã chạy thì chỉ vào lại.
if tmux has-session -t "$SESSION" 2>/dev/null; then
    echo "[OK] $SESSION already running."

    if [ -n "${TMUX:-}" ]; then
        tmux switch-client -t "$SESSION"
    else
        tmux attach -t "$SESSION"
    fi
    exit 0
fi

# Không chạy AMCL/Nav2 song song với bất kỳ mapping session nào.
tmux_session_exists_exactly() {
    tmux list-sessions -F '#{session_name}' 2>/dev/null | grep -Fqx -- "$1"
}

for mapping_session in \
    agv agv-map agv-map-filtered agv-map-tuned \
    agv-map-ekf-test agv-map-imu-tuned agv-map-ekf agv-ekf-test
do
    if tmux_session_exists_exactly "$mapping_session"; then
        echo "[ERROR] Mapping session '$mapping_session' đang tồn tại."
        echo "SLAM phải dừng trước khi AMCL được phép sở hữu map -> odom."
        exit 2
    fi
done

if [ "$UART_ONLY" -eq 0 ] && [ ! -f "$MAP" ]; then
    echo "[ERROR] Không tìm thấy map:"
    echo "$MAP"
    exit 1
fi

find_usb_by_path() {
    local wanted="$1"

    for p in /dev/ttyUSB*; do
        [ -e "$p" ] || continue

        local path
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

if [ -z "$ESP32_PORT" ] || [ ! -e "$ESP32_PORT" ]; then
    echo "[ERROR] Không tìm thấy ESP32 tại physical USB path 0:1."
    exit 1
fi

if [ "$UART_ONLY" -eq 0 ] && { [ -z "$LIDAR_PORT" ] || [ ! -e "$LIDAR_PORT" ]; }; then
    echo "[ERROR] Không tìm thấy SLLIDAR C1 tại physical USB path 0:2."
    exit 1
fi

echo "[OK] ESP32 = $ESP32_PORT"
echo "[OK] C1    = $LIDAR_PORT"
echo "[OK] MAP   = $MAP"
echo "[OK] SOURCE= $MAP_SOURCE"

mkdir -p "$WS/logs/nav_startup"
UART_LOG_DIR="$(mktemp -d "$WS/logs/nav_startup/uart_$(date -u +%Y%m%d_%H%M%S)_XXXXXX")"
UART_READY="$UART_LOG_DIR/ready.json"

tmux new-session -d -s "$SESSION" -n shell -c "$WS"
tmux new-window -d -t "$SESSION:1" -n odom    -c "$WS"
tmux new-window -d -t "$SESSION:2" -n lidar   -c "$WS"
tmux new-window -d -t "$SESSION:3" -n nav2    -c "$WS"
tmux new-window -d -t "$SESSION:4" -n monitor -c "$WS"
tmux new-window -d -t "$SESSION:5" -n tf      -c "$WS"
tmux new-window -d -t "$SESSION:6" -n safety  -c "$WS"

tmux set-option -t "$SESSION" mouse on
tmux set-option -t "$SESSION" remain-on-exit on

# Shell
tmux send-keys -t "$SESSION:0" \
"$FULL_ENV; cd $WS; clear; echo '[NAV MAINTENANCE SHELL]'" C-m

# Odometry / ESP32
tmux send-keys -t "$SESSION:1" \
"$ROBOT_ENV; cd $WS; \
echo '[ODOM] ESP32=$ESP32_PORT'; \
exec python3 '$WS/tools/uart_startup_guard.py' \
--port '$ESP32_PORT' --log-dir '$UART_LOG_DIR' --ready-file '$UART_READY' \
--attempts 3 --timeout 18" C-m

echo "[INFO] Bounded UART recovery: 3 attempts; logs=$UART_LOG_DIR"
# The supervisor writes this atomically, only after fresh odom + IMU + STOP.
# Allow time for three bounded attempts and clean process-group shutdowns.
uart_result_seen=0
for _ in $(seq 1 150); do
    if [ -f "$UART_READY" ]; then
        uart_result_seen=1
        if ! python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print("[UART RESULT]",json.dumps(r,ensure_ascii=False)); sys.exit(0 if r.get("ready") else 1)' "$UART_READY"; then
            abort_startup "UART recovery exhausted/refused; see $UART_LOG_DIR"
        fi
        break
    fi
    if [ "$(tmux display-message -p -t "$SESSION:1" '#{pane_dead}')" = 1 ]; then
        abort_startup "UART supervisor exited before readiness; see $UART_LOG_DIR and odom pane log"
    fi
    sleep 1
done
if [ "$uart_result_seen" -ne 1 ]; then
    abort_startup "UART supervisor did not return within 150 s; see $UART_LOG_DIR"
fi

wait_topic_sample /odom || abort_startup "wheel odometry is not healthy"
wait_topic_sample /imu/data_raw || abort_startup "IMU telemetry is not healthy"

if [ "$UART_ONLY" -eq 1 ]; then
    echo "[OK] UART/odom/IMU startup validated; LiDAR/AMCL/Nav2 not started."
    echo "[INFO] Stop this check before normal agv-nav: tmux kill-session -t agv-uart-check"
    if [ "${AGV_NO_ATTACH:-0}" != 1 ]; then
        tmux attach -t "$SESSION"
    fi
    exit 0
fi

# LiDAR
tmux send-keys -t "$SESSION:2" \
"$FULL_ENV; cd $WS; \
echo '[LIDAR] C1=$LIDAR_PORT'; \
ros2 launch sllidar_ros2 sllidar_c1_launch.py \
serial_port:=$LIDAR_PORT" C-m

sleep 3

wait_topic_sample /scan || abort_startup "LiDAR /scan is not healthy"

# Temporary zero-offset laser TF
tmux send-keys -t "$SESSION:5" \
"$ROBOT_ENV; cd $WS; \
echo '[TF] base_link -> laser'; \
ros2 run tf2_ros static_transform_publisher \
--x 0 --y 0 --z 0.15 \
--roll 0 --pitch 0 --yaw 3.141592653589793 \
--frame-id base_link \
--child-frame-id laser" C-m

sleep 2

# Nav2 + AMCL + map_server
tmux send-keys -t "$SESSION:3" \
"$ROBOT_ENV; cd $WS; \
echo '[NAV2] map=$MAP'; \
ros2 launch $WS/src/pi_esp32_bridge/launch/nav2_conservative.launch.py \
use_sim_time:=false \
map:=$MAP" C-m

# Đợi Nav2 spawn node.
sleep 10

# Auto lifecycle activation + monitor shell
tmux send-keys -t "$SESSION:4" \
"$FULL_ENV; cd $WS; \
$WS/nav2_activate.sh; \
echo; \
echo '===== TOPICS ====='; \
ros2 topic list | grep -E '^/(map|scan|odom|tf|tf_static|amcl_pose|cmd_vel)$' || true; \
echo; \
echo '[MONITOR READY]'" C-m


# Chassis visualization window
if ! tmux list-windows -t "$SESSION" -F '#I' | grep -qx '7'; then
    tmux new-window -t "$SESSION:7" -n chassis
fi

# Safety window
tmux send-keys -t "$SESSION:6" \
"$ROBOT_ENV; cd $WS; clear; \
echo '============================'; \
echo ' TOTE NAV2 SAFETY'; \
echo '============================'; \
echo; \
echo 'STOP ROBOT:'; \
echo '  agv-stop'; \
echo; \
echo 'RESUME NAV2:'; \
echo '  agv-resume'; \
echo; \
exec bash" C-m

echo

# Start real chassis outline publisher
tmux send-keys -t "$SESSION:7" \
"$ROBOT_ENV; cd $WS; clear; \
echo '============================'; \
echo ' TOTE CHASSIS'; \
echo '============================'; \
echo '260 x 140 mm'; \
echo 'Topic: /chassis_outline'; \
echo; \
python3 $WS/chassis_outline_pub.py" C-m

# Show saved project state in maintenance shell
tmux send-keys -t "$SESSION:0" \
"clear; cat $WS/AGV_STARTUP_STATUS.txt; echo; \
echo '[NAV MAINTENANCE SHELL]'; cd $WS" C-m

echo "[OK] Navigation stack created."
echo "[OK] NAV2 SCAN TOPIC = /scan"
echo "[INFO] No initial pose or navigation goal was sent."
echo
tmux list-windows -t "$SESSION"

if [ "${AGV_NO_ATTACH:-0}" = 1 ]; then
    exit 0
elif [ -n "${TMUX:-}" ]; then
    tmux switch-client -t "$SESSION"
else
    tmux attach -t "$SESSION"
fi
