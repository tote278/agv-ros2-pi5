# One-command local keyboard — REVIEW REQUIRED, NOT IMPLEMENTED

Existing root keyboard UI regression already fixed by preceding 2-tool patch.
Current physical approval absent, source NONE, ARM false, zero output, core fresh,
commands enabled, graph_errors empty (runtime_readonly.json). No runtime actions.

Actual remaining dependencies:
- protocol.py:90 requires sole agv_mobile_api authority publisher. A keyboard
  direct publisher on /command/control would cause an owner fault, not solve it.
- agv_mobile_api.py:2141 motion_enabled and :2181 source_selection_live require
  valid PIN token + WebSocket ownership; :2165 source_selection_gate requires
  exactly one authenticated connection. Removing only UI prompts cannot select/ARM.
- official issuer :56 requires named approved review/motorOFF/ARMfalse; :91 and
  Bridge commissioning_authorization.py:240..255 require truthful cutoff,
  supervised trial, direct standstill observation and odometry-untrusted acceptance.
  No accepted receipt exists, so auto-setting these true on startup would fake it.

Minimal proposed operation contract (awaiting explicit operator response):
1. Existing API remains SOLE /command/control authority, existing MUX sole /cmd_vel.
   Foreground operator terminal authenticated by existing private operator key;
   source lease/heartbeat managed through that API, no Web/PIN steps for terminal.
   Do not create fake PIN sessions, another controller/service or control publisher.
2. Opening terminal = UI/zero/disarmed only. Explicit on-screen statement makes
   FIRST deliberate drive key both a real operator safety attestation (directly
   observing standstill, physical cutoff ready, supervised clear area, accepts
   odometry UNTRUSTED) and a request to sign/admit existing profile and ARM locally.
   No claim that software sensed motor power/cutoff/physical standstill; no fake
   RPM/stationary or reused historical observation. Motor-OFF issuer assumption
   must be handled explicitly in the approved local workflow, not set true falsely.
3. Use existing issuer/key/boot/source/epoch/connection binding and bounded TTL.
   Keep core transport/STOP ACK/watchdog/deadman/motor fault checks, STOP before
   source switch, fresh key after handshake; no replay of the pre-handshake input.
   No takeover of an armed/active owner, no auto restart after STOP/fault/expiry.
   Any further activation must be an intentional fresh operator action, not OS
   repeats held across a stop. Exact retry policy must preserve this distinction.
4. Keep keybindings and .03 initial/.20 forward/.03 reverse/.05 angular caps.
   Terminal has no true key-up; existing repeat-based deadman is bounded250ms,
   not instantaneous physical key-release detection. Never claim zero-latency STOP.
5. Prepare host changes only after agreeing the action/attestation contract;
   no production reload/receipt/selection/ARM/nonzero by Codex in this review.
   User requests syntax-only, no suite/newtests or old builds. Such checks cannot
   certify a safety workflow or physical stopping; report NOT_TESTED honestly.

No source files changed this review. SHA of existing related files stored.
No firmware, encoder, sonar, ROS mapping/Nav2/AI work. No tests or builds run.
Daily context check remains incomplete; no full historical reread/fake receipts.
Question sent once via async tool: approve first-drive-key attestation/localARM
contract or retain separate confirmation. No answer is assumed by elapsed time.
Skill brainstorming requires design assent before implementation; linked in reply.
