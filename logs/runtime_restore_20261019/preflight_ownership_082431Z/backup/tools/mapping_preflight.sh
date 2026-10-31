#!/usr/bin/env bash
set -o pipefail

WS="/home/nhomtote/robot_ws"
SESSION="agv-map-ekf"

source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CYCLONEDDS_URI="file://$HOME/cyclonedds_wsl.xml"
export ROS2CLI_NO_DAEMON=1
source /home/nhomtote/sllidar_ws/install/setup.bash
source "$WS/install/setup.bash"
set -u

failures=0
pass() { printf '[PASS] %s\n' "$1"; }
fail() { printf '[FAIL] %s\n' "$1"; failures=$((failures + 1)); }

echo '========================================'
echo ' TOTE AGV EKF MAPPING PREFLIGHT'
echo ' PASSIVE ONLY - NO MOTION COMMANDS'
echo '========================================'

if tmux has-session -t "$SESSION" 2>/dev/null; then
    pass "tmux session $SESSION exists"
else
    fail "tmux session $SESSION is not running; run agv-map-ekf first"
    echo
    echo 'MAPPING PREFLIGHT: FAIL'
    exit 1
fi

if lifecycle="$(ros2 lifecycle get /slam_toolbox 2>&1)" && \
        grep -Fq 'active' <<<"$lifecycle"; then
    pass 'slam_toolbox lifecycle is active'
else
    fail "slam_toolbox is not active: $lifecycle"
fi

if bridge_tf="$(ros2 param get /cmd_vel_usb publish_odom_tf 2>&1)" && \
        grep -Fq 'False' <<<"$bridge_tf"; then
    pass 'bridge publish_odom_tf=false'
else
    fail "bridge TF must be OFF in agv-map-ekf: $bridge_tf"
fi

if ekf_tf="$(ros2 param get /ekf_filter_node publish_tf 2>&1)" && \
        grep -Fq 'True' <<<"$ekf_tf"; then
    pass 'EKF publish_tf=true'
else
    fail "EKF TF must be ON in agv-map-ekf: $ekf_tf"
fi

for parameter in \
    'base_frame base_link' \
    'odom_frame odom' \
    'map_frame map' \
    'scan_topic /scan_filtered'; do
    name="${parameter%% *}"
    expected="${parameter#* }"
    value="$(ros2 param get /slam_toolbox "$name" 2>&1 || true)"
    if grep -Fq "$expected" <<<"$value"; then
        pass "slam_toolbox $name=$expected"
    else
        fail "slam_toolbox $name mismatch: $value"
    fi
done

if python3 "$WS/tools/mapping_preflight.py" --duration 12; then
    :
else
    failures=$((failures + 1))
fi

spam_pattern='Failed to compute odom pose|Lookup would require extrapolation|old data|TF_OLD_DATA'
for window in 1 9 11; do
    pane_text="$(tmux capture-pane -J -p -t "$SESSION:$window" -S -300 2>/dev/null || true)"
    spam_count="$(grep -Eic "$spam_pattern" <<<"$pane_text" || true)"
    if (( spam_count >= 3 )); then
        fail "window $window contains $spam_count repeated TF/SLAM timing errors"
    else
        pass "window $window has no repeated TF/old-data/odom-pose error spam"
    fi
done

odom_pane="$(tmux capture-pane -J -p -t "$SESSION:1" -S -300 2>/dev/null || true)"
encoder_discontinuities="$(
    grep -Eic 'Encoder counter discontinuity detected' <<<"$odom_pane" || true
)"
if (( encoder_discontinuities >= 3 )); then
    fail "window 1 contains $encoder_discontinuities repeated encoder discontinuities"
else
    pass 'window 1 has no repeated encoder-discontinuity spam'
fi

if (( failures == 0 )); then
    echo
    echo 'MAPPING PREFLIGHT: PASS'
    exit 0
fi

echo
echo "MAPPING PREFLIGHT: FAIL ($failures check group(s))"
echo 'No subsystem was restarted. Inspect the reported cause before teleop.'
exit 1
