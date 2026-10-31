# Web access check24Oct16:20UTC
API24714active, bind0.0.0.0:8765 unchanged since16:05:51. No crash/traceback found
in postdeployjournal. HTTP/control,health,app.js200 via localhost, LAN192.168.137.208
andTailscale100.109.41.107 (these three probes originate onPi; not claimed laptoptest).
One unauthenticated monitoringWS viaTailIP gottelemetry+pong; no control/authrequests.
JSsyntaxPASS. RemoteWindows peer100.127.160.69 (tailscalestatus windows-user) fetched
/control20016:08:25, authenticatedWS16:08:44, continuesAPI200 through16:20. This is
actualremoteaccess evidence, not a direct fresh browserrender test on operatorlaptop.
RemoteWS1006close16:14:31,lastpingage87.7s; reconnected16:15:02; cause network/browser
not uniquely identified. Earlier3.046s authoritytimeout is separatefromHTTPavailability.
TailscaleRunning/Health[], SelfOnlinefalse butWindowsdirecttrafficactive; no confident
networkoutage inference fromSelfOnline alone. OldLAN.248 invalid; current.208.
No codechange/rollback/APIrestart/ROSrestart. Nav2READY and6VALID retained.
Operator open http://192.168.137.208:8765/control on reachableLAN, or
http://100.109.41.107:8765/control viaTailscale; explicitHTTP, notHTTPS. If stillfails,
exactbrowsererror andURL required to distinguish timeout/refused/render issue; no robottrial.
