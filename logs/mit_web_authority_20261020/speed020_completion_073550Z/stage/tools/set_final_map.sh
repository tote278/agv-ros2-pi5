#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: agv-set-map /absolute/path/to/map.yaml" >&2
    exit 2
fi

exec python3 /home/nhomtote/robot_ws/tools/map_selection.py select "$1"
