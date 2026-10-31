#!/usr/bin/env bash
set -euo pipefail
review_dir=$(cd "$(dirname "$0")" && pwd)
workspace_dir=$(cd "$review_dir/../.." && pwd)
previous_dir="$workspace_dir/logs/totet_hybrid_multiwaypoint_20261026"
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export TOTET_PRODUCTION_SHA_REFERENCE="$review_dir/production_before_sha.json"
python3 "$review_dir/test_map_review.py"
"$workspace_dir/mobile_app/.venv/bin/python" -m pytest -q -p no:cacheprovider \
  "$previous_dir/staging/tests/test_contracts.py" "$previous_dir/staging/tests/test_mission.py" \
  -k 'all_frozen_production_files_unchanged or no_added_ros_motor or rviz_admission_and_authority or one_goal_and_no_early_second or five_goals_and_return_pose or position_return_does_not_force'
node_bin=$(command -v node || true)
if [ -z "$node_bin" ]; then
  node_bin=$(find /home/nhomtote/.vscode-server/cli/servers -maxdepth 3 -type f -name node -print -quit)
fi
test -n "$node_bin"
"$node_bin" "$review_dir/test_map_review.cjs"
"$node_bin" "$previous_dir/staging/tests/test_baseline_web.cjs"
"$node_bin" "$previous_dir/staging/tests/test_ui.cjs"
"$node_bin" --check "$workspace_dir/mobile_app/web_control/app.js"
"$node_bin" --check "$review_dir/test_map_review.cjs"
python3 - "$workspace_dir" <<'PY'
import ast,hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]);out=root/'logs/totet_map_review_fix_20261027'
for rel in ['mobile_app/backend/navigation_evidence.py','mobile_app/backend/mit_sessions.py','mobile_app/backend/agv_mobile_api.py','tools/commissioning_operator_approval.py']:
    ast.parse((root/rel).read_text(),filename=rel)
# Existing isolated tests operate on preceding staging; prove it is still byte-for-byte current.
for rel in ['mobile_app/backend/agv_mobile_api.py','mobile_app/backend/mission_api.py','mobile_app/backend/mission_core.py','mobile_app/web_control/app.js','mobile_app/web_control/mission.js']:
    assert (root/rel).read_bytes()==(root/'logs/totet_hybrid_multiwaypoint_20261026/staging'/rel).read_bytes(),rel
before=json.loads((out/'production_before_sha.json').read_text())
after={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in before}
assert before==after
(out/'production_after_sha.json').write_text(json.dumps(after,indent=2)+'\n')
print('Python/JS syntax PASS; current/staging parity PASS; 25 protected SHA unchanged.')
print('OFFLINE ONLY: no API app initialization, service restart, TCP control or ROS actions.')
PY
