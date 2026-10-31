# MAPPING020 flash/host deployment — 2026-10-17T18:11:57.164448+00:00

Explicit operator confirmed MOTOROFF and physicalSTOP/cutoffready, approved app-only
flash + exactowner hostdeploy. No receipt/signing/ARM/nonzero permission; none sent.
No rebuild or old/new unit suite rerun; all source/artifact SHA matched receipts.

## Actual deployment
- Saved PID/UID/startticks/currentboot/USB/graph/source SHA/rollback artifact.
- Stopped exact old Bridge launch14174/child14228 and MUX14005/children14058/14059.
  ROSlaunch escalated Bridge shutdown as in historical receipts; logs retained.
- Verified CP2102serial0001 USB0 physicalpath and ESP32 MAC20:50:0d:14:bd:bc BEFORE
  write. ReadMAC in ROM, no secondowner. Application-only0x10000,296912bytes,
  SHA01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe,
  esptool HASH VERIFIED. Erase0x10000..0x58fff only; no NVS/bootloader/partitions.
- New MUX+adapter from keyboard_adjust_20261017T175829Z, Bridge from
  source020_20261017T173737Z; loaded_owners_after.json records actualcurrent PIDs.
  API984/EKF6641/C16837/SLAM7646/staticTF4520 unchanged startticks; PIN/maps retained.
- First graph probe preceded DDSdiscovery: UNKNOWN captured, waited for samealive
  MUX, no duplicate restart. First Bridge32703 saw no coreTEL/ACK after initial
  esptool hardreset. Stopped exactlaunch32625/child32703, USBreleased; reused approved
  application reset/passive capture (releasedDTR/RTS,HUPCLclear),1HELLO+355TEL/IMU/UST,
  zero serialbyteswritten/PWM0/STOPtrue. No reflash/sourceedit. Restored oneBridge.
  First line-state stall rootcause is NOT proven; preserved logs, not fake clean.

## Final minimal live acceptance
FLASH_PASS/HOST_DEPLOY_PASS/MAPPING_STATIC_PASS. SoleMUXpublisher/oneBridgecmdvel
subscriber, stricttrue/BridgeTFfalse/OPTIONAL_TELEMETRY. Newcurrentcontext/source
fingerprint31b6c1a2...8a619a0b. STOPACK44.75ms, pendingfalse,
stationarytelemetrytrue/freshcore/PWM0/UARTERRcount0/ownerfaultfalse.12swindow:
odom/EKF~20Hz, scan_filtered~10Hz,7mapmessages and requiredTFpairs preserved.
No nonzero observed; settledTwistmessages=0 because idlezero is not
republished20Hz; authoritative MUX.last_output[0,0], serialPWM0/ARMfalse confirmed.

Profile implementation deployed, NOT activeauthorization. commands_enabledtrue,
sourceNONE/leaseNONE, command_profileNone/limitszero until real acceptedreceipt.
Manualapproval NOTSIGNED/NOTLOADED/NOTACCEPTED; ARMfalse. Physicalspeed0.20 and
loadedSTOP NOTTESTED, no motion/encoder/sonarcalibration/Nav2/AI work.

Keyboard script keeps oldmovement/STOP keys, starts0.03/max0.20, +/= orw +0.02,
- orx -0.02, STOP/disarm/timeout resethighspeed. Actualforegroundkeyboard NOT
started byCodex; operator starts only after separate motionapproval/operatorARM.

## Stop boundary / next session
STOP HERE asoperator requested. Do not autoissue receipts/selectsources/ARM/drive.
Firmwareidentity evidence now COMPLETE for actualthisdeployment: MAC+appSHA+
uploaderhashverify+actualboottelemetry. Reuse it, do not flash/readback again merely
to make newapproval. Before any future issue resample actual current boot/source/
epoch/connection and sourceKEYBOARD; no snapshotcontext is a reusablegrant.
Physicalchecks need actual operator review, no falsePASS. Existing key/PIN remain.
Rollback sources/images preserved per previousdeploymentplan; no rollbackneeded.
Evidencefiles: operator_approval.json, owner_snapshot.json, sourceSHA_before/after,
esp32_identity_read_mac.log, flash_write.log/flash_exit.json, application_boot_*,
loaded_owners_after.json, protected_owners_unchanged.json, cmd_vel_after.txt,
steady_final/,api_after.json,deployment_result.json. No secretsprinted.
