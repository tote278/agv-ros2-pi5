#!/usr/bin/env bash
set -euo pipefail
hotfix_dir=$(cd "$(dirname "$0")" && pwd)
# Operator deployed the preceding staged revision. Preserve historical baseline;
# explicitly freeze the CURRENT source for this read-only hotfix review.
export TOTET_PRODUCTION_SHA_REFERENCE="$hotfix_dir/production_before_sha.json"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
"$hotfix_dir/../run_tests.sh"
