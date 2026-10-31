# Mapping command-ownership preflight — 2026-10-19T08:25:48.288526+00:00

Result: MAPPING PREFLIGHT FAIL (one group), REAL_MISSING_AUTHORITY. No falsePASS,
no production source changed, no runtime restart/ARM/nonzero/serial/build/flash.

Exact invocation bash -ic 'cd ~/robot_ws; source ~/.bashrc; source ./agv_env.sh; agv-preflight'
resolved function→tools/mapping_preflight.sh→tools/mapping_preflight.py:263→
CommandMonitor.errors tools/command_topology.py:65-69→graph_errors protocol.py:90.
Predicate requires publishers['/command/control']==['agv_mobile_api']; this is NOT
legacyzero/cmd_vel logic. protocol.py:87 already requires exactlyoneMUXpublisher.
Root and deployedfrozenMUX protocol SHA identical; no contract mismatch.

Live graph rechecked4samples/~4s: cmd_vel oneMUXpublisher + Bridge subscriber,
command/status oneMUXpublisher, command/control ZERO publishers + MUXsubscriber.
API PID984 HTTPactive but ROSreadyfalse/node absent; journal atboot04:40:45 records
`tailscale0: does not match an available interface` then rmw_create_node domainfailure.
Later tailscale0 exists, but currentAPI retains ROScreationerror. Thus no authority
publisher exists. SingleBridge4645USB0; singleMUX3144; agv-command/agv-map-ekf present.
ThesePIDs currentboot only, must reinspect before action.

Offline8assertions (existing productionassess): cmd_vel0/1/2 and authority0/1/2,
wrongauthority, nonzero. Correct1 accepted; missingduplicateforeign/nonzero rejected.
No codefix justified: removingauthoritycheck would weaken existingMUXcontract.
User forbids API/MUX/Bridge modifications and grants preflight-only scope, so no
API restart/change attempted. API recovery/restart is remainingruntimeblocker,
not a preflightpredicatebug. Exactpreflight run exit1; all othergroupsPASS,
only commandownershipFAIL. No historicalsuite rerun or sensors/hardware tested.

Backups ofthreepreflightfiles, before/afterSHAprove nochange. Evidence:
preflight_resolution.txt, bounded_graph_check.json, authority_failure_journal.txt,
api_status.json, owners/uart_owner.txt, offline_ownership.txt, agv_preflight_after.log.
Scopedcontextcheck saved; fullMarkdownaudit notmarkedPASS.

Next prerequisite: restore ROSconnection of existing API (separate authorizedscope),
then rerun samepreflight without changingownershipcontract. KeepSTOPuntil validauthority.
To enter existing window WITHOUTstartingteleop/motion:
`tmux select-window -t agv-map-ekf:10; tmux attach -t agv-map-ekf`
