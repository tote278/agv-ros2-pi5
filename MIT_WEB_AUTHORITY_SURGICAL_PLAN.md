# MIT/WEB authority — surgical plan, offline first

## Source-confirmed blockers
- `commissioning_authorization.py:319` accepts LOCAL_KEYBOARD only, signed source KEYBOARD; changing client labels cannot authorize WEB.
- `node.py:19,139` validates metadata + local session binding for KEYBOARD only.
- `cmd_vel_usb.py:418` manual_start_ready explicitly requires KEYBOARD; widening the issuer alone is insufficient.
- API manual_open_loop_status/manual_motion_ready mirror those contracts.
- API connection_lost clears source ownership immediately after mux.stop; release is not confirmed STOP/revoke completion.
- Pending `mit_sessions.py` HTTP registry is source-only from previous task, not proof of deployed support.

## Minimal intended files
1. Existing authorization module and issuer: additive WEB signed capability, source WEB, server-generated session identity, bounded expiry, existing key/signature/context/replay verification; keep old KEYBOARD schema unchanged.
2. Bridge/MUX: only WEB scope admission/metadata/session binding; preserve STOP execution, UART, motion code and old fix.
3. Existing API/mit_sessions: authenticated per-client acquisition, no takeover, release barrier through existing STOP and revoke services. No owner release until fresh STOP and revoke confirmed. Idle deadline separate from heartbeat; no renewal of expired receipt.
4. Existing Web app: explicit acquisition and release on navigation/logout/background; no layout redesign.
5. MIT generator based on V3.1: explicit acquire/release, HTTP heartbeat, sequenced intents, TouchUp zero, native UI.

## State contract
NONE → WAIT_STOP → WAIT_AUTH → SELECTED → ARM only by explicit operator request → OWNED.
Release/disconnect/expiry → RELEASING: reject nonzero, STOP, verify new ACK and zero, revoke via existing service, verify grant removed, then NONE.
Missing STOP/revoke proof stays RELEASING; no takeover or automatic ARM retry. New session cannot use an old context/receipt. Owner identity is server-generated, token-bound; client label is diagnostic only.

WEB forward ceiling remains .10; reverse .03 and angular no higher than existing profile/API intersections. No MAPPING_020_V2 limit changes. No physical PASS is inferred from PIN/ACK/PWM.

## Protected
Firmware, encoder, ultrasonic, hardware, motion execution, STOP race algorithm, LOCAL_KEYBOARD input/timing, EKF/SLAM/TF/LiDAR/Nav2/network and launch remain untouched. No new ROS publisher/controller/service.

## Deployment and rollback
No production reload before separate operator approval and current zero/STOP/no-owner proof. Backup files and SHA: logs/mit_web_authority_20261020/backup and before_sha.json. Staged changes must not overwrite pending unrelated patches. Restore only changed files; reload only approved owners, never full mapping. Test failures prohibit deployment. P0 physical acceptance requires operator and stays pending.

Daily historical Markdown audit remains incomplete; no fake audit PASS. This task reads relevant authority source/checkpoints rather than re-testing historical hardware.
