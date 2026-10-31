# TOTET mapping020 source candidate — NOT FLASHED / NOT MOTION APPROVED

Baseline: approved 12Oct candidate sources and app3acf70a0...06f0d7d, preserved in
logs/ultrasonic_firmware_prep_20261012_0725. Canonical old disabled firmware outside
workspace is historical and is NOT the baseline for this candidate.

This source copy is a separately versioned proposed update, not a replacement of
historical flash evidence. UART R1/pins/CPR/encoder paths/sonar/BNO055/wheel geometry
and1kHz PWM110..140 are unchanged. No encoder feedback/control enabled.

New motor command geometry: left=v-w*0.218/2, right=v+w*0.218/2, ratio-preserving
wheel command saturation atabs0.20, normalized toexisting open-loop PWM. Envelope
forward0.20/reverse0.08/angular0.30 is an outer firmware bound; signed host proposal
is stricter reverse0.03/angular0.05 and KEYBOARD-only. Limits are COMMAND units.

Duty rise above starting floor110 limited to20PWMunits/s; reductions and STOP are
immediate at control tick, opposite direction requires100ms zero. The starting
jump from0 to110 still exists because of the hardware's active duty floor. This
is NOT calibrated acceleration control. Out-of-envelope valid CMD stops outputs;
500ms watchdog/control20ms/STOP behavior remain. No extra UART fields introduced.

Replacing0.10 with0.20 alone would only rescale duty. This candidate additionally
corrects wheel geometry, rejects outside bounds, preserves wheel ratio, bounds
PWM rise and inserts reversal zero. Maximum/default duty remains140/120, so it
cannot establish greater achievable top physical speed.0.10 and0.20 now request
different duties (115vs120 at default); actual wheel/ground speed remains unknown.

PHYSICAL_SPEED_UNVERIFIED / STOP_UNDER_LOAD_NOT_TESTED. Do not flash, ARM or use
at runtime until separate operator approval and acceptance. Candidate compile and
native fake-GPIO tests do not prove robot speed, stopping distance or safety at0.20.
