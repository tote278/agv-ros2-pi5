'use strict';
const $=id=>document.getElementById(id);
let state={jobs:[],datasets:[],models:[]},token='',selected='',busy=false,history=[];
const liveStates=new Set(['STARTING','RUNNING','PAUSED','PAUSING','STOPPING']);
const fmt=(v,d=3)=>Number.isFinite(v)?v.toFixed(d):'—';
function error(e){$('error').textContent=e?String(e):'';}
async function api(path,body){
  const c=new AbortController(),t=setTimeout(()=>c.abort(),10000);
  try{const r=await fetch(path,{signal:c.signal,method:body?'POST':'GET',
    headers:body?{'Content-Type':'application/json','X-Training-Token':token}:{},body:body?JSON.stringify(body):undefined});
    const data=await r.json();if(!r.ok)throw new Error(data.error||`HTTP ${r.status}`);return data;
  }finally{clearTimeout(t);}
}
function options(id,items,value){const el=$(id);el.replaceChildren();for(const [val,label] of items){const o=document.createElement('option');o.value=val;o.textContent=label;el.append(o);}el.value=value;}
function datasetInfo(){const d=state.datasets.find(d=>d.name===$('dataset').value);$('datasetInfo').textContent=d?`${d.source||'UNKNOWN'} · ${d.samples||0} scan · ${d.sessions||0} phiên. ${d.error||(!d.split_ready?'Chưa đủ 3 phiên độc lập.':'Session split sẵn sàng; nhãn chưa xác minh thực tế.')}`:'Dataset mô phỏng, không dữ liệu sensor thực.';}
function render(){
  const ds=$('dataset').value||'SIM_GENERATE';options('dataset',[['SIM_GENERATE','Tạo dataset mô phỏng mới — SIMULATION'],...state.datasets.map(d=>[d.name,`${d.name} · ${d.samples||0} scan`])],ds);datasetInfo();
  if(!selected||!state.jobs.some(j=>j.id===selected))selected=(state.jobs.find(j=>liveStates.has(j.status))||state.jobs[0]||{}).id||'';
  options('job',state.jobs.length?state.jobs.map(j=>[j.id,`${j.id} · ${j.status} · ${j.purpose}`]):[['','Chưa có phiên']],selected);
  const job=state.jobs.find(j=>j.id===selected),m=job?.metrics||{};
  $('status').textContent=job?.status||'CHƯA HUẤN LUYỆN';$('purpose').textContent=job?`${job.purpose} · ${job.author}`:'Chưa có model được train';
  $('progress').value=m.progress||0;$('progressText').textContent=job?`${fmt((m.progress||0)*100,1)}% · ${m.kind||'—'} · epoch ${m.epoch||'—'} · timestep ${m.timesteps||'—'}`:'—';
  $('loss').textContent=fmt(m.loss);$('accuracy').textContent=Number.isFinite(m.accuracy)?`${fmt(m.accuracy*100,1)}%`:'—';$('reward').textContent=fmt(m.episode_reward,2);$('elapsed').textContent=Number.isFinite(m.wall_elapsed_sec)?`${fmt(m.wall_elapsed_sec,1)}s`:'—';
  $('checkpoint').textContent=`Checkpoint: ${job?.checkpoint||'chưa có'}${job?.model_run?' · Model: '+job.model_run:''}`;
  $('checkpointLink').hidden=!job?.checkpoint;$('checkpointLink').href=job?.checkpoint?`/api/checkpoint?job=${encodeURIComponent(job.id)}`:'#';
  $('start').disabled=busy||!$('consent').checked||state.jobs.some(j=>liveStates.has(j.status));
  $('pause').disabled=busy||!['RUNNING','STARTING'].includes(job?.status);
  $('stop').disabled=busy||!liveStates.has(job?.status);
  $('resume').disabled=busy||!['PAUSED','PAUSING','STOPPED','INTERRUPTED','FAILED'].includes(job?.status)||(['STOPPED','INTERRUPTED','FAILED'].includes(job?.status)&&!job?.checkpoint);
  if(m.error)error(m.error);
  const body=$('models');body.replaceChildren();
  for(const model of state.models){const row=document.createElement('tr'),test=model.metrics.test||{},ppo=model.rl_metrics.PPO||{},base=model.rl_metrics.reactive_baseline||{};
    const values=[`${model.name}\n${model.run}`,`${model.source}\n${model.purpose}\n${model.author}\nDataset SHA: ${model.dataset_sha256?.slice(0,16)||'SIM_ENV'}`,`${fmt(test.precision)} / ${fmt(test.recall)}`,`${fmt(ppo.success_rate)} / ${fmt(base.success_rate)}`,fmt(model.metrics.onnx?.latency_ms_p95)];
    for(const value of values){const td=document.createElement('td');td.textContent=value;row.append(td);}const td=document.createElement('td');
    const bundle=document.createElement('a');bundle.textContent='BUNDLE → PC / Pi';bundle.href=`/api/export?run=${encodeURIComponent(model.run)}`;td.append(bundle);
    for(const name of Object.keys(model.artifacts).filter(n=>['model.onnx','actor.onnx','model.pt','model.zip','metrics.json'].includes(n))){const a=document.createElement('a');a.textContent=name;a.href=`/api/artifact?run=${encodeURIComponent(model.run)}&file=${encodeURIComponent(name)}`;td.append(a);}row.append(td);body.append(row);
  }
  $('compareNote').textContent=state.models.length?`${state.models.length} model nghiên cứu. Không có model nào được cấp quyền điều khiển robot.`:'Chưa có phiên bản model; không hiển thị kết quả giả.';
  drawCharts();drawSimulation(m.simulation);
}
function chart(id,series){const c=$(id),box=c.getBoundingClientRect(),dpr=window.devicePixelRatio||1;c.width=Math.max(1,box.width*dpr);c.height=Math.max(1,box.height*dpr);const ctx=c.getContext('2d');ctx.scale(dpr,dpr);ctx.clearRect(0,0,box.width,box.height);
  ctx.font='11px system-ui';ctx.fillStyle='#64788e';const all=series.flatMap(s=>s.values).filter(Number.isFinite);if(!all.length){ctx.fillText('Chưa có số liệu thực từ worker.',15,35);return;}
  const min=Math.min(...all),max=Math.max(...all),range=Math.max(max-min,1e-6),w=box.width-55,h=box.height-55;
  ctx.strokeStyle='#dce5ef';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(40,15);ctx.lineTo(40,h+20);ctx.lineTo(w+40,h+20);ctx.stroke();ctx.fillText(fmt(max,2),2,20);ctx.fillText(fmt(min,2),2,h+20);
  for(let j=0;j<series.length;j++){const s=series[j];ctx.strokeStyle=s.color;ctx.fillStyle=s.color;ctx.fillText(s.name,45+j*110,box.height-8);ctx.beginPath();let first=true;s.values.forEach((v,i)=>{if(!Number.isFinite(v))return;const x=40+i*w/Math.max(1,s.values.length-1),y=20+h-(v-min)/range*h;if(first){ctx.moveTo(x,y);first=false;}else ctx.lineTo(x,y);});ctx.stroke();}
}
function drawCharts(){const rewards=new Map();for(const v of history)if(Number.isFinite(v.episode_reward)&&v.episodes>0)rewards.set(v.episodes,v.episode_reward);chart('dlChart',[{name:'Loss',color:'#e88b28',values:history.map(v=>v.loss)},{name:'Accuracy [0..1]',color:'#176ada',values:history.map(v=>v.accuracy)}]);chart('rlChart',[{name:'Episode reward',color:'#1a9d72',values:[...rewards.values()]}]);}
function drawSimulation(s){const c=$('simCanvas'),box=c.getBoundingClientRect(),dpr=window.devicePixelRatio||1;c.width=Math.max(1,box.width*dpr);c.height=Math.max(1,box.height*dpr);const ctx=c.getContext('2d');ctx.scale(dpr,dpr);ctx.font='12px system-ui';ctx.fillStyle='#61768b';if(!s||s.source!=='SIMULATION'){ctx.fillText('Chưa có episode RL đang chạy. Không tạo robot giả.',15,35);return;}
 const [xmin,xmax,ymin,ymax]=s.bounds,scale=Math.min((box.width-40)/(xmax-xmin),(box.height-40)/(ymax-ymin)),ox=box.width/2,oy=box.height/2;
 ctx.save();ctx.translate(ox,oy);ctx.scale(scale,-scale);ctx.strokeStyle='#99afc4';ctx.lineWidth=1/scale;ctx.strokeRect(xmin,ymin,xmax-xmin,ymax-ymin);
 for(const [x,y,r,low]of s.obstacles){ctx.fillStyle=low?'#ee9b46':'#627c94';ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();}
 ctx.fillStyle='#179d70';ctx.beginPath();ctx.arc(s.goal[0],s.goal[1],.05,0,Math.PI*2);ctx.fill();ctx.translate(s.pose[0],s.pose[1]);ctx.rotate(s.pose[2]);ctx.fillStyle='#176ada';ctx.fillRect(-.07,-.13,.14,.26);ctx.strokeStyle='#176ada';ctx.lineWidth=2/scale;ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(.20,0);ctx.lineTo(.15,.04);ctx.moveTo(.20,0);ctx.lineTo(.15,-.04);ctx.stroke();ctx.restore();ctx.fillStyle='#61768b';ctx.fillText(`SIM · ${s.scene}`,15,17);
}
async function action(name){if(!selected)return;busy=true;error('');render();try{await api(`/api/jobs/${selected}/${name}`,{});}catch(e){error(e.message);}finally{busy=false;await pollOnce();}}
async function pollOnce(){try{state=await api('/api/state');token=state.csrf_token;$('connection').textContent='Dashboard kết nối · Không kết nối robot';render();history=selected?await api('/api/metrics/'+selected):[];drawCharts();}catch(e){$('connection').textContent='MẤT KẾT NỐI · trạng thái chưa xác nhận';$('start').disabled=true;error(e.message);}}
$('start').addEventListener('click',async()=>{if(!$('consent').checked)return;if(!confirm('Bạn tự bắt đầu TRAIN offline với cấu hình này? Không điều khiển robot.'))return;busy=true;error('');render();try{const payload={kind:$('kind').value,dataset:$('dataset').value,operator_confirmed:true};for(const id of ['seed','epochs','steps','batch_size','episodes','n_steps','max_seconds'])payload[id]=Number($(id).value);const j=await api('/api/jobs',payload);selected=j.id;$('consent').checked=false;}catch(e){error(e.message);}finally{busy=false;await pollOnce();}});
for(const name of ['pause','resume','stop'])$(name).addEventListener('click',()=>action(name));
$('consent').addEventListener('change',render);$('dataset').addEventListener('change',datasetInfo);$('job').addEventListener('change',()=>{selected=$('job').value;history=[];pollOnce();});
$('uploadBtn').addEventListener('click',async()=>{const f=$('upload').files[0];if(!f)return error('Chọn một file .npz trước.');try{const r=await fetch(`/api/datasets/upload?name=${encodeURIComponent(f.name)}`,{method:'POST',headers:{'X-Training-Token':token},body:f});const d=await r.json();if(!r.ok)throw new Error(d.error);await pollOnce();$('dataset').value=d.name;datasetInfo();}catch(e){error(e.message);}});
window.addEventListener('resize',()=>{drawCharts();drawSimulation(state.jobs.find(j=>j.id===selected)?.metrics?.simulation);});
(async function tick(){await pollOnce();setTimeout(tick,1000);})();
