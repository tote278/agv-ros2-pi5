# Keyboard preservation

No keyboard launcher/input/timing/phím/profile code changed. Existing signed LOCAL_KEYBOARD payload accepted unchanged; WEB payload cannot claim KEYBOARD. MAPPING_020_V2 limits .20/.03/.15 unchanged.

Offline test proves confirmed WEB STOP/revoke clears reservation, then existing signed loopback LOCAL_KEYBOARD open succeeds without API/MUX restart and without ARM. Source conflict tests deny takeover while keyboard/other owner exists. This is software admission evidence, not physical keyboard driving acceptance.

Pending: operator sequential physical handover MIT→Web→Keyboard after approved deployment. No encoder/sonar/hardware work.
