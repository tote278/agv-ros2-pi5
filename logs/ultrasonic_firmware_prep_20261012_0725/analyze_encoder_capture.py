"""Analyze existing checksummed capture only; no serial, reset or ROS entities."""
import json
from pathlib import Path
from pi_esp32_bridge.protocol import decode_frame, parse_telemetry

source=Path('logs/firmware_readback_20261012_0646/boot_uart.jsonl')
rows=[]
for line in source.read_text().splitlines():
    event=json.loads(line)
    if event.get('raw','').startswith('$R1,TEL,'):
        rows.append((event['utc'],parse_telemetry(decode_frame(event['raw']))))
changes=[]
for previous,current in zip(rows,rows[1:]):
    p,c=previous[1],current[1]
    dl,dr=c.encoder_left-p.encoder_left,c.encoder_right-p.encoder_right
    if dl or dr:
        changes.append({'utc':current[0],'uptime_ms':c.uptime_ms,'sequence':c.sequence,
            'left_previous':p.encoder_left,'left_current':c.encoder_left,'left_delta':dl,
            'right_previous':p.encoder_right,'right_current':c.encoder_right,'right_delta':dr,
            'rpm_left':c.rpm_left,'rpm_right':c.rpm_right,'pwm_left':c.pwm_left,
            'pwm_right':c.pwm_right,'safety_stop':c.safety_stop})
result={'source':str(source),'samples':len(rows),'first_utc':rows[0][0],
    'last_utc':rows[-1][0],'uptime_first':rows[0][1].uptime_ms,
    'uptime_last':rows[-1][1].uptime_ms,
    'uptime_strictly_increasing':all(b[1].uptime_ms>a[1].uptime_ms for a,b in zip(rows,rows[1:])),
    'sequence_every_step_one':all((b[1].sequence-a[1].sequence)&0xffff==1 for a,b in zip(rows,rows[1:])),
    'pwm_always_zero':all(t.pwm_left==t.pwm_right==0 for _,t in rows),
    'safety_always_stop':all(t.safety_stop for _,t in rows),
    'command_never_received':all(t.command_age_ms==0xffffffff for _,t in rows),
    'left_start':rows[0][1].encoder_left,'left_end':rows[-1][1].encoder_left,
    'right_start':rows[0][1].encoder_right,'right_end':rows[-1][1].encoder_right,
    'nonzero_left_steps':sum(e['left_delta']!=0 for e in changes),
    'nonzero_right_steps':sum(e['right_delta']!=0 for e in changes),
    'left_min_step':min(e['left_delta'] for e in changes),
    'left_max_step':max([0]+[e['left_delta'] for e in changes]),
    'left_sum_steps':sum(e['left_delta'] for e in changes),
    'changes':changes,
    'cause':'UNRESOLVED; changes already present in checksummed absolute ESP32 counters'}
print(json.dumps(result,indent=2))
