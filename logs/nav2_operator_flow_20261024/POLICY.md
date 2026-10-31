# NAV2 operator activity —24Oct2026 extension

Operator explicitly requested that real Goal setup interaction be counted, without
telemetry-only liveness or automatic signing/ARM. Previous policy counted only
successful preview/readiness/ARM, omitting map input before preview.

POST /api/v1/navigation/activity accepts MAP_INTERACTION, GOAL_EDIT, CONFIRMATION
only. Current valid PIN, own one live browser connection, exact connection_id,
command_epoch, increasing sequence, source_owner, NAV2 READY/SELECTED, signed
navigation authority/map/receipt and unexpired30s idle are required. Invalid or
alreadyexpired activity cannot revive a lease. No receipt/PIN/ACK changes; no source
selection or motion command is performed. Response explicitly grants_motion=false.
Browser sends at most one in-flight event and one per2s, solely from isTrusted
input on map/Goal/confirmation/review/internaltabs while visible/focused and
currently owning NAV2. Hover without pressed buttons, programmatic events,
telemetry, timers, and monitoring heartbeat do not send activity. No retry/replay.
This is authenticated UI intent, not cryptographic proof of physical supervision;
operator still provides supervision and STOP readiness. Absolute signedTTL is the
bound even if all requests continue. Registryevidence lifetime is independent.

Actualinactivity30s still releases. Existing defaultreceipt120s/max300s and PINTTL
are unchanged; receipt expiry requires explicit new review, never automatic signing.
Internal Web tab navigation does not withdraw NAV2 source; realdocumentbackground,
blur, pagehide, logout, STOP and source-switch policies remain in force.
Backend reviewidle gate remains strict; frontend reuses existing owner by directing
Goal setup, or waits existing pending/releasing state, rather than trying to sign.
Pending is never force-selected. Backend freshSTOPACK and ARM remain required.
