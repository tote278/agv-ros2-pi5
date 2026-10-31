# NAV2 UI activity policy — 2026-10-24

Operator explicitly authorized a bounded policy adjustment for supervised NAV2 UI activity.
Only a valid Goal preview or explicit passive Goal readiness request counts as NAV2
operator activity. Validation requires same authenticated owner/live connection, READY
NAV2 authority, current signed transport/map/source, receipt not expired, and previous
activity less than30s ago. An already expired idle lease is never revived. Neither
polling telemetry nor heartbeat renews operator activity. No extra periodic activity
request is introduced. Readiness does not ARM, send motion, select source or sign.

Unchanged lifetimes: evidence persists; PIN and signed receipt keep existing TTL;
MUX renews only the existing valid lease through its existing transport; idle30s
remains; STOP proof5s, connection watchdogs and motion deadman unchanged. Valid
preview/readiness resets activity within the absolute receipt deadline only.
A motionless operator who performs no qualifying operation for30s still loses
idle authority. A continuous session still ends at its signed receipt deadline;
operator must explicitly sign a new receipt, never automatic renewal. This is
not a promise of indefinite supervision from a foreground browser alone.

Initial pose is a localization mutation, not Goal selection. Reject it before
publishing whenever source/ARM is reserved. Operator must release intentionally
before re-localizing. Existing source/STOP behavior is not suppressed.

The final explicit Goal POST retains all server admission checks. No slow readiness
inspection is launched after ARM by the final confirmation; expired cache/ACK is
rejected with no replay. Real robot commissioning remains operator-controlled.
