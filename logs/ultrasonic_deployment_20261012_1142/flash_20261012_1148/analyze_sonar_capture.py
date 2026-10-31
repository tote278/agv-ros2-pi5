"""Read existing UART evidence; no serial/ROS/motion, only ultrasonic analysis."""
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, '/home/nhomtote/robot_ws/src/pi_esp32_bridge')
from pi_esp32_bridge.protocol import decode_frame, parse_telemetry, ProtocolError
from pi_esp32_bridge.ultrasonic_measurements import parse_measurements

frames=[]; invalid=[]; ust=[]; tel=[]; hello=[]
for line in Path(sys.argv[1]).read_text().splitlines():
    row=json.loads(line)
    if not row.get('raw','').startswith('$R1,'): continue
    try:
        frame=decode_frame(row['raw']); frames.append(frame)
        if frame.frame_type=='UST': ust.append((row['utc'],parse_measurements(frame)))
        if frame.frame_type=='TEL': tel.append(parse_telemetry(frame))
        if frame.frame_type=='HELLO': hello.append(list(frame.fields))
    except ProtocolError as error: invalid.append(str(error))
result={'hello':hello,'counts':dict(Counter(f.frame_type for f in frames)),
    'invalid_r1_frames':invalid,'ust_first_utc':ust[0][0],'ust_last_utc':ust[-1][0],
    'ust_uptime_increasing':all(b[1].uptime_ms>a[1].uptime_ms for a,b in zip(ust,ust[1:])),
    'ust_sequence_continuous':all((b[1].sequence-a[1].sequence)&0xffff==1 for a,b in zip(ust,ust[1:])),
    'tel_safety_stop_all':all(t.safety_stop for t in tel),
    'tel_pwm_zero_all':all(t.pwm_left==t.pwm_right==0 for t in tel),
    'tel_no_command_all':all(t.command_age_ms==0xffffffff for t in tel),'channels':{}}
for i,name in enumerate(('left','center','right')):
    valid=[u for _,u in ust if u.states[i]=='VALID']
    values=[u.values_mm[i] for u in valid]
    result['channels'][name]={'valid_samples':len(valid),
        'states':dict(Counter(u.states[i] for _,u in ust)),
        'min_mm':min(values) if values else None,'median_mm':statistics.median(values) if values else None,
        'max_mm':max(values) if values else None,
        'max_measurement_age_ms':max((u.ages_ms[i] for u in valid),default=None),
        'last':{'distance_m':ust[-1][1].values_mm[i]/1000 if ust[-1][1].states[i]=='VALID' else None,
                'state':ust[-1][1].states[i],'measurement_age_ms':ust[-1][1].ages_ms[i]}}
by_uptime={t.uptime_ms:t for t in tel}
result['ust_tel_same_snapshot_values']=all(
    (u.values_mm == (by_uptime[u.uptime_ms].ultrasonic_left_mm,
                    by_uptime[u.uptime_ms].ultrasonic_center_mm,
                    by_uptime[u.uptime_ms].ultrasonic_right_mm)) for _,u in ust)
assert hello and hello[0][2]=='111' and not invalid
assert result['ust_uptime_increasing'] and result['ust_sequence_continuous']
assert result['tel_safety_stop_all'] and result['tel_pwm_zero_all'] and result['tel_no_command_all']
assert result['ust_tel_same_snapshot_values']
print(json.dumps(result,indent=2))
