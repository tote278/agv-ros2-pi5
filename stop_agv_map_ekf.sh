#!/usr/bin/env bash
set -eo pipefail

SESSION="agv-map-ekf"

if ! tmux list-sessions -F '#{session_name}' 2>/dev/null | \
        grep -Fqx -- "$SESSION"; then
    echo "[OK] $SESSION is not running."
    exit 0
fi

echo "[STOP] Stopping experimental EKF mapping session only."
echo "[STOP] No /cmd_vel message will be published by this script."

# Stop the user command source first, then mapping/sensors, and bridge last.
for window in 10 9 8 2 11 5 7; do
    tmux send-keys -t "$SESSION:$window" C-c 2>/dev/null || true
    sleep 1
done

# Give the bridge watchdog time to keep the already-idle robot stopped.
sleep 1
tmux send-keys -t "$SESSION:1" C-c 2>/dev/null || true
sleep 3
tmux kill-session -t "$SESSION"

echo "[OK] $SESSION stopped. Original mode can be restored with:"
echo "     agv-map-imu-tuned"
