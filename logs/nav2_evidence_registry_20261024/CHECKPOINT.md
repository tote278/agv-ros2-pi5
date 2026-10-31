# NAV2 persistent evidence registry — deployed24Oct

Productionfiles: mobile_app/backend/navigation_evidence.py (new),
mobile_app/backend/agv_mobile_api.py (readonlyGET route),
mobile_app/web_control/app.js (backendautofill/status/manualattestation),
config/nav2_evidence_registry.json (persistentPi catalog).

GET /api/v1/navigation/evidence is read-only/no-auth like existingstatus; accepts
no filepaths/writebody, does not createcontext/receipt/lease/ARM. Always no-store.
Only trustedlocalprovisioning writesregistry atomically(temp+fsync+replace+dirfsync).
Registryvalidated schema/version bounded1MiB; evidence docs bounded2MiB, absolute
canonicalpaths confinedworkspace (symlinkescape rejected), SHA recomputed from
actualfile; missing/tamper returnsMISSING, no PASS. Backend choosesmaprecord by
actual selectedmapSHA; unknownmap nofallback towrongapproval. Existing23Octmap
record PARTIAL becauseoperatorrejecteditforcurrentlocation; old10Octmap has
historicalacceptance+restoration+latestoperatorLOCALIZED statement, reviewer
stillmustconfirmrealfit. No physicalmetric/approval fabricated.

Knowncatalogs persisted acrossprocess/browser/PIN/reboot; nolocalStoragedependency.
NoHTTPwriteendpoint; trustednewrecords provisionlocally only. Do notmanually edit
hash to hide changedcontent; inspect newevidence then atomicallyprovisioncatalog.
F5/newtab loadsGET atstartup, drawer/context loadsagain,10s refreshautomatically
selects maprecord. Requestsequence discardslatecallbacks. Filledvalues update only
ifunchanged sincepreviousautofill orbothblank; manualedits preserved. Mapchanges
clearoldmapcheck/context/approvalconfirm andreplacewrongmaprecord. Partial/Missing
neverautocheck; allVALIDchecks also defaultfalse andremainoperatoractions.
Signingform rejects registryPARTIAL/MISSING; existingissuer/freshcontext/sixchecks/
SHA/STOPpolicy/signedreceipt/MUX/ACK/lease/ARM/Goal unchanged. Old hardcoded
mapautocheck was removed, not carried forward.

Currentcatalogstatus: ODOM PARTIAL; STOP/cutoff/costmap/map10Oct/supervision VALID
foroperatorreview, NOTsignedPASS. Odomstillneedsactualexternalangle/method for
24Octturn and matchingreferenceinterval for58/65cmdistance. No request forrobot
rerun/encoderwork. Rawbags/video/maps/historyuntouched. CurrentmapsSHA:
023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec.

Deployment gates verifiedIDLE/LOCALIZED/READY/noowner/ARMfalse/ZERO/noGoal. Only
agv-mobile-api restart, PID19224 after; allobservedcore/Nav2processPID/args
unchanged. AfterREADY/LOCALIZED/IDLE8active retained, noowner/disarmedZERO.
Productionapp.js parsed byNode24 andliveChromium; PythoncompilePASS.

Tests:11registrytargetedPASS (all6SHAfalse, missingfiles, symlinkescape, failedwrite
preservesregistry, unknown/othermap, partialkeepspath/hash, repeatedreaderloads).
24STOPpolicyvalidatorregressionsPASS (2oldfrontendstructuretests deselected because
hardcodedautofillintentionallyreplaced; theirbehavior coveredbylivebrowser).
LiveChromiumPASS: sixautofill/F5/newtab/drawer/manualeditpreservation/partial/
noautocheck, simulatedmapchangeclearswrongmap, zero nonGETrequests/zeroJSerrors.
Simulatedmapchange intercepts browserfetchonly; productionmapnotchanged.
RealPINlogin/relogin notexecuted (noPIN/sign requested); endpointworkswithoutPIN,
startup/newcontextreads samepersistentdata. OSreboot notperformed: persistence
verifieddisk+atomicwrite+newreaders+APIrestart; no claim actualreboottestPASS.
Browser binaries alreadycached; temporaryplaywrightpipattemptcancelled; used
existingNodeWebSocketCDP/Chromium, no systempackageinstallation.

Operator: F5→openNGHIỆMTHUNAV2 (no path/SHAcopy), loginPIN/freshcontext whenneeded.
ReviewmissingODOMreference, supplyexistingmeasurementfacts; aftervalidrecord
provisioned, operatorattests6checks and clicksKÝREVIEW&NHẬNQUYỀNNAV2. NoautoARM.
Expiryrequiresauth/signagain butneverinputunchangedevidenceagain. Mapcurrent
visualconfirmation remainsoperatorresponsibility even ifcatalogVALID.

Rollback: atsameIDLE/disarmedZERO/noowner restorebackup app.js/agv_mobile_api.py,
removeonlynewGETmodule ifunused, APIrestartonly. Keepregistry/evidenceon disk;
neverdeletephysicalrecords. NoROS/Nav2restart orsource/motionchanges.
