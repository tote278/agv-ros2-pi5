/* STAGED mission UI, same map and authenticated API bridge as existing Control Center. */
(function(root){
'use strict';
const ACTIVE=new Set(['AUTHORIZED','RUNNING_WAYPOINT','BETWEEN_WAYPOINTS','RETURNING_HOME']);
class Draft {
  constructor(){this.points=[];this.returnMode='NONE';this.revision=0;this.preview=null;this.mission=null;}
  change(){this.revision++;this.preview=null;}
  editable(){return !ACTIVE.has(this.mission?.state);}
  add(p){if(!this.editable())throw Error('Nhiệm vụ đang chạy');if(this.points.length>=30)throw Error('Tối đa 30 điểm');if(!['x','y','yaw_deg'].every(k=>Number.isFinite(p[k])))throw Error('Tọa độ không hợp lệ');this.points.push({...p});this.change();}
  remove(i){if(!this.editable())throw Error('Nhiệm vụ đang chạy');this.points.splice(i,1);this.change();}
  move(i,delta){if(!this.editable())throw Error('Nhiệm vụ đang chạy');const j=i+delta;if(j<0||j>=this.points.length)return;[this.points[i],this.points[j]]=[this.points[j],this.points[i]];this.change();}
  edit(i,p){if(!this.editable()||!['x','y','yaw_deg'].every(k=>Number.isFinite(p[k])))throw Error('Không sửa được điểm');this.points[i]={...p};this.change();}
  acceptPreview(value,revision){if(revision!==this.revision)return false;this.preview=value;return true;}
  received(value){this.mission=value;if(value.state==='PAUSED_NEEDS_OPERATOR'||value.state==='CANCELED'||value.state==='FAILED')this.preview=null;/* Never start, ARM, sign or resume from telemetry. */}
}
function mount({api,run,message,selectMode,host,stop,initial=null,onUnavailable=()=>{}}){
  const d=new Draft(),panel=document.createElement('section');panel.className='panel';panel.id='missionPanel';
  panel.innerHTML=`<h3>NHIỆM VỤ AGV</h3><p>Chọn nhiều điểm trên bản đồ. Preview không làm xe chạy.</p>
  <div class="command-row"><button id="missionNew">TẠO NHIỆM VỤ</button><button id="missionAdd">THÊM TỪ X/Y/YAW</button></div>
  <p>Thứ tự · X (m) · Y (m) · Yaw (độ) · Trạng thái</p><div id="missionRows" class="mission-rows"></div>
  <label>QUAY VỀ ĐIỂM XUẤT PHÁT <select id="missionReturn"><option value="NONE">TẮT</option><option value="POSITION">RETURN POSITION — X/Y</option><option value="POSE">RETURN POSE — X/Y/HƯỚNG</option></select></label>
  <p>Giữ thứ tự đã chọn; chưa có tối ưu thứ tự bằng planner. Home lấy lúc bắt đầu. Sai số đề xuất 0,20 m / 15°, chưa phải độ chính xác đã đo.</p>
  <div class="command-row"><button id="missionPreview">XEM TRƯỚC TOÀN BỘ</button><button id="missionStart" class="primary" disabled>XÁC NHẬN VÀ BẮT ĐẦU</button></div>
  <div class="command-row"><button id="missionCancel">HỦY NHIỆM VỤ / STOP</button><button id="missionStop" class="danger">DỪNG ROBOT</button><button id="missionHistory">LỊCH SỬ</button></div>
  <p>Quyền tối đa 300 s; không tự gia hạn. Hết quyền: STOP và chờ operator khôi phục quyền, ARM, xem trước và xác nhận một nhiệm vụ mới từ phần còn lại. Không tự chạy tiếp.</p>
  <p>RETURN POSITION dùng hướng tiếp cận, không ép hướng HOME. RETURN POSE kiểm tra 15° sau kết quả Nav2; có thể báo không đạt dù Nav2 cho phép 0,70 rad.</p>
  <div id="missionProgress" role="status"></div><ol id="missionResults"></ol>
  <pre id="missionStatus" role="status">STAGED — chờ backend hỗ trợ; không tự nhận quyền/ARM.</pre>`;
  host.after(panel);let generation=0,busy=false,polling=false,closed=false;
  if(initial)d.received(initial);
  const $=id=>panel.querySelector('#'+id);
  function render(){
    const m=d.mission||{};
    $('missionProgress').textContent=`${m.state||'IDLE'} · Hoàn thành ${m.completed||0}/${m.waypoints?.length||0}`+(m.index!==undefined?` · Đang xét điểm ${m.index+1}`:'')+(m.reason?` · ${m.reason}`:'')+(m.home?` · HOME (${m.home.x.toFixed(3)}, ${m.home.y.toFixed(3)}, ${m.home.yaw_deg.toFixed(1)}°)`:'');
    const results=$('missionResults');results.replaceChildren();
    for(const [i,w] of (m.waypoints||[]).entries()){
      const li=document.createElement('li');li.textContent=`${w.is_home?'HOME':'Điểm '+(i+1)}: ${w.status}`+(w.arrival_error?` · Sai số TF ${w.arrival_error.position_m.toFixed(3)} m / ${w.arrival_error.yaw_deg.toFixed(1)}°`:'');results.append(li);
    }
    if(m.home_error){const li=document.createElement('li');li.textContent=`HOME: sai số TF ${m.home_error.position_m.toFixed(3)} m / ${m.home_error.yaw_deg.toFixed(1)}° (ước lượng, không phải thực đo độc lập)`;results.append(li);}
    const editable=d.editable()&&!busy,rows=$('missionRows');
    // Telemetry must not destroy a numeric input while operator is editing it.
    const preserveInput=editable&&rows.contains(document.activeElement);
    if(!preserveInput){rows.replaceChildren();
    d.points.forEach((p,i)=>{
      const row=document.createElement('div');row.className='mission-row';
      const label=document.createElement('strong');label.textContent=String(i+1);row.append(label);
      for(const k of ['x','y','yaw_deg']){const input=document.createElement('input');input.type='number';input.step=k==='yaw_deg'?'1':'.01';input.value=p[k];input.disabled=!editable;input.setAttribute('aria-label',`${k} điểm ${i+1}`);input.onchange=run(()=>{const next={...d.points[i],[k]:Number(input.value)};d.edit(i,next);generation++;render();});row.append(input);}
      for(const [text,fn] of [['↑',()=>d.move(i,-1)],['↓',()=>d.move(i,1)],['XÓA',()=>d.remove(i)]]){const b=document.createElement('button');b.textContent=text;b.disabled=!editable;b.onclick=run(()=>{fn();generation++;render();});row.append(b);}
      const status=document.createElement('small');status.textContent=d.mission?.waypoints?.[i]?.status||'PENDING';row.append(status);rows.append(row);
    });
    }
    $('missionReturn').disabled=!editable;$('missionReturn').value=d.returnMode;
    $('missionNew').disabled=!editable;$('missionAdd').disabled=!editable;
    $('missionPreview').disabled=!editable||!d.points.length;
    $('missionStart').disabled=!editable||!d.preview||!d.points.length;
  }
  function add(p){if(closed)throw Error('MISSION_CAPABILITY_UNAVAILABLE');d.add(p);generation++;render();message('Đã thêm điểm '+d.points.length+'; chưa gửi Goal.');}
  $('missionNew').onclick=run(()=>{if(!d.editable())throw Error('Hủy nhiệm vụ đang chạy trước');d.points=[];d.mission=null;d.change();generation++;selectMode('mission');render();});
  $('missionAdd').onclick=run(()=>add({x:Number(document.getElementById('goalX').value),y:Number(document.getElementById('goalY').value),yaw_deg:Number(document.getElementById('goalYaw').value)}));
  $('missionReturn').onchange=()=>{d.returnMode=$('missionReturn').value;d.change();generation++;render();};
  $('missionPreview').onclick=run(async()=>{
    busy=true;const revision=d.revision,g=++generation;render();
    try{const value=await api('/api/v1/nav/mission/preview',{points:d.points,return_mode:d.returnMode});
      if(g===generation&&d.acceptPreview(value,revision))$('missionStatus').textContent=`PREVIEWED · ${value.segments.length} chặng · ${value.length_m.toFixed(2)} m\nPhiên/receipt vẫn có hạn; chưa ARM hoặc gửi Goal. Hành trình dài có thể bị dừng khi hết quyền.${value.authority_budget?`\nQuyền WEB còn ${value.authority_budget.web_grant_remaining_sec.toFixed(0)} s; thời gian đi tối thiểu lý tưởng ${value.authority_budget.optimistic_min_travel_sec.toFixed(0)} s. ${value.authority_budget.warning}`:''}`;
    }finally{busy=false;render();}
  });
  $('missionStart').onclick=run(async()=>{
    if(busy||!d.preview) return;
    if(!confirm('Bắt đầu toàn bộ nhiệm vụ trong phiên WEB NAV2 đã được operator cấp quyền và ARM? Không tự ARM hoặc ký mới.'))return;
    busy=true;const p=d.preview,g=++generation;render();
    try{const value=await api('/api/v1/nav/mission/start',{preview_id:p.preview_id,confirmed:true,client_request_id:crypto.randomUUID()});
      if(g===generation){d.received(value);d.preview=null;$('missionStatus').textContent=JSON.stringify(value,null,2);}
    }finally{busy=false;render();}
  });
  $('missionCancel').onclick=run(async()=>{generation++;d.preview=null;const value=await api('/api/v1/nav/mission/cancel',{});d.received(value);$('missionStatus').textContent=JSON.stringify(value,null,2);render();});
  $('missionStop').onclick=run(async()=>{generation++;d.preview=null;await stop();message('Đã yêu cầu STOP chính thức; chờ ACK và telemetry thật.');});
  $('missionHistory').onclick=run(async()=>{const value=await api('/api/v1/nav/mission/history');$('missionStatus').textContent=JSON.stringify(value,null,2);});
  async function poll(){
    if(closed||polling)return;polling=true;const g=generation;
    try{const value=await api('/api/v1/nav/mission');if(g===generation){const before=JSON.stringify(d.mission);d.received(value.mission);if(before!==JSON.stringify(d.mission)){render();$('missionStatus').textContent=JSON.stringify(value.mission,null,2);}}}
    catch(error){if(!closed){d.preview=null;$('missionStatus').textContent='Mission chưa sẵn sàng: '+error.message;onUnavailable(error);}}
    finally{polling=false;}
  }
  const timer=setInterval(poll,1000);render();
  return {add,draw(marker,line){const pts=ACTIVE.has(d.mission?.state)?d.mission.waypoints:d.points;pts.forEach((p,i)=>marker(p,p.status==='SUCCEEDED'?'#22905c':'#b66ae2',p.is_home?'HOME':String(i+1)));if(d.preview)for(const s of d.preview.segments)line(s.path.map(p=>[p.x,p.y]),'#b66ae2',3);},stopPolling(){clearInterval(timer);},destroy(){closed=true;generation++;d.preview=null;clearInterval(timer);panel.remove();},draft:d};
}
const exported={Draft,mount,ACTIVE};if(typeof module!=='undefined')module.exports=exported;else root.TotetMissionUI=exported;
})(typeof window!=='undefined'?window:globalThis);
