"""Record direct operator evidence and atomically refresh catalog; no authority API."""
import datetime,hashlib,importlib.util,json
from pathlib import Path
ROOT=Path('/home/nhomtote/robot_ws');P=ROOT/'logs/nav2_odom_acceptance_20261024'
def ref(path):return {'path':str(path.resolve()),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
def save(path,doc):path.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n')
def check(record):assert hashlib.sha256(Path(record['path']).read_bytes()).hexdigest()==record['sha256']
now=datetime.datetime.now(datetime.timezone.utc)
turn=json.loads((ROOT/'logs/nav2_turn_20261024/turn_evidence.json').read_text())
for k in ['latest_bag','whole_bag_analysis','segmented_analysis']:check(turn[k])
confirmation={
 'operator':'TOTET','provenance':'DIRECT_OPERATOR_CHAT_CONFIRMATION','recorded_at_utc':now.isoformat(),'recorded_at_utc_plus_7':now.astimezone(datetime.timezone(datetime.timedelta(hours=7))).isoformat(),
 'confirmation_message_title':'TOTET — P0 CHỐT ODOM VÀ MỞ QUYỀN CHẠY NAV2',
 'statements_verbatim':[
 'Robot đã quay thực tế khoảng 90°, đối chiếu hướng xe với mốc/hướng thực tế bên ngoài ROS.',
 'Góc thực tế là giá trị XẤP XỈ, không phải số đo chính xác tuyệt đối.',
 'EKF đo 95,23°, IMU đo 94,81°.',
 'Sai lệch so với mốc danh định 90° khoảng 5,23° (EKF) và 4,81° (IMU), chỉ có ý nghĩa tham khảo vì góc thực là xấp xỉ.',
 'Operator chấp nhận độ chính xác tương đối cho mục tiêu điều hướng Nav2.',
 'Quãng đường bánh trái 58 cm, phải 65 cm đã được ghi nhận trước đó.',
 'Không hiệu chuẩn encoder hay yêu cầu thử lại.'],
 'method':'Đối chiếu hướng thân xe với mốc/hướng thực tế bên ngoài ROS; operator ước lượng khoảng90deg.',
 'approximate_external_angle_deg':90.0,'angle_is_approximate':True,'uncertainty_deg':None,'calibrated_instrument':None,
 'relative_accuracy_accepted_by_operator':True,'signed_review':False,'grants_authority':False}
save(P/'operator_odometry_confirmation.json',confirmation)
evidence={
 'classification':'VALID_OPERATOR_ACCEPTED_RELATIVE_ODOMETRY','command_profile':'NAV2_EXISTING_V1','operator':'TOTET',
 'operator_confirmation':ref(P/'operator_odometry_confirmation.json'),
 'previous_odometry_evidence':ref(ROOT/'logs/nav2_turn_20261024/odometry_review_evidence.json'),
 'turn_bag':turn['latest_bag'],'turn_analysis':turn['whole_bag_analysis'],'segmented_turn_analysis':turn['segmented_analysis'],
 'straight_bag':ref(ROOT/'logs/mit_web_authority_20261020/nav2_acceptance/evidence/20261024T073433_582109Z_straight/rosbag/rosbag_0.mcap'),
 'straight_segment_analysis':ref(ROOT/'logs/nav2_acceptance_20261024/segmented_straight.json'),
 'turn_comparison':{'external_reference_deg_approx':90.0,'wheel_odom_deg':56.362941172778605,'ekf_deg':95.2271029872758,'integrated_imu_deg':94.8058604463497,'reference_difference_deg_rounded':{'ekf':5.23,'imu':4.81},'meaning':'Differences to nominal90 are reference only; not calibrated absolute errors. Wholebag values include stopping tail/stationary drift; command-window sample times preserved in source analysis. IMU is an EKF input and not an independent reference.'},
 'straight_comparison':{'operator_left_total_m':.58,'operator_right_total_m':.65,'first_nonzero_to_final_zero_odom_path_m':.31533711066402303,'first_nonzero_to_final_zero_ekf_path_m':.31332730944080156,'synchronized_physical_measurement_endpoints':False,'physical_body_path_m':None,'calibrated_distance_error_m':None,'meaning':'Operator wheel travel figures retained; physical measurement reference/method and exact alignment to three command intervals remain unquantified. Do not average46/52STOPtrial into this run, or substitute wheel travel for body path.'},
 'acceptance_basis':'Current policy has no mandatory90deg/5deg threshold. Direct operator supplies external approximate heading reference and accepts relative navigation accuracy with disclosed prior straight/turn data. Evidence is sufficient for this operator review; no precision certification or automatic signedPASS.',
 'limitations':['Approximate angle has no stated instrument uncertainty. No precise angle/distance accuracy certificate inferred.','Wheel odom56.36deg differs fromEKF95.23/IMU94.81; retained visibly, no rootcause or calibration claim.','58/65cm and bag telemetry do not have shared independent endpoint timestamps; no quantitative distance error or tolerancePASS claimed.','Relative acceptance is scoped to existing supervised.10profile; does not approve .20 or unattended operation.'],
 'ready_for_operator_attestation':True,'signed_review':False,'grants_authority':False}
# Read exact existing wholebag angle values rather than introducing new numerical estimates.
text=(ROOT/'logs/nav2_turn_20261024/analysis.txt').read_text()
assert '95.2271' in text and '94.8059' in text and '56.3629' in text
# Published rounding is the supported precision of the preserved analysis.
evidence['turn_comparison'].update(ekf_deg=95.2271,integrated_imu_deg=94.8059,wheel_odom_deg=56.3629)
save(P/'odometry_accepted_evidence.json',evidence)
registry=ROOT/'config/nav2_evidence_registry.json';before=json.loads(registry.read_text());(P/'registry.before.json').write_bytes(registry.read_bytes())
record={**before['common']['odometry_validated'],**ref(P/'odometry_accepted_evidence.json'),'classification':'VALID_OPERATOR_ACCEPTED_RELATIVE_ODOMETRY','ready_for_operator_attestation':True,'may_mark_true':True,'missing_required_facts':[],'meaning':'TOTET xác nhận mốc ngoài ROS≈90° và chấp nhận độ chính xác tương đối. EKF95.23°/IMU94.81°; wheel56.36° vẫn công khai.58/65cm giữ giới hạn đồng bộ; không chứng nhận sai số đo chính xác.'}
after=json.loads(json.dumps(before));after['common']['odometry_validated']=record
spec=importlib.util.spec_from_file_location('registry',ROOT/'mobile_app/backend/navigation_evidence.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.write_registry(after)
assert {k:v for k,v in before['common'].items() if k!='odometry_validated'}=={k:v for k,v in after['common'].items() if k!='odometry_validated'}
assert before['maps']==after['maps']
manifest_path=ROOT/'logs/nav2_acceptance_20261024/evidence_for_web.json';(P/'evidence_for_web.before.json').write_bytes(manifest_path.read_bytes());manifest=json.loads(manifest_path.read_text());manifest['odometry_validated']=record;save(manifest_path,manifest)
# Update existing CSV with approximation without inventing calibrated errors.
csv_path=ROOT/'logs/mit_web_authority_20261020/nav2_acceptance/MEASUREMENTS.csv'
import csv
(P/'MEASUREMENTS.before.csv').write_bytes(csv_path.read_bytes());rows=list(csv.DictReader(csv_path.open()));fields=list(rows[0])
for row in rows:
 if row['trial']=='turn':
  row.update(measured_yaw_deg='90 (APPROX_OPERATOR_REFERENCE)',independent_method='Body heading compared to external real-world orientation/reference; approximate, uncertainty not stated',result='OPERATOR_ACCEPTED_RELATIVE_ACCURACY',evidence_notes='TOTET directconfirmation24Oct: actualangleapprox90, acceptsrelativeNav2accuracy. EKF95.2271/IMU94.8059, deviations5.23/4.81deg referenceonly; wheel56.3629 preserved. No mandatory5degtolerancePASS. See '+str((P/'odometry_accepted_evidence.json').resolve()))
 if row['trial']=='straight':
  row['result']='OPERATOR_ACCEPTED_RELATIVE_ACCURACY_WITH_LIMITS';row['evidence_notes']+=' TOTET24Oct accepts relativeNav2accuracy; physical endpoints not time-aligned, no exacterror inferred.'
with csv_path.open('w') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
print('Recorded confirmation:',confirmation['recorded_at_utc']);print('ODOM evidence:',ref(P/'odometry_accepted_evidence.json'));print('Atomic registry update: odometry only; all other records unchanged.')
