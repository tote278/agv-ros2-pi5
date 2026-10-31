#!/usr/bin/env bash
# Source explicitly; reuses existing AI wheels and system ROS dependencies.
HYBRID_WS="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
source /opt/ros/jazzy/setup.bash
if [[ -f "$HYBRID_WS/install/setup.bash" ]]; then source "$HYBRID_WS/install/setup.bash"; fi
export PYTHONPATH="$HYBRID_WS/src/totet_hybrid_ai:$HYBRID_WS/ai_research/.venv/lib/python3.12/site-packages:${PYTHONPATH:-}:/usr/lib/python3/dist-packages"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
# Caller selects production domain7 or isolated test181; preserve its choice.
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-7}" RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
