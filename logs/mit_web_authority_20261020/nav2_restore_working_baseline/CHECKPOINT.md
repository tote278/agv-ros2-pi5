# Restore working Nav2 baseline — 2026-10-20T15:44:15.457506+00:00

## Đã thực hiện
Boundedsimplification đãđượcuserphêduyệt, khônghệthốngmới. Skillssystematicdebugging/brainstorming/TDD/verificationđượcáp dụng; yêu cầutựlàmphầnmềmcủauser thay thếviệcxinduyệtthiếtkếlặptrongskill. Norefactorauthorization. ReusedAGENTS/master/currentcheckpoints/evidencematrix; historicalNavrawGoal/controller/map/Bridge/launch+backupAPI/config11/10đối chiếu trongOLD_NEW.md/fullSHAold_baseline_sha.json.

DEPLOYED **2productionstaticfiles**, app.js+index.html, +55/-24lines (diff_stats.json/changes.diff), khôngAPI/ROS/service/build/reload. This isworkflowduplicationfix, notclaimallmissingphysicalevidencewasadministrative. Existingissuer/API/MUX/Bridge/Pi/map giữ11guardedSHA (unchanged_guard.json). Ngày11/10WebActionGoal→DWB/smoother→cmdvel/BridgeLegacy; ngày20/10existingMUX/adapter/strictboundary/signedNAV2 đượcgiữ. No oldlauncherrollback.

## Hợpnhất đúng phần thừa
- KhiLẤYCONTEXT/NHẬNQUYỀN gặpmissingreview, mapacceptance20/10đượctáidùng chỉvớicombinedmapSHA023bf021…4264ec, exactevidencefileSHA767786…bced. Khôngđòingười dùngchépfileSHA/tickmaplại. Serverofficialissuer vẫnvalidatefileSHA. Đổimaphash clearreusedmapcheck/path; khôngreuseoldmapPASS. Useruncheckmapđượcrespectkhirefreshcontext.
- Cutoffapprovedreview18/10fba7…6b5a đượcđiềnsẵnpath/SHA, **khôngtựtickphysicalcutoff**. Operatorchỉadoptcutoffcũnếuvẫncònhiệulực; khôngtesthardwarelạimặcđịnh. KhôngoverwritepathSHA dooperatorđãnhập. Missingodo/STOP/costmap/supervisionchecks giữfalse, khôngfakeRPM/stationary/evidence.
- Explicitbutton **KÝ REVIEW & NHẬN QUYỀN NAV2**: singlepending→freshPINboundcontext→validateactualchecks/files→existingreviewPOSTofficialissuer→existingselectCommandSourceNAV2. Removedseparatecontextstep/prerequisitecachedcontext vàbấmselectlầnnữa. ChuỗibackendSTOPACK/authorize/SELECTEDgiữnguyên; errorissuer/context/PIN/sourcebusy vẫnthrowreason, neverARM/Goal. Doubleclickkhôngsign/selecttrùng. Khôngnewscope/token/profile/issuer/TTLchange; TTL120default/≤300/native5sACK giữ.

## Targeted verification
- red.log: expectedfailMissingreusableNavigationEvidence trướcpatch.
- green.log: **10newfocusedJSgroupsPASS**, actualextractedUIfunctions: correctmapreuse/wrongmapclears/nooverwrite/noautootherphysicalchecks; freshcontextnotcached; issue→selectexplicitrequestonly; pendingguard; physicalPENDING/PINexpired/signerrorfailclosed; noARM/Goal. Script syntaxnode--checkPASS.
- api_integration.log: **1newintegrationcasePASS1.13s**, actualAPI/officialissuer/verifier/tempHOME/testkey+fakeR1transport, realexistingmap/cutofffileshashread-only. Cutofffalse→NAVIGATION_EVIDENCE_REJECTED/noowner/no receipt; explicitFAKEoperatoradoptscutoff+syntheticotherchecks → signedNAVreceipt → sourceWAIT_STOP→fakeACK→SELECTED/currentnativeNAVscope, STILLARMfalse. No productionreceipt/secret/PINwritten/readout. Notphysicalacceptance. Nohistorical45/59/21/fullsuite.
- RuntimefinalJSON actualAPIrosreadytrue/mockfalse/NAVIGATION/map10/10/AMCLLOCALIZED/Navready; MUXSTOPPED/sourceNONE/disarmed/outputZERO, nativeauthorizedfalse. Anonymousserved/controlGET+SHAversionedJSexactmatch=702652f4974927ccd2790e0a4508a9d4b1924f73691f0f65b4e10e0bb62b20ec. NoPIN/ARM/controlPOST torealrobot. Staticchangeserverreadsfilesdirectly; noMOTOROFFinference/reload required. BrowseruserneedsCtrl+F5; actualPINclaim/handoverNOT_VERIFIED thisturn.
- FullfakeGoal/feedback/Cancel/STOP/revoke path receipt remainspriornav2_acceptance/fake_chain.log1PASS; backendSHAunchanged, notrerunwholehistoricalsuite. ActualGraph/preflightfromimmediatelyprecedingnav2_final_recovery ishistoricalreusedinthisturn; freshpostpatchtopologycheckrecordedseparatelywhenperformed.

## Chính xác còn chặn gì
CurrentNAV2signedreceipt **NOT ISSUED**; source **BLOCKED/NONE/STOPPED**; ARM **FALSE**. Softwaredupeproceduresfixed, nhưngkhôngtựxóaprotectionsautonomous. **Mộtđiềukiệncuốilà reviewNAV2đượcoperatorphêduyệtthậtvớiđủevidence**: independentdistance/yaw +loadedSTOPtime/distance/clearance +labeledcostmap/obstacleacceptance cònthiếusốđo; cutoffcũ/supervisionoperatoradoption cònPENDING. Cáccon khôngđượcgiấu thànhchỉthiếuPINhaytickbox. Khôngcalibrate/inspectencoder. DùngDUYNHẤT../nav2_acceptance/CHECKLIST.md vàcapture.sh hiệncó, khôngtạochecklist/logger mới.

Nav2V2historicalGoalSUCCESS11/10verifiedrawlogs; Nav2V3.2physicalGoal **NOT VERIFIED**. CóvalidreviewthìflowrútgọnPIN→receiveNAV2(SIGNED/STOPACK/SELECTEDinbackend)→operatorARM→preview/confirmGoal→feedback/CancelSTOP. NoagentARM/nonzero/Goal/initialpose/prioritySTOP/kýphysicalapproval. SpeedNAV2_EXISTING_V1.10unchanged. Không chứng minhloadedstopchỉbằngstaticACK.

## Rollback / docs
Backup2files/beforeSHA/afterSHA/diff/ROLLBACK.md đủ; rollbackNOT_EXECUTED. Masterprependcheckpoints, alloldrecords/PASS/mapsgiu. NoGitmetadata inworkspace; dùngexactSHA/difflib/backup, khônggitreset/commit. DailybroadauditINCOMPLETE (userexplicitfocusedwork), khôngtựackEOFmọifilelịch sử.

Fresh postdeploy topology: cmd_vel publisher1totet_command_arbiter/subscriber1cmd_vel_usb; command/control publisher1agv_mobile_api/subscriberMUX. API104724, USB0Bridge57125/USB1LiDAR8856 unchanged. final_verification.json actualHTTP+anonymousWSpong/telemetry, noowner/disarmed/ZERO; no process reload.
