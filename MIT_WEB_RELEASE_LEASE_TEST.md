# Targeted evidence

45 unique new pytest cases PASS, plus 5 targeted JS assertion groups PASS:
- Signed scope 9: WEB/KEYBOARD separation, signature, TTL, source/profile tampering, replay/revoke, speed bounds. `tests/test_web_scope.py`; backend_tests.log includes these.
- API ownership 15: PIN, server client binding, acquisition only, owner conflicts, STOP proof/revoke barrier, idle/heartbeat/PIN/TTL expiry, delayed commands, in-flight authorization before revoke, stale revoke response, browser binding, WEB→KEYBOARD handover, metadata binding. ownership_final.log (14) + api_binding.log (1).
- MUX/Bridge 10: exact WEB session/source binding, freshness/ACK/owner/revoke/limits, manual admission, existing first-command zero barrier with fake serial. bridge_mux_tests.log has 9 PASS + fixture missing debug method; barrier_recheck.log has corrected remaining test PASS. No hardware test.
- MIT Blocks 11: no startup motion/acquire, explicit acquire, nonowner deny, TouchUp zero/sequence, timeout/background gap, page release, ARM request once and actual MUX confirmation, stale callbacks, globals. app_tests.log (9) + app_lifecycle_tests.log (2).
- JS 5 assertion groups: explicit acquire, no duplicate acquisition, bound sequence, zero before release, no automatic ARM/nonzero. web_tests.log.

No historical hardware suites rerun. Mock uses synthetic keys, no ROS init, serial device or production POST. Real classes imported for Bridge/MUX tests, but fake transport only. Build imports do not activate nodes.

HTTP lease remains500ms; browser existing heartbeat budget3s; idle ownership30s even if observer heartbeat continues; receipt≤300s without auto renewal. Motion deadman unchanged. RELEASING blocks all nonzero and keeps reservation until new STOP ACK + zero + successful existing revoke + new Bridge epoch/no authorization. No proof means no new grant; service failure does not pretend NONE.

Android pause/resume and BlueStacks lifecycle remain NOT_TESTED. Native Clock TimerAlwaysFires=false, Button TouchUp/cancel behavior and timer-gap guard are the implemented mechanisms; no fictitious OnPause event. Short focus transitions must be checked on actual device, not inferred from mock.
