# TOTET Hybrid AI — safety validation

SOFTWARE_SHADOW_ONLY_PASS; không chứng nhận physical stopping/avoidance.
MotorOFF theo operator, không đo công tắc; ARMfalse GET trước/sau.

## Bằng chứng không có control authority

- GuardedNode resolve name trước create, chỉ 7DiagnosticArray và1MarkerArray
  allowlist /ai. Sai topic/type/remap tới /cmd_vel bị reject trước tạo publisher.
- ROS typed serialization thật và graph domain181 được kiểm tra. Live domain7
  observerPID24603 có đúng8publisher; control publishers before/during giống
  nhau. Tồn tại subscription /cmd_vel_nav không phải command publication.
- Không Action Client, Goal/InitialPose/ARM/STOP client, motor/velocitypublisher.
  Một client Trigger /ultrasonic/status đọc; TF listener và type-description/
  TFgraph service đọc. Parameter writes services/rosout/events không được bật.
- Missing/invalid/stale/timestamp/TF/QoS giữ gate đóng; geometryunknown không
  CLEAR. AI output hết hạn theo input cũ nhất; optionalrequired mất→withhold.
- TEST_ONLY/historicalpolicy không được promote; chưa modelaccepted, khôngtrain.
- Dashboard GET-only, không control forms/buttons/POST route; HTTP limits;
  disconnect/stale bỏ LIVE/sensor/model/chart cũ. Fixturelabel tách nguồn thật.
- Fixture ROS domain181; OFFLINE/SYNTHETIC configuration bị từ chối domain7.
- Tools stop chỉ pidfd của process khớp PID/starttime/bootid/token/argv.
  Không broadkill/restartservice; boundedobserver stop và không cònprocess.

106tests PASS; browser desktop/mobile PASS; live10snapshots PASS.
Chi tiết tests.xml/full_suite.log/dashboard_browser.json/live_observer_evidence.json.
Production sourceSHA baseline 14file khớp; không sửa production controller/Web/firmware/GPIO/TF/STOP/watchdog.
Không serial access/flash/reboot/ARM/Goal/nonzeroCMD, training hoặc autostart.

## Còn BLOCKED / NOT_TESTED

PretrainedDL/RL, physicalAI avoidance, liveAI/Nav2 disagreement, mount/FOVreview,
qualitygroundtruth, load khi Nav2 chạy và end-to-end motion safety chưa nghiệmthu.
Không bypass commissioning/guard; không đổi DWB sangMPPI. Triển khai control
và mọi thử motion cần operator duyệt riêng sau engineering validation.

## Cập nhật Phase 2 — 15/10/2026 UTC+7

Số106tests và runtime/PID phía trên là snapshot Phase1. Package đã harden sau
independent audit7findings;116PASS/build/browserPASS,5modules+10regressions mới.
DL/RL pretrained vẫn BLOCKED,0acceptedartifact; production không đổi.
Xem [Phase2 audit](HYBRID_AI_PHASE2_AUDIT.md), [artifact gate](HYBRID_AI_ARTIFACT_VERIFICATION.md)
và [bàn giao/commands](HYBRID_AI_PHASE2_NEXT_STEPS.md). Dashboard8787 hiệnSTOPPED.
