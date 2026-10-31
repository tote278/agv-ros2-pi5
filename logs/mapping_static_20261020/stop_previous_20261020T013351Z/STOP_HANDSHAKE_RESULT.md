# Priority STOP handshake — 2026-10-20T01:30:05.348504+00:00

STOP_HANDSHAKE_PASS. Operator MOTOR OFF and one STOP-only authorization. Published exactly one std_msgs/Bool true on existing /command/stop, no /cmd_vel publisher from verifier. Before/after topology: sole totet_command_arbiter output, cmd_vel_usb subscriber; STOP subscriber sole MUX. No restart/deploy/source modification/receipt/ARM/nonzero/latch reset.

Issued monotonic 3922.223926693; latest matched R1 zero sent 3922.771805111, ACK 3922.790541514; latency 18.736ms, observed ACK age 0.617s (<5). Bridge watchdog may send its own bounded zero after initial zero; this is latest acknowledged transaction, not a second operator STOP. Numeric ACK sequence NOT_EXPOSED by current status; correlation evidenced by deployed handler requiring exact _stop_ack_sequence and OK/OUTPUT_DISABLED after checksum decode. No raw UART sniff or numeric sequence fabricated.

Bridge boot/source/epoch/connection context identical before/after. MUX generation changed and reason Priority STOP. Fresh telemetry after ACK: PWM0/0, MCU STOPtrue, MUX output00/disarmed, active/requested/pending lease null, graph_errors[]. Corefresh, ACKpendingfalse, ownerfaultfalse. UART_ERR: TOO_LONG unchanged; motion_permittedfalse/manual_start_readyfalse/authorizedfalse. healthyfalse expected without motion approval.

Result valid at observation time only; five-second freshness not transferable across waiting/reload. Await separate V3.2 deployment approval; before execution revalidate current safety and fresh handshake under that authorization, then establish new STOP proof after new owner startup. V3.2 still staging, no physical manual PASS. Numeric sequence cannot be reported without additional observability; no production logging changed.
Evidence: one_stop_result.json and one_stop_handshake.py (one-shot authorized verifier; DO NOT rerun without approval).
