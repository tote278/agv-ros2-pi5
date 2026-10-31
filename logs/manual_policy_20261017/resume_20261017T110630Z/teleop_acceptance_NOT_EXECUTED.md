# Operator-only acceptance — NOT EXECUTED

Current authorization: static startup/restart API only, MOTOR OFF, ARM=false.
Global commands, motion receipt issuance/activation, source selection, motor power,
ARM and motion require separate operator approval. No pending question implies approval.

1. Review fresh STOP ACK, stationary/current zero telemetry, UART errors and owners.
   At robot, operator checks actual physical cutoff/STOP and controlled floor area.
2. After separate approval only: enable the single existing live_commands_enabled
   key (prepared diff only); preserve PIN. No --set-control-pin, hardcoded bypass.
3. Existing issuer: tools/commissioning_operator_approval.py --scope MANUAL_SUPERVISED.
   Use a private operator key distinct from the MUX key; no second signer.
   Obtain current /robot/safety_status.context after startup; bind all four IDs.
   Operator supplies actual firmware/hardware evidence SHA and names physical_checks;
   missing evidence is NOT VERIFIED, never replace with source hash or fake SHA.
   Scope allowed_sources=[KEYBOARD], TTL<=300s. Reboot/reconnect requires new receipt.
   The issuer --template is unsigned/defaultfalse; --issue requires explicit named approval.
4. With approved real receipt only, /robot/authorize_motion consumes configured private
   operator key and motion certificate, sends STOPzero, does not ARM. Confirm new ACK.
   Sonar commissioning/UST anchors are not required for manual review.
5. Operator login existing PIN + active authenticated WebSocket, select KEYBOARD,
   await SELECTED with outputzero; source selection does not ARM.
6. Operator starts foreground terminal on Pi, without duplicate keyboard process:
   bash tools/manual_teleop.sh --linear 0.03 --angular 0.05
   Operator alone ARMs and holds/releases keys. k/Space prioritySTOP, Ctrl+C STOP/exit.
   Test command-loss/lease/disconnect/physical cutoff on approved safe bench/trial;
   any uncommanded movement, UART fault, inconsistent stationary proof => cutoff/NO_GO.
   Historical 9Oct teleop does not certify current MUX motor-stop/braking acceptance.
7. Loaded stopping-distance check/floor trial only after separate motion approval.
   Do not mark physical_checks true until actual accepted evidence exists. If first
   commissioning trial needs a different unverified scope, stop for operator decision;
   never sign a fully accepted manual receipt to bootstrap missing tests.
8. After operator confirms teleop/STOP and agrees saving, save new timestamp map via
   existing map saver while stopped; do not change final selected map or start Nav2.

No encoder audit/calibration/protection change, sonar commissioning or firmware change.
Rollback of global gate: restore only live_commands_enabled=false, controlled owner reload
when approved; old firmware/legacy CMD codec is not a valid R1 rollback.
