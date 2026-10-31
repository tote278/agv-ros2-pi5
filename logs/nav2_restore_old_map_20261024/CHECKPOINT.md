# Restore historical successful Nav2 map —24Oct

Exactmap maps/totet_20261010_102243.yaml/.pgm. Historicalmap_server33780
1791725627log loads exactfiles104x105/.05/origin[-1.457,-3.192,0], pairedBT33786
GoalSUCCESS11Oct13:40:53 and13:55:42UTC. Not guessed fromfilename. Operatorexplicitly
requested this historicmap, rejected23Octmapforcurrentlocation. Physicalfit must
still be checked againstrealwalls/pose; no newmapmade orfileoverwritten/deleted.

Before noowner/nolease/disarmedZERO/noGoal/WAITING_INITIAL_POSE verified.
AMCLfirst_map_onlyfalse/set_initial_posefalse. Existingworkflow LoadMap while
AMCLawaitingpose: map_serveryaml_filename setexactoldpath, load_map result0,
map_selection.py selectoldpath. No newnodes/restarts or duplicateTFowner. No
initialpose/ARM/sign/lease/Goal sent. No needrepeatlauncher agv-nav.

After APIselectedoldmap, map_revision61; /map onepublisher; /map_server and/amcl
ACTIVE, remaining6Navnodesunconfigured while existingnav2_activate.sh PID5779
waits foroperatorpose. NoSLAMnode in nodeinventory, oneAMCL. Core/mapserver/AMCL
processPID/argsunchanged. ProtectedallmapYAML/PGM anddeployedSTOPapp/issuerhashes
unchanged. NavigationREADYfalse is expected untilinitialpose/lifecycleactivation.

MapcombinedSHA023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec.
Mapevidenceentrynowreferencesselected_map_evidence.json; old23acceptance notused
fornewselection. Other5evidenceentriesunchanged; no oldapprovalreused orreceipt
signed. ExistingWeb mayautofillhistorical20Octmapacceptance foroldmapSHA; that
historicalautofilldoesnotprovecurrentpose: operatorverifybeforeattesting. Use
updatedmanifestpath/SHA forcurrentrecord; contextmustberefreshed aftermapchange.

NextWeb: reloadoldmap, chooseInitialPosemode; clickactualrobotlocation, dragarrow
alongbody+Xactualheading, reviewthenconfirmInitialPose. NoARM/GOAL. Observe
scanwallalignment and AMCLLOCALIZED; existinglifecycleworkeractivatesnavigation
servers. Then read-only nav_preflight.sh --require-localized. Ifmismatchdo not
forcepose/Goal; recorddifference. No repeatedSTOP/LiDAR/encoder/turntrial.

Rollback: bothmapsintact; selectionbeforefile saved. Ifoperatorrequestsrollback
under same noowner/disarmedZERO/noGoal condition, map_serverparam+LoadMap old
23Octpath then map_selectionselect, obtainnewactualinitialpose; neverreuse map-
boundreceipt. No wholeROSrestart. All runtime/evidencechanges recorded here.
