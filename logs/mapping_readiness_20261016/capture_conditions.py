"""Operational evidence only: GET/PMIC reads; no ROS publisher, serial or activation."""
import json,time,subprocess,re
from pathlib import Path
from urllib.request import urlopen
out=Path(__file__).resolve().parent
rows=[];power=[];deadline=time.monotonic()+30;next_power=0.
while time.monotonic()<deadline:
    at=time.monotonic()
    s=json.load(urlopen('http://127.0.0.1:8765/api/v1/status',timeout=2))
    g=s['ultrasonic'].get('guard') or {};c=s['control']
    rows.append({'at_mono':at,'at_unix':time.time(),'mode':s['mode'],'operation_mode':c['operation_mode'],
        'armed':c['armed'],'commands_enabled':c['commands_enabled'],
        'mux':{k:c['command_mux'].get(k) for k in ('phase','active_source','armed','healthy','generation','graph_errors','last_output')},
        'guard_fresh':s['ultrasonic']['guard_fresh'],
        'guard':{k:g.get(k) for k in ('channels','measurement_sequence','esp32_uptime_ms','measurement_age_verified','transport_delay_sec','blocked','latched','releasable','hardware_verified','reason','commissioning','uart','stop_transaction','command_boundary','release_m')},
        'rates':s['rates'],'pi_temp_c':s['system']['pi_temp_c'],'battery_available':s['battery']['available']})
    # Never infer a commissioning grant from these measurements.
    if at>=next_power:
        d={'at_mono':time.monotonic()}
        for name,args in [('throttled',['vcgencmd','get_throttled']),('supply_adc',['vcgencmd','pmic_read_adc','EXT5V_V'])]:
            p=subprocess.run(args,capture_output=True,text=True,timeout=2);d[name]=p.stdout.strip();d[name+'_exit']=p.returncode
        power.append(d);next_power=at+2.
    time.sleep(max(0.,.25-(time.monotonic()-at)))
summary={'provenance':'LIVE_READONLY_OPERATIONAL_EVIDENCE','operator_motor_off':'CONFIRMED_BY_USER',
         'records':len(rows),'grants':{'hardware_verified':False,'arm':False,'motion':False},
         'source_selected_frames':sum(r['mux']['phase']=='SELECTED' and r['mux']['active_source']=='WEB' for r in rows),
         'source_other_states':sorted({r['mux']['phase'] for r in rows}),
         'arm_true_frames':sum(r['armed'] or r['mux']['armed'] for r in rows),'channels':{}}
clear_start=None;longest=0.;clear_samples=0
for r in rows:
    g=r['guard'];clear=r['guard_fresh'] and g.get('measurement_age_verified') is True
    for name in ('left','center','right'):
        c=(g.get('channels') or {}).get(name,{})
        valid=c.get('state')=='VALID' and c.get('source_state')=='VALID' and isinstance(c.get('age_sec'),(int,float)) and 0<=c['age_sec']<=.5
        clear=clear and valid and isinstance(c.get('distance_m'),(int,float)) and c['distance_m']>=g.get('release_m',.22)
    if clear:
        clear_samples+=1
        if clear_start is None:clear_start=r['at_mono']
        longest=max(longest,r['at_mono']-clear_start)
    else:clear_start=None
for name in ('left','center','right'):
    samples=[r['guard']['channels'][name] for r in rows]
    summary['channels'][name]={'states':{v:sum(c['state']==v for c in samples) for v in sorted({c['state'] for c in samples})},
        'unique_measurement_timestamps':len({c.get('sampled_uptime_ms') for c in samples}),
        'max_age_sec':max(c['age_sec'] for c in samples),
        'distance_m_min_max':[min(c['distance_m'] for c in samples if c['distance_m'] is not None),max(c['distance_m'] for c in samples if c['distance_m'] is not None)]}
volts=[float(re.search(r'=([\d.]+)V',p['supply_adc']).group(1)) for p in power if re.search(r'=([\d.]+)V',p['supply_adc'])]
summary.update(measurement_release_samples=clear_samples,longest_observed_all_clear_sec=longest,
    measurement_release_observed=longest>=1.,hardware_release_granted=False,
    supply_adc_v_min_max=[min(volts),max(volts)] if volts else None,
    throttle_reports=sorted({p['throttled'] for p in power}),pi_temp_c_min_max=[min(r['pi_temp_c'] for r in rows),max(r['pi_temp_c'] for r in rows)],
    limitations='Stationary 30s observations only; not beam coverage, current firmware attestation, Pi transient/motor-load acceptance or motion approval.')
(out/'current_window.json').write_text(json.dumps({'summary':summary,'status_records':rows,'power_records':power},indent=2))
(out/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
