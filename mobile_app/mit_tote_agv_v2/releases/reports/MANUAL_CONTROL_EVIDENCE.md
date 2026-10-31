# Manual evidence — offline only
8 synthetic HTTP tests: wrong PIN rejected, passive open, duplicate connection denied,
expired heartbeat rejected, other-token/replayed ping denied, foreign WEB/KEYBOARD/Nav2
owner cannot be displaced, closing owned link disarms, late nonzero after ZERO rejected.
2 synthetic login tests: correct/wrong salted credential, missing config fail closed.
13 native Blocks interpreter checks: both archives, four direction intents, release ZERO
ordering, startup unarmed, resumed foreground gap drops touch, observer timeout/back
cannot STOP another owner, explicit STOP available before PIN, speed bounds and API clamp.
Interpreter executes generated XML but is NOT App Inventor compiler or Android runtime.

MIT official TouchComponent.java handles ACTION_UP and ACTION_CANCEL via TouchUp:
https://github.com/mit-cml/appinventor-sources/blob/master/appinventor/components/src/com/google/appinventor/components/runtime/TouchComponent.java
Foreground Clock TimerAlwaysFires=false; >250ms clock gap clears held input. HTTP motion
one outstanding request; failed/late request stops and clears held input. No auto replay.
Actual phone background, lock-screen, multi-touch and Wi-Fi loss still NOT_TESTED.
No request from these tests reached ROS, real API motion endpoint or serial.

Do not attempt robot movement yet: WEB open-loop signed policy unavailable. Import AIA
may be inspected with offline mock only. Companion/phone response timing has not passed.
