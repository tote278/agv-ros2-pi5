# Web connection investigation —24Oct2026

## Production facts (UTC)
15:40:59 POST session200 and newWS while oldowner67cad46d35e1ee7b82861565
closed→WEB_CONNECTION_LOST. Existing login handler explicitly closes oldsocket.
15:41:42 owner9f5251297e45f1a93b45e934 idle30.038s→WEB_IDLE_TIMEOUT.
15:41:57 freshreview;15:42:01 actualNAV2READY/SELECTED.
FIRST loss for that lease:15:42:19.946905 WEB_HEARTBEAT_TIMEOUT on
9f5251297e45f1a93b45e934: lastping age3.045571s, idle21.784s, TTL97.754s,
PINvalidtrue, leasea7c47612f52a4446b03887263b38d7ef, generation
92b4f1a31859456387286dd5deda3ece, epoch2. This precedes reloadburst by13s.

15:42:33–34 eight GET/control?utm_source=chatgpt.com plusWSopen/close sequences
from100.127.160.69. Not the recorded Codex Chromium run (localhost127.0.0.1,
finished15:27:29, no browserprocess now). app.js contains no documentreload;
connect retries WS only. Evidence shows document reload/navigation at remote
client, not proof of human gesture vs browser/wrapper automaticreload or exact
number of tabs. No historical clientID/closecode/visibility log. Cannot recover
why that client's heartbeat paused from server logs alone.

15:42:40 login.15:42:46 source409 before freshreview; responsebody not logged,
so NAVIGATION_REVIEW_REQUIRED is consistent with flow, not proven exact code.
15:42:58 review200/source200; actualREADY event15:43:00 connection
aa6052e20b74b3fcac73299c, leasef4ec812b990b4736badb4f0aaae1e048,
generation988c22f171eb45fe80d6aa5047dd92b8.15:43:28 idle30.0246s revoke,
TTL89.846/hb.891. No proof new monitorWS revoked owner or stole a lease.
HTTP200 source means admission request, READYevent proves laterSELECTED.

## Independently reproduced protocol defects; not asserted historic cause
Actual FastAPI WS route calls connection_lost(ident) on every authenticate,
even duplicate same-token on sameconnection. RED test1failed2passed beforepatch;
repeat auth can revoke a live owner's lease. Now idempotent, no freshnessrenewal.
Only one live authenticatedlink perPIN accepted; anothergets4409 without touching
original. Monitor has no authorityentry; monitorclose does not affectowner.
Expiredlink does not become valid by repeat authenticate. Browserconnect() guards
OPEN/CONNECTING, so repeatedcalls cannot orphan an alreadyactive socket.4409
clears only rejectedtab's token and reconnects monitor-only, no autoreacquire.

Add WS_TRACE with connection/clientID,peer,authboolean,owner,closecode,lastpingage;
SOURCE_RESPONSE includes safe status/code/source/phase/epoch. Trace stdout goes
to persistent APIjournal, events remain available. No PIN/token/key/signatures.
Frontend random pageclientID distinguishes documents (not an authcredential).
Visibility/blur/pagehide release safety unchanged; no TTL/watchdog changes.

## Validation/deploy
38PythonPASS (3 actualWS integration +16 boundedactivity/initialpose/renew +19
Goalhandler); JS actualconnect OPEN/CONNECTING/CLOSED PASS; syntaxPASS.
No live Chromium launched thisturn. No productionauth/sign/ARM/Goal/sourcePOST.
After actualnoowner/DISARMED/ZERO/IDLE/noGoal, static+APIonly deployed. ROS/Nav2
unchanged READY/LOCALIZED. See before/after JSON, servedJSbyte-match.
Historicalheartbeatgap cause and remote browserreload trigger NOT VERIFIED;
root incident cannot honestly be marked fully fixed from a different regression.

## Next observation / rollback
OperatorCtrl+F5 then freshPIN/review ifneeded; sixevidence unchanged. No physical
retest. If issue repeats, persistentWS_TRACE now identifies exactconnection/peer/
closecode andSOURCE_RESPONSE preserves rejectioncode; never autoARM/GO.
Rollback onlynoowner/disarmedZERO/noGoal: restore app.js.before and
agv_mobile_api.py.before to originalpaths; APIonlyrestart. Do not restartROS.
