# Operator acceptance — PENDING_OPERATOR

Do not use V3.2 to drive before server candidate is approved/deployed and current STOP proof exists. No Codex ARM/nonzero/receipt issuance has occurred.

1. Operator controls motor power, verifies STOP/cutoff and clear area. Start at a low selected WEB speed (cap .10), not higher profile.
2. Import Coursework V3.2 in MIT; inspect Designer/Blocks and build/Companion. Import/APK not yet verified here. Login coursework is UI-only; enter real Pi PIN separately.
3. Manual: explicitly check the STOP/area confirmation then NHẬN QUYỀN LÁI. App acquires server session and requests ARM once following READY. Wait for actual server/MUX armed status. Opening app/login alone never ARM.
4. Operator briefly presses TIẾN, releases; verify stop physically. DỪNG & TRẢ QUYỀN must show pending until server NONE, not merely HTTP200.
5. Web PIN → existing source selector WEB acquires grant; existing explicit ARM control remains. Brief drive/release by operator only. Switch away from controls/logout to release; await confirmed NONE.
6. Existing keyboard command may then obtain its own valid authority. No robot/API restart should be needed for handover.
7. App close/background/BlueStacks shutdown tests initially STATIONARY only. Verify server expiry/STOP/revoke/NONE. Verify brief background/resume cannot replay touch on target Android before any moving lifecycle test.

If STOP proof, revoke or ownership fails: operator STOP/cutoff, no retry ARM and no physical PASS. Odometry stays UNTRUSTED; this does not certify mapping/navigation accuracy. HTTP remains unencrypted; not a public security certification.
