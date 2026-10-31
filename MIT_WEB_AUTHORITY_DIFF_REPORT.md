# WEB authority candidate — NOT DEPLOYED

7 existing host files: **+356/−18 lines** against exact pre-task source. Isolated under `logs/mit_web_authority_20261020/staging/`; original seven files remain byte-identical. Native app adds builder/test + separate V3.2 artifacts; V3/V3.1 preserved.

| Candidate file | Diff |
|---|---|
| `src/pi_esp32_bridge/pi_esp32_bridge/commissioning_authorization.py` | +47/−1 |
| `src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py` | +4/−4 |
| `src/totet_command_arbiter/totet_command_arbiter/node.py` | +17/−2 |
| `tools/commissioning_operator_approval.py` | +16/−0 |
| `mobile_app/backend/agv_mobile_api.py` | +54/−4 |
| `mobile_app/backend/mit_sessions.py` | +180/−0 |
| `mobile_app/web_control/app.js` | +38/−7 |

Scope `WEB_MANUAL_SESSION`, profile `WEB_MAPPING_010_V1`: WEB only, +.10/−.03 m/s, ±.15 rad/s. Existing MAX_LINEAR=.10, MAX_ANGULAR=.30 and MAPPING_020_V2 unchanged; new scope uses a narrower profile intersection, no limit increase. Official issuer uses existing server operator key, never MUX key or copied KEYBOARD receipt. New random grant session is token/connection bound at API and carried in signed MUX context; Bridge verifies its signed context/scope/TTL. No physical acceptance is asserted.

Bridge diff is four admission conditions: allow new scope in service, source-specific start proof, authenticated-capability admission and applying SAME existing executed-zero barrier to WEB. STOP race algorithm/UART IO unchanged. MUX only metadata/source/session checks. No new ROS publisher, node or service (API adds client to existing /robot/revoke_motion).

Backend keeps existing HTTP registry, adds acquire/release endpoint and bounded handshake in its worker. Web uses existing source/ARM controls, no redesign. Coursework login remains local; current existing /app/login route preserved. Runtime OpenAPI now contains connection/login after external reboot, unlike snapshot19/10; /web_authority is still absent.

Build: 2 packages PASS in isolated build/install. Python syntax + JavaScript node --check PASS. Offline evidence does not prove Android import/timing or robot motion. P0 physical acceptance PENDING_OPERATOR.
