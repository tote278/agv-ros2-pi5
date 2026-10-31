"use strict";
(function(){
const $=id=>document.getElementById(id), M=ToteCoordinates, E=ToteEngine;
const defaults={host:'tote-pi.local',port:8765,linearMax:.10,angularMax:.30,refresh:500,demo:true,autoReconnect:true,enableCommands:false,theme:'light',remember:false,passwordHash:null};
const state={settings:{...defaults},loggedIn:false,page:'home',connected:false,status:null,meta:null,image:null,visual:{},selected:null,preview:null,token:null,command:'IDLE',holding:false,drive:[0,0],epoch:0,serial:0,pending:new Map(),busy:new Set(),events:[],lastSeen:0,lastPoll:0,lastBeat:0,lastMap:0,nextReconnect:0,latency:null,native:false,restored:false,backendId:null,confirmAction:null,trail:[],nativeTick:0,socket:null,socketRetry:0};
const sim=new E.Simulator(), timer=new E.ElapsedTimer();
const views=['home','manual','map','nav','sensors','logs','settings'];
const endpoint={status:'/api/v1/status',meta:'/api/v1/map/meta',readiness:'/api/v1/nav/readiness',preview:'/api/v1/control/preview',goal:'/api/v1/nav/goal',initial:'/api/v1/localization/initial_pose',stop:'/api/v1/stop',cancel:'/api/v1/nav/cancel',teleop:'/api/v1/teleop',session:'/api/v1/control/session'};
function base(){return `http://${state.settings.host}:${state.settings.port}`;}
function num(value,d=2){return typeof value==='number'&&Number.isFinite(value)?value.toFixed(d):'N/A';}
function statusVi(s){return ({IDLE:'CHỜ',NAVIGATING:'ĐANG ĐI ĐẾN',PLANNING:'ĐANG LẬP KẾ HOẠCH',SUCCEEDED:'ĐÃ ĐẾN ĐÍCH',FAILED:'THẤT BẠI',CANCELED:'ĐÃ HỦY',BLOCKED:'BỊ CHẶN',NOT_READY:'CHƯA SẴN SÀNG',WAITING_FOR_INITIAL_POSE:'CHỜ ĐẶT VỊ TRÍ'})[s]||s||'N/A';}
function AddLog(category,message,severity='INFO'){
  state.events.unshift({timestamp:new Date().toISOString(),category,message:String(message),severity});
  state.events.length=Math.min(state.events.length,200);renderLog();
}
function renderLog(){const box=$('eventLog');box.replaceChildren();state.events.forEach(e=>{const row=document.createElement('div');row.className='event';const title=document.createElement('small');title.textContent=`${e.timestamp} / ${e.category} / ${e.severity}`;row.append(title,document.createTextNode(e.message));box.append(row);});}
function SetCommandState(value,detail=''){state.command=value;$('commandState').textContent=value;$('commandDetail').textContent=detail||'DỪNG luôn được ưu tiên.';}
function SetConnectionState(online,detail=''){
  const before=state.connected;state.connected=online;
  $('connection').textContent=state.settings.demo?'MÔ PHỎNG':online?'ĐÃ KẾT NỐI':'MẤT KẾT NỐI';
  $('connection').className='badge '+(online?'good':'error');
  if(before!==online)AddLog(online?'CONNECT':'DISCONNECT',detail||$('connection').textContent,online?'INFO':'WARN');
}
function nativeMessage(message){if(window.AppInventor){window.AppInventor.setWebViewString(JSON.stringify(message));return true;}return false;}
function save(){const text=JSON.stringify(state.settings);if(!nativeMessage({type:'storage',value:text}))localStorage.setItem('tote-v2-settings',text);}
function loadSettings(raw){try{const obj=typeof raw==='string'?JSON.parse(raw):raw;if(obj&&typeof obj==='object')state.settings={...defaults,...obj};}catch{AddLog('SETTINGS','Cấu hình lưu không hợp lệ; dùng mặc định.','WARN');}
  if(!E.validHost(state.settings.host))state.settings.host=defaults.host;
  state.settings.port=E.clamp(Number(state.settings.port)||8765,1,65535);
  state.settings.linearMax=E.clamp(Number(state.settings.linearMax)||.1,.02,.3);state.settings.angularMax=E.clamp(Number(state.settings.angularMax)||.3,.05,.8);state.settings.refresh=E.clamp(Number(state.settings.refresh)||500,250,1000);
  state.settings.enableCommands=false; // A new application session always starts locked.
  for(const [id,key] of [['host','host'],['port','port'],['linearMax','linearMax'],['angularMax','angularMax'],['refresh','refresh'],['theme','theme']])$(id).value=state.settings[key];
  for(const [id,key] of [['demoMode','demo'],['autoReconnect','autoReconnect'],['remember','remember']])$(id).checked=!!state.settings[key];
  $('enableCommands').checked=false;document.body.classList.toggle('dark',state.settings.theme==='dark');
  applyLimits();state.restored=true;if(state.settings.remember)openApp();
}
function applyLimits(){$('linear').max=state.settings.linearMax;$('angular').max=state.settings.angularMax;$('linear').value=Math.min(Number($('linear').value),state.settings.linearMax);$('angular').value=Math.min(Number($('angular').value),state.settings.angularMax);speedLabels();}
function speedLabels(){$('linearValue').textContent=num(Number($('linear').value))+' m/s';$('angularValue').textContent=num(Number($('angular').value))+' rad/s';}
async function digest(text){const bytes=new TextEncoder().encode('TOTE_AGV_V2_LOCAL:'+text);const result=await crypto.subtle.digest('SHA-256',bytes);return [...new Uint8Array(result)].map(x=>x.toString(16).padStart(2,'0')).join('');}
async function login(){const hash=await digest($('password').value);const expected=state.settings.passwordHash||await digest('1234');if(hash!==expected){$('loginMessage').textContent='Mật khẩu chưa đúng.';return;}
  state.settings.remember=$('remember').checked;save();$('password').value='';openApp();AddLog('LOGIN','Đăng nhập ứng dụng.');}
function openApp(){state.loggedIn=true;$('login').hidden=true;$('app').hidden=false;changeMode();}
function ShowPage(page){if(!views.includes(page))return;if(state.holding)EmergencyStop('Đổi trang');state.page=page;
  document.querySelectorAll('[data-panel]').forEach(e=>e.hidden=e.dataset.panel!==page);document.querySelectorAll('nav [data-page]').forEach(e=>e.classList.toggle('active',e.dataset.page===page));resize();}
function changeMode(){if(state.socket){state.socket.close();state.socket=null;}state.status=null;state.meta=null;state.image=null;state.visual={};state.selected=null;state.preview=null;state.token=null;state.trail=[];state.backendId=null;sim.reset();state.epoch++;state.lastPoll=0;state.lastSeen=0;
  $('demoBanner').hidden=!state.settings.demo;$('hostLabel').textContent=state.settings.demo?'Mô phỏng nội bộ / V2':base();SetCommandState('IDLE');SetConnectionState(state.settings.demo);
  if(state.settings.demo){state.meta={width:160,height:120,resolution:.05,origin_x:-4,origin_y:-3,origin_yaw:0,revision:1};state.status=sim.snapshot();}
  render();fitMap();
}
// Transport uses native MIT Web components only. There is no fetch fallback to a robot.
function API_Request(path,method='GET',body=null,channel='read'){
  if(state.settings.demo)return Promise.reject(new Error('Demo không được gọi HTTP robot.'));
  if(!state.native)return Promise.reject(new Error('Live yêu cầu app MIT / Companion. Trình duyệt chỉ chạy demo.'));
  if(state.busy.has(channel))return Promise.reject(new Error('BUSY'));
  if(channel==='motion'&&performance.now()-state.nativeTick>350)return Promise.reject(new Error('App đang ở nền; dừng deadman.'));
  const id=++state.serial,epoch=state.epoch,url=base()+path+(path.includes('?')?'&':'?')+`_aia=${epoch}_${id}`;
  state.busy.add(channel);
  return new Promise((resolve,reject)=>{
    const timeout=setTimeout(()=>{if(!state.pending.has(url))return;state.pending.delete(url);state.busy.delete(channel);reject(new Error('HTTP timeout'));if(channel==='motion')EmergencyStop('HTTP timeout');},channel==='motion'?650:2500);
    state.pending.set(url,{resolve,reject,channel,epoch,id,timeout,start:performance.now()});
    nativeMessage({type:'request',channel,id,url,base:base(),method,body:JSON.stringify(body||{}),token:state.token||''});
  });
}
function API_HandleResponse(url,code,content){const req=state.pending.get(url);if(!req){if(url.includes(endpoint.teleop)&&!state.holding&&!state.settings.demo)requestStop();return;}
  clearTimeout(req.timeout);state.pending.delete(url);state.busy.delete(req.channel);
  if(req.epoch!==state.epoch){req.reject(new Error('STALE'));if(req.channel==='motion')requestStop();return;}
  state.latency=performance.now()-req.start;let data;try{data=JSON.parse(content||'{}');}catch{data={detail:'Response JSON không hợp lệ'};}
  if(code<200||code>=300){req.reject(new Error(typeof data.detail==='object'?data.detail.message: data.detail||`HTTP ${code}`));return;}
  req.resolve(data);
}
function requestStop(){if(state.settings.demo||!state.native||state.busy.has('stop'))return;
  API_Request(endpoint.stop,'POST',{},'stop').then(()=>{if(state.command==='STOPPING')SetCommandState('IDLE','Máy chủ đã xác nhận STOP.');}).catch(e=>{SetCommandState('ERROR',`STOP chưa được xác nhận: ${e.message}. Deadman máy chủ vẫn áp dụng.`);});}
function EmergencyStop(reason='Dừng khẩn cấp'){
  state.holding=false;state.drive=[0,0];state.epoch++;state.preview=null;sim.stop();
  document.querySelectorAll('[data-drive]').forEach(e=>e.classList.remove('held'));$('deadman').textContent='ĐÃ NHẢ NÚT';
  SetCommandState(state.settings.demo?'IDLE':'STOPPING',reason);AddLog('STOP',reason,'WARN');requestStop();render();
}
function canDrive(){const s=state.status;return state.settings.demo||(state.settings.enableCommands&&state.connected&&state.token&&s?.ros_ready&&s?.safety_available&&s?.control?.commands_enabled&&s?.command_state!=='NAVIGATING'&&performance.now()-state.lastSeen<1200);}
function TeleopStart(direction){if(!state.loggedIn||document.hidden||state.page!=='manual'||!canDrive()||!['IDLE','ERROR'].includes(state.command)){AddLog('TELEOP','Lệnh bị chặn: chưa sẵn sàng hoặc đang thực thi.','WARN');return;}
  const v=E.clamp(Number($('linear').value),0,state.settings.linearMax),w=E.clamp(Number($('angular').value),0,state.settings.angularMax);
  state.drive=({forward:[v,0],backward:[-v,0],left:[0,w],right:[0,-w]})[direction]||[0,0];state.holding=true;state.lastBeat=0;SetCommandState('EXECUTING');$('deadman').textContent='ĐANG GIỮ NÚT';
  if(state.settings.demo)sim.manual(...state.drive);else heartbeat();AddLog('TELEOP',`Giữ nút ${direction}; v=${state.drive[0]} m/s, w=${state.drive[1]} rad/s.`);
}
function heartbeat(){if(!state.holding||state.settings.demo||state.busy.has('motion'))return;if(!canDrive()){EmergencyStop('Deadman: mất điều kiện điều khiển');return;}
  state.lastBeat=performance.now();API_Request(endpoint.teleop,'POST',{linear:state.drive[0],angular:state.drive[1],ttl_ms:300,takeover:false},'motion')
    .then(()=>{if(!state.holding)requestStop();}).catch(e=>{if(e.message!=='STALE')EmergencyStop(`Teleop lỗi: ${e.message}`);});
}
function TeleopStop(){if(state.holding)EmergencyStop('Nhả nút / deadman STOP');}
function validatePose(p){return p&&[p.x,p.y,p.yaw_deg].every(Number.isFinite)&&Math.abs(p.x)<=10000&&Math.abs(p.y)<=10000&&Math.abs(p.yaw_deg)<=180;}
function enteredPose(){const inputs=['goalX','goalY','goalYaw'];if(inputs.some(id=>$(id).value.trim()===''))throw new Error('Nhập đủ X, Y và Yaw.');const p={x:Number($('goalX').value),y:Number($('goalY').value),yaw_deg:Number($('goalYaw').value)};if(!validatePose(p))throw new Error('Tọa độ phải hữu hạn; Yaw từ -180 đến +180 độ.');return p;}
function SelectGoal(x,y){if(!state.meta)return;state.selected={x,y,yaw_deg:Number($('mapYaw').value)||0};state.preview=null;updateSelected();AddLog('GOAL','Chỉ chọn điểm; chưa gửi goal.');draw();}
function updateSelected(){if(!state.selected)return;$('goalX').value=state.selected.x.toFixed(3);$('goalY').value=state.selected.y.toFixed(3);$('goalYaw').value=state.selected.yaw_deg;$('selectedText').textContent=`X ${num(state.selected.x,3)} m / Y ${num(state.selected.y,3)} m / Yaw ${num(state.selected.yaw_deg,1)} độ`;}
async function preview(kind='goal'){
  if(!['IDLE','ERROR'].includes(state.command))throw new Error('Dừng/hủy lệnh hiện tại trước.');
  const p=enteredPose();state.selected={...p};draw();
  if(state.settings.demo){state.preview={kind,p,preview_id:'INTERNAL_DEMO',epoch:state.epoch,expires:performance.now()+60000};}
  else{const result=await API_Request(endpoint.preview,'POST',{kind,points:[{...p,wait_sec:0}]},'nav');if(!result.valid)throw new Error(result.errors.join('; '));state.preview={kind,p,preview_id:result.preview_id,epoch:state.epoch,expires:performance.now()+60000};}
  $('previewText').textContent=`Preview ${kind}: X ${num(p.x,3)} / Y ${num(p.y,3)} / Yaw ${num(p.yaw_deg,1)} độ. Chưa gửi lệnh.`;AddLog('GOAL','Preview hợp lệ.');return state.preview;
}
function confirm(title,text,action){state.confirmAction=action;$('confirmTitle').textContent=title;$('confirmText').textContent=text;$('confirmDialog').showModal();}
async function SendGoal(kind='goal'){
  if(!state.settings.demo&&(!state.settings.enableCommands||!state.token))throw new Error('Lệnh thật đang khóa hoặc chưa xác thực PIN Pi.');
  const p=enteredPose();const plan=state.preview;
  if(!plan||plan.kind!==kind||plan.epoch!==state.epoch||plan.expires<performance.now()||['x','y','yaw_deg'].some(k=>plan.p[k]!==p[k]))throw new Error('Cần preview mới đúng tọa độ trước khi GO.');
  confirm(kind==='goal'?'Gửi đích di chuyển?':'Đặt vị trí robot? ',`X ${num(p.x,3)} m; Y ${num(p.y,3)} m; Yaw ${num(p.yaw_deg,1)} độ. ${state.settings.demo?'MÔ PHỎNG NỘI BỘ':'LỆNH ĐẾN ROBOT THẬT'}`,async()=>{
    if(state.preview!==plan||state.epoch!==plan.epoch||plan.expires<performance.now())throw new Error('Preview đã hết hiệu lực.');
    if(!['IDLE','ERROR'].includes(state.command)||state.holding)throw new Error('Lệnh hiện tại chưa kết thúc.');
    SetCommandState('SENDING');state.preview=null;
    if(state.settings.demo){if(kind==='goal'){sim.go(p);SetCommandState('EXECUTING');}else{sim.stop();sim.pose={available:true,frame:'map',...p};SetCommandState('IDLE');}AddLog(kind==='goal'?'GOAL':'AMCL','Thao tác mô phỏng đã xác nhận.');return;}
    if(kind==='goal'){const ready=await API_Request(endpoint.readiness);if(!ready.ready)throw new Error((ready.reasons||['Nav2 chưa sẵn sàng']).join('; '));}
    if(state.epoch!==plan.epoch||state.command!=='SENDING'||document.hidden)throw new Error('Lệnh đã bị STOP hoặc app chuyển nền.');
    await API_Request(kind==='goal'?endpoint.goal:endpoint.initial,'POST',{...p,preview_id:plan.preview_id},'nav');SetCommandState(kind==='goal'?'EXECUTING':'IDLE');AddLog(kind==='goal'?'GOAL':'AMCL','Đã gửi yêu cầu; vị trí ban đầu chưa chứng nhận hội tụ.');
  });
}
async function CancelGoal(){state.epoch++;state.preview=null;SetCommandState('STOPPING');if(state.settings.demo){sim.stop();SetCommandState('IDLE');}else{await API_Request(endpoint.cancel,'POST',{},'stop');SetCommandState('IDLE');}AddLog('GOAL CANCEL','Hủy đích.');}
async function poll(){if(state.settings.demo||state.busy.has('read')||!state.loggedIn||document.hidden)return;
  if(!state.connected&&!state.settings.autoReconnect&&state.lastPoll)return;
  state.lastPoll=performance.now();
  try{const snapshot=await API_Request(endpoint.status);UpdateTelemetry(snapshot);if(!state.meta||snapshot.map_revision!==state.meta.revision||performance.now()-state.lastMap>3000)await loadMap();}
  catch(e){if(e.message==='STALE'||e.message==='BUSY')return;SetConnectionState(false,e.message);if(state.holding)EmergencyStop('Mất kết nối');state.status=null;state.visual={};render();}
}
function UpdateTelemetry(s){if(state.settings.demo&&!s.mock)return;if(!state.settings.demo&&s.mock){SetConnectionState(false,'Pi trả MOCK: không dùng để cấp phép lệnh thật.');state.status=null;render();return;}
  if(state.backendId&&s.backend_id!==state.backendId){state.token=null;state.preview=null;if(state.holding)EmergencyStop('Backend đã khởi động lại');}
  state.backendId=s.backend_id;state.status=s;state.lastSeen=performance.now();SetConnectionState(true);
  if(s.pose?.available&&s.pose.frame==='map'){state.trail.push([s.pose.x,s.pose.y]);if(state.trail.length>800)state.trail.shift();}
  if(state.holding&&(!s.safety_available||s.safety_stop)){EmergencyStop('ESP32 safety báo STOP hoặc dữ liệu safety không còn hợp lệ');}
  if(!state.holding&&['SUCCEEDED','FAILED','CANCELED'].includes(s.nav_state)&&state.command==='EXECUTING')SetCommandState('IDLE',statusVi(s.nav_state));render();
}
function openVisualSocket(){
 if(state.settings.demo||!state.native||!state.loggedIn||document.hidden||state.socket||performance.now()<state.socketRetry)return;
 state.socketRetry=performance.now()+5000;
 const ws=new WebSocket(base().replace(/^http:/,'ws:')+'/ws/realtime');state.socket=ws;
 ws.onmessage=e=>{if(state.settings.demo||state.socket!==ws)return;try{const msg=JSON.parse(e.data);if(msg.type==='telemetry'){if(msg.status.mock){ws.close();return;}state.visual={...state.visual,...msg.visual};UpdateTelemetry(msg.status);}}catch{AddLog('SENSOR WARNING','Không đọc được realtime packet.','WARN');}};
 ws.onclose=()=>{if(state.socket===ws){state.socket=null;if(state.holding)EmergencyStop('WebSocket ngắt kết nối');}};
 ws.onerror=()=>ws.close();
}
async function loadMap(){state.lastMap=performance.now();try{const meta=await API_Request(endpoint.meta);if(!Number.isFinite(meta.resolution)||meta.resolution<=0||!meta.width||!meta.height)throw new Error('Map metadata không hợp lệ');state.meta=meta;
  const image=new Image(),revision=meta.revision,backend=meta.backend_id;image.onload=()=>{if(!state.settings.demo&&state.meta?.revision===revision&&state.meta.backend_id===backend){state.image=image;fitMap();}};image.onerror=()=>{state.image=null;$('mapMessage').textContent='Không tải được ảnh map.';};image.src=base()+`/api/v1/map/image.png?r=${meta.revision}&e=${encodeURIComponent(meta.backend_id||'')}`;
  }catch(e){state.meta=null;state.image=null;$('mapMessage').textContent='Chưa có map hợp lệ: '+e.message;}}
function card(label,value,detail='',level=''){const e=document.createElement('div');e.className='card';const h=document.createElement('h3');h.textContent=label;const v=document.createElement('div');v.className='value '+level;v.textContent=value;const d=document.createElement('div');d.className='detail';d.textContent=detail;e.append(h,v,d);return e;}
function render(){
 const s=state.status;const fresh=state.settings.demo||performance.now()-state.lastSeen<1500;
 $('latency').textContent='API: '+(state.settings.demo?'MÔ PHỎNG':num(state.latency,0)+' ms');
 $('lockLabel').textContent=state.settings.demo?'LỆNH DEMO: NỘI BỘ':state.settings.enableCommands&&s?.control?.commands_enabled&&state.token?'LỆNH THẬT: SẴN SÀNG':'LỆNH THẬT: KHÓA';
 $('modeLabel').textContent=s?.mode||'N/A';$('mapState').textContent=state.settings.demo?'MAP MÔ PHỎNG':s?.selected_map?.valid?'MAP ĐÃ CHỌN':'FINAL MAP CHƯA CHỌN';
 $('safetyLabel').textContent='An toàn: '+(!s?.safety_available?'N/A':s.safety_stop?'STOP':'OK');
 $('navStatus').textContent=statusVi(s?.nav_state);$('navFeedback').textContent=`Còn ${num(s?.nav_feedback?.distance_remaining)} m / ${num(s?.nav_feedback?.navigation_time_sec,0)} s`;$('readyReasons').textContent=s?.navigation_ready?'Nav2 sẵn sàng theo backend.':s?.localization_state||'CHƯA CÓ DỮ LIỆU ROBOT';
 const health=$('healthCards');health.replaceChildren();for(const [key,label,rate] of [['api','Pi / API'],['ros','ROS'],['esp32','ESP32'],['lidar','LiDAR','scan_hz'],['imu','IMU','imu_hz'],['odometry','Odometry','odom_hz'],['ekf','EKF','filtered_odom_hz'],['map','SLAM / Map','map_hz'],['nav2','Nav2'],['amcl','AMCL'],['safety','Safety']]){const val=!s||!fresh?'N/A':key==='api'?'OK':key==='ros'?(s.ros_ready?'OK':'OFF'):s.health?.[key]||'N/A';health.append(card(label,val,rate?num(s?.rates?.[rate],1)+' Hz':'',val==='OK'?'good':val==='WARN'?'warning':''));}
 const b=s?.battery;$('batteryValues').textContent=b?.available?`${num(b.voltage)} V / ${num(b.percent,1)} % / ${num(b.current,3)} A / ${num(b.power)} W`:'CHƯA CÓ DỮ LIỆU PIN';$('batteryBar').style.width=b?.available&&Number.isFinite(b.percent)?E.clamp(b.percent,0,100)+'%':'0%';
 const sensors=$('sensorCards');sensors.replaceChildren();const tel=s?.esp32?.telemetry||{};
 for(const [key,label,unit] of [['encoder_left','Encoder trái','tick'],['encoder_right','Encoder phải','tick'],['rpm_left','Wheel RPM trái','RPM'],['rpm_right','Wheel RPM phải','RPM'],['pwm_left','PWM trái',''],['pwm_right','PWM phải','']]){const t=tel[key];sensors.append(card(label,t?.available?num(t.value,key.startsWith('encoder')?0:2):'N/A',unit,t?.available?'good':''));}
 const imu=s?.imu;for(const [label,value,unit] of [['Gyro X',imu?.angular_velocity?.[0],'rad/s'],['Gyro Y',imu?.angular_velocity?.[1],'rad/s'],['Gyro Z',imu?.angular_velocity?.[2],'rad/s'],['Heading map',s?.pose?.available?s.pose.yaw_deg:null,'độ']])sensors.append(card(label,num(value),unit));
 $('rawStatus').textContent=JSON.stringify({pose:s?.pose||null,odom:s?.odom||null,filtered_odom:s?.filtered_odom||null,imu:s?.imu||null,tf:s?.tf_health||null,lifecycle:s?.lifecycle_states||null,system:s?.system||null},null,2);
 $('elapsed').textContent=timer.text();draw();
}
const canvas=$('mapCanvas'),ctx=canvas.getContext('2d');let scale=1,offsetX=0,offsetY=0,pointer=null;
function resize(){const r=canvas.getBoundingClientRect();if(!r.width)return;const dpr=Math.min(devicePixelRatio||1,2);canvas.width=Math.round(r.width*dpr);canvas.height=Math.round(r.height*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);fitMap();}
function fitMap(){if(!state.meta)return;const r=canvas.getBoundingClientRect();scale=Math.min(r.width/state.meta.width,r.height/state.meta.height)*.93;offsetX=(r.width-state.meta.width*scale)/2;offsetY=(r.height-state.meta.height*scale)/2;draw();}
function screen(x,y){const p=M.mapToPixel(state.meta,x,y);return{x:offsetX+p.x*scale,y:offsetY+p.y*scale};}
function line(points,color,width=2){if(!points?.length||!state.meta)return;ctx.strokeStyle=color;ctx.lineWidth=width;ctx.beginPath();points.forEach((p,i)=>{const q=screen(...p);i?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y);});ctx.stroke();}
function draw(){const r=canvas.getBoundingClientRect();if(!r.width)return;ctx.clearRect(0,0,r.width,r.height);ctx.fillStyle='#e2e9ef';ctx.fillRect(0,0,r.width,r.height);if(!state.meta){$('mapMessage').textContent='CHƯA CÓ BẢN ĐỒ / POSE MAP';return;}
 if(state.settings.demo){ctx.fillStyle='#fafcfd';ctx.fillRect(offsetX,offsetY,state.meta.width*scale,state.meta.height*scale);ctx.strokeStyle='#8294a6';ctx.lineWidth=3;ctx.strokeRect(offsetX+5,offsetY+5,state.meta.width*scale-10,state.meta.height*scale-10);for(const o of sim.obstacles){const p=screen(o.x,o.y);ctx.fillStyle='#5c6b7c';ctx.beginPath();ctx.arc(p.x,p.y,o.r/state.meta.resolution*scale,0,Math.PI*2);ctx.fill();}line(sim.trail,'#8aa7c3',1);if(sim.goal)line([[sim.pose.x,sim.pose.y],[sim.goal.x,sim.goal.y]],'#28a392');}
 else if(state.image){ctx.imageSmoothingEnabled=false;ctx.drawImage(state.image,offsetX,offsetY,state.meta.width*scale,state.meta.height*scale);line(state.trail,'#96a9bc',1);}
 const layers=state.visual;line(layers.global_path?.points,'#168c62',2);line(layers.local_path?.points,'#c28118',2);for(const p of (layers.scan?.frame==='map'?layers.scan.points:[])||[]){const q=screen(...p);ctx.fillStyle='#c75739';ctx.fillRect(q.x,q.y,2,2);}
 const pose=state.status?.pose;if(pose?.available&&pose.frame==='map'&&(state.settings.demo||performance.now()-state.lastSeen<1500)){
   const a=pose.yaw_deg*Math.PI/180,c=Math.cos(a),s=Math.sin(a),p=screen(pose.x,pose.y),unit=scale/state.meta.resolution;
   // Operator symbol remains readable when zoomed out; center/yaw stay exact.
   const displayUnit=Math.max(unit,130),imageYaw=a-state.meta.origin_yaw;
   function body(x,y){return{x:p.x+(Math.cos(imageYaw)*x-Math.sin(imageYaw)*y)*displayUnit,y:p.y-(Math.sin(imageYaw)*x+Math.cos(imageYaw)*y)*displayUnit};}
   const corners=[[.07,.13],[.07,-.13],[-.07,-.13],[-.07,.13]].map(([x,y])=>body(x,y));ctx.fillStyle='#1457b5';ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.beginPath();corners.forEach((q,i)=>i?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y));ctx.closePath();ctx.fill();ctx.stroke();
   for(const y of [-.14,.14]){const from=body(-.055,y),to=body(.055,y);ctx.strokeStyle='#253342';ctx.lineWidth=Math.max(3,displayUnit*.04);ctx.beginPath();ctx.moveTo(from.x,from.y);ctx.lineTo(to.x,to.y);ctx.stroke();}
   const front=body(.25,0);ctx.strokeStyle='#ef752d';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(front.x,front.y);ctx.stroke();ctx.fillStyle='#eef4fb';ctx.beginPath();ctx.arc(p.x,p.y,3,0,2*Math.PI);ctx.fill();
   if(state.settings.demo){ctx.strokeStyle='rgba(184,74,42,.28)';ctx.lineWidth=1;for(let i=0;i<28;i++){const angle=i*Math.PI*2/28,q=screen(pose.x+1.5*Math.cos(angle),pose.y+1.5*Math.sin(angle));ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke();}}
 }
 if(state.selected){const p=screen(state.selected.x,state.selected.y);ctx.strokeStyle='#d17914';ctx.lineWidth=3;ctx.beginPath();ctx.arc(p.x,p.y,8,0,Math.PI*2);ctx.stroke();const a=state.selected.yaw_deg*Math.PI/180,q=screen(state.selected.x+.3*Math.cos(a),state.selected.y+.3*Math.sin(a));ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke();}
 $('mapMessage').textContent=state.settings.demo?'MÔ PHỎNG: pose đứng yên đến khi giữ nút hoặc xác nhận GO.':'Map / robot chỉ lấy từ dữ liệu Pi; click chỉ chọn điểm.';
}
async function guarded(fn){try{await fn();}catch(e){if(!['BUSY','STALE'].includes(e.message)){SetCommandState('ERROR',e.message);AddLog('HTTP ERROR',e.message,'ERROR');$('previewText').textContent=e.message;}}}
window.ToteNative={
 restore(raw){state.native=!!window.AppInventor;$('nativeState').textContent=state.native?'MIT Web + TinyDB đã kết nối.':'Chế độ trình duyệt: chỉ demo.';loadSettings(raw);},
 response:API_HandleResponse,
 failure(url,message){API_HandleResponse(url,0,JSON.stringify({detail:message||'Lỗi HTTP / timeout'}));},
 nativeError(){state.holding=false;state.drive=[0,0];state.epoch++;sim.stop();SetConnectionState(false,'Lỗi kết nối native');SetCommandState('ERROR','Lỗi HTTP native; đã ngừng heartbeat.');for(const [url,r] of state.pending){clearTimeout(r.timeout);state.pending.delete(url);state.busy.delete(r.channel);r.reject(new Error('Lỗi HTTP native'));}},
 tick(){const now=performance.now();if(state.nativeTick&&now-state.nativeTick>350&&state.holding)EmergencyStop('Ứng dụng vừa trở lại; cần giữ nút lại');state.nativeTick=now;},
 ready(){return state.restored;},
 invoke(name,...args){const api={EmergencyStop,SetConnectionState,SetCommandState,TeleopStart,TeleopStop,UpdateTelemetry,SelectGoal,SendGoal,CancelGoal,UpdateSimulation:dt=>sim.update(dt),UpdateElapsedTimer:()=>timer.text(),AddLog};if(api[name])return api[name](...args);},
 back(){EmergencyStop('Android Back / đổi trang');ShowPage('home');},
};
document.querySelectorAll('[data-page]').forEach(b=>b.addEventListener('click',()=>ShowPage(b.dataset.page)));
$('loginBtn').onclick=()=>guarded(login);$('showPassword').onchange=()=>$('password').type=$('showPassword').checked?'text':'password';
$('logout').onclick=()=>{EmergencyStop('Đăng xuất');state.settings.remember=false;state.token=null;save();state.loggedIn=false;$('login').hidden=false;$('app').hidden=true;};
$('emergency').onclick=()=>EmergencyStop();$('padStop').onclick=()=>EmergencyStop('Dừng tay');
document.querySelectorAll('[data-drive]').forEach(b=>{b.addEventListener('pointerdown',e=>{e.preventDefault();b.setPointerCapture(e.pointerId);TeleopStart(b.dataset.drive);if(state.holding)b.classList.add('held');});for(const name of ['pointerup','pointercancel','pointerleave','lostpointercapture'])b.addEventListener(name,TeleopStop);});
for(const ev of ['blur','pagehide'])window.addEventListener(ev,()=>{if(state.holding||state.command==='EXECUTING')EmergencyStop('Ứng dụng chuyển nền');});
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(state.holding||state.command==='EXECUTING')EmergencyStop('Ứng dụng chuyển nền');timer.pause();}});
$('linear').oninput=speedLabels;$('angular').oninput=speedLabels;
$('timerStart').onclick=()=>timer.start();$('timerPause').onclick=()=>{timer.pause();render();};$('timerReset').onclick=()=>{timer.reset();render();};
$('fitMap').onclick=fitMap;$('zoomIn').onclick=()=>{scale*=1.2;draw();};$('zoomOut').onclick=()=>{scale/=1.2;draw();};window.addEventListener('resize',resize);
canvas.addEventListener('pointerdown',e=>{pointer={x:e.clientX,y:e.clientY};});canvas.addEventListener('pointerup',e=>{if(!pointer||Math.hypot(e.clientX-pointer.x,e.clientY-pointer.y)>12||!state.meta)return;const r=canvas.getBoundingClientRect(),px=(e.clientX-r.left-offsetX)/scale,py=(e.clientY-r.top-offsetY)/scale;if(px<0||px>=state.meta.width||py<0||py>=state.meta.height)return;const p=M.pixelToMap(state.meta,px,py);SelectGoal(p.x,p.y);pointer=null;});
$('mapYaw').oninput=()=>{if(state.selected){state.selected.yaw_deg=Number($('mapYaw').value);state.preview=null;updateSelected();draw();}};
$('mapPreview').onclick=()=>guarded(()=>preview($('selectionMode').value));$('mapGo').onclick=()=>guarded(()=>SendGoal($('selectionMode').value));$('previewGoal').onclick=()=>guarded(()=>preview('goal'));$('sendGoal').onclick=()=>guarded(()=>SendGoal('goal'));$('initialPose').onclick=()=>guarded(async()=>{await preview('initial_pose');await SendGoal('initial_pose');});$('cancelGoal').onclick=()=>guarded(CancelGoal);
$('confirmNo').onclick=()=>{$('confirmDialog').close();state.confirmAction=null;};$('confirmYes').onclick=()=>{const fn=state.confirmAction;state.confirmAction=null;$('confirmDialog').close();if(fn)guarded(fn);};
$('demoReset').onclick=()=>{if(!state.settings.demo)return;EmergencyStop('Đặt lại demo');sim.reset();state.status=sim.snapshot();render();};
$('clearLog').onclick=()=>{state.events=[];renderLog();};$('exportLog').onclick=()=>{$('logExport').hidden=false;$('logExport').value=state.events.map(e=>JSON.stringify(e)).join('\n');$('logExport').select();AddLog('LOG','Nhật ký được xuất dưới dạng text, có thể sao chép.');};
for(const [id,path,label] of [['mappingStart','/api/v1/mode/mapping','Bắt đầu mapping'],['mapSave','/api/v1/mapping/save','Lưu map'],['lidarOn','/api/v1/lidar/on','Bật LiDAR'],['lidarOff','/api/v1/lidar/off','Tắt LiDAR']])$(id).onclick=()=>confirm(label+'?',state.settings.demo?'Chỉ demo; không chạy robot.':'Tính năng hiện bị backend khóa NOT_READY.',()=>guarded(async()=>{if(state.settings.demo)AddLog('MAPPING',label+' mô phỏng; không tác động robot.');else{if(!state.settings.enableCommands)throw new Error('Lệnh thật đang khóa.');await API_Request(path,'POST',{},'nav');}}));
$('authPi').onclick=()=>guarded(async()=>{if(state.settings.demo)throw new Error('Demo dùng đăng nhập cục bộ; không gọi Pi.');const pin=$('backendPin').value;if(!pin)throw new Error('Nhập PIN điều khiển Pi.');const res=await API_Request(endpoint.session,'POST',{pin},'nav');state.token=res.token;$('backendPin').value='';AddLog('LOGIN','Session Pi đã xác thực.');render();});
$('settingsForm').onsubmit=async e=>{e.preventDefault();await guarded(async()=>{
 const host=$('host').value.trim(),port=Number($('port').value),linearMax=Number($('linearMax').value),angularMax=Number($('angularMax').value),refresh=Number($('refresh').value);
 if(!E.validHost(host)||!Number.isInteger(port)||port<1||port>65535)throw new Error('Hostname/IP hoặc port không hợp lệ.');
 if(![linearMax,angularMax,refresh].every(Number.isFinite)||linearMax<.02||linearMax>.3||angularMax<.05||angularMax>.8||refresh<250||refresh>1000)throw new Error('Tốc độ/chu kỳ nằm ngoài giới hạn.');
 if(state.holding||state.command==='EXECUTING')EmergencyStop('Đổi cài đặt');
 const enabled=$('enableCommands').checked;if(enabled&&!state.settings.enableCommands){confirm('Cho phép thao tác robot thật?', 'Mỗi lệnh vẫn cần PIN Pi, backend readiness và thao tác chủ động. Lần mở app mới sẽ khóa lại.',()=>{$('enableCommands').checked=true;state.settings.enableCommands=true;render();});$('enableCommands').checked=false;}
 state.settings={...state.settings,host,port,linearMax,angularMax,refresh,demo:$('demoMode').checked,autoReconnect:$('autoReconnect').checked,enableCommands:enabled&&state.settings.enableCommands,theme:$('theme').value};
 if($('newPassword').value){if($('newPassword').value.length<4)throw new Error('Mật khẩu ứng dụng tối thiểu 4 ký tự.');state.settings.passwordHash=await digest($('newPassword').value);$('newPassword').value='';}
 save();applyLimits();document.body.classList.toggle('dark',state.settings.theme==='dark');changeMode();$('settingsMessage').textContent='Cài đặt đã lưu. Session Pi cần xác thực lại sau đổi kết nối.';
 });};
let last=performance.now(),uiTick=0;
setInterval(()=>{
 const now=performance.now(),dt=(now-last)/1000;last=now;if(!state.loggedIn)return;
 if(state.settings.demo){if(!document.hidden)sim.update(dt);state.status=sim.snapshot();if(!state.holding&&sim.nav==='SUCCEEDED'&&state.command==='EXECUTING'){SetCommandState('IDLE');AddLog('GOAL','Mô phỏng đã đến đích.');}}
 else{if(state.holding&&now-state.lastBeat>=150)heartbeat();if(now-state.lastPoll>=state.settings.refresh)poll();if(state.connected&&state.settings.autoReconnect)openVisualSocket();if(state.connected&&now-state.lastSeen>1500){SetConnectionState(false,'Telemetry đã cũ');state.status=null;if(state.holding)EmergencyStop('Telemetry timeout');}}
 if(now-uiTick>=250){uiTick=now;render();}else if(state.settings.demo)draw();
},50);
if(window.AppInventor){state.native=true;nativeMessage({type:'restore'});}else{state.native=false;loadSettings(localStorage.getItem('tote-v2-settings'));$('nativeState').textContent='Trình duyệt: chỉ demo, không HTTP robot.';}
// Test hooks expose pure state and mock injection; no production HTTP fallback.
window.ToteV2={state,sim,timer,ShowPage,EmergencyStop,TeleopStart,TeleopStop,SelectGoal,preview,SendGoal,CancelGoal,API_HandleResponse,UpdateTelemetry,validatePose};
})();
