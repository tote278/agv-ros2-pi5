# ODOM acceptance completed from direct operator reference —24Oct

Source: latest direct TOTETmessage explicitly supplies approximate90deg external
body-heading reference and accepts relative accuracy for Nav2. RecordedUTC and
UTC+7 timestamps are statement-recordingtime, not invented experimenttime.
operator_odometry_confirmation.json preserves exactstatements, method andunknown
uncertainty. No instrumentaccuracy or precisegroundtruth inferred. No newphysical
trials, calibration or source/policycodechanges.

Existingbag20261024T101052_774337Z_turn andpreservedanalysis hashes reverified.
Wholebagwheel56.3629/EKF95.2271/gyro94.8059deg; differences5.23/4.81 toapproxnominal90
referenceonly. GyroisEKFinput; noindependentIMUvalidationclaim. Wheel discrepancy
retained, not hidden. Straight58/65cm operatorfigures andmatchedcommandwindows
referenced; precisephysicalendpointalignment unknown; calibrateddistanceerrornull.
Operator's acceptance completesrelativeaccuracyreview for existing.10supervised
profile, not a claim ofpassinghard5degtolerance/precisepathaccuracy or.20approval.

Newimmutable odometry_accepted_evidence.json aggregates operatorconfirmation and
allpreviousfiles; oldPENDINGrecords remainhistorical unchanged. Registry updated
atomically viaexistingwriter, odometryrecordonly; othercommon/maprecordsexactly
unchanged. Existing evidence_for_web.json updatedaccordingly. CSVturn records
90approx + method, no fabricatederror; straightnotesrelativeacceptance+limits.
Backendhotreadsregistry, noAPI/ROSrestart. Sourcepolicy/runtimeprotections unchanged.

Verification: liveGETmanifest6/6VALID, sixactualfileSHA andnestedsourceSHAverify,
correctoldmapSHA023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec.
Chromiumlive: sixautofill/F5/newtab/drawer/operatoreditpreserved/mapchangesimulation,
6VALID, allcheckboxesunchecked, noPOST/JSerrors. Actualmapnotchanged.
GETreadinessafter: NAVIGATION, READY/nav2_active=true, LOCALIZED,8/8ACTIVE,IDLE,
noGoal/cancel, noowner/ARMfalse/outputZERO; MUXgeneration unchanged. API19224
unchanged. NoPIN/receipt/lease/ARM/Goal requestmade. No oldPASSsuites rerun because
only factualevidence/catalog changed. Currentreadiness andbrowser data saved.

No remaining evidenceblocker for operatorreview undercurrent.10policy. Authority
stillrequiresfreshPINcontext, operator6attestations+explicitreview, issuerreceipt,
STOPACK/Bridgeadmission/MUXNAV2SELECTED. VALIDcatalog doesnotgrantsignedauthority.
WEB_REVIEW_TABLE.md listsactualsixpairs andexactbuttonflow. No repeatedSTOP/
LiDAR/Mapping/straight/encoder/turn requested. Operatorreadytogoalshortsupervised
onlyaftervalidlease/ARM andexplicitGoalconfirm.

Rollbackfactualrecordlink only ifneeded: registry.before.json andmanifestbefore
saved, previousCSVcopy preserved. Do notremove originalmeasurements/recordings.
No executable/configruntime rollback or restartneeded.
