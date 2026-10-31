# Targeted verification
PASS: manifest-to-source/binary provenance; candidate YAML roundtrip and exact three-leaf semantic diff.
PASS: native CPU-only mappingWheels speed-bound and duty STOP assertions; no UART access.
PASS: production protocol accepts supported envelope, rejects .25/.30 and 251ms stale frames; NAV signed profile limits preserved.
PASS: read-only runtime parameters and single-publisher graph (see JSON).
Harness corrections: initial native compile lacked cstdint include; initial Python import root used wrong parent. Corrected only local probe files, rerun PASS. Production unchanged.
NOT VERIFIED: physical stopping distance, odometry accuracy, obstacle acceptance, actual .25/.30 speed, current real PIN/ARM/Goal. No new Goal/obstacle simulation suite run: production unchanged, prior backend14 cases retained by SHA.
