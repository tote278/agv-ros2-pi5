# Space STOP24Oct — offline evidence update

Latest bag:20261024T082058_675954Z_straight, SHA6a4145038c913f8bb9fec1026326fe222cc16ea74ac425c6aa4c1e679fbd671f.
Earlier08:18bag has no cmd_vel samples. Old07:34bag58/65cm excluded from this trial.
Latest has four nonzero windows0.10m/s and final ZERO08:22:05.892690UTC;
MUX08:22:05.919018 Priority STOP, disarmed, ownerNone. PWM both0 at05.96542
(~72.73ms), odom linear/angular0 at06.205721 (~313.03ms), EKF threshold06.641126
(~748.44ms). Odom linear beforeSTOP0.102651m/s; EKF0.107254m/s. Offline bag
timestamps include acquisition/transport delays, not Space key-down latency.
Per-wheel encoder velocity topics absent: cannot claim independent measured
left/right wheel stopping times. No nonzero after finalZERO in recorded bag.

Operator totaltravel left46cm/right52cm, NOT braking distance. Exact observation:
“Khi nhấn Space, xe dừng ngay theo quan sát thực tế.” Telemetry consistent with
successful STOP, not independent measured physical brake duration/distance.

Video metadata/hash supplied byoperator:6.233s/186frames/~29.84FPS;
b887a965f1b559f7718bae2f1c734c470540434a425edbba6866c293471d46a8.
No video file located in workspace/Downloads/Videos. No video bytes available
for inspection in this turn; reportedSHA not independently verified. Do not
assume synchronization or infer0s/0m braking from immediate-stop observation.

stop_evidence.json is newunsigned evidence; parent evidence_for_web.json now
points STOP field to this file. Other5entries/files remain unchanged. Old58/65
odom/góc/LiDAR/map/cutoff facts preserved. STOP check remainsPARTIAL because UI
requires measured physical stopping time/distance atNAVlimit and adequate space.
Need existing originalvideo plus identifiable Space cue/time, physical scale/
reference for displacement (or justified upperbounds), load/clearance statement.
Ifvideo lacks cue/scale, state that limitation; no new trial requested.

Next: transfer existing video to Pi or accessible file, identify Space cue and
reference scale ifpresent; verifyhash then analyze. Keep independent yaw/distance
provenance pending perprevious table. Onlyoperator may attest/sign once actual
requirements satisfied; no agentARM/review/Goal. No runtime/config modifications.

Validation: two newbags deserialized; fourmotion/fourZERO windows, finalPriority
STOP trace; syntax, hashes and unchanged5evidence entries checked. Rollback only
manifest using evidence_for_web.before.json; no runtime rollback needed.

## Xác nhận cuối của TOTET — không thử lại

operator_final_confirmation.json ghi trực tiếp: Space→dừng ngay, không trôi thấy
được, không mất điều khiển; tiếng Space nghe được trong video theo operator.
Đây là bằng chứng quan sát thật, không signed review.46/52cm tổng hành trình.
Không truy cập được video/audio bytes hoặc báo cáo cótimestamp trong context
hiện tại; không tự nhận đã nghe/đọc báo cáo video.29.84FPS tương ứng~33.5ms/frame
danh định, KHÔNG chứng minh dừng≤33.5ms. Cần mốc tiếngSpace và frame cuối còn
chuyển động/đầu đứng yên; dùngPTS thực và xem skewaudio/video trước tính khoảng.
Không spatialscale/visibilitybound thì không tính quãng phanh hoặc gán0cm.

Đính chính policy: tools/commissioning_operator_approval.py:120+ chỉ bắt numeric
STOPmeasurements với020profiles. NAV2_EXISTING_V1 .10 yêu cầu6attestations thật,
file/hash/context; không có numericthresholdSTOP riêng. Tuy nhiên checkboxWeb
app.js:830 ghi 'đã đo thời gian/quãng dừng ... vùng trống đủ'. Quan sátSTOPngay
không được tự đổi thành đãđo. FunctionalSTOP được operator xácnhận +telemetry;
chưa đủ tích checkbox theo câu hiện tại. Không sửa policy/label hoặc ký thay.

Mục còn ngăn hoàn tất hồ sơ: odometry independentmeasurementalignment/yawreference
và STOPquantification; costmap chỉ phụ thuộc phần nghiệmthu dừng, không thử lại
vật cản. Map/cutoff/supervision và tấtcảevidencecũ giữ nguyên. RuntimeNAV2READY
không tái kiểm trong lượt offline này. SELECTED còn cần context/receipt/lease/
STOPACK hợp lệ, không suy rằng checkbox xong tự cóauthority.

Operator có thể điền path/SHA mới và3mụcđủ trongWeb, đểSTOP/odom/phầncostmap chưa
đủ chưa tick. Bổ sung video/báocáo ĐÃ CÓ với timestamps/scale nếu có; không yêu
cầu quay lại/chạy lại. Khi6attestations đủ: freshcontext→operator ký&nhậnNAV2→
serverSTOPACK/lease; ARM/Goal chỉoperator thao tác sau, agent khôngthực hiện.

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
