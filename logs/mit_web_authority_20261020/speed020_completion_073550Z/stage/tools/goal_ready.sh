#!/usr/bin/env bash
set -uo pipefail

if /home/nhomtote/robot_ws/tools/nav_preflight.sh --require-localized "$@"; then
    echo
    echo "READY FOR FIRST GOAL: YES"
    echo "Use only a user-approved 0.3-0.5 m goal in a clear open area."
    exit 0
fi

echo
echo "READY FOR FIRST GOAL: NO"
echo "No goal was sent. Resolve the failures above first."
exit 1
