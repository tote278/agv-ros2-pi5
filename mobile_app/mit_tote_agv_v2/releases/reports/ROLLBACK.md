# Minimal rollback / deployment boundary
Production service not restarted. Source patch lives on disk, not loaded by PID988.
Before any reload: confirm existing Bridge/MUX idle/disarmed/zero/STOP proof, no active
owner; preserve API config and PIN. Only agv-mobile-api.service may be reloaded.
Current missing runtime means this condition was NOT established, so no reload executed.
No Bridge/MUX/firmware build or deployment required by this patch.

To undo source change only (after verifying no newer edits):
```bash
cp logs/mit_app_20261019/165154Z/backup/mobile_app/backend/agv_mobile_api.py mobile_app/backend/agv_mobile_api.py
```
Keep new module/evidence/archives; old API does not import it. Do not restore whole
workspace. Keep coursework credential private; it grants no robot authorization.
Before future deployment compare after_sha.json, verify syntax, then use existing
API service reload runbook. Fresh ros_ready and /command/control ownership mandatory;
HTTP200 is insufficient. Do not start teleop, select source, sign receipt or ARM as part
of reload. Existing V2 archive/build source remain unchanged.
