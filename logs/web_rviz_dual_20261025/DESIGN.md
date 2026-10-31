# Dual Web/RViz — baseline protected, candidate offline only

Operator confirms repeated actual RViz Goal success; preserve this fact, MUX ZERO
fix, all acceptance, map, AMCL/EKF/LiDAR/Bridge/MUX/PIDs and Nav2 parameters.
No candidate file is installed or served automatically.

Code-proven constraints:
- Existing BT subscribes directly to /goal_pose; no API-only selector can prevent
  a ROS RViz click preempting an armed Web Goal. Cancelling after receipt is too
  late to be admission control. Candidate reuses existing API ROS subscriber and
  forwards to the SAME native BT via one admitted topic only for RVIZ mode. This
  needs one controlled BT remap/reload. It does not change RViz GoalTool /goal_pose,
  native preemption, cmd_vel or any planner/controller. No new Goal framework.
- Existing AMCL directly subscribes /initialpose. Cannot guarantee safe RViz
  InitialPose while armed without gating its INPUT. Candidate RViz config sends
  PoseEstimate to existing API gate topic then existing AMCL initialpose publisher.
  AMCL unchanged. Old WSL config must explicitly load candidate tool topic before
  treating RViz localization input as gated. No claim arbitrary ROS client blocked.
- Current command_state FAULT despite Nav2READY/noGoal/disarmedZERO. Per operator
  deploy rules keep STAGED until operator official STOP/ACK and IDLE verified;
  no auto fault reset, no live BT/API/ROS restart, ARM or test Goal.

Plan: stage all edits in candidate/, RED/GREEN targeted HTTP/ROS-callback/JS tests,
planner-only Web preview using existing ComputePathToPose client; same lease/epoch
ARM continuation distinguished from first admission with fresh Bridge motion-zero
ACK still mandatory at motor boundary. Mode bound to one source grant. Explicit
mode switch uses existing STOP/release barrier (no automatic reacquire/ARM).
Existing STOP button renamed/help for relocation; wait noowner/disarmed/PWM0 before
operator moves or places initial pose; clear obsolete previews/epoch on placement.
No new auth signer, command publisher, separate controller, node or MUX.

Deploy remains gated on STOP acknowledgment + controlled native BT admission route
activation. Current baseline runs untouched while patch/tests are prepared.
