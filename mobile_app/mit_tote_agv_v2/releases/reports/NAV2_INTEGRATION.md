# P2 deferred until P0 unblocked
Native V3 currently has NO goal/map controls; never auto-sends Goal.
Existing V2 coordinate math kept intact but NOT a native Canvas implementation yet.
Existing real routes: GET /api/v1/map/meta (404 when no map), /map/image.png with revision
and backend binding; /nav/readiness, /control/preview, /nav/goal and /nav/cancel.
Native follow-up must apply origin/resolution/yaw and inverted image Y, retain preview
binding and all Nav2/AMCL gates. Current mapping/navigation runtime not started here.
No MAP_DISPLAY_PASS or NAV2_INTEGRATION_PASS claimed.
