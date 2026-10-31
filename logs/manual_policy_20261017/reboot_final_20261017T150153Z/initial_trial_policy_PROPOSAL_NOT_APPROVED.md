# Existing MANUAL_SUPERVISED: initial-trial gap — PROPOSAL, NOT IMPLEMENTED

Exact conditions: issuer review_payload requires MANUAL_CHECKS alltrue; verifier
AuthorizationGate.accept requires physical_checks[physical_cutoff,command_loss_stop,
supervised_trial] alltrue before motion_authorized. SCOPES only ultrasonic
commissioning, legacy MOTION_TEST and MANUAL_SUPERVISED. Legacy MOTION_TEST requires
commissioned+commissioning digest/UST anchor; it is not an optional-manual initial
trial route. Source selection/ARM alone cannot override Bridge signed-review gate.

If command_loss_stop means prior measured motor stop under command loss, first
physical test cannot be authorized by any existing optional-manual path. Static
ACK and fake tests must not be relabeled physical motor-stop PASS. Existing valid
physical historical acceptance could resolve this without a code change, but the
read evidence09Oct explicitly labels timeout/expiry cases isolated/no motor;
real forward+STOP recording does not independently certify that missing case.

Minimum proposed policy change, requiring explicit operator approval:
- Keep SAME MANUAL_SUPERVISED scope, signer/key/context/revoke/MUX/Bridge/API.
- Distinguish signed acceptance_stage=INITIAL_TRIAL vs full physical acceptance.
  For INITIAL_TRIAL preserve command_loss_stop=false honestly; require actual
  current physical_cutoff and supervised_trial confirmations, known core health,
  new STOP ACK/real stationary, sole owner, existing explicit operator ARM.
- Restrict initial trial to KEYBOARD, TTL<=60s and enforce <=0.03m/s, <=0.05rad/s
  in existing Bridge boundary (and MUX where appropriate), not merely CLI defaults.
- User directly operates short straight10–20cm then release/STOP; measure actual
  stopping response. No automated nonzero, auto ARM or auto-renewal. Any fault,
  timeout/reboot/reconnect revokes and requires review; never auto-resume.
- Record loaded stopping/command-loss results after actual trial. Only real
  acceptance can produce full MANUAL_SUPERVISED review. Nav2 remains out of scope.

No new ROS node/controller/Hazard Detector/Motion Authority framework. No source
change or production policy change made in this proposal. If operator does not
approve this limited schema/policy extension and no valid prior physical proof
exists, signing a full receipt is blocked truthfully; do not keep re-requesting
encoder/sonar commissioning, arbitrary hashes, or call static ACK full acceptance.

Firmware/hardware identity remains independent: reuse actual flash/uploader
receipt and real hardware/config manifest with operator continuity confirmation.
Manual scope does NOT require new serial ROM readback or sonar geometry. Disk
candidate identity alone does not attest the flashed image. No fake hashes.
