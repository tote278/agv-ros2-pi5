#!/usr/bin/env bash
set -euo pipefail
report_dir=$(cd "$(dirname "$0")" && pwd)
workspace_dir=$(cd "$report_dir/../.." && pwd)
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
# Never run legacy whole-workspace tests: they have documented production side effects.
"$workspace_dir/mobile_app/.venv/bin/python" -m pytest -q -p no:cacheprovider "$report_dir/staging/tests"
node_bin=$(command -v node || true)
if [ -z "$node_bin" ]; then
  node_bin=$(find /home/nhomtote/.vscode-server/cli/servers -maxdepth 3 -type f -name node -print -quit)
fi
if [ -z "$node_bin" ]; then echo 'Node unavailable: JS NOT VERIFIED'; exit 1; fi
"$node_bin" "$report_dir/staging/tests/test_ui.cjs"
"$node_bin" "$report_dir/staging/tests/test_feature_gate.cjs"
"$node_bin" "$report_dir/staging/tests/test_baseline_web.cjs"
"$node_bin" "$report_dir/staging/tests/test_request_budgets.cjs"
"$node_bin" --check "$report_dir/staging/mobile_app/web_control/app.js"
"$node_bin" --check "$report_dir/staging/mobile_app/web_control/mission.js"
"$workspace_dir/mobile_app/.venv/bin/python" - "$report_dir" <<'PY'
import ast,sys
from pathlib import Path
report=Path(sys.argv[1])
for p in (report/'staging').rglob('*.py'):
 if '__pycache__' not in p.parts:ast.parse(p.read_text(),filename=str(p))
print('All staged Python AST syntax PASS. No Runtime.start, ROS executor or network server started.')
PY
