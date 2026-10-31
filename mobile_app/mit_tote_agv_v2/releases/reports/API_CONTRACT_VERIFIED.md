# Source-verified contract (not deployed)
MIT native → existing Mobile API → existing WEB input → MUX → Bridge.
No additional ROS node/publisher/serial owner.

Existing POST /api/v1/control/session {pin} returns unique in-memory PIN token.
Use X-AGV-Token. No PIN/token in TinyDB, assets or logs.
New POST /api/v1/control/connection:
- {action:open,client_id}: authenticated passive connection; random connection_id.
- {action:ping,connection_id,sequence}: monotonic sequence, 500ms deadline.
- {action:close,connection_id,sequence}: releases only this connection.
Expiry cannot be renewed; worker removes expired link and uses existing STOP/disarm.
Client ID is descriptive, NOT authentication. Token and random connection ID own lease.
500ms connection lifetime does not change 250ms command TTL or existing MUX deadman.

Existing /control/source {source:WEB|null,command_epoch}: now denies another owner's
request before side effects. Existing owner must STOP and release/close first. Source
selection does not ARM. Browser websocket connections keep their existing contract.
Existing /control/arm retains confirmed/physical_stop_released/connection_id/command_epoch
and every approval/transport gate. Native app requires explicit operator checkbox/button.
No physical evidence signer, no new receipt, no automatic ARM.

Existing /teleop: HTTP_APP requests add connection_id/command_epoch/sequence. Both ZERO
and nonzero require valid binding/order. A later ZERO consumes a newer sequence, so
older nonzero arriving afterwards is rejected. Legacy browser fields remain compatible.
Existing /stop remains unconditional priority STOP, independent of client PIN.
Existing /status, /control/state, /control/capabilities used for read-only data.
New /api/v1/app/login {username,password}: verifies server PBKDF2-SHA256 salted hash;
returns login success only, NOT robot PIN/token/motion. Rate limited12/minute globally.

PIN login and coursework passwords travel over existing HTTP on trusted LAN only.
Public release cannot claim encrypted authentication until TLS/pairing is addressed.
WebSocket remains supported; HTTP adapter does not require an extension.
