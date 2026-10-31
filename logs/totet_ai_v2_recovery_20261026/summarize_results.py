"""Read artifacts and write honest results, never train/select from finaltest."""
from pathlib import Path
import json,hashlib,csv,collections
import numpy as np
R=Path(__file__).parent;P=Path('/home/nhomtote/robot_ws/totet_nav_ai_v1').resolve()
baseline=next(R.glob('evaluation_*/summary.json'));b=json.loads(baseline.read_text());rows=[json.loads(x) for x in baseline.with_name('episodes.jsonl').read_text().splitlines()]
lines=['# RESULTS — classroom recovery','', 'Mọi kết quả dưới đây là simulation; A* tracker KHÔNG PHẢI NAV2.','', '## Validation mới13000..13039','|Checkpoint|n|Success|Collision|Timeout|Pathdeviation m|Pathlength m|Time sec|MinSATclearance m|p95infer ms|','|---|---|---|---|---|---|---|---|---|---|']
for label,s in b['models'].items():lines.append(f"|{label}|{s['n']}|{s['success']:.1%}|{s['collision']:.1%}|{s['timeout']:.1%}|{s['mean_path_deviation_m']:.4f}|{s['path_length_m']:.3f}|{s['time_sec']:.2f}|{s['minimum_clearance_m']:.4f}|{s['inference_p95_ms']:.3f}|")
lines+=['','## Hành vi checkpoint suy giảm','Tỷ lệhànhđộngtiến>.05m/s khi localheading phía sau(>|π/2|), tính theo bước/episode; không tự coi là va chạm:','|Checkpoint|Initial25meanv|Initial25meanabsω|Unsafeheadingfraction|Fliprate|Contacts|','|---|---|---|---|---|---|']
for label in b['models']:
 rr=[x for x in rows if x['model']==label];init=[z for x in rr for z in x['initial25']];contacts=collections.Counter(o['kind'] for x in rr for o in (x.get('contact')or{}).get('objects',[]))
 lines.append(f"|{label}|{np.mean([z['v'] for z in init]):.4f}|{np.mean([abs(z['w']) for z in init]):.4f}|{np.mean([x['heading_forward_unsafe_fraction'] for x in rr]):.3f}|{np.mean([x['angular_flip_rate'] for x in rr]):.3f}|{dict(contacts)}|")
lines+=['','LATEST390kkhôngchỉđứngyên: meanpath~37.36m vàquay lớn,0angularflip trongmetric,61.2%thờiđiểmyêucầutiếnkhi targetphíasaulưng. Tìnhhuốngtimeout làđivòng/lệchđường trongmôphỏng, khôngthểtựgán sensorblindspot hayhardware. Collisiongặpboundarycao/tĩnh. Metricsnày hỗtrợcollapsehànhvi; causalityn_steps/LR/optimizerphảithửđối chứng.', '', '## PilotA']
active=P/'checkpoints/classroom_v2_recovery/active.json'
if active.exists():
 st=json.loads(active.read_text());run=Path(st['run']);summ=run/'summary.json'
 if summ.exists():
  s=json.loads(summ.read_text());lines += [f"Run:{run}",f"Additionalsteps:{s['additional_steps']}; stopreason:{s['reason']}; technicalsmoke:{s['technical_smoke']}"]
  if (run/'evaluations.jsonl').exists():
   lines+=['|Step|Complete n|Success|Collision|Timeout|Qualified|','|---|---|---|---|---|---|']
   for line in (run/'evaluations.jsonl').read_text().splitlines():
    ev=json.loads(line);v=ev['summary'];lines.append(f"|{ev['step']}|{v.get('complete')} /{v.get('n')}|{v.get('success')}|{v.get('collision')}|{v.get('timeout')}|{v.get('qualified')}|")
  lines += [f"BESTpointer:{s['best']}",f"LATESTpointer:{s['latest']}"]
 else:lines+=['Pilot vẫn đang chạy; chưa kết luận.']
lines += ['','## Phạm vi kết luận','BESTvẫn phải kiểmcollision≤5%, invalid0 vàstabilityqua≥2evaltiếp. V1đạt90%nhưngcollision10% nênchưaqualified. B/Csmoke khôngđủsosánhquality. Không tuyên bố AhoặcB/Ctốt hơn trước khi có số liệu. Final29000..29049 NOTRUN nếu chưađủqualification/stability. Khôngrobotshadow/realnavigationtest.']
(R/'RESULTS.md').write_text('\n'.join(lines))
print('\n'.join(lines[:13]))
