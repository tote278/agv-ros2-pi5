# INITIAL_TRIAL speed0.05 — OFFLINE PASS / NOT DEPLOYED

User requested offline preparation of0.05m/s linear cap; angular0.05rad/s unchanged.
No operator receipt accepted at intake, ARM=false/sourceSTOPPED/outputzero; blocker
MANUAL_APPROVAL_OR_TRANSPORT_PENDING. No evidence of motor torque deficiency.
No receipt signed or loaded, no nonzero, no runtime reload, no key/PIN change.

Changes: existing signed fixed linear limit .03→.05 in AuthorizationGate (issuer
imports it; Bridge checks same constant) and existing MUX metadata validator.
Absolute linear bound .05, angular .05; test covers ±linear/±angular. Existing
teleop --linear0.05 is supported; default/global limits remain unchanged. No PWM,
firmware, encoder, sonar, STOP, watchdog, deadman, lease or TTL change.
19 targeted testsPASS/31deselected; old42suite not rerun. StagedBridge+MUXbuildPASS
4.59s and stagedimport/syntaxPASS. Old0.03 signed-limit metadata is rejected by new
verifier/MUX; no receipt upgrade or relabeling, no limiter bypass.

## Deployment boundary — NOT EXECUTED
Wait for operator confirmation deployment condition: motor OFF and robot disarmed.
Keep sourceNONE/outputzero; verify fresh stationary/STOP ACK + owner identity.
Only exact current Bridge+MUX owners reload; preserve API984/EKF6641/C16837/
SLAM7646/TF/PIN/maps. Requery PIDs, never blindly reuse these numbers.
Pinned script files start_mux_NOT_EXECUTED.sh and start_bridge_NOT_EXECUTED.sh
source this build's install/setup.bash. Use controlled owner-safe procedure from
initial_trial_deploy_20261017T154209Z; never run whole mapping launcher or a second
Bridge/publisher. Each old owner must release before replacement.
After approved reload verify source fingerprint from staged_import_syntax.log,
new epoch/connection, sole MUX /cmd_vel, mapping/coreTF, R1/newSTOPACK/zero/ARMfalse.
No signing/source/ARM/motion is included in staging deployment.

Current RAM is STILL0.03 policy/fingerprint2ce9cd...619b, while disk issuer/new
staging use0.05. Do not issue/load a0.05 receipt against the old runtime. Do not
mistake current live source context for new policy acceptance.

## Receipt and actual keyboard trial after approved deployment
Preserve actual FW/HW evidence from approval_ready_20261017T160159Z/evidence_review.json.
Operator cutoff/supervision/current continuity acceptance still required. Initial
command_loss_stop staysfalse; no fake physicalchecks. Use existing official issuer,
no custom signer or new key. Operator PIN/WS selects KEYBOARD disarmed; immediately
resample current boot/source/epoch/connection, reviewtimestamp and sourcelease.
New INITIAL_TRIAL payload must sign limits {linear_m_s:0.05,angular_rad_s:0.05},
TTL<=60s/KEYBOARDonly. Oldreceipt cannot be reused/edited. Official serviceacceptance
and newSTOPACK must be verified before operator independently ARMs.
Only after accepted approval/physical checks/operatorARM, operator runs:

```bash
./tools/manual_teleop.sh --linear 0.05 --angular 0.05
```

k/Space prioritySTOP, Ctrl+C STOP+exit; no automatic nonzero. Physicaldistance10–20cm
measured by operator; stop on any unexpected motion/fault. Official revoke remains
/robot/revoke_motion. No claim of physical performance from synthetic tests.
Previous0.03 guides/evidence are historical; this note supersedes only speed.

Rollback if approved deployment fails: keep motorOFF/disarmed, stop only exact new
owners; restore ONLY production files from this directory's backup (save new files
first), then use prior initial_trial0.03 overlay. Old overlays are symlinks tosource,
so prefix switching alone is not rollback. Preserve receipts/logs/maps/history; never
auto-reuse old receipts. Verify new context/zero/STOP after rollback; no whole stack.
