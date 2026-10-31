# Web — revised010policy (STAGED, not deployed)

Không dùng wording mới để tick form cũ. Chỉ sau triển khai đồng bộ và runtimeNAV2ready.

| Review | Trạng thái |
|---|---|
| map_environment_verified | VALID |
| supervised_navigation_trial | VALID |
| physical_cutoff_verified | REUSABLE |
| odometry_validated | PARTIAL_PENDING_OPERATOR_REVIEW |
| stop_under_load_verified | EVIDENCE_SUFFICIENT_UNDER_REVISED_010_POLICY |
| costmap_obstacle_verified | EVIDENCE_SUFFICIENT_UNDER_REVISED_010_POLICY |

## map_environment_verified

Path: `/home/nhomtote/robot_ws/logs/nav2_review_evidence_20261023/map_operator_acceptance.json`

SHA256: `0a5d69a6750fbb1882fda3bc90a4d47ee804cb71d56e0a5d438b3cb5b085988e`

## supervised_navigation_trial

Path: `/home/nhomtote/robot_ws/logs/nav2_review_evidence_20261023/operator_readiness_confirmation.json`

SHA256: `0718532c6ed0b88049ef02b85252785eafca25d8f51cde24116516e7d47b4e73`

## physical_cutoff_verified

Path: `/home/nhomtote/robot_ws/logs/manual_policy_20261018/local_keyboard_113555Z/approved_operator_review/review.json`

SHA256: `fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a`

## odometry_validated

Path: `/home/nhomtote/robot_ws/logs/nav2_acceptance_20261024/straight_stop_evidence.json`

SHA256: `925d1fb0659343deb5a5d997ba319b48eb890c0ad2c12e0c1995c86b94d4a67b`

## stop_under_load_verified

Path: `/home/nhomtote/robot_ws/logs/nav2_functional_stop_policy_20261024/functional_stop_evidence.json`

SHA256: `d8dc134d537722d3e99d9e0888c1ad14c16bbf5159b6aa8f9f01eb1e1c87840f`

## costmap_obstacle_verified

Path: `/home/nhomtote/robot_ws/logs/nav2_functional_stop_policy_20261024/costmap_review_evidence.json`

SHA256: `e6f78a5cdd66735a8fb3d417ab2577ccdc9aa2249a582db09857f30828a280cb`

Odometry remains the physical-evidence blocker: existing independent yaw/provenance and distance interval alignment not resolved. No repeated trial requested. Runtime currently MAPPING/NOT_READY; do not selectNAV2 or change mode automatically. After deployment and NAVIGATIONREADY/IDLE, operator opens freshPIN/context, enters verified6proofs and ticks onlytruechecks, then signs&requestsNAV2; freshSTOPACK/lease/ARM/Goal remain separate protected operations.

## Deployment supersedes staged status above
Policy live after APIrestart20531; STOP/costmap pathSHA auto-fill on LẤY CONTEXT when bothfieldsblank, noautocheck. RefreshWeb/loginPINnew. Odometry stillpending; do not signallchecks prematurely.
