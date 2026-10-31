# P0 NAV2_EXISTING_V1 policy audit — 24/10/2026

Scope: source/docs/offline tests only. No production code/config modification,
deploy/restart, review signing, lease request, ARM, STOP, Goal or robot motion.
No repeat physical tests requested. Existing acceptance files remain unchanged.

## Finding: numeric schema is not the entire acceptance policy

1. tools/commissioning_operator_approval.py navigation_review_payload:
   NAV2_EXISTING_V1(.10) requires six true named operator attestations, each
   actual file/SHA, current session/map/context and bounded TTL. No separate
   quantitative STOPfields. NAV2_020_V2 adds speed020check and actual speed,
   stop_time_s>0, stop_distance_m>0 and clearance>stopdistance. Pure validation
   cannot establish physical truth from arbitrary file content.
2. mobile_app/web_control/app.js:828–891 uses only NAV2_EXISTING_V1. Existing
   validation checks sixcheckboxes/path/SHA and explicitoperatorconfirmation;
   no numeric STOPvalidator or implicit020profile. No frontend/backend schema
   mismatch found. STOPwording asks measured time/distance at.10.
3. That wording is consistent with existing original acceptance record:
   logs/mit_web_authority_20261020/nav2_completion/NAVIGATION_OPERATOR_ACCEPTANCE.md
   line9 explicitly requires actual stopping time/distance at Nav2 .10 under
   operating load, and clearance over distance+uncertainty/latency. The same
   .10 requirement is in nav2_backend_authorization/CHECKPOINT.md line44.
   Therefore absence of numeric fields is NOT evidence that measurement-free
   STOP attestation is currently authorized. Prior statements suggesting solely
   a wrong-profile checkbox are not supported by these original documents.
4. Odometry: original acceptance line8 requires independent distance/yaw
   comparison. 1m/5cm,90deg/5deg are expressly proposed examples, NOT hardcoded
   validation/mandatory new test lengths. Frontend labels these 'tham khảo'.
   Issuer boolean-only schema does NOT erase independent comparison requirement.

## Decision / minimal patch status

Condition for relaxing wording ('currentpolicy truly does not require measured
braking') is NOT established; existing written .10 policy states the opposite.
No production patch prepared/applied that would replace measuredSTOP acceptance
with only functionalSTOP. Such a change would be an explicit change of acceptance
policy, not a cosmetic/profile consistency fix, outside this task's prohibition
on relaxing actual safety requirements. No fabricatedPASS or re-signing.

FunctionalSTOP is supported by TOTET/video/bag, LiDAR trial completed. Those
facts remain accepted and preserved. Outstanding paperwork: quantified/defensibly
bounded stopping evidence with source/uncertainty/clearance percurrentdocument;
independent yaw/reference and matching distance measurement interval. Existing
video may support a conditional time estimate but not calibrated cm bound.
Do not ask for new physical trials. Seek only missing provenance/scale/reference
from existing records. If existing-policy intent is formally revised byoperator,
record that separately before preparing any semantic acceptance change.

After complete truthful6attestations, operator flow remains freshPIN/context→
sign&requestNAV2→freshSTOPACK/admission/lease→operatorARM separately. No runtime
GET in this audit, so do not claim present NAV2READY or diagnose sourceNONE live.

## Targeted tests

11PASS in0.06s using pure navigation_review_payload, temporary MOCKONLY files,
synthetic context and fixedtime. No key, HMAC/signing, receipt, API, ROS or motion.
- .10 accepts six attestations+proofs without numericfields; signature absent.
- Each of6false attestations rejects, includingSTOP andodometry.
- Missing file and mismatchedSHA reject.
- .20 without numericmeasurements rejects.
- Frontend uses .10, no numericSTOPvalidation, stillexplicitoperatorconfirm and
  checkbox/path/hashgates.
Tests demonstrate schema boundaries, NOT physicalacceptancePASS.

Rollback: no production change. Only this audit report/test/hash inventory and
master/contextaudit notes added. Existingevidence andsix-itemmanifest untouched.
