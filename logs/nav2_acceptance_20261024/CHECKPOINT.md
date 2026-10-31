# NAV2 evidence update — 24/10/2026

Scope: offline analysis only. No ROS replay/node/ARM/Goal/signing/restart/config,
encoder calibration or map change. No repeat physical trials requested.
Prior checkpoint: logs/nav2_review_evidence_20261023/CHECKPOINT.md.

## Phép 1 — physical observation accepted, no repeat

Operator confirms placing/removing obstacle and correct LiDAR/costmap in RViz.
Found 20261023T092740_814074Z_obstacle, closed successful bag: 739 scan samples,
124 local grids (94 distinct), 49 global grids (49 distinct), wheel odom stationary.
Both grids change. Without placement timestamps/ROI, changes alone cannot label
object; operator observation is the physical evidence. No autonomous avoidance
claim. Full costmap review wording also includes accepted stopping behavior;
that dependency remains pending, not a request to redo obstacle placement.

## Phép 2 — measured data recorded, acceptance still partial

Exact operator numbers: left 0.58m/right 0.65m from start to release of key i;
command 0.10m/s; immediate stop by observation. Measurement method, actual release
timestamp, load/clearance and quantitative physical braking metrics not supplied.
No replacement with fabricated 0s/0m. Bag 20261024T073433_582109Z_straight is
42.239s, 9781 messages, captured in MAPPING; no costmap messages in this bag.
That does not invalidate manual evidence or prove current Nav2 runtime state.

Offline deserialized all required motion topics. Exported timeseries CSV and
bag_analysis.json. /odom path0.333038m, displacement0.211907m, yaw179.264deg;
EKF path0.348987m/displacement0.331052m/yaw18.249deg. Actual max reported speed
wheel0.111205m/s, EKF0.114500m/s. These are telemetry estimates, not external
speed/accuracy measurements. 58/65cm do not directly match bag distances;
measurement method/time correspondence unresolved. No encoder diagnosis or fix.

Three nonzero intervals at command0.10/angular0, separated by ZERO. Final ZERO
07:35:09.568824 UTC; PWM both0 at07:35:09.64758 (~78.8ms); /odom linear/angular0
at07:35:09.885798 (~317ms). Telemetry path between last pre-ZERO sample and first
zero0.019675m. This is NOT a measured physical stopping distance. Linear EKF
settles below.001m/s ~772ms later; combined angular/linear threshold ~3.925s
reflects filter settling, NOT a physical braking time. No key-release event in
bag, so operator-release-to-stop latency cannot be determined. Intermediate
ZERO evaluation bounded by next nonzero to avoid mixing independent intervals.
PWM is not measured wheel speed; /odom is the available wheel-derived response.

## Phép 3 — found historical trials; independent reference still missing

Searched project Markdown/CSV/analysis/measurement records (inventory in
yaw_search_files.txt), motion_tests turn90/180/360 reports and previous evidence
indices/checkpoints. turn_search.json preserves all found analysis contents and
actual hashes. Old06Oct90: wheel84.2955°,EKF104.5382°,gyro104.5454°.
Old06Oct360: wheel323.8542°,EKF342.1611°,gyro342.2258°; explicitly nominal reference
NOT GROUND TRUTH. Prior acceptance of IMU/EKF comparison and GoalSUCCESS11Oct
remain recognized. They do not supply an independently measured actual body
angle/method. Operator reports prior measurement: PENDING provenance, not FAIL
and not a request to measure again. CPR10wheelrevs untouched.

## Six review fields and policy

Source mobile_app/web_control/app.js:829–834 requires independent distance/yaw
comparison, measured loaded STOP time/distance at0.10, actual obstacle/costmap
plus stopping acceptance. commissioning_authorization.py NAV_CHECKS requires
all6 operator attestations. Backend boolean validation cannot manufacture
physical truth. 1m/5cm and90°/5° are reference proposals, not mandatory new tests.

- map_environment_verified: VALID existing23Oct map acceptance, same SHA.
- physical_cutoff_verified: REUSABLE18Oct + operator continuity23Oct, same SHA.
- supervised_navigation_trial: VALID readiness23Oct; no Codex motion permission.
- odometry_validated: PARTIAL, independent distance facts recorded; bag alignment
  and existing measured angle provenance unresolved.
- stop_under_load_verified: PARTIAL, observed stop and telemetry response present;
  quantitative physical stop time/distance/load/clearance not recorded.
- costmap_obstacle_verified: placement/removal completed; full check PARTIAL only
  because its wording also requires stopping acceptance. Do not repeat obstacle.

All six paths and real SHA in evidence_for_web.json. Partial evidence files are
traceable records, NOT permission to tick true. No signed receipt created.
MEASUREMENTS.csv updated factual fields; empty unknowns retained, original copy
MEASUREMENTS.before.csv for rollback. Previous evidence files unchanged.

Signing full NAV2 review is not yet supportable from available facts. One next
operator action: provide the existing measurement record/video/notes (no new
run), especially actual angle + reference method and the time/interval/method
of58/65cm; include any already-recorded STOP timing/distance if available. This
single evidence handoff resolves provenance first, not a promise that angle
alone unlocks all6 checks. If STOP metrics were never measured, keep PENDING;
do not invent them or instruct another motion trial in this task.

## Validation and rollback

Both MCAP bags read successfully; original bag SHA stored. Script syntax checked;
manifest6entries/eachSHA reverified, observations preserve0.58/0.65 and null
physicalSTOPmetrics. No production tests rerun because no production change.
Rollback report/CSV only: restore MEASUREMENTS.before.csv; runtime unchanged.
Scoped context audit partial; initial combined master/daily read truncated, no
claim full-document EOF/full-day audit. Relevant checkpoint read fully.

## Chốt phân đoạn offline (bổ sung24/10)

FINAL_REVIEW_TABLE.md là bảng nhập Web cuối; segmented_straight.json có từng biên nội suy và6khoảng tách biệt. Từ nonzero đầu đến ZERO cuối: odom0.3153371107m/EKF0.3133273094m (gồmZEROgiữa); sốwholebag0.333/0.349 không dùng thay khoảng này. 58/65cm chưa ánh xạ được với timestamp/mốc đo nên không tính accuracyerror. Đã kiểm tổng các đoạn bằng tích phân toàn khoảng (sai số<1e-8), SHA6file, giữ nguyên null physicalSTOP và historicalevidence. No runtime changes.

## New Space STOP trial
See space_stop/CHECKPOINT.md. New08:20bag (not07:34old): TOTAL46/52cm, operator immediateSTOP, ZERO→PWM0~73ms→odom0~313ms. Video hash reported only, file absent in searched Pi paths; physical metrics pending. STOPmanifest updated only; other5entries unchanged.

Finaloperator attestation recorded in space_stop/operator_final_confirmation.json. Policy distinction010attestations vs020numericfields verified; see space_stop/CHECKPOINT.md. VideoFPS33.5ms nominal only, no fabricated timebound. No newphysicaltrial/sign/runtimechange.

## Video gốc đã tới Pi — phân tích trực tiếp

MP4 và báo cáoSHA khớp manifestoperator. Originalframes xem qua contact sheet;
186frames, AACdecoded44100Hzstereo, audioPTS retained. Không còn blocker thiếu
file. Audio renderer của agent không hỗ trợ nghe; đã phân tích waveform thật,
không giả nhận dạng Space độc lập. Operator xác nhận Space có trongaudio.
Hai peak~5.45/~5.64s; opticalflow bùfloor cho thấy chuyển động giảm5.5s, gần
stationary5.6–5.8s. Nếupeakđầu làSpace thìước lượng~0.15–0.35s; cóđiềukiện,
khôngupperbound đượcchứngnhận. PTSframes quanhSTOP33.333ms; A/Voffset/exposure/
keyeventuncertainty chưa biết. Không có thang đo mặt sàn/visibilitybound để đổi
thànhcm. Không gán0ms/0cm hoặc dùng46/52cm làmquãngphanh. Khôngép đồngbộROSphone.

STOPfunctional được cảoperator/video/bag hỗ trợ. CheckboxWeb 'đã đo thời gian/
quãng dừng ... vùng trống đủ' vẫnPARTIAL vìquãngdừng/giớihạncm chưa địnhlượng và
mốcSpace cụthể chưa chốt. Backend010 chỉattestation, khôngnumericfields như020;
không tựnângpolicy hoặc ticktrái nội dunglabel. Odometry/yaw vẫnpending theo
hồsơcũ; costmapđãhoànthành phépvậtcản, phụthuộcSTOPacceptance. Map/cutoff/
supervision giữ nguyên. Không thửlại/chạyxe/kýreview/ARM/Goal/restart.

Web: điềnSTOPpath/hash mới từmanifest, hoànthiện3mụcđủ; đểmụcchưađủ unticked.
Bổsungchỉthôngtin từvideo/hồsơcũ: xácđịnhxungSpace vàthangđo/vịtrídừng nếu có;
khôngtạo bài thử mới. Khi6attestationthậtđủ mớioperator lấyfreshcontext/kýnhậnNAV2.

## Superseding operator-requested policyrevision
See ../nav2_functional_stop_policy_20261024/CHECKPOINT.md and WEB_REVIEW_TABLE.md. Operatorchanged010STOPpolicy explicitly;STOP/costmap evidencereview sufficient undernewpolicy, stagednotlive; odometrypending unchanged. Quantitativeoldpolicy notclaimedPASS.
