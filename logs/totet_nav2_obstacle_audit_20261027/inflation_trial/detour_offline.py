"""One finite synthetic blockage on a COPY of map10, installed Navfn core only."""
from pathlib import Path
import json,subprocess,numpy as np,hashlib,math
P=Path(__file__).parent
summary=json.loads((P/'results.json').read_text());s=max((x for x in summary['paths'] if x['baseline_found']),key=lambda x:x['same_metrics_before_after_if_same_path']['length_m'])
orig=json.loads((P/'baseline_native.json').read_text())['paths'][s['id']-1]
pt=orig['points'][len(orig['points'])//2];ix,iy=map(lambda z:int(round(z)),pt)
h,w=summary['map_shape'];raw=np.fromfile(P/'map10_static.raw',dtype=np.uint8).reshape(h,w).copy();raw[max(0,iy-2):min(h,iy+2),max(0,ix-2):min(w,ix+2)]=254;raw.tofile(P/'synthetic_block.raw')
(P/'detour_pair.txt').write_text(' '.join(map(str,s['start_goal_cells']))+'\n');out={'scope':'SYNTHETIC OFFLINE ONLY: 4x4 cells (0.20m square) added on a COPY of map10, not a real observed obstacle; no production map change','original_route_id':s['id'],'block_cell': [ix,iy],'original_length_m':s['same_metrics_before_after_if_same_path']['length_m']}
paths=[]
for label,r in [('baseline',.15),('candidate',.135)]:
 cmd=[str(P/'native_probe/build/inflation_probe'),str(w),str(h),'.05',str(r),'4','.09',str(P/'synthetic_block.raw'),str(P/(label+'_blocked.raw')),str(P/'detour_pair.txt')]
 x=subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=5);d=json.loads(x.stdout);z=d['paths'][0];paths.append(z)
 out[label]={'found':z['found'],'path':z['points'],'grid_sha256':hashlib.sha256((P/(label+'_blocked.raw')).read_bytes()).hexdigest()}
 if z['found']:out[label]['length_m']=sum(math.hypot(b[0]-a[0],b[1]-a[1])*.05 for a,b in zip(z['points'],z['points'][1:]))
out['identical_path']=paths[0]==paths[1];out['identical_grid']=out['baseline']['grid_sha256']==out['candidate']['grid_sha256'];(P/'detour_results.json').write_text(json.dumps(out,indent=2));print({k:({a:b for a,b in v.items() if a!='path'} if isinstance(v,dict) else v) for k,v in out.items()})
