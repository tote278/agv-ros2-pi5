#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
exec /usr/bin/python3 -m totet_hybrid_ai.tools start "$@"
