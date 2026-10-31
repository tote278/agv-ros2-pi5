# Operator — MANUAL_OPEN_LOOP INITIAL_TRIAL (CHƯA THỰC HIỆN)

Host/staging đã deploy. Codex KHÔNG ký, nạp approval, chọn nguồn, ARM hay lái.
DRAFT chứa context boot mới nhưng mọi physical check/approval vẫn PENDING.
Không cần commissioning/test encoder hoặc ultrasonic. Dữ liệu odometry vẫn UNTRUSTED.

## Xác nhận thực tế để tự ký
Operator tự xem DRAFT và chỉ xác nhận những điều đang đúng:
- Robot thực sự đứng yên do quan sát trực tiếp, không suy từ RPM/PWM.
- STOP/cutoff độc lập sẵn sàng; vùng thử trống và operator trực tiếp giám sát.
- Chấp nhận encoder DEFERRED / odometry UNTRUSTED, chỉ thử manual có giám sát.
- MOTOR OFF và ARM=false lúc phát hành/nạp approval; nguồn motor do totet quản lý.

Giữ command_loss_stop=false cho INITIAL_TRIAL. Không dùng STOPACK tĩnh để khai
đã nghiệm thu dừng dưới tải. FULL_ACCEPTANCE chỉ sau thử thực được operator chấp nhận.

Dùng bản sao riêng của review, không biến file DRAFT thành evidence đã được Codex duyệt:

```bash
cd /home/nhomtote/robot_ws
source ./agv_env.sh
EVIDENCE=/home/nhomtote/robot_ws/logs/manual_policy_20261018/manual_open_loop_deploy_095954Z
cp -n "$EVIDENCE/REVIEW_MANUAL_OPEN_LOOP_NOT_APPROVED.json" "$EVIDENCE/REVIEW_OPERATOR_CONFIRMED.json"
```

Mở REVIEW_OPERATOR_CONFIRMED.json bằng editor. Operator đặt operator.approved,
operator.motor_power_off_confirmed, operator.arm_false_confirmed thành true CHỈ khi
đúng; đặt physical_cutoff, supervised_trial, stationary_observed,
odometry_untrusted_accepted thành true theo xác nhận trên. Giữ command_loss_stop=false.
Giữ scope MANUAL_SUPERVISED / mode MANUAL_OPEN_LOOP / profile MAPPING_020_V1 /
INITIAL_TRIAL / allowed_sources=[KEYBOARD]. Firmware/hardware hashes đã tham chiếu
artifact hiện hữu; phần hardware là identity lịch sử, không phải nghiệm thu sensor mới.

## Ký/nạp bằng issuer chính thức — operator chạy, không phải Codex
Chạy block dưới khi đang trực tiếp quan sát robot đứng yên. Việc chạy này xác nhận
quan sát hiện tại; không chạy tự động/để nền hay tái dùng xác nhận vật lý cũ.
Block chỉ cập nhật binding/timestamp của các checks mà operator ĐÃ xác nhận; không
đổi bất kỳ check false thành true. Issuer ký bằng operator key riêng, không MUX key.
Nếu motion_approval.json đã tồn tại, issuer sẽ từ chối overwrite: giữ evidence và
xử lý file cũ riêng; không xóa/ghi đè để ép ACCEPTED.

```bash
set -eo pipefail
REVIEW="$EVIDENCE/REVIEW_OPERATOR_CONFIRMED.json"
CTX="$EVIDENCE/CURRENT_CONTEXT_FOR_SIGNING.json"
# STOP qua MUX; không gọi revoke_motion sau khi ký vì sẽ đổi approval epoch.
ros2 topic pub --once /command/stop std_msgs/msg/Bool '{data: true}'
REVIEW="$REVIEW" CTX="$CTX" python3 - <<'BIND'
import json,os,time,urllib.request
from pathlib import Path
review=Path(os.environ['REVIEW']);r=json.loads(review.read_text())
assert r['operator']['name']=='totet'
assert all(r['operator'].get(k) is True for k in ['approved','motor_power_off_confirmed','arm_false_confirmed'])
assert all(r['checks'].get(k) is True for k in ['physical_cutoff','supervised_trial','stationary_observed','odometry_untrusted_accepted'])
assert r['checks']['command_loss_stop'] is False
s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=5))
assert s['mode']=='MAPPING' and s['ros_ready'] is True and s['control']['armed'] is False
rs=s['robot_safety']['status'];tx=rs['stop_transaction']
assert rs['core_telemetry_fresh'] is True and rs['uart']['stop_confirmation_pending'] is False
assert 0 < tx['last_stop_sent_mono'] <= tx['last_stop_ack_mono'] <= time.monotonic()
assert time.monotonic()-tx['last_stop_ack_mono'] <= 5
assert rs['context']['source_sha256']=='d03a0400dac1518cb799f627313170867348a425b5ebcc750ce13d04b2676461'
r['context']=rs['context'];r['provenance']='LIVE_RECORDED_PHYSICAL'
r['operator']['reviewed_at_unix']=time.time()
r['stationary_observed_at_unix']=time.time()
review.write_text(json.dumps(r,indent=2));review.chmod(0o600)
ctx=Path(os.environ['CTX']);ctx.write_text(json.dumps(r['context'],indent=2));ctx.chmod(0o600)
BIND
python3 tools/commissioning_operator_approval.py --issue --scope MANUAL_SUPERVISED --acceptance-stage INITIAL_TRIAL --command-profile MAPPING_020_V1 --control-mode MANUAL_OPEN_LOOP --review "$REVIEW" --context "$CTX" --key /home/nhomtote/.config/totet/ultrasonic_commissioning/operator.key --output /home/nhomtote/.config/totet/ultrasonic_commissioning/motion_approval.json --operator-name totet --operator-approval-confirmed
ros2 service call /robot/authorize_motion std_srvs/srv/Trigger '{}'
```

Dừng khi bất kỳ lệnh nào FAIL; không tiếp tục ARM hoặc retry mù. Xác nhận service
success=True và status manual_approval.authorized=true, control_mode=MANUAL_OPEN_LOOP,
command_profile=MAPPING_020_V1. Receipt có TTL60s từ lúc ký; không phải quyền vô hạn.
Source/Gate sẽ fail-closed nếu boot/connection/context thay đổi. Hai hash từ snapshot
không thể thay thế binding lấy lại ngay trước ký như block trên.

## Chọn nguồn và keyboard — thứ tự quan trọng
1. Mở Web /control bằng PIN cũ, giữ WebSocket heartbeat.
2. SAU khi approval accepted, chọn KEYBOARD — STOP TRƯỚC; chờ SELECTED/disarmed.
3. Mở keyboard trong terminal đã chuẩn bị sẵn, trước khi operator ARM:

```bash
cd ~/robot_ws
source ./agv_env.sh
bash ./tools/manual_teleop.sh --linear 0.20 --angular 0.05
```

4. Chỉ operator chủ động ARM bằng cơ chế chính thức khi gate PASS. Không ARM trước
khi keyboard input publisher đã tồn tại: MUX đúng thiết kế sẽ STOP nếu thiếu input owner.
Bản policy đã duyệt yêu cầu STOPACK mới<=5s cho start/ARM. Chuẩn bị sẵn terminal,
chọn nguồn rồi mở keyboard và ARM ngay trong cửa sổ này. Nếu quá hạn, dừng để xem
reason; không sửa RPM/encoder/guard. File điều kiện: cmd_vel_usb.manual_stop_transport_ready
và manual_start_ready; không phải commissioning ultrasonic.
5. Mức đầu0.03; +/= hoặcw tăng0.02, - hoặcx giảm0.02, giữi tiến; k/Space STOP;
Ctrl+C STOP/thoát. Caps +.20/-.03/±.05 là lệnh, không phải vận tốc thực đã đo.

Operator tự quyết định nguồn motor và thử chuyển động; Codex không thực hiện.
Sau thử, chỉ operator mới xác nhận dừng/mất lệnh đạt thực tế và cho phép tiếp tục
mapping/lưu map mới theo timestamp. Chưa chạy Nav2/Goal; không coi map từ odometry
UNTRUSTED là định vị đã được nghiệm thu. Không có map mới được lưu trong deployment này.
