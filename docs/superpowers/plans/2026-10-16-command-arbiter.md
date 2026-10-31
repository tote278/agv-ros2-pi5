# TOTET command arbiter — design và kế hoạch offline

Scope user: implementoffline/targetedtests, không restart/serial/motion/encoder audit.
Một output /cmd_vel của /totet_command_arbiter; Bridge subscriber duy nhất.
Private inputs /command/input/web|keyboard|nav2 dùng String JSON v1 cóleaseid/seq/
wallstamp/SIvelocity; NAV2adapter chỉ nhận TwistStamped hoặc DDSsource_timestamp
fresh trên /command/nav2_raw, không Action/Goal/ARM client.
Control /command/control: HMAC32byteprivatekey, select/renew, leaseid/source/seq/
stamp/armed/context/generation; generation bound at explicit select, rotate on STOP/revoke. Web PIN/operator chọn nguồn explicit, không autoselect.
Stop /command/stop Booltrue từ mọi nguồn, revokelease và zero; renewkhôngresume.
Lease/control TTL.30s; commanddeadman.25s sau frame đầu; idleARM alwayszero; clockskew<=.05; +.10/-.08/±.30bounds.
Switch clearscache, zerooutput, chờ driverSTOPACKmtime>=switch plusstationaryTEL
(.5sfresh), timeout1s thu hồilease. TrướcARM/newsource không replayoldcommand.
Healthphải freshbridge.5s/commissioningbothflags/hardwareverified/unlatched,
controlsignedcontextmatchhostboot/connection/approval/sourceSHA; defaultkeyNone
chặn authority. LegacyPIN/ARM/STOP/watchdogchecks không giảm. TrustedlocalUID/
DDSdomain hiện hữu; token làgeneration, khôngSROScybersecurity. Graphallowlists
chặn rogue/duplicatepublishers, outputremap bị từchối.
Bridge migrationopt-in require_command_arbiter readonly; legacyconfig/runtime
không đổi trướcdeploy. Thêm STOPsent/ACKmtime và stationary vào status, không
thay UARTencoding/STOP/watchdoglogic/encoder. Web monitoring giữmap/TF/canvas,
filteredscanhiểnthịfresh fallback raw cósource label. Web+keyboard không /cmd_vel.
Nav2 migrationremap tất cảmotoroutputs to raw input; DWB/paramsproductiongiữ nguyên.

Tasks native implementation đã được user yêu cầu:
- [x] Purelease/protocol core; RED→GREEN invalid/replay/STOP/switch/deadman/clockcases.
- [x] ROSNode+NAVadapter; graph/remap/healthfailsafe, isolateddomain181 integration.
- [x] Webclient/input/status/explicitsourcePOST, keyboardconsumer, strictpreflight.
- [x] Bridgeingress migrationguard+ACKmetadata; targetedregressions.
- [x] UI sourcecontrol + filtered2Dscan; offline desktop/mobilevalidation.
- [x] Syntax/stagedcolcon/targetedtests; SHA/backup/diff/checkpoint/handofftopicdiagram
  và migration/rollback. No claimMOTION_READY.
