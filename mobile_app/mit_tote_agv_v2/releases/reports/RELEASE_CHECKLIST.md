# Release status
- COURSEWORK_PRIVATE and PUBLIC AIA ZIPs generated; versioncode30/versionname3.0-P0.
- Coursework login retained, salt/hash in ~/.config/totet/coursework_login.json mode0600.
- Public source does not embed shared credentials, PIN or operator key.
- Both use native MIT components, no WebViewer, demo, icons or hidden extensions.
- Personal account credentials must not be included in public release documentation.
- No APK/AAB: local Java/Ant/Android build toolchain missing; MIT online import untested.
- Package main: appinventor.ai_nhomtote.TOTET_AGV_MIT_V3_{COURSEWORK|PUBLIC}.Screen1.
- Intended Android permission: INTERNET; no location, camera or storage feature added.
  Final generated manifest/permissions must be checked after an actual APK build.
- Privacy draft: app sends entered login/PIN and robot intents/status to configured Pi;
  secrets kept in memory, coursework hash only on Pi. No cloud analytics added. HTTP
  is not encrypted; this is not a completed privacy/Google Play release review.
- Need Android layout tests320/360/390/412px, touch-cancel/background/deadman evidence,
  signed WEB policy approval, runtime static validation, then operator physical trial.
- Hotspot NOT enabled. nmcli shows wlan0 unmanaged, Tailscale active; do not change Wi-Fi.
  Optional TOTET_AGV AP needs network-manager/runbook review or separate Wi-Fi adapter.
