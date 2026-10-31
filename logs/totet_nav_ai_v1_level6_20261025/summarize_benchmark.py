import json,math,collections
from pathlib import Path
import numpy as np
ROOT=Path(__file__).parent;d=json.loads((ROOT/'heldout_wide/summary.json').read_text());assert d['complete_pairs']==d['required_pairs']==20
rows=d['rows'];names=['latest400k','best330k','reference_NOT_NAV2'];metrics={}
def wilson(k,n):
 z=1.96;p=k/n;a=1+z*z/n;mid=(p+z*z/(2*n))/a;delta=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/a;return [mid-delta,mid+delta]
for name in names:
 r=[x for x in rows if x['policy']==name];assert len(r)==20
 counts={k:sum(bool(x[k]) for x in r) for k in ['success','collision','timeout']};types=collections.Counter(o['kind'] for x in r if x.get('contact_event') for o in x['contact_event']['objects'])
 metrics[name]={'completed':20,'successes':counts['success'],'collisions':counts['collision'],'timeouts':counts['timeout'],'success_rate':counts['success']/20,'collision_rate':counts['collision']/20,'success_wilson95':wilson(counts['success'],20),'collision_wilson95':wilson(counts['collision'],20),'mean_path_m':float(np.mean([x['path_length_m'] for x in r])),'mean_episode_sec':float(np.mean([x['time_sec'] for x in r])),'min_sat_clearance_m':min(x['min_clearance_m'] for x in r),'mean_inference_p95_ms':float(np.mean([x['inference_p95_ms'] for x in r])),'contact_types':dict(types)}
old={x['seed']:x for x in rows if x['policy']=='latest400k'};new={x['seed']:x for x in rows if x['policy']=='best330k'}
paired={'best_success_latest_fail':sum(new[k]['success'] and not old[k]['success'] for k in old),'latest_success_best_fail':sum(old[k]['success'] and not new[k]['success'] for k in old)}
r={'scope':'20completeheldoutwide20–26mmapinstances, samefamily notOOD','complete':True,'selection_or_promotion_allowed':False,'selection_frozen_from_validation':True,'policies':metrics,'paired_best_vs_latest':paired,'no_superiority_claim':'SmallN, broadCIs, modelselectionnotchangedfromtest. NotNav2benchmark. SATdistanceissimulatorproxy.'}
(ROOT/'heldout_metrics.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
