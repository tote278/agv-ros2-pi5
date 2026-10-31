from pathlib import Path
import json,csv,hashlib,zipfile,collections
import numpy as np
R=Path(__file__).parent;P=Path('/home/nhomtote/robot_ws/totet_nav_ai_v1').resolve()
run=P/'checkpoints/classroom_v2_recovery/A_20261026T032227_418875Z';state=json.loads((run/'summary.json').read_text());ev=[json.loads(s) for s in (run/'evaluations.jsonl').read_text().splitlines()];old=json.loads((R/'historical_checkpoints.json').read_text())
checkpoints={'V1_BEST330k':P/'checkpoints/auto/run_20261025T150511_370306Z/snapshots/000000330000_best_20261025T153558_672483Z/model.zip','V1_LATEST400k':P/'checkpoints/auto/run_20261025T150511_370306Z/snapshots/000000400000_final_20261025T155630_528800Z/model.zip','V2_BEST340k':P/'checkpoints/classroom_reward_v2/20261025T173447_218112Z/340000_best_20261025T173644_522752Z/model.zip','V2_LATEST390k':P/'checkpoints/classroom_reward_v2/20261025T173447_218112Z/390000_final_20261025T174638_556863Z/model.zip','RECOVERY_A_BEST':Path(state['best']['checkpoint']),'RECOVERY_A_LATEST':Path(state['latest']['checkpoint'])}
table=[]
for label,p in checkpoints.items():
 with zipfile.ZipFile(p) as z:d=json.loads(z.read('data'))
 table.append({'label':label,'checkpoint':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'steps':d['num_timesteps'],'n_steps':d['n_steps'],'learning_rate':d['learning_rate'],'target_kl':d['target_kl'],'qualified':False})
(R/'checkpoint_table.json').write_text(json.dumps(table,indent=2))
with (R/'checkpoint_table.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=table[0].keys());w.writeheader();w.writerows(table)
rr=[json.loads(s) for s in (run/'losses.jsonl').read_text().splitlines()]
stats={k:{'median':float(np.median([r[k] for r in rr if k in r])),'p95':float(np.percentile([r[k] for r in rr if k in r],95)),'max':float(max(r[k] for r in rr if k in r))} for k in ['train/approx_kl','train/clip_fraction','train/entropy_loss','train/value_loss','train/explained_variance','train/learning_rate','train/std']}
(R/'pilot_A_metrics.json').write_text(json.dumps({'run':str(run),'additional_steps':state['additional_steps'],'stats':stats,'evaluations':ev},indent=2))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
for key in ['success','collision','timeout']:
 axes[0,0].plot([t['step'] for t in old],[t[key]/20 for t in old],marker='o',label=key)
 axes[0,1].plot([e['step'] for e in ev],[e['summary'][key] for e in ev],marker='o',label=key)
axes[0,0].set_title('HistoricalV2 repeated20validation (12000+)');axes[0,1].set_title('RecoveryA new40validation (13000+)')
for ax in axes[0]:ax.set_ylim(0,1);ax.legend()
axes[1,0].plot([r['step'] for r in rr],[r['train/approx_kl'] for r in rr],lw=.8);axes[1,0].axhline(.015,color='r',ls='--',label='1.5targetKL (earlyepochstop)');axes[1,0].legend();axes[1,0].set_title('RecoveryA actual KL; not a hard bound')
for key in ['train/value_loss','train/explained_variance']:
 axes[1,1].plot([r['step'] for r in rr],[r[key] for r in rr],label=key,lw=.6)
axes[1,1].set_yscale('symlog');axes[1,1].legend();axes[1,1].set_title('Value loss/EV remain imperfect')
fig.savefig(R/'recovery_training_validation.png',dpi=140);plt.close(fig)
text=(R/'RESULTS.md').read_text();text+='\n\n## Kết luận pilot và lựa chọn\n'
text+='PilotA19968bước:33/40→34/40→33/40. BEST34998434success/6collision, LATEST35996833/7. Không có cải thiện ổn định, chưa chứng minh khác biệt có ý nghĩa; không chọnlatest. KLmaxmới'+str(round(stats['train/approx_kl']['max'],5))+' nhỏ hơnspikecũ~1.168, nhưng không chứng minh đã giải quyết nguyênnhânnavigation.\n'
text+='TrongPPOđã đánhgiá cùng40validation, V1BEST330k36/40vẫn cao nhất,collision4/40=10% nênkhôngqualified. TrongnhánhrecoverychọnA349984làcandidateđểlưu,khôngdeploymentapproval; SHA'+state['best']['sha256']+'. B/Cchỉtechnicalsmoke, chưa córankingquality.\n'
text+='FINAL29000..29049 NOT RUN vìkhôngmodelPPOđạtcollision≤5% vàstability. Không cần tiêu tốn heldout vào modelchưađủđiềukiện. KhuyếnnghịthửB20k đểđối chứngoptimizer; khôngkhẳngđịnhB tốt hơn vàkhôngtựkhởichạy.\n'
if (R/'stochastic_diagnostic.json').exists():
 ss=json.loads((R/'stochastic_diagnostic.json').read_text());text+='\n## Stochastic sensitivity —5seed/môhình, không chọnmodel\n'
 for label in ['BEST340k','LATEST390k']:
  rows=[r for r in ss['rows'] if r['model']==label and r['complete']];text+=f"{label}:n={len(rows)},success={sum(r['success'] for r in rows)},collision={sum(r['collision'] for r in rows)},timeout={sum(r['timeout'] for r in rows)}.\n"
 text+='Đây làsample5episode nhỏ, không đủsosánhratevới40deterministic haychọnBEST; randomseedTorchđượcghi. Đánhgiá chính vẫn deterministic.\n'
(R/'RESULTS.md').write_text(text)
print('A_best',state['best']);print('A_latest',state['latest']);print('KL',stats['train/approx_kl'])
