"use strict";
(() => {
  const $ = id => document.getElementById(id), C = ToteCoordinates;
  const webNavigationOnly=true; // Manual API/source WEB stays available to MIT.
  const demo = false; // Operator Control Center only accepts real ROS telemetry.
  const canvas = $("mapCanvas"), ctx = canvas.getContext("2d", {alpha:false});
  // Only the existing explicit loopback dev server may display backend --mock.
  const devMock = location.hostname==="127.0.0.1" && location.port!=="8765";
  const state = {meta:null, image:null, status:null, visual:{}, scale:1, ox:0, oy:0,
    fitted:false, preview:null, previewGeneration:0, lastTelemetry:null, lastWS:null, serverTime:0, lastHUD:0, ws:null, retry:0, retryTimer:null,
    backendId:null, expectedMapRevision:null, mapGeneration:0, mapRetryAt:0, mapNeedsReload:false, badPacketAt:-Infinity,
    wsLatency:null, apiLatency:null, trajectory:[], pointer:null, initStage:0,
    mapLoading:false, mapRevision:null, events:[], waypoints:[], driveTimer:null,
    driveGeneration:0, driveRequest:null, driveButton:null, token:null,
    followRobot:false, measureStart:null, measureEnd:null, eventFilter:"ALL",
    initialSelection:null, selectedTarget:null, touches:new Map(), pinch:null,
    initialAttempt:null, executing:false, fitScale:1,armAcknowledged:false,armSending:false,
    confirmGate:null,confirmPending:false,confirmRequest:0};
  const layers = {map:true, grid:true, scan:true, global_path:true, local_path:true, global_costmap:false,
    local_costmap:false, trajectory:true, robot:true, heading:true, goal:true, inflation:true};
  const layerNames = {map:"Map tĩnh",scan:"LaserScan",global_path:"Global path",local_path:"Local path",
    global_costmap:"Global costmap",local_costmap:"Local costmap",trajectory:"Trajectory",
    robot:"Chassis robot thật",heading:"Hướng +X robot",goal:"Đích Nav2",inflation:"Inflation (vùng chi phí)",grid:"Lưới tọa độ"};
  const demoState = {running:false, elapsed:0, lastTick:performance.now(), nav:"IDLE",
    goal:null, deadline:0, sequence:[], index:0, waitUntil:0, paused:false,
    command:"IDLE", plans:new Map()};
  let missionUI=null,missionGate=null;
  // BEGIN MISSION CAPABILITY GATE
  function createMissionCapabilityGate({context,api,load,mount,show,hide}) {
    let last=null,version=0,ui=null;
    const same=(a,b)=>a&&b&&a.token===b.token&&a.socket===b.socket&&a.backend===b.backend&&a.authenticated===b.authenticated&&a.available===b.available;
    function clear(){version++;const old=ui;ui=null;old?.destroy();hide();}
    function unavailable(){clear();/* Cache rejected context: no remount/404 loop. */}
    async function refresh(){
      const current=context();
      if(!current.token||!current.authenticated||!current.available||!current.backend){if(last||ui){last=null;clear();}return;}
      if(same(last,current))return;
      last=current;clear();const generation=version;
      const fresh=()=>generation===version&&same(current,context());
      try{
        const health=await api('/api/v1/health');
        if(!fresh()||health.backend_id!==current.backend||health.features?.multi_waypoint?.supported!==true||health.features.multi_waypoint.api_version!==1)return;
        const initial=await api('/api/v1/nav/mission');
        if(!fresh()||initial.grants_motion!==false||typeof initial.mission?.state!=='string')return;
        const module=await load();if(!fresh())return;
        ui=mount(module,initial,()=>{if(fresh())unavailable();});show();
      }catch(_){if(fresh())unavailable();}
    }
    return {refresh,disable(){last=null;clear();}};
  }
  // END MISSION CAPABILITY GATE
  let saved = [];
  const usPanel=document.createElement('section'),usTitle=document.createElement('h3'),usRows=document.createElement('div'),usNote=document.createElement('small');
  usTitle.textContent='SIÊU ÂM — TELEMETRY THẬT';usRows.id='ultrasonicStatus';usRows.className='key-values';usPanel.className='ultrasonic-panel';
  usNote.id='ultrasonicNote';usPanel.append(usTitle,usRows,usNote);$('liveTelemetry').after(usPanel);
  try { const value=JSON.parse(localStorage.getItem("tote.locations.v1") || "[]");
    if(Array.isArray(value)) saved=value.filter(p=>p && typeof p.name==="string" &&
      [p.x,p.y,p.yaw_deg].every(Number.isFinite)).slice(0,50); } catch (_) { /* storage unavailable */ }
  function number(id) {const raw=$(id).value.trim(), n=Number(raw); if(!raw || !Number.isFinite(n)) throw new Error("Giá trị không hợp lệ: " + id); return n;}
  function fmt(n,d=2) {return Number.isFinite(n) ? n.toFixed(d) : "—";}
  function message(text) {$("commandMessage").textContent=text;}
  function event(level,source,text) {state.events.push({timestamp:Date.now()/1000,level,source,message:text}); state.events=state.events.slice(-200); renderEvents();}
  function kv(id, values) {
    const parent=$(id); parent.replaceChildren();
    for(const [key,value] of Object.entries(values)) {const row=document.createElement("div"), label=document.createElement("span"), text=document.createElement("b");label.textContent=key;text.textContent=String(value ?? "—");row.append(label,text);parent.append(row);}
  }
  function invalidate() {state.confirmRequest++;state.confirmPending=false;state.confirmGate=null;state.previewGeneration++;state.preview=null; $("confirmPreview").disabled=true; $("confirmation").close();}
  function pointFromFields() {return {x:number("goalX"),y:number("goalY"),yaw_deg:C.normalizeYaw(number("goalYaw")),wait_sec:0};}
  function setFields(p) {if($("mapMode").value==="initial")switchMode("goal");$("goalX").value=p.x.toFixed(4);$("goalY").value=p.y.toFixed(4);$("goalYaw").value=String(C.normalizeYaw(p.yaw_deg ?? number("goalYaw")));invalidate();state.selectedTarget=pointFromFields();}
  function initialFromFields() {return {x:number("initialX"),y:number("initialY"),yaw_deg:C.normalizeYaw(number("initialYaw")),wait_sec:0};}
  function setInitial(p) {
    $("initialX").value=p.x.toFixed(4);$("initialY").value=p.y.toFixed(4);$("initialYaw").value=String(C.normalizeYaw(p.yaw_deg));
    invalidate();state.initialSelection=initialFromFields();$("reviewInitial").disabled=false;
    $("initialReadiness").textContent=`VỊ TRÍ DỰ KIẾN: X ${fmt(p.x,3)} m · Y ${fmt(p.y,3)} m · Yaw ${fmt(p.yaw_deg,1)}°. Chưa gửi ROS.`;
  }
  function hasSourceAuthority(s=displayStatus()) {
    const c=s?.control || {},m=c.command_mux || {};
    return Boolean(m.active_source || m.requested_source || c.armed || c.web_authority?.owned);
  }
  async function waitNavigationStopped() {
    const until=performance.now()+10000;
    while(performance.now()<until){
      const c=await api('/api/v1/control/state'),s=await api('/api/v1/status');
      const m=s.control?.command_mux || {},t=s.esp32?.telemetry || {};
      const zero=['pwm_left','pwm_right','rpm_left','rpm_right'].every(k=>t[k]?.available && Number.isFinite(t[k].value) && Math.abs(t[k].value)<=.1 && Number.isFinite(t[k].age_sec) && t[k].age_sec<=.5);
      if(c.web_authority?.phase==='NONE' && !s.control?.armed && m.available && m.armed===false && !m.active_source && !m.requested_source && m.last_output?.every(v=>v===0) && zero && !s.active_goal && !s.cancel_pending && !['NAVIGATING','UNKNOWN'].includes(s.nav_state) && s.stop_status?.state==='STOPPED' && s.stop_status?.confirmed)return;
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    throw new Error('STOP/ACK/ZERO/trả quyền chưa xác nhận; không chuyển chế độ hoặc di chuyển robot.');
  }
  async function beginRelocation() {
    state.armAcknowledged=false;
    await api('/api/v1/stop',{});
    await waitNavigationStopped();
    switchMode('initial');
    message('Đã STOP, DISARM và trả quyền. Operator có thể đặt robot bằng tay; chọn vị trí/hướng thật rồi xác nhận Initial Pose. Chưa ARM hoặc gửi Goal.');
  }
  async function changeNavigationClient() {
    const wanted=$('navigationClient').value;
    state.armAcknowledged=false;
    try {
      await api('/api/v1/stop',{});
      await waitNavigationStopped();
      state.desiredNavigationClient=wanted;invalidate();
      message('Đã STOP/trả phiên cũ. Chọn '+wanted+'; operator nhận quyền và ARM mới, không giữ ARM cũ.');
    }catch(error){$('navigationClient').value=state.desiredNavigationClient || 'RVIZ';throw error;}
  }
  function initialReady(s=displayStatus()) {return Boolean(!hasSourceAuthority(s) && s?.localization_readiness?.ready && canSessionCommand());}
  function goalReady(s=displayStatus()) {return Boolean(s?.navigation_ready && s.pose?.available && s.localization_state==="LOCALIZED" && canCommand() && !s.active_goal && !['NAVIGATING','UNKNOWN'].includes(s.nav_state));}
  function switchMode(mode) {
    if(mode==='initial' && hasSourceAuthority()){
      $('mapMode').value='goal';message('Đang giữ quyền NAV2: chọn ĐÍCH. Muốn đặt lại vị trí robot phải STOP/trả quyền trước.');return;
    }
    $("mapMode").value=mode;state.initStage=0;state.initialSelection=null;state.selectedTarget=null;
    state.pointer=null;state.touches.clear();state.pinch=null;state.measureStart=null;state.measureEnd=null;invalidate();
    $("initialX").value="";$("initialY").value="";$("reviewInitial").disabled=true;$("initialPanel").hidden=mode!=="initial";
    $("measureResult").textContent="ĐO —";$("previewText").textContent="CHƯA CHỌN LỆNH. CLICK BẢN ĐỒ KHÔNG LÀM ROBOT CHẠY.";
    const text=mode==="mission"?"NHIỆM VỤ: CLICK VÀ KÉO HƯỚNG ĐỂ THÊM ĐIỂM, CHƯA GỬI GOAL":mode==="initial"?"VỊ TRÍ ROBOT: CLICK VỊ TRÍ, KÉO HOẶC CLICK LẦN HAI ĐỂ CHỌN HƯỚNG":mode==="goal"?"CHỌN ĐÍCH: CLICK CHỈ PREVIEW, KHÔNG TỰ GỬI":mode==="measure"?"ĐO: CLICK HAI ĐIỂM":"XEM BẢN ĐỒ, KÉO ĐỂ PAN";
    $("interactionState").textContent=text;$("selectionHint").textContent=text;
    $("confirmPreview").textContent=mode==="initial"?"XÁC NHẬN VỊ TRÍ ROBOT":"XÁC NHẬN HÀNH TRÌNH";
    $("confirmPreview").hidden=mode==="initial";
    updateStatus();
  }
  function serverNowSec() {return state.serverTime/1000 + (state.lastTelemetry===null?0:(performance.now()-state.lastTelemetry)/1000);}
  function dataAge() {return state.lastTelemetry===null?Infinity:(performance.now()-state.lastTelemetry)/1000;}
  function connectionState() {
    if(demo) return "CONNECTED";
    if(state.ws?.readyState!==WebSocket.OPEN || state.lastWS===null) return "DISCONNECTED";
    const age=(performance.now()-state.lastWS)/1000;
    return age>3?"DISCONNECTED":age>.7?"DEGRADED":"CONNECTED";
  }
  function displayStatus() {
    const raw=state.status;if(!raw) return null;
    const s={...raw,pose:{...raw.pose},health:{...raw.health},rates:{...raw.rates},sensors:{...raw.sensors},tf_health:{...raw.tf_health}};
    const live=demo || (connectionState()!=="DISCONNECTED" && dataAge()<=1);
    const p=s.pose;
    if(!live || !p.available || ![p.x,p.y,p.yaw_deg].every(Number.isFinite) ||
       (!demo && (!Number.isFinite(p.timestamp) || Math.abs(serverNowSec()-p.timestamp)>1))) {
      s.pose={available:false,frame:p.frame || "map",x:null,y:null,yaw_deg:null,timestamp:p.timestamp};
      s.navigation_ready=false;s.navigation_display="NOT READY";s.localization_display=live?"WAITING":"UNAVAILABLE";
      if(s.localization_state==="LOCALIZED") s.localization_state="UNAVAILABLE";
    }
    if(!live) {
      s.ros_ready=false;s.navigation_ready=false;s.localization_display="UNAVAILABLE";s.navigation_display="NOT READY";
      s.nav_state=['NAVIGATING','UNKNOWN'].includes(raw.nav_state)||raw.cancel_pending?"UNKNOWN":"NOT_READY";s.lifecycle_states={};s.active_goal=s.nav_state==="UNKNOWN"?raw.active_goal:null;
      s.battery={available:false};s.safety_available=false;s.map_loaded=false;
      for(const key of Object.keys(s.health)) s.health[key]="OFF";
      for(const key of Object.keys(s.rates)) s.rates[key]=0;
      for(const key of Object.keys(s.sensors)) s.sensors[key]=false;
    } else if(!demo && !raw.mock) {
      for(const [field,health,rate] of [["odom","odometry","odom_hz"],["imu","imu","imu_hz"],["filtered_odom","ekf","filtered_odom_hz"]]) {
        const value=raw[field],extra=dataAge();
        if(value && (!value.available || (Number.isFinite(value.age_sec) && value.age_sec+extra>1))) {s.health[health]="OFF";s.rates[rate]=0;}
      }
      const scanAge=raw.topic_age_sec?.scan;
      if(!raw.sensors?.lidar || (Number.isFinite(scanAge) && scanAge+dataAge()>1)) {s.health.lidar="OFF";s.rates.scan_hz=0;s.sensors.lidar=false;}
    }
    for(const [key,value] of Object.entries(s.tf_health)) {
      if(!live || (key!=="base_link_to_laser" && Number.isFinite(value.timestamp) &&
         (serverNowSec()-value.timestamp>1 || serverNowSec()-value.timestamp < -1.25))) s.tf_health[key]={available:false,status:live?"STALE":"UNAVAILABLE"};
    }
    return s;
  }
  function clearMap() {
    state.mapGeneration++;state.image=null;state.meta=null;state.mapRevision=null;state.fitted=false;
    state.visual={};state.trajectory=[];state.selectedTarget=null;state.initialSelection=null;invalidate();
    $("mapSource").textContent="CHƯA CÓ BẢN ĐỒ";$("mapMessage").hidden=false;$("mapMessage").textContent="BẢN ĐỒ KHÔNG CÓ DỮ LIỆU";
  }
  function freshPose() {
    const p=displayStatus()?.pose;
    if(!p?.available || p.frame!=="map" || (!demo && state.mapNeedsReload)) throw new Error("Pose map không có hoặc quá cũ");
    return p;
  }
  function mapKey() {return state.status?.selected_map?.yaml || state.meta?.source || "unknown";}
  function demoTick() {
    const d=demoState, now=performance.now();
    if(d.running) d.elapsed+=Math.min(.25,Math.max(0,(now-d.lastTick)/1000));
    d.lastTick=now;
    const simMs=d.elapsed*1000;
    if(d.running && d.nav==="NAVIGATING" && simMs>=d.deadline) {d.nav="SUCCEEDED";d.waitUntil=simMs+(d.sequence[d.index]?.wait_sec || 0)*1000;}
    if(d.running && d.sequence.length && !d.paused && d.nav==="SUCCEEDED" && simMs>=d.waitUntil) {
      d.index++;
      if(d.index<d.sequence.length) {d.goal=d.sequence[d.index];d.nav="NAVIGATING";d.deadline=simMs+1000;}
      else {d.sequence=[];d.command="IDLE";event("INFO","DEMO","Waypoints hoàn tất");}
    }
    const t=d.elapsed, yaw=C.normalizeYaw(25+t*2), pose={available:true,frame:"map",x:.6*Math.cos(t/8),y:.4*Math.sin(t/8),yaw_deg:yaw,timestamp:Date.now()/1000};
    const lifecycle=Object.fromEntries(["map_server","amcl","planner_server","controller_server","behavior_server","bt_navigator","smoother_server","velocity_smoother"].map(k=>[k,"active"]));
    const status={mock:true,ros_ready:false,mode:"NAVIGATION",pose,nav_state:d.nav,command_state:d.command,
      active_goal:d.goal,safety_stop:false,map_loaded:true,localization_state:"LOCALIZED",nav2_active:true,navigation_ready:true,
      selected_map:{valid:true,yaml:"DEMO DATA"},auth:{enabled:false,configured:false},
      control:{commands_enabled:true,live_locked:false,sequence_count:d.sequence.length,sequence_index:d.index,sequence_paused:d.paused,demo_running:d.running},
      battery:{available:true,voltage:11.7,percent:75,current:.13,power:1.52,detail:"DEMO DATA"},
      rates:{odom_hz:20,scan_hz:10,imu_hz:19.5,filtered_odom_hz:20,map_hz:.5},
      health:Object.fromEntries(["pi","api","esp32","lidar","imu","odometry","ekf","map","amcl","nav2","safety","battery","wifi"].map(k=>[k,"OK"])),
      lifecycle_states:lifecycle,system:{cpu_percent:12,ram_percent:25,disk_percent:30,pi_temp_c:48,uptime_sec:t,network_ips:{demo:["DEMO DATA"]},wifi_ap_state:"DEMO DATA"},ros_error:"DEMO DATA; không có kết nối ROS"};
    const nowSec=Date.now()/1000, scan=Array.from({length:120},(_,i)=>{const a=i*Math.PI*2/120,r=2.1+.18*Math.sin(i*.37+t); return [r*Math.cos(a),r*Math.sin(a)];});
    const global=Array.from({length:76},(_,i)=>[-1+i*.04,-.4+i*.018]),local=global.slice(20,45),cost=Array.from({length:38},(_,i)=>[-1.5+i*.08,1.2,80]);
    consume({status,visual:{scan:{frame:"base_link",points:scan,timestamp:nowSec},global_path:{frame:"map",points:global,timestamp:nowSec},local_path:{frame:"map",points:local,timestamp:nowSec},global_costmap:{frame:"map",points:cost,cell_size:.08,timestamp:nowSec},local_costmap:{frame:"map",points:cost.slice(8,24),cell_size:.06,timestamp:nowSec}},map_revision:1});
    $("demoState").textContent=d.running?"MÔ PHỎNG ĐANG CHẠY":"MÔ PHỎNG ĐANG TẠM DỪNG";
    $("demoPlay").disabled=d.running;$("demoPause").disabled=!d.running;
  }
  function resetDemo() {
    const d=demoState;
    d.running=false;d.elapsed=0;d.lastTick=performance.now();d.nav="IDLE";
    d.goal=null;d.deadline=0;d.sequence=[];d.index=0;d.waitUntil=0;
    d.paused=false;d.command="IDLE";d.plans.clear();
    state.trajectory=[];state.preview=null;state.measureStart=null;state.measureEnd=null;state.lastHUD=0;
    $("measureResult").textContent="ĐO —";
    demoTick();
  }
  async function demoAPI(path,body) {
    const d=demoState;
    if(path.endsWith("/preview")) {
      const errors=[];
      for(const [i,p] of body.points.entries()) {
        if(![p.x,p.y,p.yaw_deg,p.wait_sec].every(Number.isFinite) || p.wait_sec<0 || p.wait_sec>3600) errors.push(`P${i+1}: dữ liệu không hợp lệ`);
        const pixel=C.mapToPixel(state.meta,p.x,p.y);
        if(pixel.x<13 || pixel.x>226 || pixel.y<13 || pixel.y>166) errors.push(`P${i+1}: ngoài vùng demo`);
      }
      const preview_id=String(performance.now());d.plans.set(preview_id,{body,expires:performance.now()+60000});
      if(d.plans.size>32) d.plans.delete(d.plans.keys().next().value);
      return {valid:!errors.length,errors,points:body.points,preview_id:errors.length?null:preview_id,expires_sec:60,warning:"DEMO DATA. Không gửi ROS"};
    }
    if(path.endsWith("/readiness")) return {ready:true,reasons:[],gate:"DEMO DATA"};
    if(path.endsWith("/stop") || path.endsWith("/cancel")) {d.running=false;d.command="STOPPED";d.nav="CANCELED";d.sequence=[];d.paused=false;return {ok:true};}
    if(path.endsWith("/teleop")) {if(d.nav==="NAVIGATING" || d.sequence.length) throw new Error("COMMAND_CONFLICT: hủy Nav trước");d.command="MANUAL";return {ok:true};}
    if(path.endsWith("/goal") || path.endsWith("/initial_pose")) {
      const plan=d.plans.get(body.preview_id);d.plans.delete(body.preview_id);
      if(!plan || plan.expires<performance.now()) throw new Error("Preview hết hạn");
      if(d.command==="MANUAL" || d.nav==="NAVIGATING" || d.sequence.length) throw new Error("COMMAND_CONFLICT");
      if(path.endsWith("/goal")) {d.goal=body;d.nav="NAVIGATING";d.command="NAVIGATING";d.deadline=d.elapsed*1000+1000;d.sequence=body.waypoints || [];d.index=0;d.paused=false;}
      return {ok:true,message:"DEMO DATA; không gửi ROS"};
    }
    if(path.endsWith("/pause")) {d.paused=true;d.nav="CANCELED";d.command="PAUSED";return {ok:true};}
    if(path.endsWith("/resume")) {if(!d.paused || !d.sequence.length) throw new Error("Không có chuỗi đang tạm dừng");d.paused=false;d.nav="NAVIGATING";d.command="NAVIGATING";d.deadline=d.elapsed*1000+1000;return {ok:true};}
    return {ok:true};
  }
  async function api(path,body) {
    // This branch is before fetch: demo commands can NEVER reach the real API.
    if(demo) return demoAPI(path,body);
    const requestToken=state.token,requestSocket=state.ws;
    const started=performance.now(), controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(), path.split("?")[0]==='/api/v1/nav/mission/preview'?35000:path.split("?")[0]==='/api/v1/nav/mission/start'?25000:path.split("?")[0].endsWith("/readiness") || path.endsWith('/control/preview') || path.startsWith("/api/v1/maps/")?25000:5000);
    try {
      const response=await fetch(path,{method:body===undefined?"GET":"POST",cache:"no-store",signal:controller.signal,
        headers:{"Content-Type":"application/json",...(requestToken?{"X-AGV-Token":requestToken}:{})},
        body:body===undefined?undefined:JSON.stringify(body)});
      state.apiLatency=performance.now()-started;
      const data=await response.json().catch(()=>({detail:{code:"HTTP_RESPONSE_ERROR",message:"API trả phản hồi không hợp lệ"}}));
      if(!response.ok) {
        const detail=data.detail,code=detail?.code || "HTTP_ERROR";
        if(state.token===requestToken && ["AUTH_REQUIRED","SESSION_EXPIRED"].includes(code)){state.token=null;state.armAcknowledged=false;invalidate();updateStatus();}
        const reason=detail?.message || detail?.reasons?.join("; ") || (typeof detail==="string"?detail:JSON.stringify(detail));
        const error=new Error(`HTTP ${response.status} · ${code}: ${reason || response.statusText}${detail?.hint?" · "+detail.hint:""}`);
        error.status=response.status;error.code=code;error.detail=detail;throw error;
      }
      return data;
    } catch(error) {
      if(state.token===requestToken && state.ws===requestSocket && error.status===undefined && ['/api/v1/control/arm','/api/v1/nav/goal'].includes(path)) {state.armAcknowledged=false;state.ws?.close();}
      throw error;
    } finally {clearTimeout(timeout);}
  }
  function sessionReasons(s=displayStatus()) {
    if(demo || s?.mock)return [];
    const reasons=[];
    if(!s?.control?.commands_enabled)reasons.push('Chuyển động đang khóa trong cấu hình; chọn nguồn để thử tĩnh không cần ARM');
    if(!state.token || !s?.control?.session_authenticated)reasons.push('PIN/phiên điều khiển chưa hợp lệ hoặc hết hạn; mở phiên trong CÀI ĐẶT');
    if(connectionState()!=='CONNECTED' || dataAge()>=1)reasons.push('Mất kết nối/telemetry quá cũ');
    if(document.hidden)reasons.push('Trang không ở foreground');
    if(s?.cancel_pending || s?.nav_state==='UNKNOWN')reasons.push('Đang hủy hoặc chưa xác định trạng thái hành trình');
    if(['STOPPING','UNCONFIRMED'].includes(s?.stop_status?.state))reasons.push('STOP đang xử lý/chưa xác nhận');
    if(s?.map_load?.state==='LOADING')reasons.push('Đang nạp bản đồ');
    return reasons;
  }
  function canSessionCommand() {return sessionReasons().length===0;}
  function navigationAuthority(s) {
    const c=s?.control || {},m=c.command_mux || {},a=s?.robot_safety?.status?.manual_approval || {},owner=c.web_authority || {};
    const source=m.active_source || m.requested_source;
    const signed=a.scope==='NAVIGATION_SUPERVISED' && a.authorized===true;
    const selected=m.active_source==='NAV2' && m.phase==='SELECTED' && m.available===true && !(m.graph_errors || []).length;
    const owned=owner.source==='NAV2' && owner.owned===true && owner.ready===true;
    const live=s?.ros_ready===true && s?.robot_safety?.fresh===true;
    const accepted=Boolean(live && signed && selected && owned && c.session_authenticated);
    const code=!c.session_authenticated?'PIN_SESSION_REQUIRED':!live?'NAVIGATION_TELEMETRY_NOT_READY':source && source!=='NAV2'?'NAVIGATION_SOURCE_BUSY':!signed?'NAVIGATION_REVIEW_REQUIRED':!selected?'NAVIGATION_SOURCE_NOT_SELECTED':!owned?'NAVIGATION_OWNER_NOT_CONFIRMED':'NAVIGATION_AUTHORIZATION_ACCEPTED';
    const reason=code==='PIN_SESSION_REQUIRED'?'Mở phiên PIN; chưa cấp quyền NAV2 hoặc ARM.':
      code==='NAVIGATION_TELEMETRY_NOT_READY'?'ROS/telemetry chưa sẵn sàng; không nhận Goal.':
      code==='NAVIGATION_SOURCE_BUSY'?`Nguồn ${source} đang được sử dụng; owner hiện tại phải STOP/trả quyền. Không dùng receipt manual cho Nav2.`:
      code==='NAVIGATION_REVIEW_REQUIRED'?'Chưa có NAVIGATION_SUPERVISED hợp lệ. Hoàn tất review odometry/STOP/cutoff/costmap và xác nhận thử có giám sát.':
      code==='NAVIGATION_SOURCE_NOT_SELECTED'?'Receipt chưa đủ: cần STOP/ACK và lease NAV2 SELECTED.':
      code==='NAVIGATION_OWNER_NOT_CONFIRMED'?'Phiên PIN này chưa có owner/lease NAV2 được xác nhận.':'Quyền NAV2 hợp lệ; ARM và Goal vẫn là hai thao tác riêng.';
    return {accepted,code,reason};
  }
  function motionReasons(s=displayStatus()) {
    const reasons=sessionReasons(s);if(demo || s?.mock)return reasons;
    if(webNavigationOnly && !navigationAuthority(s).accepted)reasons.push(navigationAuthority(s).code+': '+navigationAuthority(s).reason);
    if(!state.armAcknowledged || !s?.control?.arm_owned)reasons.push('Chưa ARM cho phiên này — bấm MỞ KHÓA ĐIỀU KHIỂN');
    if(!s?.safety_available)reasons.push('Safety ESP32 không xác định/quá cũ');
    const robot=s?.robot_safety,rs=robot?.status;
    if(rs?.ultrasonic_role==='OPTIONAL_TELEMETRY'){
      if(!robot.fresh || rs.core_telemetry_fresh!==true || dataAge()>.5)reasons.push('Core telemetry/transport quá cũ');
      if(rs.manual_approval?.authorized!==true || rs.motion_permitted!==true)reasons.push('Signed motion authority chưa hợp lệ cho nguồn hiện tại');
    }else if(!s?.ultrasonic?.guard_fresh || dataAge()>.5 || s.ultrasonic.guard?.blocked!==false)reasons.push('Siêu âm/guard chưa hợp lệ hoặc đang khóa bảo vệ');
    if(s?.hardware_stop || s?.safety_fault)reasons.push('STOP vật lý/lỗi safety đang tác động');
    if(s?.stop_status?.state!=='IDLE')reasons.push('STOP vẫn khóa lệnh mới');
    if(['FAULT','PAUSED'].includes(s?.command_state))reasons.push('Lệnh FAULT/PAUSED — xử lý và STOP trước khi ARM lại');
    return reasons;
  }
  function canCommand() {return motionReasons().length===0;}
  function canRefreshWebStop(s) {
    if(s?.control?.arm_owned && s.control.nav_continuation_ready)return false;
    const failures=(s?.control?.arm_gate?.checks || []).filter(c=>c.state==='FAIL');
    return ['MAPPING','NAVIGATION'].includes(s?.mode) && ['WEB','NAV2'].includes(s?.control?.command_mux?.active_source) &&
      failures.length===1 && failures[0].code==='UART_STOP_PROOF';
  }
  async function prepareNewStart() {
    if(state.armSending)return;
    state.armSending=true;
    state.armAcknowledged=false;
    try{
      const result=await api('/api/v1/control/web_authority',{action:'prepare',connection_id:state.status.control.connection_id,command_epoch:state.status.control.command_epoch});
      state.armAcknowledged=result.requires_arm===false && result.armed===true;
      message(result.message);
    }finally{state.armSending=false;}
  }

  function updateConfirmation() {
    const p=state.preview,s=displayStatus();if(!s)return;
    const reasons=p?.kind==='initial_pose'?sessionReasons(s):motionReasons(s);
    if(p?.kind==='goal' && s.control?.command_mux?.active_source!=='NAV2')reasons.push('Goal cần nguồn NAV2 và NAVIGATION_SUPERVISED; chọn NAV2 để STOP/trả WEB trước.');
    if(!p?.valid)reasons.push('Chưa có preview hợp lệ');
    if(p && (performance.now()-p.created>60000 || p.mapKey!==mapKey()))reasons.push('Preview hết hạn/bản đồ thay đổi');
    if(p?.kind==='goal' && (!s.navigation_ready || !s.pose?.available || s.localization_state!=='LOCALIZED'))reasons.push('AMCL/TF/Nav2 chưa READY');
    if(s.active_goal || ['NAVIGATING','UNKNOWN'].includes(s.nav_state))reasons.push('Hành trình khác đang xử lý');
    if(state.confirmPending)reasons.push('Đang kiểm tra backend readiness');
    if(state.executing)reasons.push('Đang gửi/kiểm tra lệnh — STOP vẫn khả dụng');
    if(p?.kind==='goal' && !state.armAcknowledged && !$('dialogPhysicalCheck').checked)reasons.push('Chưa xác nhận đã kiểm tra công tắc STOP vật lý');
    if(!state.confirmGate?.ready)reasons.push(...(state.confirmGate?.reasons || ['Chưa có backend readiness PASS']));
    $('executeConfirmed').disabled=reasons.length>0;
    $('confirmationBlockers').textContent=reasons.length?'CHƯA THỂ THỰC HIỆN:\n'+[...new Set(reasons)].join('\n'):p?.kind==='initial_pose'?'PIN / LOCALIZATION READINESS: PASS. Đặt vị trí không yêu cầu ARM/Planner; chưa xác nhận AMCL hội tụ.':'PIN / ARM / SAFETY / AMCL / TF / NAV2 / READINESS: PASS. Chỉ nút xác nhận mới gửi lệnh.';
    $('dialogArmPanel').hidden=p?.kind==='initial_pose' || Boolean(state.armAcknowledged && s.control?.arm_owned);
    $('dialogArm').disabled=state.armSending || !state.token || state.executing || state.confirmPending;
  }
  async function refreshConfirmation() {
    const p=state.preview,generation=state.previewGeneration;
    if(!p)return;
    const request=++state.confirmRequest;
    state.confirmGate=null;state.confirmPending=true;updateConfirmation();
    const current=()=>request===state.confirmRequest && p===state.preview && generation===state.previewGeneration;
    try {const gate=await api(p.kind==='initial_pose'?'/api/v1/localization/readiness':'/api/v1/nav/readiness?preflight=true');
      if(current())state.confirmGate=gate;
    } catch(error) {if(current())state.confirmGate={ready:false,reasons:[error.message]};}
    finally {if(current()){state.confirmPending=false;updateConfirmation();}}
  }
  let navigationActivityAt=-Infinity,navigationActivitySequence=0,navigationActivityPending=false;
  async function recordNavigationInteraction(event){
    if(!event.isTrusted || document.hidden || !document.hasFocus() || !state.token ||
       state.ws?.readyState!==WebSocket.OPEN || !navigationAuthority(state.status).accepted)return;
    const target=event.target;
    if(!target || !target.closest)return;
    const map=target.closest('#mapCanvas');
    const goal=target.closest('#goalX,#goalY,#goalYaw,#previewGoal,#previewWaypoints,#armControl,#confirmPreview,#missionPanel');
    const confirm=target.closest('#dialogPhysicalCheck,#dialogArm,#confirmationText');
    const reviewing=target.closest('[data-tab],#fitMap,#zoomIn,#zoomOut,#navigationContext,#navigationIssue,#navigationAcceptance');
    if(!map && !goal && !confirm && !reviewing)return;
    if(navigationActivityPending || performance.now()-navigationActivityAt<2000)return;
    const connection=state.status?.control?.connection_id,epoch=state.status?.control?.command_epoch;
    if(!connection)return;
    navigationActivityAt=performance.now();navigationActivityPending=true;
    try{
      await api('/api/v1/navigation/activity',{connection_id:connection,command_epoch:epoch,
        sequence:++navigationActivitySequence,kind:map||reviewing?'MAP_INTERACTION':confirm?'CONFIRMATION':'GOAL_EDIT'});
    }catch(error){
      if(connection===state.status?.control?.connection_id && epoch===state.status?.control?.command_epoch)message(error.message);
    }finally{navigationActivityPending=false;}
  }
  for(const type of ['pointerdown','pointermove','wheel','input','keydown','click']){
    document.addEventListener(type,event=>{
      if(type==='pointermove' && !event.buttons)return;
      recordNavigationInteraction(event);
    },{capture:true,passive:true});
  }
  let webMotionSequence=0, webClaimed=false, webClaimedSource="WEB";
  function boundManual(body) {
    return {...body,connection_id:state.status?.control?.connection_id,
      command_epoch:state.status?.control?.command_epoch,sequence:++webMotionSequence};
  }
  async function releaseWeb() {
    const connection=state.status?.control?.connection_id;
    if(!webClaimed || !connection || !state.token)return;
    state.armAcknowledged=false;
    await stopManual();
    const result=await api('/api/v1/control/web_authority',{
      action:'release',connection_id:connection,command_epoch:state.status?.control?.command_epoch || 0});
    // RELEASING is not NONE; server keeps reservation until ACK/revoke.
    message('Đang STOP và trả quyền; chờ xác nhận từ server: '+result.phase);
    webClaimed=false;
  }
  async function pauseForFocusLoss() {
    // Switching from the session page to RViz is not an operator release.
    // No idle/receipt extension here; the existing owner heartbeat must stay live.
    const keepNavigation=navigationAuthority(state.status).accepted &&
      state.status?.control?.command_mux?.active_source==='NAV2';
    stopManual();$('confirmation').close();
    if(!keepNavigation)await releaseWeb();
  }
  // A restored form value (or another source's .20 limit) is not WEB020 intent.
  let webSpeed020Requested=false;
  function resetWebSpeedRequest() {
    webSpeed020Requested=false;$('linearSpeed').value='0.10';
  }
  function requestedWebProfile() {
    if(number('linearSpeed')>.10 && !webSpeed020Requested)resetWebSpeedRequest();
    return number('linearSpeed')>.10?'WEB_MAPPING_020_V1':'WEB_MAPPING_010_V1';
  }
  async function acquireWeb() {
    if(webClaimed)return;
    const connection=state.status?.control?.connection_id;
    if(!connection || !state.token)throw new Error('Cần phiên PIN và kết nối hiện hành');
    let profile=requestedWebProfile();
    const acquire=()=>{
      message(`Yêu cầu ${profile} · tiến ${fmt(Math.min(number('linearSpeed'),profile==='WEB_MAPPING_010_V1'?.10:.20))} m/s; chưa ARM`);
      return api('/api/v1/control/web_authority',{action:'acquire',connection_id:connection,
        command_epoch:state.status?.control?.command_epoch || 0,command_profile:profile});
    };
    try{await acquire();}
    catch(error){
      if(error.code!=='SPEED020_REVIEW_REQUIRED' || profile!=='WEB_MAPPING_020_V1')throw error;
      if(!confirm('WEB020 chưa có review hợp lệ. Chuyển sang WEB010, tối đa 0,10 m/s? Chưa ARM.'))throw error;
      resetWebSpeedRequest();profile='WEB_MAPPING_010_V1';await acquire();
    }
    webClaimed=true;webClaimedSource="WEB";
    message(`Đã yêu cầu ${profile} · ${profile==='WEB_MAPPING_010_V1'?'0.10':'0.20'} m/s; chờ STOP/authorization. Chưa ARM.`);
  }
  async function armControl(inDialog=false) {
    if(state.armSending)return;
    if(webNavigationOnly && !navigationAuthority(state.status).accepted)throw new Error(navigationAuthority(state.status).code+': '+navigationAuthority(state.status).reason);
    if(!$(inDialog?'dialogPhysicalCheck':'armPhysicalCheck').checked)throw new Error('Xác nhận đã kiểm tra STOP vật lý và khu vực vận hành trước khi ARM');
    if(!inDialog && state.status?.control?.command_mux?.active_source==='WEB'){
      const gate=await api('/api/v1/control/state');
      if(!gate.web_authority?.ready)throw new Error('Quyền WEB chưa READY: '+(gate.web_authority?.phase || 'NONE'));
    }
    state.armSending=true;updateConfirmation();
    const socket=state.ws,generation=state.previewGeneration,epoch=state.status?.control?.command_epoch;
    try {
      // Passive inspection must finish BEFORE the operator ARM request.
      // A slow post-ARM inspection ages the fresh STOP proof before GO.
      if(inDialog){
        await refreshConfirmation();
        if(generation!==state.previewGeneration || !state.confirmGate?.ready)throw new Error('Readiness chưa PASS; chưa gửi ARM.');
      }else if(webNavigationOnly){
        const gate=await api('/api/v1/nav/readiness?preflight=true');
        if(!gate.ready)throw new Error((gate.code || 'NOT_READY')+': '+(gate.reasons || []).join('; '));
      }
      if(epoch!==state.status?.control?.command_epoch)throw new Error('STOP/phiên đã thay đổi; chưa gửi ARM.');
      if(socket!==state.ws || socket.readyState!==WebSocket.OPEN)throw new Error('Kết nối đã thay đổi; chưa gửi ARM.');
      const result=await api('/api/v1/control/arm',{confirmed:true,physical_stop_released:true,connection_id:state.status?.control?.connection_id,command_epoch:state.status?.control?.command_epoch});
      if((inDialog && generation!==state.previewGeneration) || epoch!==state.status?.control?.command_epoch){state.ws?.close();throw new Error('STOP/phiên đã thay đổi trong lúc ARM; cần xác nhận lại');}
      if(socket!==state.ws || socket.readyState!==WebSocket.OPEN)throw new Error('Kết nối đã thay đổi; cần ARM lại');
      if(result.armed!==true)throw new Error('Backend chưa xác nhận ARM; giữ khóa chuyển động.');
      state.armAcknowledged=true;message(result.message);$('armMessage').textContent=result.message;
      // Keep the pre-ARM result; final Goal still checks live authority/ACK and the existing 5s cache.
    } catch(error) {state.armAcknowledged=false;$('armMessage').textContent=error.message;if(inDialog)state.confirmGate={ready:false,reasons:[error.message]};throw error;}
    finally {state.armSending=false;updateStatus();updateConfirmation();}
  }
  function reconcileNavigationSession(previous,next,backendChanged=false) {
    const before=previous?.control || {},after=next.control || {};
    const sessionChanged=backendChanged || Boolean(before.connection_id && before.connection_id!==after.connection_id) ||
      Boolean(before.session_authenticated && !after.session_authenticated);
    const lostOwner=before.web_authority?.owned===true && after.web_authority?.owned!==true;
    const revoked=['NONE','RELEASING','WAIT_REVOKE'].includes(after.web_authority?.phase) &&
      before.web_authority?.phase==='READY';
    if(sessionChanged || lostOwner || revoked){
      state.armAcknowledged=false;webClaimed=false;navigationReviewContext=null;
      $('navigationApprovalConfirmed').checked=false;
      invalidate(); // Fence pending callbacks; never carry a Goal across authority loss.
    }
  }
  function consume(packet,transport="ws") {
    if(!packet || !packet.status || typeof packet.status!=="object" || Array.isArray(packet.status) ||
       ![packet.status.pose,packet.status.health,packet.status.control].every(v=>v && typeof v==="object" && !Array.isArray(v))) return false;
    if(!demo && packet.status.mock && !devMock) {
      state.lastTelemetry=null;state.lastWS=null;clearMap();
      if(performance.now()-state.badPacketAt>5000) {state.badPacketAt=performance.now();event("WARN","UI","Dữ liệu mock bị từ chối trong live mode");}
      updateStatus();return false;
    }
    const epoch=packet.backend_id || packet.status.backend_id;
    if(epoch && state.lastTelemetry!==null && epoch!==state.backendId) {clearMap();state.token=null;state.expectedMapRevision=null;state.wsLatency=null;}
    const backendChanged=Boolean(epoch && state.backendId && epoch!==state.backendId);
    if(epoch) state.backendId=epoch;
    reconcileNavigationSession(state.status,packet.status,backendChanged);
    const controlChanged=state.status?.control?.arm_owned!==packet.status.control.arm_owned || state.status?.control?.session_authenticated!==packet.status.control.session_authenticated;
    state.status=packet.status;state.lastTelemetry=performance.now();state.serverTime=Number.isFinite(packet.server_time_ms)?packet.server_time_ms:Date.now();
    if(transport==="ws") state.lastWS=performance.now();
    for(const [key,value] of Object.entries(packet.visual || {})) {
      if(value && typeof value==="object" && Array.isArray(value.points)) state.visual[key]={...value,receivedAt:performance.now()};
    }
    const p=displayStatus()?.pose;
    if(p?.available && p.frame==="map") {
      const last=state.trajectory.at(-1);
      if(!last || Math.hypot(last[0]-p.x,last[1]-p.y)>.01) {state.trajectory.push([p.x,p.y]); if(state.trajectory.length>1000) state.trajectory.shift();}
      if(state.followRobot && state.meta) centerOnRobot(p);
    }
    if(!demo) {
      const revision=Object.prototype.hasOwnProperty.call(packet,"map_revision")?packet.map_revision:packet.status.map_revision;
      if(revision!==undefined) {
        state.expectedMapRevision=revision;
        if(revision===null) {if(state.image || state.meta) clearMap();}
        else if(revision!==state.mapRevision || state.mapNeedsReload) refreshMap();
      } else if(packet.status.map_loaded && !state.image) refreshMap();
    }
    updateLocalizationHUD();updateConfirmation();
    if(controlChanged || performance.now()-state.lastHUD>=500) {state.lastHUD=performance.now();updateStatus();}
    return true;
  }
  function updateLocalizationHUD() {
    const s=displayStatus();if(!s)return;const p=s.pose || {},pending=s.localization_confirmation;
    const phase=connectionState()==="DISCONNECTED"?"DISCONNECTED":s.mode==="MAPPING"?"MAPPING_MANUAL":s.navigation_ready?"READY":s.localization_required||s.localization_state==="LOCALIZED"?"LOCALIZING":"PREVIEW";
    $("robotLive").dataset.phase=phase;$("robotLive").dataset.valid=String(Boolean(p.available));
    $("robotLivePose").textContent=`X ${fmt(p.x,3)} m · Y ${fmt(p.y,3)} m · Yaw ${fmt(p.yaw_deg,1)}°`;
    const checking=s.localization_required || !s.amcl_observed;
    $("robotLiveTF").textContent=p.available?`TF: VALID · ${fmt(serverNowSec()-p.timestamp,2)} s · ${phase=== "LOCALIZING"?(checking?"ĐỊNH VỊ ĐANG KIỂM TRA":"ĐỊNH VỊ HỢP LỆ — NAV2 CHƯA SẴN SÀNG"):"+X phía trước"}`:"MẤT ĐỊNH VỊ — CHƯA CÓ TF MAP HỢP LỆ";
    if(s.mode==="MAPPING"){$("localizationProgress").textContent="NOT_REQUIRED_IN_MAPPING — pose từ SLAM/TF; không đặt AMCL.";return;}
    $("localizationProgress").textContent=phase+" — "+(pending?.reason || "Chưa gửi vị trí robot");
    if(!s.localization_required && s.amcl_observed) $("localizationProgress").textContent=p.available?`${phase} — AMCL và TF thật hợp lệ; ${s.nav2_active?"lifecycle Nav2 active":"Nav2 lifecycle chưa READY"}. Kiểm tra scan khớp map. Không tự ARM hoặc gửi Goal.`:"AMCL đã có dữ liệu nhưng TF mất/quá cũ; Goal bị khóa.";
    if(pending?.state==="UNCONFIRMED") $("localizationProgress").textContent="LOCALIZING / CHƯA XÁC NHẬN SAU 10 s: "+pending.reason+". Không tự gửi lại vị trí.";
    const a=state.initialAttempt,trace=s.localization_timing;
    if(a && trace?.request_id===a.id) {
      if(p.available && a.tfPacket===null)a.tfPacket=performance.now();
      if(s.navigation_ready && a.navPacket===null)a.navPacket=performance.now();
      $("localizationLatency").textContent="Server từ T2 (ms): "+JSON.stringify(trace.elapsed_ms)+"\nBrowser từ T1 (ms): "+JSON.stringify({HTTP:a.httpReturned===null?null:+(a.httpReturned-a.t1).toFixed(2),T7:a.painted===null?null:+(a.painted-a.t1).toFixed(2),WS_to_draw:a.painted===null||a.tfPacket===null?null:+(a.painted-a.tfPacket).toFixed(2),T8:a.navPacket===null?null:+(a.navPacket-a.t1).toFixed(2)})+"\nHai miền monotonic riêng; không trừ clock browser và Pi.";
    } else if(trace?.request_id) $("localizationLatency").textContent="Trace server (ms từ T2): "+JSON.stringify(trace.elapsed_ms)+". T1/T7 không đo ở phiên trình duyệt này.";
  }
  function updateStatus() {
    missionGate?.refresh();
    const connection=connectionState();
    $("connection").textContent=connection;$("connection").dataset.state=connection;
    const s=displayStatus();if(!s) return;
    const mapping=s.mode==="MAPPING",operation=s.control?.operation_mode || "MONITOR_ONLY";
    $("operationMode").textContent=`WEB NAV2 · Stack ${s.mode || "UNKNOWN"} · ${mapping?"Chưa ở NAVIGATION; không nhận Goal":"Cần NAVIGATION_SUPERVISED; quyền manual không cấp quyền tự hành"}`;
    const navAuthority=navigationAuthority(s);
    $("navigationAuthorityStatus").textContent=navAuthority.code+" — "+navAuthority.reason;
    const rows=$("controlConditions");rows.replaceChildren();
    for(const item of s.control?.conditions || []) {
      const row=document.createElement("div"),title=document.createElement("b"),badge=document.createElement("span"),detail=document.createElement("small");
      row.dataset.state=item.state;title.textContent=item.label;badge.textContent=item.state;
      const reasons=item.code==='ARM_MOTION' && item.state==='PASS'?[]:item.reasons || item.details?.filter(c=>c.state==="FAIL").map(c=>c.reason) || [];
      if(item.code==='STOP_DEADMAN' && item.state==='START_PROOF_REQUIRED'){
        badge.textContent='START_PROOF_REQUIRED';
        reasons.splice(0,reasons.length,'Phiên chưa hết hạn; cần STOP/ACK mới trước lần khởi động tiếp theo. Không dùng ACK cũ làm proof.');
      }
      detail.textContent=[item.reason,...reasons].filter(Boolean).join("; ");row.append(title,badge,detail);rows.append(row);
    }
    $("systemClock").textContent=new Date(serverNowSec()*1000).toLocaleString("vi-VN");
    const age=dataAge();
    $("connection").textContent=connection;$("connection").dataset.state=connection;
    const battery=s.battery?.available?`${fmt(s.battery.voltage)} V / ${fmt(s.battery.percent,1)}% est.`:"BATTERY DATA UNAVAILABLE";
    const items={"CHẾ ĐỘ":s.mode,"AN TOÀN":!s.mock&&!s.safety_available?"UNKNOWN":s.safety_stop?"WATCHDOG STOP":"WATCHDOG ACTIVE","PIN":battery,"MAP":s.selected_map?.valid?"SELECTED":"NOT SELECTED","ĐỊNH VỊ":mapping?"NOT_REQUIRED_IN_MAPPING":s.mock?s.localization_state:s.localization_display || "WAITING","NAV2":mapping?"NOT_REQUIRED_IN_MAPPING":s.mock?s.nav_state:s.navigation_display || "NOT READY","ĐỘ TRỄ":`${fmt(state.wsLatency,0)} ms`};
    const strip=$("statusStrip");strip.replaceChildren();
    for(const [key,value] of Object.entries(items)) {const span=document.createElement("span"),b=document.createElement("b");span.textContent=key+": ";b.textContent=value;span.append(b);strip.append(span);}
    const hasLiveRobot=Boolean(s.pose?.available && age<=1);
    $("safetyBanner").textContent=demo || s.mock?"DỮ LIỆU MÔ PHỎNG — KHÔNG ĐIỀU KHIỂN ROBOT THẬT":!hasLiveRobot?s.ros_ready?(mapping?"CHỜ TF SLAM MAP → BASE_LINK; mapping không dùng AMCL":"CHƯA CÓ VỊ TRÍ TRONG MAP — CẦN ĐẶT VỊ TRÍ AMCL. ODOMETRY VÀ LIDAR ĐANG CÓ DỮ LIỆU."):"KHÔNG CÓ DỮ LIỆU ROBOT — LIVE MODE KHÔNG DÙNG POSE GIẢ":s.control?.live_locked?"LỆNH ROBOT THẬT: KHÓA — CHỈ QUAN SÁT":"LỆNH ROBOT THẬT: SẴN SÀNG — VẪN CẦN PREVIEW VÀ XÁC NHẬN";
    const sessionOpen=canSessionCommand(),armed=canCommand();
    $("commandLock").textContent=armed?'ĐÃ ARM — CHỌN GOAL TRONG CHẾ ĐỘ ĐÃ CẤP':state.token&&s.control?.session_authenticated?'PIN HỢP LỆ — MOTION KHÓA':'GIÁM SÁT — CHƯA MỞ PHIÊN PIN';
    $("commandLock").className=`state-badge ${armed?'good':'bad'}`;
    if(!s.mock && hasLiveRobot && !armed)$('safetyBanner').textContent='LỆNH ROBOT THẬT: KHÓA — '+motionReasons(s).join('; ');
    $('armControl').disabled=state.armSending || state.executing || state.confirmPending || !sessionOpen || armed || (webNavigationOnly?!navAuthority.accepted:(!s.control?.arm_gate?.ready && !canRefreshWebStop(s)));
    if(webNavigationOnly)$('armControl').textContent=armed?'ĐÃ ARM PHIÊN NAV2':'ARM PHIÊN NAV2';
    $('armControl').title=armed?'Đã ARM':canRefreshWebStop(s)?'Làm mới STOP/ACK cho cùng owner rồi kiểm tra ARM; không bỏ gate':(s.control?.arm_gate?.reasons || sessionReasons(s)).join('; ') || 'Cần phiên PIN và safety hợp lệ';
    if(!state.armSending)$('armMessage').textContent=armed?'ĐÃ ARM phiên NAV2. Click 2D Goal Pose trên RViz là lệnh chạy. STOP/mất heartbeat/hết quyền sẽ khóa lại.': [...sessionReasons(s),...(s.control?.arm_gate?.reasons || []),s.control?.arm_reason || 'Chưa ARM'].join('\n');
    const p=s.pose || {};
    kv("robotStatus",{"Command":s.command_state,"Mode":s.mode,"Pose frame":p.frame,"X (m)":fmt(p.x,3),"Y (m)":fmt(p.y,3),"Yaw (độ)":fmt(p.yaw_deg,1),"Localization":s.localization_state,"Map":s.selected_map?.yaml,"Nav2":s.nav_state,"Waypoints":`${s.control?.sequence_index ?? 0}/${s.control?.sequence_count ?? 0}`});
    kv("batteryStatus",s.battery?.available?{"Voltage":`${fmt(s.battery.voltage)} V`,"Percent estimate":`${fmt(s.battery.percent,1)}%`,"Current":`${fmt(s.battery.current,3)} A`,"Power":`${fmt(s.battery.power)} W`,"Source":s.battery.detail}:{"Battery":"BATTERY DATA UNAVAILABLE"});
    kv("health",s.health || {});kv("rates",Object.fromEntries(Object.entries(s.rates || {}).map(([key,v])=>[key,`${fmt(v,1)} Hz`])));
    const sys=s.system || {};
    kv("system",{"CPU":`${fmt(sys.cpu_percent,1)}%`,"RAM":`${fmt(sys.ram_percent,1)}%`,"Disk":`${fmt(sys.disk_percent,1)}%`,"Pi temperature":`${fmt(sys.pi_temp_c,1)} °C`,"Uptime":`${fmt(sys.uptime_sec,0)} s`,"IP":JSON.stringify(sys.network_ips),"Wi-Fi/AP":sys.wifi_ap_state,"API latency":`${fmt(state.apiLatency,0)} ms`,"WS latency":`${fmt(state.wsLatency,0)} ms`});
    kv("lifecycle",s.lifecycle_states || {});$("lastError").textContent="Last error: "+(s.ros_error || "NONE");
    $("telemetryAge").textContent=`Telemetry age ${fmt(age,2)} s · Pose age ${fmt(p.timestamp?serverNowSec()-p.timestamp:null,2)} s · ${s.last_update_ms?new Date(s.last_update_ms).toLocaleTimeString("vi-VN"):"—"}`;
    $("latency").textContent=`WS ${fmt(state.wsLatency,0)} ms · API ${fmt(state.apiLatency,0)} ms`;
    const mux=s.control?.command_mux || {};
    $("commandSourceState").textContent=`${mux.active_source || mux.requested_source || "CHỈ GIÁM SÁT"} · ${mux.phase || "UNAVAILABLE"} · ${mux.reason || "Chưa migration arbiter"} · Chọn nguồn không ARM`;
    const web=s.control?.web_authority;
    if(web?.phase){
      const idle=Number.isFinite(web.idle_remaining_sec)?Math.max(0,web.idle_remaining_sec-dataAge()):null;
      $("commandSourceState").textContent+=` · nguồn ${web.source || '—'} / owner ${web.phase==='NONE'?'KHÔNG CÓ':web.owned?'PHIÊN NÀY':'CLIENT KHÁC'} · ${web.phase} · cấp ${web.command_profile || 'CHƯA CẤP'}${idle===null?'':` · tự trả quyền sau ${Math.ceil(idle)}s không thao tác (heartbeat không gia hạn idle)`}${Number.isFinite(web.expires_in_sec)?' · receipt còn '+Math.max(0,Math.ceil(web.expires_in_sec-dataAge()))+'s':''}${web.reason?' · '+web.reason:''}`;
      if(web.phase==='NONE' && webClaimed){webClaimed=false;state.armAcknowledged=false;}
    }
    const authority=navigationAuthority(s);
    const client=web?.navigation_client || state.desiredNavigationClient || 'RVIZ';
    if(web?.owned)$('navigationClient').value=client;
    $('previewGoal').disabled=Boolean(web?.owned && client!=='WEB');
    if(!navigationReviewPending){
      $('navigationAuthorityReason').textContent=authority.accepted
        ? 'NAV2 SELECTED. Xác nhận STOP/cutoff và ARM một lần; sau đó chọn 2D Goal Pose trên RViz. Giữ trang kết nối; không cần Terminal.'
        : `${authority.code}: ${authority.reason} ${web?.reason || ''} · Evidence đã lưu trên Pi. LẤY CONTEXT NAV2 → operator ký review mới nếu quyền đã bị thu hồi; không dùng preview cũ.`;
    }
    const sourceGate=s.control?.source_selection_gate;
    $("selectCommandSource").disabled=!state.token || !s.control?.session_authenticated || !sourceGate?.ready;
    $("selectCommandSource").title=state.token?(sourceGate?.reasons || []).join("; "):"Giám sát đang hoạt động; mở phiên PIN để chọn WEB/KEYBOARD, không cần ARM";
    for(const option of $("commandSource").options) if(option.value==="NAV2"){option.disabled=mapping;option.title=mapping?"NOT_REQUIRED_IN_MAPPING — chọn WEB/KEYBOARD":"Nav2 tự động";}
    $("authStatus").textContent=s.mock?"DEMO DATA: không cần PIN":state.token&&s.control?.session_authenticated?`Phiên PIN hợp lệ · ${Number.isFinite(s.control?.session?.expires_in_sec)?Math.ceil(s.control.session.expires_in_sec)+" giây còn lại":"server kiểm tra thời hạn"}`:state.token?"Đang xác nhận lại phiên PIN qua WebSocket; không tự ARM":s.auth?.configured?"Nhập PIN để mở phiên":"PIN server chưa được cấu hình; lệnh thật vẫn khóa";
    $("currentPoseCompact").textContent=p.available?`HIỆN TẠI X ${fmt(p.x,2)} · Y ${fmt(p.y,2)} · YAW ${fmt(p.yaw_deg,1)}°`:"KHÔNG CÓ POSE ROBOT";
    $("rotationCurrent").textContent=p.available?`${fmt(p.yaw_deg,1)}°`:"—";
    $("rotationTarget").textContent=`${fmt(Number($("goalYaw").value),1)}°`;
    $("rotationDelta").textContent=p.available?`${fmt(C.normalizeYaw(Number($("goalYaw").value)-p.yaw_deg),1)}°`:"—";
    $("mapRobotPose").innerHTML=p.available&&p.frame==="map"?`<b>X ${fmt(p.x,3)} m</b><b>Y ${fmt(p.y,3)} m</b><b>YAW ${fmt(p.yaw_deg,1)}°</b>`:"<b>KHÔNG CÓ DỮ LIỆU ROBOT</b>";
    const goal=(state.preview?.kind==="goal"?state.preview.points?.[0]:null) || state.selectedTarget || s.active_goal;
    $("mapGoalPose").innerHTML=goal?`<b>X ${fmt(goal.x,3)} m</b><b>Y ${fmt(goal.y,3)} m</b><b>YAW ${fmt(goal.yaw_deg,1)}°</b>`:"<b>CHƯA CHỌN MỤC TIÊU</b>";
    $("goalDistance").textContent=goal&&p.available&&p.frame==="map"?`KHOẢNG CÁCH THẲNG ${fmt(Math.hypot(goal.x-p.x,goal.y-p.y),2)} m`:"KHOẢNG CÁCH —";
    $("navStateCompact").textContent=mapping?"NOT_REQUIRED_IN_MAPPING":s.nav_state || "NOT_READY";
    const feedback=s.nav_feedback || {};
    const rpm=s.esp32?.telemetry || {}, amcl=s.amcl_diagnostics, cov=amcl?.covariance;
    const us=s.ultrasonic || {},usValues={};
    for(const [index,name] of ['left','center','right'].entries()) {
      const c=us.channels?.[name] || {},age=Number.isFinite(c.age_sec)?c.age_sec+dataAge():Infinity;
      const status=age>.5&&c.state!=='UNAVAILABLE'?'STALE':c.state || 'UNAVAILABLE';
      usValues[`US${index+1} (${name} — nhãn firmware)`]=`${['VALID','DANGER','CAUTION'].includes(status)?fmt(c.distance_m*100,1)+' cm':'—'} · ${status}`;
    }
    kv('ultrasonicStatus',usValues);
    [...usRows.children].forEach((row,i)=>{const text=Object.values(usValues)[i];row.dataset.state=text.split(' · ').at(-1);});
    const guard=us.guard || {},validMeasurements=Object.values(us.channels || {}).filter(c=>Number.isFinite(c.age_sec) && c.age_sec+dataAge()<=.5 && (c.source_state==='VALID' || ['VALID','CAUTION','DANGER'].includes(c.state))).length;
    const explanation=us.blocker_details || {},blockers=[...(explanation.codes || [])];
    const sonarFrameAge=dataAge(),allMeasurementsFresh=['left','center','right'].every(name=>{const c=us.channels?.[name];return c?.state==='VALID'&&Number.isFinite(c.age_sec)&&c.age_sec>=0&&c.age_sec+sonarFrameAge<=.5;});
    const staleMeasurement=Object.values(us.channels || {}).some(c=>c.state==='STALE'||(c.state!=='UNAVAILABLE'&&(!Number.isFinite(c.age_sec)||c.age_sec+sonarFrameAge>.5)));
    if(!us.guard_fresh || sonarFrameAge>.5 || staleMeasurement){if(!blockers.includes('STALE'))blockers.unshift('STALE');}
    const commissioningState=us.guard_fresh&&dataAge()<=.5?(explanation.commissioning_state || 'UNKNOWN'):'UNKNOWN';
    $('ultrasonicNote').textContent=`Ultrasonic bảo vệ CHUYỂN ĐỘNG; không khóa Web giám sát, chọn nguồn hoặc SLAM quan sát. Mẫu VALID/fresh: ${validMeasurements}/3 · Measurement release: ${explanation.measurement_release_ready&&allMeasurementsFresh&&sonarFrameAge<=.5?'READY (không cấp motion)':'PENDING'} · Hardware commissioning: ${commissioningState} · ${blockers.join(' / ') || (guard.latched?'STOP_LATCHED — cần ACK riêng':'Không có lỗi đo được báo')} · GPIO: ${explanation.gpio_verification || 'NOT_SEPARATELY_REPORTED'}; CENTER beam cần evidence vật lý.`;
    $('ultrasonicNote').title=(explanation.details || []).map(d=>`${d.code}: ${d.reason}`).join('\n');
    $("robotLive").dataset.valid=String(Boolean(p.available));
    $("robotLivePose").textContent=`X ${fmt(p.x,3)} m · Y ${fmt(p.y,3)} m · Yaw ${fmt(p.yaw_deg,1)}°`;
    $("robotLiveTF").textContent=p.available?`TF: VALID · ${fmt(serverNowSec()-p.timestamp,2)} s · +X phía trước`:"MẤT ĐỊNH VỊ — CHƯA CÓ TF MAP HỢP LỆ";
    const pending=s.localization_confirmation;
    $("localizationProgress").textContent=pending?.reason || (p.available?"Có TF map; kiểm tra AMCL và hướng thực tế trước khi gửi goal.":"Chưa gửi /initialpose; chọn vị trí thật rồi xác nhận.");
    if(!s.localization_required && s.amcl_observed) $("localizationProgress").textContent=p.available?"Có dữ liệu AMCL và TF map hợp lệ. Kiểm tra scan khớp map trước khi gửi goal.":"AMCL đã có dữ liệu nhưng TF map mất hoặc quá cũ. Goal bị khóa; kiểm tra TF, không tự gửi lại vị trí.";
    if(pending?.state==="UNCONFIRMED") $("localizationProgress").textContent="CHƯA XÁC NHẬN SAU 10 s: "+pending.reason+". Kiểm tra AMCL, scan và TF; không tự gửi lại.";
    const comparison=s.initial_pose_comparison;
    if(comparison?.available && !mapping){const r=comparison.requested,e=comparison.estimated;
      $("localizationProgress").textContent+=` Đã gửi map: X ${fmt(r.x,3)}, Y ${fmt(r.y,3)}, yaw ${fmt(r.yaw_deg,1)}°. AMCL: X ${fmt(e.x,3)}, Y ${fmt(e.y,3)}, yaw ${fmt(e.yaw_deg,1)}°. Lệch ${fmt(comparison.distance_m,3)} m / ${fmt(comparison.yaw_delta_deg,1)}°; ước lượng sau hội tụ, chưa chứng nhận vị trí thật.`;}
    if(mapping)$("localizationProgress").textContent="NOT_REQUIRED_IN_MAPPING — pose từ SLAM/TF, không yêu cầu AMCL.";
    const gate=s.localization_readiness;
    if($("mapMode").value==="initial" && !gate?.ready) $("initialReadiness").textContent=(gate?.reasons || ["Chờ telemetry"]).join("; ");
    $("previewGoal").disabled=["initial","mission"].includes($("mapMode").value);
    $("confirmPreview").disabled=!state.preview?.valid || state.executing;
    const labels={IDLE:"CHƯA CÓ HÀNH TRÌNH",NOT_READY:"NAV2 CHƯA SẴN SÀNG",UNKNOWN:"MẤT QUAN SÁT HÀNH TRÌNH",NAVIGATING:"ĐANG ĐIỀU HƯỚNG",SUCCEEDED:"ĐÃ ĐẾN ĐÍCH",CANCELED:"HÀNH TRÌNH ĐÃ HỦY",FAILED:"HÀNH TRÌNH THẤT BẠI"};
    $("journeyLabel").textContent=s.cancel_pending?"ĐANG CHỜ XÁC NHẬN HỦY":s.action_phase==="SENDING"?"ĐANG GỬI GOAL":labels[s.nav_state] || s.nav_state;
    $("journeyMessage").textContent=mapping?"MAPPING_MANUAL: SLAM/TF phục vụ map; AMCL, goal và global path không bắt buộc. Chọn nguồn/PIN tách khỏi ARM.":s.nav_state==="UNKNOWN"?"Mất quan sát hành trình; chưa xác nhận robot đã dừng. STOP hoặc công tắc vật lý nếu cần.":feedback.error_message?.includes("Failed to make progress")?"Robot không tiến triển: Nav2 đã báo lỗi. Không tự thử lại.":s.nav_state==="FAILED"?"Nav2 không hoàn thành hành trình; xem mã lỗi bên dưới.":!s.ros_ready?"Chưa có odometry/LiDAR hợp lệ; lệnh điều hướng bị khóa.":!s.nav2_active?"Nav2 chưa sẵn sàng: lifecycle chưa active.":s.localization_state!=="LOCALIZED"?"Chưa xác định vị trí. Đặt vị trí robot trên bản đồ rồi chờ AMCL.":labels[s.nav_state] || feedback.message;
    kv("liveTelemetry",{"X hiện tại":`${fmt(p.x,3)} m`,"Y hiện tại":`${fmt(p.y,3)} m`,"Yaw (+X)":`${fmt(p.yaw_deg,1)} độ`,"Nguồn pose":p.available?p.source || "TF map → base_link":"CHƯA CÓ TF MAP HỢP LỆ","X đích":`${fmt(goal?.x,3)} m`,"Y đích":`${fmt(goal?.y,3)} m`,"Vận tốc thẳng":s.velocity?.available?`${fmt(s.velocity.linear,3)} m/s`:"N/A","Vận tốc quay":s.velocity?.available?`${fmt(s.velocity.angular,3)} rad/s`:"N/A","AMCL":s.localization_state,"Odometry":`${fmt(s.rates?.odom_hz,1)} Hz`,"LiDAR":`${fmt(s.rates?.scan_hz,1)} Hz`});
    kv("actionDetails",{"Goal ID":s.goal_id || "—","Giai đoạn":s.action_phase || s.nav_state,"Còn lại":Number.isFinite(feedback.distance_remaining)?`${fmt(feedback.distance_remaining,2)} m`:"N/A","Thời gian":Number.isFinite(feedback.navigation_time_sec)?`${fmt(feedback.navigation_time_sec,1)} s`:"N/A","ETA":Number.isFinite(feedback.estimated_time_remaining_sec)?`${fmt(feedback.estimated_time_remaining_sec,1)} s`:"N/A","Mã lỗi":feedback.error_code ?? "N/A","Chi tiết":feedback.error_message || "—"});
    const extra={"Heading (+X)":`${fmt(p.yaw_deg,1)}°`,"TF map":p.available?"VALID":"MẤT ĐỊNH VỊ","Độ tuổi pose":`${fmt(Number.isFinite(p.timestamp)?serverNowSec()-p.timestamp:null,2)} s`,"RPM trái":rpm.rpm_left?.available?fmt(rpm.rpm_left.value,1):"—","RPM phải":rpm.rpm_right?.available?fmt(rpm.rpm_right.value,1):"—","AMCL covariance X/Y/yaw":cov?`${fmt(cov.x_variance,4)} / ${fmt(cov.y_variance,4)} m² / ${fmt(cov.yaw_variance,4)} rad²`:"—","Tuổi AMCL":`${fmt(Number.isFinite(amcl?.timestamp)?serverNowSec()-amcl.timestamp:null,1)} s`};
    for(const [label,value] of Object.entries(extra)){const row=document.createElement("div"),a=document.createElement("span"),b=document.createElement("b");a.textContent=label;b.textContent=value;row.append(a,b);$("liveTelemetry").append(row);}
    $("stopAcknowledgement").textContent=s.stop_status?.message || "STOP phần mềm; công tắc vật lý là lớp độc lập.";
    const config=s.nav_parameters || {};
    $("runtimeNavConfig").textContent=JSON.stringify(config,null,2)+(Object.entries(config).some(([key,value])=>key.endsWith('.yaw_goal_tolerance')&&Number.isFinite(value)&&Math.abs(value-.7)>.01)?"\nYaw tolerance khác mong muốn 0.7 rad; Web giữ nguyên cấu hình.":"")+(s.lifecycle_states?.controller_server!=="active"?"\nController chưa active; chưa đọc tolerance runtime.":"");
    kv("navMetrics",{"STATE":s.nav_state,"DISTANCE REMAINING":Number.isFinite(feedback.distance_remaining)?`${fmt(feedback.distance_remaining,2)} m`:"—","ELAPSED":Number.isFinite(feedback.navigation_time_sec)?`${fmt(feedback.navigation_time_sec,1)} s`:"—","PLANNER":s.lifecycle_states?.planner_server || "OFF","CONTROLLER":s.lifecycle_states?.controller_server || "OFF"});
    const dashboard=$("healthDashboard");dashboard.replaceChildren();
    const rates=s.rates || {};
    for(const [key,label,rateKey] of [["pi","PI/API",null],["esp32","ESP32","odom_hz"],["lidar","LIDAR","scan_hz"],["imu","IMU","imu_hz"],["odometry","ODOM","odom_hz"],["ekf","EKF","filtered_odom_hz"],["map","MAP","map_hz"],["amcl","AMCL",null],["nav2","NAV2",null],["safety","SAFETY",null],["battery","BATTERY",null],["wifi","NETWORK",null]]) {const card=document.createElement("div"),status=s.health?.[key]||"OFF";card.className="health-card";card.dataset.state=status;const a=document.createElement("span"),b=document.createElement("b"),c=document.createElement("small");a.textContent=label;b.textContent=status;c.textContent=rateKey?`${fmt(rates[rateKey],1)} Hz`:status==="OFF"?"Không hoạt động":"Dữ liệu hiện tại";card.append(a,b,c);dashboard.append(card);}
    const percent=s.battery?.available?Math.max(0,Math.min(100,s.battery.percent || 0)):0;
    $("batteryHeadline").textContent=s.battery?.available?`${fmt(s.battery.voltage,2)} V · ${fmt(s.battery.percent,1)}%`:"N/A";
    $("batteryFill").style.width=`${percent}%`;
    $("mapDiagnostics").textContent=s.selected_map?.valid?`${s.selected_map.yaml}\n${s.selected_map.resolution ?? "—"} m/px\n${s.selected_map.width ?? "—"} × ${s.selected_map.height ?? "—"}\norigin ${JSON.stringify(s.selected_map.origin ?? [])}`:"FINAL MAP: NOT SELECTED";
    for(const [id,key] of [["tfMapOdom","map_to_odom"],["tfOdomBase","odom_to_base_link"],["tfBaseLaser","base_link_to_laser"]]) {
      const tf=s.tf_health?.[key];
      $(id).textContent=demo||s.mock?"DEMO DATA":tf?.available?"OK":tf?.status || "UNAVAILABLE";
    }
    if(!demo && state.image) {
      const mapPose=p.available&&p.frame==="map"&&age<=1;
      $("mapMessage").hidden=mapPose;
      $("mapSource").textContent=connection==="DISCONNECTED"?"BẢN ĐỒ CACHE — KHÔNG CÓ TELEMETRY LIVE":state.mapNeedsReload?"BẢN ĐỒ CACHE — CHỜ XÁC NHẬN SAU RECONNECT":`${state.meta.source} · ${state.meta.width}×${state.meta.height} · ${state.meta.resolution} m/px`;
      if(!mapPose) $("mapMessage").textContent=state.meta?.source==="saved"?"KHÔNG CÓ DỮ LIỆU ROBOT — MAP LƯU CHỈ ĐƯỢC HIỂN THỊ READ-ONLY":"KHÔNG CÓ POSE MAP — CHỈ HIỂN THỊ BẢN ĐỒ THỰC";
    }
    for(const button of document.querySelectorAll("[data-drive]")){button.disabled=!canCommand();button.title=motionReasons(s).join("; ") || "Giữ nút để duy trì deadman";}
    if(age>1 && state.driveTimer) stopManual();
    updateLocalizationHUD();updateConfirmation();
  }
  const pageClientId=globalThis.crypto?.randomUUID?.() || Math.random().toString(36).slice(2);
  function connect() {
    if(demo) return;
    if(state.ws && [WebSocket.OPEN,WebSocket.CONNECTING].includes(state.ws.readyState))return;
    clearTimeout(state.retryTimer);
    const ws=new WebSocket(`${location.protocol==="https:"?"wss":"ws"}://${location.host}/ws/realtime?client_id=${encodeURIComponent(pageClientId)}`);state.ws=ws;
    ws.onopen=()=>{if(state.ws!==ws)return;state.armAcknowledged=false;if(state.token)ws.send(JSON.stringify({type:'authenticate',token:state.token}));event("INFO","WEBSOCKET","Đã kết nối realtime; cần ARM chủ động");};
    ws.onmessage=e=>{if(state.ws!==ws)return;try {const p=JSON.parse(e.data);if(p.type==="telemetry") {if(consume(p))state.retry=0;}else if(p.type==="pong" && Number.isFinite(p.client_time_ms)) state.wsLatency=performance.now()-p.client_time_ms;} catch (_) {if(performance.now()-state.badPacketAt>5000){state.badPacketAt=performance.now();event("WARN","WEBSOCKET","Dữ liệu không hợp lệ");}}};
    ws.onerror=()=>ws.close();
    ws.onclose=e=>{if(state.ws!==ws)return;state.armAcknowledged=false;if(e.code===4409){state.token=null;message("Phiên này đã có kết nối điều khiển khác; tab này chỉ giám sát. Không chuyển quyền tự động.");}if(e.code===4401){state.token=null;message("WS 4401 · SESSION_EXPIRED: phiên PIN hết hạn hoặc API đã restart; mở phiên PIN lại. Không tự ARM.");}state.lastWS=null;state.visual={};state.mapNeedsReload=true;stopManual();invalidate();updateStatus();const wait=Math.min(10000,500*2**state.retry++)+Math.random()*200;state.retryTimer=setTimeout(connect,wait);event("WARN","WEBSOCKET","Mất kết nối; tự kết nối lại, không tự ARM/chạy lại");};
  }
  async function refreshMap() {
    if(state.mapLoading || demo || performance.now()<state.mapRetryAt) return;state.mapLoading=true;
    const generation=state.mapGeneration;
    try {const meta=await api("/api/v1/map/meta");
      if(generation!==state.mapGeneration) return;
      if(![meta.width,meta.height,meta.resolution,meta.origin_x,meta.origin_y,meta.origin_yaw].every(Number.isFinite) ||
          meta.width<=0 || meta.height<=0 || meta.resolution<=0 ||
          !["live","saved",...(devMock?["mock"]:[])].includes(meta.source)) throw new Error("Map metadata không hợp lệ trong live mode");
      if(meta.backend_id && state.backendId && meta.backend_id!==state.backendId) {state.mapRetryAt=performance.now()+1000;return;}
      if(meta.revision===state.mapRevision && !state.mapNeedsReload) return;
      const response=await fetch(`/api/v1/map/image.png?r=${encodeURIComponent(meta.revision)}${meta.backend_id?`&e=${encodeURIComponent(meta.backend_id)}`:""}`,{cache:"no-store"});if(!response.ok) throw new Error("Không tải được ảnh map");
      const blob=await response.blob(), url=URL.createObjectURL(blob), image=new Image();
      try {await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=reject;image.src=url;});} finally {URL.revokeObjectURL(url);}
      if(generation!==state.mapGeneration) return;
      const geometryChanged=state.meta && ["width","height","resolution","origin_x","origin_y","origin_yaw"].some(key=>state.meta[key]!==meta[key]);
      state.meta=meta;state.image=image;state.mapRevision=meta.revision;state.mapNeedsReload=false;
      if(geometryChanged) {invalidate();state.trajectory=[];state.waypoints=[];renderWaypoints();state.fitted=false;}
      const noLivePose=!state.status?.pose?.available && !demo;
      $("mapMessage").hidden=!noLivePose;
      if(noLivePose) $("mapMessage").textContent=meta.source==="live"?"BẢN ĐỒ ROS THẬT — CHƯA CÓ VỊ TRÍ ROBOT TRONG MAP":"MAP LƯU — CHỈ HIỂN THỊ, CHƯA CÓ POSE MAP";
      $("mapSource").textContent=`${meta.source} · ${meta.width}×${meta.height} · ${meta.resolution} m/px`;
      if(!state.fitted) fit();
    } catch(error) {
      if(generation!==state.mapGeneration) return;
      state.mapRetryAt=performance.now()+1000;
      if(error.status===404) clearMap();
      $("mapMessage").hidden=false;$("mapMessage").textContent=error.message;
    } finally {state.mapLoading=false;}
  }
  function makeDemoMap() {
    const image=document.createElement("canvas");image.width=240;image.height=180;
    const c=image.getContext("2d");c.fillStyle="#f2f2f2";c.fillRect(0,0,240,180);c.strokeStyle="#121212";c.lineWidth=1;c.strokeRect(12.5,12.5,215,155);c.beginPath();c.moveTo(55,78);c.lineTo(180,78);c.lineTo(180,145);c.stroke();
    state.image=image;state.meta={width:240,height:180,resolution:.05,origin_x:-6,origin_y:-4.5,origin_yaw:0,revision:1,source:"DEMO DATA"};state.mapRevision=1;
    $("mapMessage").hidden=true;$("mapSource").textContent="DEMO DATA · 240×180 · 0.05 m/px";fit();
  }
  function resize() {const r=canvas.getBoundingClientRect(),m=C.canvasMetrics(r.width,r.height,devicePixelRatio);if(!m)return;canvas.width=m.width;canvas.height=m.height;ctx.setTransform(m.scaleX,0,0,m.scaleY,0,0);if(state.fitted) fit();}
  function fit() {
    if(!state.image) return;const r=canvas.getBoundingClientRect(),p=displayStatus()?.pose;if(!(r.width>0&&r.height>0))return;
    const points=[{x:0,y:0},{x:state.meta.width,y:state.meta.height}];
    if(p?.available && p.frame==="map")for(const q of C.robotGeometry(p).chassis){const v=C.mapToPixel(state.meta,q.x,q.y);points.push({x:v.x+.5,y:v.y+.5});}
    const minX=Math.min(...points.map(q=>q.x)),minY=Math.min(...points.map(q=>q.y)),maxX=Math.max(...points.map(q=>q.x)),maxY=Math.max(...points.map(q=>q.y));
    state.scale=Math.min(r.width/(maxX-minX),r.height/(maxY-minY))*.92;
    state.fitScale=state.scale;
    state.ox=(r.width-(maxX-minX)*state.scale)/2-minX*state.scale;state.oy=(r.height-(maxY-minY)*state.scale)/2-minY*state.scale;state.fitted=true;
  }
  function screenPoint(x,y) {return C.mapToScreen(state.meta,state,x,y);}
  function screenToMap(clientX,clientY) {if(!state.meta) return null;const r=canvas.getBoundingClientRect();return C.screenToMap(state.meta,state,clientX-r.left,clientY-r.top);}
  function zoom(factor,cx,cy) {if(!state.meta) return;state.fitted=false;const r=canvas.getBoundingClientRect(),x=cx ?? r.width/2,y=cy ?? r.height/2,ix=(x-state.ox)/state.scale,iy=(y-state.oy)/state.scale;state.scale=Math.max(.08,Math.min(30,state.scale*factor));state.ox=x-ix*state.scale;state.oy=y-iy*state.scale;}
  function line(points,color,width=2) {if(!points?.length) return;ctx.strokeStyle=color;ctx.lineWidth=width;ctx.beginPath();points.forEach((p,i)=>{const q=screenPoint(p[0],p[1]);if(i)ctx.lineTo(q.x,q.y);else ctx.moveTo(q.x,q.y);});ctx.stroke();}
  function centerOnRobot(p=state.status?.pose) {if(!state.meta || !p?.available || p.frame!=="map") return;const q=C.mapToPixel(state.meta,p.x,p.y),r=canvas.getBoundingClientRect();state.ox=r.width/2-(q.x+.5)*state.scale;state.oy=r.height/2-(q.y+.5)*state.scale;}
  function drawGrid() {
    if(!layers.grid || !state.meta) return;
    const corners=[[0,0],[state.meta.width,0],[0,state.meta.height],[state.meta.width,state.meta.height]].map(([x,y])=>C.pixelToMap(state.meta,x,y));
    const minX=Math.floor(Math.min(...corners.map(p=>p.x))),maxX=Math.ceil(Math.max(...corners.map(p=>p.x)));
    const minY=Math.floor(Math.min(...corners.map(p=>p.y))),maxY=Math.ceil(Math.max(...corners.map(p=>p.y)));
    ctx.lineWidth=1;ctx.strokeStyle="rgba(85,122,142,.22)";ctx.beginPath();
    for(let x=minX;x<=maxX;x++){const a=screenPoint(x,minY),b=screenPoint(x,maxY);ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);}
    for(let y=minY;y<=maxY;y++){const a=screenPoint(minX,y),b=screenPoint(maxX,y);ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);}
    ctx.stroke();
  }
  function marker(p,color,label) {
    const q=screenPoint(p.x,p.y),yaw=(p.yaw_deg || 0)*Math.PI/180;
    ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=2;ctx.beginPath();ctx.arc(q.x,q.y,7,0,Math.PI*2);ctx.stroke();
    const end=screenPoint(p.x+.3*Math.cos(yaw),p.y+.3*Math.sin(yaw)),a=Math.atan2(end.y-q.y,end.x-q.x);
    ctx.beginPath();ctx.moveTo(q.x,q.y);ctx.lineTo(end.x,end.y);ctx.moveTo(end.x-7*Math.cos(a-.45),end.y-7*Math.sin(a-.45));ctx.lineTo(end.x,end.y);ctx.lineTo(end.x-7*Math.cos(a+.45),end.y-7*Math.sin(a+.45));ctx.stroke();
    ctx.font="12px system-ui";ctx.fillText(`${label} · X ${fmt(p.x,2)} Y ${fmt(p.y,2)} · ${fmt(p.yaw_deg,1)}°`,q.x+10,q.y-8);
  }
  function drawRobot(p,preview=false) {
    const geometry=C.robotGeometry(p), color=preview?"#bf7300":"#226bd0";
    const vertices=geometry.chassis.map(q=>[q.x,q.y]);ctx.save();ctx.setLineDash(preview?[5,3]:[]);
    if(preview || layers.robot){ctx.beginPath();vertices.forEach((q,i)=>{const v=screenPoint(...q);if(i)ctx.lineTo(v.x,v.y);else ctx.moveTo(v.x,v.y);});
      ctx.fillStyle=preview?"#eaa53030":"#226bd045";ctx.fill();line(vertices,color,2);
      for(const wheel of geometry.wheels) line(wheel.map(q=>[q.x,q.y]),color,3);
      line(geometry.axle.map(q=>[q.x,q.y]),color,1);}
    if(layers.heading || preview){line(geometry.heading.map(q=>[q.x,q.y]),color,2);line(geometry.arrow.map(q=>[q.x,q.y]),color,2);}
    const center=screenPoint(p.x,p.y);ctx.fillStyle=color;ctx.beginPath();ctx.arc(center.x,center.y,2,0,2*Math.PI);ctx.fill();
    const laser=displayStatus()?.tf_health?.base_link_to_laser;
    if(!preview && laser?.available && [laser.translation?.[0],laser.translation?.[1]].every(Number.isFinite)) {const l=C.robotPoint(p,laser.translation[0],laser.translation[1]),s=screenPoint(l.x,l.y);ctx.beginPath();ctx.arc(s.x,s.y,Math.max(3,.018/state.meta.resolution*state.scale),0,2*Math.PI);ctx.strokeStyle=color;ctx.stroke();}
    ctx.setLineDash([]);ctx.font="600 11px system-ui";
    const label=preview?"VỊ TRÍ DỰ KIẾN":"TOTET AGV",w=ctx.measureText(label).width;
    ctx.fillText(label,Math.max(4,Math.min(canvas.clientWidth-w-4,center.x+12)),Math.max(90,Math.min(canvas.clientHeight-48,center.y-12)));
    ctx.restore();
  }
  function draw() {
    canvas.dataset.view=JSON.stringify({scale:state.scale,ox:state.ox,oy:state.oy});
    canvas.dataset.mapAvailable=String(Boolean(state.image && state.meta));
    canvas.dataset.realRobot="false";canvas.dataset.previewKind="none";
    canvas.dataset.laserCount="0";
    const r=canvas.getBoundingClientRect();ctx.fillStyle="#0b1520";ctx.fillRect(0,0,r.width,r.height);
    if(state.image && state.meta) {
      ctx.imageSmoothingEnabled=false;if(layers.map)ctx.drawImage(state.image,state.ox,state.oy,state.meta.width*state.scale,state.meta.height*state.scale);
      drawGrid();
      if(missionUI)missionUI.draw(marker,line);
      const shown=displayStatus(),pose=shown?.pose,fresh=demo || (dataAge()<1 && connectionState()!=="DISCONNECTED" && !state.mapNeedsReload);
      if(state.preview?.valid && state.preview.path?.length && state.preview.mapKey===mapKey() && performance.now()-state.preview.created<60000)line(state.preview.path.map(p=>[p.x,p.y]),'#d650e0',3);
      for(const kind of ["global_costmap","local_costmap","global_path","local_path","scan"]) {
        const value=state.visual[kind];if(!layers[kind] || !value?.points || !fresh) continue;
        if(kind==="scan" && !pose?.available) continue;
        const maximumAge=kind==="scan"?.7:kind.includes("costmap")?3:15;
        if((value.timestamp && Math.abs(serverNowSec()-value.timestamp)>maximumAge) ||
           (Number.isFinite(value.age_sec) && value.age_sec+(performance.now()-value.receivedAt)/1000>maximumAge)) continue;
        let points=value.points.filter(p=>Array.isArray(p) && Number.isFinite(p[0]) && Number.isFinite(p[1]));
        if(kind.includes("costmap") && !layers.inflation) points=points.filter(p=>p[2]===100);
        if(value.frame==="base_link" && (demo || state.status?.mock) && pose?.available && pose.frame==="map") points=points.map(p=>{const q=C.relativeTarget(pose,p[0],p[1],0);return [q.x,q.y,...p.slice(2)];});
        else if(value.frame!=="map") continue;
        if(kind.includes("path")) line(points,kind==="global_path"?"#1c9fce":"#d39c00",2);
        else if(kind==="scan") {
          const style=C.lidarStyle($("laserSize").value,Number($("laserBrightness").value),$("laserContrast").checked,state.scale,state.fitScale);
          ctx.save();ctx.globalAlpha=style.opacity;ctx.fillStyle=style.color;
          for(const p of points) {const q=screenPoint(p[0],p[1]);if($("laserContrast").checked){ctx.fillStyle="#16465a";ctx.fillRect(q.x-style.size/2-.5,q.y-style.size/2-.5,style.size+1,style.size+1);ctx.fillStyle=style.color;}ctx.fillRect(q.x-style.size/2,q.y-style.size/2,style.size,style.size);}
          ctx.restore();canvas.dataset.laserSize=String(style.size);canvas.dataset.laserOpacity=String(style.opacity);canvas.dataset.laserColor=style.color;canvas.dataset.laserCount=String(points.length);
        } else {
          const opacity=Number($("costmapOpacity").value)/100;
          for(const [category,color,alpha] of [["inflation",kind==="global_costmap"?"#8065c4":"#ce9a4b",opacity],["inscribed","#d16c23",Math.min(.7,opacity+.15)],["lethal","#9c3535",Math.min(.9,opacity+.3)]]) {
            ctx.save();ctx.globalAlpha=alpha;ctx.fillStyle=color;ctx.beginPath();
            for(const p of points) {if(C.costmapClass(p[2])!==category)continue;const vertices=C.cellCorners(p[0],p[1],value.cell_size || .05,value.cell_yaw_deg || 0);vertices.forEach((v,i)=>{const q=screenPoint(v.x,v.y);if(i)ctx.lineTo(q.x,q.y);else ctx.moveTo(q.x,q.y);});ctx.closePath();}ctx.fill();ctx.restore();
          }
        }
      }
      if(layers.trajectory) line(state.trajectory,"#869aa2",1);
      const initialMode=$("mapMode").value==="initial";
      if(layers.goal && !initialMode) {
        if(state.status?.active_goal) marker(state.status.active_goal,"#22905c","ĐÍCH P1 — ĐANG CHẠY");
        if(state.selectedTarget && !state.preview) marker(state.selectedTarget,"#22905c","ĐÍCH P1 — CHƯA GỬI");
        if(state.preview?.kind==="goal") state.preview.points.forEach((p,i)=>marker(p,"#22905c",`ĐÍCH P${i+1}`));
      }
      if(initialMode && state.initialSelection) drawRobot(state.initialSelection,true);
      canvas.dataset.previewKind=initialMode&&state.initialSelection?"initial_pose":state.selectedTarget||state.preview?.kind==="goal"?"goal":"none";
      canvas.dataset.realRobot=String(Boolean(layers.robot && pose?.available && fresh));
      if(state.measureStart && state.measureEnd) {line([[state.measureStart.x,state.measureStart.y],[state.measureEnd.x,state.measureEnd.y]],"#d8ae58",2);marker({...state.measureStart,yaw_deg:0},"#d8ae58","A");marker({...state.measureEnd,yaw_deg:0},"#d8ae58","B");}
      if((layers.robot || layers.heading) && pose?.available && pose.frame==="map" && fresh) {
        drawRobot(pose);
        const a=state.initialAttempt;
        if(a && a.tfPacket!==null && a.painted===null && shown?.localization_timing?.request_id===a.id){a.painted=performance.now();canvas.dataset.localizationDrawMs=String(a.painted-a.tfPacket);updateLocalizationHUD();}
      }
    }
    requestAnimationFrame(draw);
  }
  async function preview(points,kind="goal",label="Đích tọa độ",relative=false) {
    await stopManual();invalidate();const generation=state.previewGeneration;
    const body={kind,points:points.map(p=>({...p,yaw_deg:C.normalizeYaw(p.yaw_deg),wait_sec:p.wait_sec || 0}))};
    const data=await api("/api/v1/control/preview",body);
    if(generation!==state.previewGeneration) return;
    state.preview={...data,kind,label,created:performance.now(),mapKey:mapKey(),reference:relative?{...freshPose()}:null};
    $("previewText").textContent=`${label}\n${data.points.map((p,i)=>`${kind==="initial_pose"?"VỊ TRÍ DỰ KIẾN":"ĐÍCH P"+(i+1)}: X ${fmt(p.x,3)} m · Y ${fmt(p.y,3)} m · Yaw ${fmt(p.yaw_deg,1)}°`).join("\n")}\nKiểm tra tọa độ / map: ${data.valid?"PASS":"FAIL"}\n${data.errors.join("\n")}\n${data.warning || ""}\n${data.planner_checked?'PLANNER PASS · '+fmt(data.length_m,2)+' m; đường màu tím.':'Initial Pose preview, chưa gửi AMCL.'} Chưa gửi NavigateToPose. Phiên ARM hợp lệ được giữ; xác nhận Goal để chạy.`;
    $("confirmPreview").textContent=kind==="initial_pose"?"XÁC NHẬN VỊ TRÍ ROBOT":"XÁC NHẬN HÀNH TRÌNH";
    updateStatus();message(data.valid?"Đã xem trước. Chưa gửi lệnh.":"Vị trí không hợp lệ");
  }
  function validatePreview(p,allowLocked=false) {
    if(!p?.valid || p!==state.preview) throw new Error("Chưa có preview hợp lệ");
    if(performance.now()-p.created>60000 || p.mapKey!==mapKey()) {invalidate();throw new Error("Preview hết hạn/bản đồ thay đổi");}
    if(!allowLocked && !canSessionCommand()) throw new Error(sessionReasons().join('\n'));
    if(p.kind==="initial_pose" && $("mapMode").value!=="initial") throw new Error("Không còn ở chế độ đặt vị trí robot");
    if(p.kind==="goal" && $("mapMode").value==="initial") throw new Error("Đang đặt vị trí robot; không được gửi goal");
    if(p.reference) {const current=freshPose();if(Math.hypot(current.x-p.reference.x,current.y-p.reference.y)>.1 || Math.abs(C.normalizeYaw(current.yaw_deg-p.reference.yaw_deg))>5) throw new Error("Pose đã thay đổi; tính relative preview lại");}
  }
  async function openConfirmation() {
    const p=state.preview;validatePreview(p,true);
    if(p.kind==="initial_pose" && !demo && !state.status.mock && (state.status.mode!=="NAVIGATION" || !state.status.selected_map?.valid || !state.status.map_loaded)) throw new Error("Cần navigation mode và map_server trước initial pose");
    $("confirmationTitle").textContent=p.kind==="initial_pose"?"XÁC NHẬN ĐẶT VỊ TRÍ ROBOT":"XÁC NHẬN ĐÍCH / WAYPOINTS";
    $("confirmationText").textContent=$("previewText").textContent;$("confirmation").showModal();
    await refreshConfirmation();
  }
  async function execute() {
    if(state.executing)return;state.executing=true;$("executeConfirmed").disabled=true;
    const p=state.preview;updateConfirmation();
    try {validatePreview(p);
      if(p.kind==='goal'){
        if(state.status?.control?.command_mux?.active_source!=='NAV2')throw new Error('Goal chưa gửi: chọn NAV2 sau khi STOP/trả WEB; cần receipt NAVIGATION_SUPERVISED.');
        if(canRefreshWebStop(state.status) && !state.status?.control?.nav_continuation_ready)throw new Error('START_PROOF_REQUIRED: phiên ARM/transport chưa đủ điều kiện; chưa gửi Goal.');
      }
      const point=p.points[0],body={...point,preview_id:p.preview_id,confirmed:true};if(p.kind==="goal" && (p.points.length>1 || point.wait_sec))body.waypoints=p.points;
      if(p.kind==="initial_pose") {const id="web-"+(globalThis.crypto?.randomUUID?.() || Date.now().toString(36)+Math.random().toString(36).slice(2));state.initialAttempt={id,t1:performance.now(),httpReturned:null,tfPacket:null,painted:null,navPacket:null};body.client_request_id=id;message("LOCALIZING — đang gửi vị trí; chưa xác nhận AMCL/TF.");}
      // Initial-pose POST already rechecks authoritative localization safety.
      // Only Goal needs the existing cached passive Nav2 readiness script here.
      // Final POST rechecks recent preflight + fresh ACK + authority atomically.
      // Never run another slow preflight AFTER ARM or auto-replay a rejected Goal.
      validatePreview(p);
      const result=await api(p.kind==="initial_pose"?"/api/v1/localization/initial_pose":"/api/v1/nav/goal",body);if(p.kind==="initial_pose")state.initialAttempt.httpReturned=performance.now();message(result.message || "Đã nhận lệnh");event("INFO",demo?"DEMO":"CONTROL",p.label);invalidate();if(p.kind==="initial_pose"){state.initialSelection=null;$("localizationProgress").textContent="Đã gửi /initialpose; chờ AMCL và TF. Chưa xác nhận định vị.";}}
    catch(error) {state.confirmGate={ready:false,reasons:[error.message]};message(error.message);throw error;}
    finally {state.executing=false;updateConfirmation();}
  }
  async function startManual(button,direction,isPressed) {
    if(webNavigationOnly)return; // Web navigation cannot emit manual input.
    await stopManual();if(!isPressed() || !canCommand()) return;
    if(!state.status.control?.command_mux?.available || state.status.control.command_mux.active_source!=="WEB")throw new Error("Chọn WEB và chờ lease/STOP ACK trước khi lái");
    if(state.status.nav_state==="NAVIGATING" || state.status.control?.sequence_count) throw new Error("Hủy Nav/waypoints và chờ hoàn tất trước khi điều khiển tay");
    if(canRefreshWebStop(state.status)){
      await prepareNewStart();return; // Never cache/replay this direction after ACK or ARM.
    }
    const generation=++state.driveGeneration, linear=Math.max(0,Math.min(.20,number("linearSpeed"),state.status?.control?.command_mux?.command_limits?.linear_m_s ?? 0)),angular=Math.max(0,Math.min(.15,number("angularSpeed")));
    const command={linear:direction==="forward"?linear:direction==="back"?-Math.min(state.status?.control?.command_mux?.command_limits?.reverse_m_s ?? .03,linear):0,angular:direction==="left"?Math.min(angular,state.status?.control?.command_mux?.command_limits?.angular_rad_s ?? 0):direction==="right"?-Math.min(angular,state.status?.control?.command_mux?.command_limits?.angular_rad_s ?? 0):0,ttl_ms:350};
    state.driveButton=button;button.classList.add("holding");$("deadmanState").textContent="ACTIVE";
    async function heartbeat() {
      if(generation!==state.driveGeneration || !canCommand()) {stopManual();return;}
      const request=api("/api/v1/teleop",boundManual(command));state.driveRequest=request;
      try {await request;} catch(error) {if(generation===state.driveGeneration){message(error.message);stopManual();}return;}
      finally {if(state.driveRequest===request)state.driveRequest=null;}
      if(generation===state.driveGeneration) state.driveTimer=setTimeout(heartbeat,100);
    }
    heartbeat();
  }
  async function stopManual(force=false) {
    if(force){state.armAcknowledged=false;state.confirmGate=null;}
    const active=state.driveButton || state.driveTimer || state.driveRequest;
    ++state.driveGeneration;clearTimeout(state.driveTimer);state.driveTimer=null;state.driveButton?.classList.remove("holding");state.driveButton=null;$("deadmanState").textContent="RELEASED";
    if(!active && !force) return;
    const inFlight=state.driveRequest;
    // Send STOP immediately, then again after the last heartbeat settles: no late refresh can restart.
    const endpoint=force?"/api/v1/stop":"/api/v1/teleop",zero=force?{}:{linear:0,angular:0};
    api(endpoint,force?zero:boundManual(zero)).catch(error=>message(error.message));
    if(inFlight) {try {await inFlight;} catch (_) {} }
    try {await api("/api/v1/teleop",boundManual({linear:0,angular:0}));message(force?"Đã yêu cầu STOP; chờ xác nhận lifecycle/RPM.":"Đã thả điều khiển tay.");} catch(error) {message("Mất kết nối: chưa xác nhận dừng. "+error.message);}
  }
  function run(fn) {return async (...args)=>{try {await fn(...args);} catch(error) {message(error.message);event("WARN","UI",error.message);}};}
  function renderLocations() {const select=$("savedLocations");select.replaceChildren();saved.forEach((p,i)=>{const option=document.createElement("option");option.value=i;option.textContent=p.name;select.append(option);});}
  function persistLocations() {try {localStorage.setItem("tote.locations.v1",JSON.stringify(saved));} catch (_) {message("Không lưu được vào browser storage");}renderLocations();}
  function renderWaypoints() {const list=$("waypointList");list.replaceChildren();state.waypoints.forEach((p,i)=>{const li=document.createElement("li");li.textContent=`P${i+1}: ${fmt(p.x)}, ${fmt(p.y)}, ${fmt(p.yaw_deg,1)}° · ${p.wait_sec}s`;for(const [text,action] of [["LÊN",()=>{if(i>0)[state.waypoints[i-1],state.waypoints[i]]=[state.waypoints[i],state.waypoints[i-1]];}],["XUỐNG",()=>{if(i<state.waypoints.length-1)[state.waypoints[i+1],state.waypoints[i]]=[state.waypoints[i],state.waypoints[i+1]];}],["XÓA",()=>state.waypoints.splice(i,1)]]){const b=document.createElement("button");b.textContent=text;b.onclick=()=>{action();invalidate();renderWaypoints();};li.append(b);}list.append(li);});}
  function renderEvents() {const parent=$("eventLog");parent.replaceChildren();const filter=state.eventFilter;for(const item of state.events.slice(-200).reverse()) {if(filter!=="ALL"&&item.level!==filter&&item.source!==filter)continue;const p=document.createElement("p");p.textContent=`${new Date(item.timestamp*1000).toLocaleTimeString("vi-VN")} ${item.level} ${item.source} ${item.message}`;parent.append(p);}}
  function relative(dx,dy,dyaw,label) {const target=C.relativeTarget(freshPose(),dx,dy,dyaw);switchMode("goal");setFields(target);return preview([target],"goal",label,true);}
  $("previewGoal").onclick=run(()=>{if($("mapMode").value==="initial")throw new Error("Đang đặt vị trí robot; không chọn đích");return preview([pointFromFields()]);});
  $("previewInitial").onclick=()=>{switchMode("initial");canvas.scrollIntoView({block:"center"});message("Chọn vị trí thật và hướng đầu xe trên bản đồ. Chưa gửi /initialpose.");};
  $("reviewInitial").onclick=run(async()=>{if($("mapMode").value!=="initial" || !state.initialSelection)throw new Error("Chưa chọn vị trí robot");if(!initialReady())throw new Error(!state.token?"Mở phiên PIN trong CÀI ĐẶT trước khi xác nhận vị trí.":(state.status?.localization_readiness?.reasons || ["Chưa sẵn sàng định vị"]).join("; "));await preview([initialFromFields()],"initial_pose","ĐẶT VỊ TRÍ ROBOT");if(state.preview?.valid && state.preview.kind==="initial_pose" && $("mapMode").value==="initial")await openConfirmation();});
  $("previewMeters").onclick=run(()=>{const distance=number("meters");if(distance<0)throw new Error("Khoảng đi tới không được âm");return relative(distance,0,0,"Đi tới theo mét");});
  $("previewBackMeters").onclick=run(()=>{const distance=number("backMeters");if(distance<0)throw new Error("Khoảng lùi không được âm");return relative(-distance,0,0,"Lùi theo mét; Nav2 quyết định quỹ đạo phù hợp");});
  $("previewRelative").onclick=run(()=>relative(number("deltaX"),number("deltaY"),number("deltaYaw"),"Relative robot frame"));
  document.querySelectorAll("[data-steps]").forEach(b=>b.onclick=run(()=>{const step=number("stepSize");if(step<=0 || step>10) throw new Error("1 bước phải trong (0,10] m");return relative(Number(b.dataset.steps)*step,0,0,`${b.dataset.steps} bước AGV`);}));
  document.querySelectorAll("[data-rotate]").forEach(b=>b.onclick=run(()=>relative(0,0,Number(b.dataset.rotate),`Quay ${b.dataset.rotate}°`)));
  $("absoluteYaw").onclick=run(()=>{const p=freshPose();return preview([{x:p.x,y:p.y,yaw_deg:number("goalYaw"),wait_sec:0}],"goal","Yaw tuyệt đối",true);});
  document.querySelectorAll("[data-absolute-yaw]").forEach(b=>b.onclick=run(()=>{const p=freshPose(),yaw=Number(b.dataset.absoluteYaw);$("goalYaw").value=String(yaw);return preview([{x:p.x,y:p.y,yaw_deg:yaw,wait_sec:0}],"goal",`Yaw map ${yaw}°`,true);}));
  $("saveLocation").onclick=run(()=>{const name=$("locationName").value.trim();if(!name) throw new Error("Cần tên vị trí");const point={...pointFromFields(),name,mapKey:mapKey()},i=saved.findIndex(p=>p.name===name);if(i>=0)saved[i]=point;else {if(saved.length>=50)throw new Error("Tối đa 50 vị trí");saved.push(point);}persistLocations();message("Đã lưu trên browser này");});
  $("loadLocation").onclick=run(()=>{const p=saved[Number($("savedLocations").value)];if(!p)throw new Error("Chưa lưu vị trí");if(p.mapKey!==mapKey()) throw new Error("Vị trí thuộc bản đồ khác; không dùng đích cũ");setFields(p);return preview([{x:p.x,y:p.y,yaw_deg:p.yaw_deg,wait_sec:0}],"goal",p.name);});
  $("deleteLocation").onclick=()=>{saved.splice(Number($("savedLocations").value),1);persistLocations();};
  $("addWaypoint").onclick=run(()=>{if(state.waypoints.length>=50)throw new Error("Tối đa 50 waypoints");const wait=number("waypointWait");if(wait<0 || wait>3600)throw new Error("Thời gian chờ 0–3600 s");state.waypoints.push({...pointFromFields(),wait_sec:wait});invalidate();renderWaypoints();});
  $("previewWaypoints").onclick=run(()=>{if(!state.waypoints.length) throw new Error("Chưa có waypoints");return preview(state.waypoints,"goal","Chuỗi waypoints");});
  $("clearWaypoints").onclick=()=>{state.waypoints=[];invalidate();renderWaypoints();};
  $("saveWaypoints").onclick=()=>{try{localStorage.setItem("tote.waypoints.v1",JSON.stringify({mapKey:mapKey(),points:state.waypoints}));message("Đã lưu danh sách waypoints trên browser này");}catch(_){message("Không lưu được waypoints");}};
  $("loadWaypoints").onclick=()=>{try{const value=JSON.parse(localStorage.getItem("tote.waypoints.v1")||"null");if(!value||value.mapKey!==mapKey()||!Array.isArray(value.points))throw new Error("Không có danh sách phù hợp map hiện tại");state.waypoints=value.points.slice(0,50);invalidate();renderWaypoints();message("Đã nạp danh sách waypoints");}catch(error){message(error.message);}};
  async function selectCommandSource(source) {
    await stopManual(false);
    // Read authoritative ownership; local webClaimed can lag a disconnect/release.
    let gate=await api('/api/v1/control/state'),epoch=gate.command_epoch;
    if(gate.web_authority?.owned && gate.web_authority.phase!=='NONE'){
      if(gate.web_authority.ready && gate.web_authority.source===source){
        state.armAcknowledged=Boolean(gate.arm_owned && gate.armed && gate.web_authority.armed);
        webClaimed=true;webClaimedSource=source;message(`${source} đã SELECTED; chưa gửi lệnh mới.`);return;
      }
      state.armAcknowledged=false;
      const connection=state.status?.control?.connection_id;
      await api('/api/v1/control/web_authority',{action:'release',connection_id:connection,command_epoch:epoch});
      let released=false;
      for(let n=0;n<40;n++){
        gate=await api('/api/v1/control/state');
        if(gate.web_authority?.phase==='NONE'){released=true;epoch=gate.command_epoch;break;}
        await new Promise(resolve=>setTimeout(resolve,100));
      }
      if(!released)throw new Error('Chưa xác nhận STOP/ACK/revoke/trả owner cũ; không chọn nguồn mới.');
      webClaimed=false;
    }else if(gate.web_authority?.phase && gate.web_authority.phase!=='NONE'){
      throw new Error('Client khác đang giữ/trả quyền; không cướp nguồn.');
    }
    state.armAcknowledged=false;state.status.control.command_epoch=epoch;
    if(source==='WEB'){await acquireWeb();return;}
    try{
      await api('/api/v1/control/source',{source:source || null,command_epoch:epoch,navigation_client:$('navigationClient').value});
      if(source==='NAV2'){webClaimed=true;webClaimedSource='NAV2';message('NAV2: chờ STOP/ACK, xác minh receipt NAVIGATION_SUPERVISED và SELECTED; operator ARM riêng.');}
      else message('Đã yêu cầu chọn nguồn; chưa ARM.');
    }catch(error){
      if(source==='NAV2' && error.code==='NAVIGATION_REVIEW_REQUIRED'){
        $('navigationAcceptance').open=true;
        $('navigationAuthorityReason').textContent='NAV2 chưa có receipt đúng phiên/map. Hoàn tất evidence và ký review bên dưới; không dùng receipt WEB/KEYBOARD.';
        await loadNavigationContext();
      }
      throw error;
    }
  }
  $('selectCommandSource').onclick=run(()=>selectCommandSource('NAV2'));
  $('manualMode').hidden=true;$('manualMode').onclick=null;
  $('navigationMode').onclick=run(()=>{$('commandSource').value='NAV2';return selectCommandSource('NAV2');});
  $('releaseAuthority').onclick=run(async()=>{
    const gate=await api('/api/v1/control/state');webClaimed=Boolean(gate.web_authority?.owned);
    await releaseWeb();
  });
  let navigationReviewContext=null,navigationReviewPending=false;
  const navigationCheckLabels={
    odometry_validated:'Quãng đường/yaw đo độc lập đã đối chiếu odom/TF; ghi số đo và sai số (tham khảo 1 m/5 cm, 90°/5°).',
    stop_under_load_verified:'STOP chức năng ở 0,10 m/s: operator xác nhận dừng khi thao tác STOP, có video gốc và telemetry đối chiếu; đã đọc giới hạn bằng chứng. Không yêu cầu số đo phanh định lượng (chính sách 24/10).',
    physical_cutoff_verified:'Cutoff vật lý độc lập đã được operator xác minh hoạt động.',
    costmap_obstacle_verified:'Vật cản thật có trong scan/costmap đúng frame; hành vi dừng đã được nghiệm thu.',
    map_environment_verified:'Map hiện tại khớp môi trường và pose/hướng thực.',
    supervised_navigation_trial:'Operator sẵn sàng giám sát Goal ngắn, tiếp cận STOP/cutoff; không khai Goal đã thành công.'};
  for(const [key,label] of Object.entries(navigationCheckLabels)){
    const box=document.createElement('section'),line=document.createElement('label'),check=document.createElement('input');
    check.type='checkbox';check.id='navCheck_'+key;line.append(check,document.createTextNode(label));
    const path=document.createElement('input'),sha=document.createElement('input');
    path.id='navPath_'+key;path.placeholder='Đường dẫn evidence có thật trên Pi';path.setAttribute('aria-label','Evidence '+key);
    sha.id='navSha_'+key;sha.placeholder='SHA256 evidence';sha.maxLength=64;sha.setAttribute('aria-label','SHA256 '+key);
    box.append(line,path,sha);$('navigationChecks').append(box);
  }
  let evidenceRequest=0,evidenceRevision='',evidenceMap=null;
  const evidenceFilled=new Map();
  async function loadNavigationEvidence(){
    const request=++evidenceRequest;
    const response=await fetch('/api/v1/navigation/evidence',{cache:'no-store'});
    if(!response.ok)throw new Error('Không tải được registry evidence');
    const data=await response.json();if(request!==evidenceRequest)return;
    const mapChanged=evidenceMap!==null && evidenceMap!==data.map_sha256;
    for(const key of Object.keys(navigationCheckLabels)){
      const record=data.entries[key],path=$('navPath_'+key),sha=$('navSha_'+key),check=$('navCheck_'+key);
      const old=evidenceFilled.get(key);
      const untouched=old && path.value===old.path && sha.value===old.sha256;
      const replaceMap=mapChanged && key==='map_environment_verified';
      if(replaceMap || (!path.value.trim() && !sha.value.trim()) || untouched){
        if(path.value!==record.path || sha.value!==record.sha256 || replaceMap)check.checked=false;
        path.value=record.path;sha.value=record.sha256;
        evidenceFilled.set(key,{path:record.path,sha256:record.sha256,status:record.status});
      }
      if(record.status!=='VALID')check.checked=false;
      let hint=$('navEvidenceStatus_'+key);
      if(!hint){hint=document.createElement('p');hint.id='navEvidenceStatus_'+key;path.parentElement.append(hint);}
      hint.textContent=record.status+' · '+(record.missing_required_facts||[]).join(' ')+' '+(record.meaning||'');
    }
    if(mapChanged){navigationReviewContext=null;$('navigationApprovalConfirmed').checked=false;}
    evidenceMap=data.map_sha256;evidenceRevision=data.revision;
    return data;
  }
  async function loadNavigationContext(){
    await loadNavigationEvidence();
    const existing=await api('/api/v1/control/state');
    if(existing.web_authority?.phase && existing.web_authority.phase!=='NONE'){
      navigationReviewContext=null;
      const a=existing.web_authority;
      $('navigationAuthorityReason').textContent=a.owned && a.source==='NAV2'
        ? (a.ready?'NAV2 đã SELECTED; tiếp tục chọn Goal, không ký review lại.':'NAV2 đang '+a.phase+'; chờ STOP/ACK và SELECTED, không ký review lại.')
        : 'Owner khác hoặc đang trả quyền: '+a.phase+'. Chờ trả quyền hoàn tất.';
      return {existing_authority:a};
    }
    const current=await api('/api/v1/navigation/review');
    navigationReviewContext=current;
    if(current.map_sha256!==evidenceMap){await loadNavigationEvidence();throw new Error('Map vừa đổi; lấy context mới trước khi ký.');}
    $('navigationAuthorityReason').textContent=current.review_idle?.ready===false
      ? 'Chưa thể ký review: '+current.review_idle.reasons.join(', ')
      : 'Evidence đã tải từ Pi; sẵn sàng operator review khi đủ sáu mục. Chưa có lease/ARM/Goal.';
    return current;
  }
  $('navigationAcceptance').addEventListener('toggle',()=>{if($('navigationAcceptance').open)loadNavigationEvidence().catch(error=>message(error.message));});
  loadNavigationEvidence().catch(error=>message(error.message));
  setInterval(()=>loadNavigationEvidence().catch(()=>{}),10000);
  $('navigationContext').onclick=run(loadNavigationContext);
  async function issueNavigationReview(){
    if(navigationReviewPending)return;
    navigationReviewPending=true;$('navigationIssue').disabled=true;
    try{
      const existing=await api('/api/v1/control/state');
      const a=existing.web_authority;
      if(a?.phase && a.phase!=='NONE'){
        if(a.owned && a.source==='NAV2'){
          message(a.ready?'NAV2 đã SELECTED; chọn Goal, không ký lại.':'NAV2 đang '+a.phase+'; chờ state machine hoàn tất.');
          if(a.ready)switchMode('goal');
          return;
        }
        throw new Error('Nguồn đang được giữ/trả: '+a.phase+'. Chờ owner trả quyền; không ký chồng.');
      }
      if(!$('navigationApprovalConfirmed').checked)throw new Error('Chưa có xác nhận ký review trực tiếp của operator.');
      // One explicit action uses a fresh PIN-bound context, not a cached receipt.
      const c=await loadNavigationContext();
      if(c.existing_authority)throw new Error('Quyền nguồn vừa thay đổi; chờ telemetry, không ký chồng.');
      if(c.review_idle?.ready===false)throw new Error('Review chưa rảnh: '+c.review_idle.reasons.join(', '));
      const checks={},evidence_files={};
      for(const key of Object.keys(navigationCheckLabels)){
        checks[key]=$('navCheck_'+key).checked;
        if(evidenceFilled.get(key)?.status!=='VALID')throw new Error('Evidence còn PARTIAL/MISSING: '+key);
        evidence_files[key]={path:$('navPath_'+key).value.trim(),sha256:$('navSha_'+key).value.trim()};
        if(!checks[key] || !evidence_files[key].path || !/^[a-f0-9]{64}$/.test(evidence_files[key].sha256))throw new Error('Evidence còn PENDING: '+key);
      }
      const result=await api('/api/v1/navigation/review',{command_epoch:state.status.control.command_epoch,
        operator_confirmed:true,context:{context:c.context,navigation_session_id:c.navigation_session_id,client_sha256:c.client_sha256,map_sha256:c.map_sha256},
        review:{operator:$('navigationOperator').value.trim(),ttl_sec:number('navigationTtl'),command_profile:'NAV2_EXISTING_V1',acceptance_policy:'NAV2_010_FUNCTIONAL_STOP_20261024',checks,evidence_files}});
      $('navigationAuthorityReason').textContent=result.message;message(result.message);
      $('navigationApprovalConfirmed').checked=false;
      // This button explicitly requests receipt + source admission only, never ARM/Goal.
      await selectCommandSource('NAV2');
      switchMode('goal'); // Source intent is navigation, never a new initial pose.
    }finally{navigationReviewPending=false;$('navigationIssue').disabled=false;}
  }
  $('navigationIssue').onclick=run(issueNavigationReview);
  $("pauseSequence").onclick=run(()=>api("/api/v1/control/sequence/pause",{}));$("resumeSequence").onclick=run(()=>{if(!canSessionCommand() || (!state.status?.mock && (!state.armAcknowledged || !state.status?.control?.arm_owned)))throw new Error("Cần phiên PIN và ARM; TIẾP TỤC không mở khóa STOP");return api("/api/v1/control/sequence/resume",{});});
  $("cancelGoal").onclick=run(async()=>{invalidate();const result=await api("/api/v1/nav/cancel",{});message(result.message || "Đã yêu cầu hủy; chờ Action xác nhận, chưa khẳng định xe đã dừng.");});
  $("confirmPreview").onclick=run(openConfirmation);$("executeConfirmed").onclick=run(execute);$("dismissConfirmation").onclick=()=>$("confirmation").close();
  $("emergency").onclick=()=>{invalidate();stopManual(true);event("WARN","SAFETY","DỪNG KHẨN");};$("manualStop").onclick=()=>stopManual(true);
  $("dialogStop").onclick=()=>$("emergency").click();
  if(!webNavigationOnly)for(const b of document.querySelectorAll("[data-drive]")) {
    let pressed=false;
    b.addEventListener("pointerdown",e=>{if(e.button!==0 || document.hidden)return;e.preventDefault();pressed=true;run(()=>startManual(b,b.dataset.drive,()=>pressed))();});
    for(const type of ["pointerup","pointerleave","pointercancel","lostpointercapture"]) b.addEventListener(type,()=>{if(!pressed)return;pressed=false;if(!state.driveButton || state.driveButton===b)stopManual();});
    b.addEventListener("contextmenu",e=>e.preventDefault());
  }
  document.addEventListener("visibilitychange",()=>{if(document.hidden)pauseForFocusLoss().catch(error=>message(error.message));});window.addEventListener("blur",()=>{pauseForFocusLoss().catch(error=>message(error.message));});window.addEventListener("pagehide",()=>{if(webClaimed && state.token)fetch("/api/v1/control/web_authority",{method:"POST",keepalive:true,headers:{"Content-Type":"application/json","X-AGV-Token":state.token},body:JSON.stringify({action:"release",connection_id:state.status?.control?.connection_id,command_epoch:state.status?.control?.command_epoch || 0})}).catch(()=>{});const active=state.driveButton||state.driveTimer||state.driveRequest;stopManual();if(!demo&&active)fetch("/api/v1/stop",{method:"POST",keepalive:true}).catch(()=>{});});
  document.querySelectorAll("input[type=number]").forEach(i=>i.addEventListener("input",()=>{invalidate();if(['goalX','goalY','goalYaw'].includes(i.id) && $("mapMode").value!=="initial"){try{state.selectedTarget=pointFromFields();}catch(_){state.selectedTarget=null;}}if(['initialX','initialY','initialYaw'].includes(i.id) && $("mapMode").value==="initial"){try{state.initialSelection=initialFromFields();$("reviewInitial").disabled=false;}catch(_){state.initialSelection=null;$("reviewInitial").disabled=true;}}}));
  $("mapMode").onchange=()=>switchMode($("mapMode").value);
  canvas.addEventListener("pointerdown",e=>{
    if(e.button!==0)return;canvas.setPointerCapture(e.pointerId);state.touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(state.touches.size===2){const [a,b]=[...state.touches.values()];state.pinch={distance:Math.hypot(a.x-b.x,a.y-b.y),x:(a.x+b.x)/2,y:(a.y+b.y)/2};state.pointer=null;return;}
    const mode=$("mapMode").value,p=screenToMap(e.clientX,e.clientY);
    const orientationOnly=mode==="initial"&&state.initStage===1&&state.initialSelection;
    const anchor=orientationOnly?{...state.initialSelection}:p;
    const yaw=displayStatus()?.pose?.available?displayStatus().pose.yaw_deg:number(mode==="initial"?"initialYaw":"goalYaw");
    state.pointer={id:e.pointerId,x:e.clientX,y:e.clientY,ox:state.ox,oy:state.oy,moved:false,mode,anchor,yaw,orientationOnly};
    if(anchor && !state.mapNeedsReload && ["initial","goal"].includes(mode)) {
      state.followRobot=false;$("centerRobot").textContent="THEO ROBOT: TẮT";$("centerRobot").setAttribute("aria-pressed","false");
      const selected={...anchor,yaw_deg:orientationOnly?C.headingFromMapPoints(anchor,p,anchor.yaw_deg):yaw};
      if(mode==="initial")setInitial(selected);else setFields(selected);
    }
  });
  canvas.addEventListener("pointermove",e=>{
    const p=screenToMap(e.clientX,e.clientY);if(p)$("cursor").textContent=`X ${fmt(p.x,3)} m · Y ${fmt(p.y,3)} m`;
    if(state.touches.has(e.pointerId))state.touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(state.pinch && state.touches.size===2){const [a,b]=[...state.touches.values()],distance=Math.hypot(a.x-b.x,a.y-b.y),x=(a.x+b.x)/2,y=(a.y+b.y)/2,r=canvas.getBoundingClientRect();if(state.pinch.distance>0)zoom(distance/state.pinch.distance,state.pinch.x-r.left,state.pinch.y-r.top);state.ox+=x-state.pinch.x;state.oy+=y-state.pinch.y;state.pinch={distance,x,y};state.followRobot=false;return;}
    const pointer=state.pointer;if(!pointer || pointer.id!==e.pointerId)return;const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y;if(Math.hypot(dx,dy)>7)pointer.moved=true;
    if(pointer.moved && $("mapMode").value==="pan"){state.ox=pointer.ox+dx;state.oy=pointer.oy+dy;state.fitted=false;state.followRobot=false;}
    if(pointer.moved && pointer.anchor && p && pointer.mode===$("mapMode").value && ["initial","goal"].includes(pointer.mode)) {
      const selected={...pointer.anchor,yaw_deg:C.headingFromMapPoints(pointer.anchor,p,pointer.yaw)};
      if(pointer.mode==="initial")setInitial(selected);else setFields(selected);
    }
  });
  canvas.addEventListener("pointerup",run(e=>{
    state.touches.delete(e.pointerId);if(state.pinch){if(!state.touches.size)state.pinch=null;state.pointer=null;return;}
    const pointer=state.pointer;state.pointer=null;const mode=$("mapMode").value;
    if(!pointer || pointer.id!==e.pointerId || mode==="pan" || state.mapNeedsReload)return;
    const end=screenToMap(e.clientX,e.clientY),start=pointer.anchor;if(!start||!end||pointer.mode!==mode)return;
    if(mode==="measure"){if(!state.measureStart||state.measureEnd){state.measureStart=start;state.measureEnd=null;}else{state.measureEnd=end;$("measureResult").textContent=`ĐO ${fmt(Math.hypot(end.x-state.measureStart.x,end.y-state.measureStart.y),3)} m`;}return;}
    const yaw=pointer.moved||pointer.orientationOnly?C.headingFromMapPoints(start,end,pointer.yaw):pointer.yaw;
    if(mode==='mission'){if(!missionUI)throw new Error('Mission chưa được bật');missionUI.add({...start,yaw_deg:yaw});return;}
    if(mode==="initial")setInitial({...start,yaw_deg:yaw});else setFields({...start,yaw_deg:yaw});
    state.initStage=mode==="initial"&&!pointer.moved&&!pointer.orientationOnly?1:0;
    message(mode==="initial"?"Đã chọn vị trí ban đầu; xem trước và xác nhận riêng.":"Đã chọn đích; kéo chỉ đặt hướng, không thay đổi quãng đường. Chưa gửi lệnh.");
  }));
  canvas.addEventListener("pointercancel",e=>{state.touches.delete(e.pointerId);state.pinch=null;state.pointer=null;});canvas.addEventListener("lostpointercapture",e=>{state.touches.delete(e.pointerId);state.pointer=null;if(!state.touches.size)state.pinch=null;});
  canvas.addEventListener("wheel",e=>{e.preventDefault();const r=canvas.getBoundingClientRect();zoom(e.deltaY<0?1.15:.87,e.clientX-r.left,e.clientY-r.top);},{passive:false});
  $("zoomIn").onclick=()=>zoom(1.25);$("zoomOut").onclick=()=>zoom(.8);$("fitMap").onclick=()=>{state.followRobot=false;$("centerRobot").textContent="THEO ROBOT: TẮT";$("centerRobot").setAttribute("aria-pressed","false");fit();};$("centerRobot").onclick=run(()=>{const p=freshPose();state.followRobot=!state.followRobot;$("centerRobot").textContent=`THEO ROBOT: ${state.followRobot?"BẬT":"TẮT"}`;$("centerRobot").setAttribute("aria-pressed",String(state.followRobot));if(state.followRobot){const scale=44*state.meta.resolution/.26;if(state.scale<scale)zoom(scale/state.scale);}centerOnRobot(p);});
  $("toggleGrid").onclick=()=>{layers.grid=!layers.grid;$("toggleGrid").textContent=`LƯỚI: ${layers.grid?"BẬT":"TẮT"}`;$("toggleGrid").setAttribute("aria-pressed",String(layers.grid));};
  function syncLayerControls() {
    document.querySelectorAll('[data-layer-check]').forEach(input=>input.checked=layers[input.dataset.layerCheck]);
    document.querySelectorAll('[data-layer-button]').forEach(button=>{const key=button.dataset.layerButton,keys=key==='paths'?['global_path','local_path']:key==='costmaps'?['global_costmap','local_costmap']:[key],enabled=keys.every(name=>layers[name]);button.textContent=`${key==='scan'?'LASER':key==='paths'?'PATH':'COSTMAP'}: ${enabled?'BẬT':'TẮT'}`;button.setAttribute('aria-pressed',String(enabled));});
  }
  document.querySelectorAll("[data-layer-button]").forEach(button=>button.onclick=()=>{const key=button.dataset.layerButton,keys=key==="paths"?["global_path","local_path"]:key==="costmaps"?["global_costmap","local_costmap"]:[key],enabled=!keys.every(name=>layers[name]);keys.forEach(name=>layers[name]=enabled);syncLayerControls();});
  for(const [key,label] of Object.entries(layerNames)) {const wrapper=document.createElement("label"),checkbox=document.createElement("input");checkbox.type="checkbox";checkbox.dataset.layerCheck=key;checkbox.checked=layers[key];checkbox.onchange=()=>{layers[key]=checkbox.checked;syncLayerControls();};wrapper.append(checkbox,document.createTextNode(label));$("layers").append(wrapper);}
  document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{if(webClaimedSource!=='NAV2' && b.dataset.tab!=="controls")releaseWeb().catch(error=>message(error.message));document.querySelectorAll("[data-tab]").forEach(t=>t.setAttribute("aria-selected",String(t===b)));document.querySelectorAll(".tab-panel").forEach(p=>p.hidden=p.id!==b.dataset.tab);if(b.dataset.tab==="map")$("mapCanvas").scrollIntoView({block:"center"});});
  $("mapTabToGoal").onclick=()=>{$("mapMode").value="goal";$("mapMode").onchange();document.querySelector("[data-tab=controls]").click();};
  resetWebSpeedRequest();
  $('linearSpeed').addEventListener('input',event=>{webSpeed020Requested=event.isTrusted && number('linearSpeed')>.10;});
  window.addEventListener('pageshow',event=>{if(event.persisted)resetWebSpeedRequest();});
  document.querySelectorAll("[data-preset]").forEach(button=>button.onclick=()=>{const slow=button.dataset.preset==="slow";webSpeed020Requested=false;$("linearSpeed").value=slow?"0.05":"0.10";$("angularSpeed").value=slow?"0.10":"0.15";message(`Preset ${slow?"CHẬM":"BÌNH THƯỜNG"}; chưa gửi lệnh`);});
  $("stepSize").addEventListener("input",()=>{$("stepDistance").textContent=`DỰ KIẾN ${fmt(Number($("stepSize").value),2)} m`;});
  $("operatorView").onclick=()=>setDensity("operator");$("engineeringView").onclick=()=>setDensity("engineering");
  function setDensity(value){document.body.dataset.density=value;$("operatorView").setAttribute("aria-pressed",String(value==="operator"));$("engineeringView").setAttribute("aria-pressed",String(value==="engineering"));try{localStorage.setItem("tote.density",value);}catch(_){} }
  $("darkTheme").onclick=()=>setTheme("dark");$("lightTheme").onclick=()=>setTheme("light");
  function setTheme(value){document.body.dataset.theme=value;$("darkTheme").setAttribute("aria-pressed",String(value==="dark"));$("lightTheme").setAttribute("aria-pressed",String(value==="light"));try{localStorage.setItem("tote.theme",value);}catch(_){} }
  $("fullscreen").onclick=async()=>{try{if(!document.fullscreenElement){await document.documentElement.requestFullscreen?.();document.body.classList.add("map-fullscreen");$("fullscreen").textContent="THOÁT TOÀN MÀN HÌNH";}else await document.exitFullscreen?.();}catch(error){message(error.message);}};
  document.addEventListener("fullscreenchange",()=>{if(!document.fullscreenElement){document.body.classList.remove("map-fullscreen");$("fullscreen").textContent="TOÀN MÀN HÌNH";}resize();});
  document.querySelectorAll("[data-event-filter]").forEach(button=>button.onclick=()=>{state.eventFilter=button.dataset.eventFilter;document.querySelectorAll("[data-event-filter]").forEach(value=>value.setAttribute("aria-pressed",String(value===button)));renderEvents();});
  $("clearEvents").onclick=()=>{state.events=[];renderEvents();};
  $("checkReadiness").onclick=run(async()=>{$("readiness").textContent="Đang kiểm tra read-only...";const data=await api("/api/v1/nav/readiness");$("readiness").textContent=`${data.ready?"READY":"NOT READY"}\n${data.gate}\n${data.reasons.join("\n")}`;});
  $('navigationClient').onchange=run(changeNavigationClient);
  $('relocateRobot').onclick=run(beginRelocation);
  $('armControl').onclick=run(()=>armControl());$('dialogArm').onclick=run(()=>armControl(true));
  $("login").onclick=run(async()=>{if(demo){message("DEMO DATA: không cần PIN");return;}const data=await api("/api/v1/control/session",{pin:$("pin").value});$("pin").value="";state.armAcknowledged=false;state.token=data.token;const old=state.ws;state.ws=null;old?.close();state.lastWS=null;connect();message("Đã mở phiên PIN: chọn nguồn không cần ARM; chuyển động vẫn cần nghiệm thu/ARM riêng");updateStatus();});
  $("logout").onclick=run(async()=>{await releaseWeb();await stopManual();if(!demo)await api("/api/v1/control/session/logout",{});state.armAcknowledged=false;state.token=null;$("pin").value="";invalidate();updateStatus();});
  $("demoPlay").onclick=()=>{demoState.running=true;demoState.lastTick=performance.now();demoTick();event("INFO","DEMO","Mô phỏng bắt đầu theo yêu cầu người dùng");};
  $("demoPause").onclick=()=>{demoState.running=false;demoTick();event("INFO","DEMO","Mô phỏng tạm dừng; pose giữ nguyên");};
  $("demoReset").onclick=()=>{resetDemo();event("INFO","DEMO","Đã đặt lại trạng thái demo xác định");};
  const pressedKeys=new Map(), keyDirections={w:"forward",arrowup:"forward",s:"back",arrowdown:"back",a:"left",d:"right"};
  function typingTarget(target){return target instanceof HTMLInputElement||target instanceof HTMLSelectElement||target instanceof HTMLTextAreaElement||target?.isContentEditable;}
  document.addEventListener("keydown",eventValue=>{if(typingTarget(eventValue.target))return;const key=eventValue.key.toLowerCase();if(key===" "){eventValue.preventDefault();invalidate();stopManual(true);return;}if(webNavigationOnly)return;const direction=keyDirections[key];if(!direction||pressedKeys.has(key))return;eventValue.preventDefault();const button=document.querySelector(`[data-drive=${direction}]`);pressedKeys.set(key,true);run(()=>startManual(button,direction,()=>pressedKeys.has(key)))();});
  document.addEventListener("keyup",eventValue=>{const key=eventValue.key.toLowerCase();if(pressedKeys.delete(key))stopManual();});
  window.addEventListener("blur",()=>pressedKeys.clear());
  try{setDensity(localStorage.getItem("tote.density")==="engineering"?"engineering":"operator");setTheme(localStorage.getItem("tote.theme")==="dark"?"dark":"light");}catch(_){setDensity("operator");setTheme("light");}
  // Retain hidden legacy DOM IDs; manual driving is provided by MIT/Pi.
  const manualCard=document.querySelector('.manual-card'),manualDetails=document.createElement('details'),manualSummary=document.createElement('summary');
  manualSummary.textContent='ĐIỀU KHIỂN TAY — DEADMAN';manualDetails.className='manual-disclosure';manualDetails.hidden=true;manualCard.hidden=true;manualCard.before(manualDetails);manualDetails.append(manualSummary,manualCard);
  const operatorLayers=$("operatorLayers");
  document.querySelector('.target-card').after(document.querySelector('.preview-panel'));
  const manager=document.querySelector('.map-management'),managerFold=document.createElement('details'),managerTitle=document.createElement('summary');
  managerFold.className='panel manager-fold';managerTitle.textContent='BẢN ĐỒ ĐANG DÙNG';manager.before(managerFold);manager.classList.remove('panel');managerFold.append(managerTitle,manager);
  for(const [key,label] of Object.entries(layerNames)) {const wrapper=document.createElement("label"),input=document.createElement("input");input.type="checkbox";input.dataset.layerCheck=key;input.checked=layers[key];input.onchange=()=>{layers[key]=input.checked;syncLayerControls();};wrapper.append(input,document.createTextNode(label));operatorLayers.append(wrapper);}
  let libraryMaps=[];
  function librarySelection(){return libraryMaps.find(m=>m.id===$("mapLibrary").value);}
  function showLibrarySelection(){const m=librarySelection();$("libraryMetadata").textContent=m?`${m.name} · ${m.width} × ${m.height} · ${m.resolution} m/cell\n${m.selected?"ĐƯỢC CHỌN CHO NAV2":"CHƯA CHỌN"} · ${new Date(m.mtime*1000).toLocaleString("vi-VN")}`:"Chưa có map hợp lệ";$("libraryPreview").hidden=!m;if(m)$("libraryPreview").src=`/api/v1/maps/preview?id=${encodeURIComponent(m.id)}`;}
  async function refreshLibrary(){const data=await api("/api/v1/maps");libraryMaps=data.maps;const select=$("mapLibrary");select.replaceChildren();for(const m of libraryMaps){const option=document.createElement("option");option.value=m.id;option.textContent=m.name+(m.selected?" — ĐANG CHỌN":"");option.selected=m.selected;select.append(option);}managerTitle.textContent=libraryMaps.some(m=>m.selected)?'MAP: '+libraryMaps.find(m=>m.selected).name:'BẢN ĐỒ — CHƯA CHỌN';showLibrarySelection();}
  $("mapLibrary").onchange=showLibrarySelection;$("refreshLibrary").onclick=run(refreshLibrary);
  $("loadManagedMap").onclick=run(async()=>{const m=librarySelection();if(!m)throw new Error("Chưa chọn map");if(!state.token&&!state.status?.mock)throw new Error("Mở phiên PIN trong CÀI ĐẶT trước");if(!confirm(`Nạp ${m.name}? Robot phải dừng. Cần đặt lại vị trí AMCL sau khi nạp.`))return;$("loadManagedMap").disabled=true;$("mapOperation").textContent="Đang nạp và xác minh /map…";try{await api("/api/v1/maps/load",{id:m.id,confirmed:true});clearMap();state.selectedTarget=null;await refreshLibrary();$("mapOperation").textContent="Map đã nạp. Chọn ĐẶT VỊ TRÍ ROBOT rồi xác nhận AMCL.";}finally{$("loadManagedMap").disabled=false;}});
  $("uploadManagedMap").onclick=run(async()=>{const y=$("uploadYaml").files[0],image=$("uploadImage").files[0];if(!y||!image)throw new Error("Chọn đủ YAML và PGM/PNG");if(image.size>8*1024*1024||y.size>65536)throw new Error("Ảnh tối đa 8 MiB, YAML 64 KiB");const bytes=new Uint8Array(await image.arrayBuffer());let binary="";for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));await api("/api/v1/maps/upload",{yaml_name:y.name,image_name:image.name,yaml_text:await y.text(),image_base64:btoa(binary)});await refreshLibrary();$("mapOperation").textContent="Đã tải lên bản đồ riêng; chưa nạp, chưa kiểm định đường đi.";});
  refreshLibrary().catch(error=>{$("mapOperation").textContent=error.message;});
  if(!demo){
    let modulePromise=null;
    missionGate=createMissionCapabilityGate({
      context:()=>({token:state.token,authenticated:state.status?.control?.session_authenticated===true,
        available:connectionState()!=='DISCONNECTED'&&dataAge()<=1,backend:state.backendId,socket:state.ws}),
      api,
      load:()=>{
        if(window.TotetMissionUI)return Promise.resolve(window.TotetMissionUI);
        if(!modulePromise)modulePromise=new Promise((resolve,reject)=>{
          const script=document.createElement('script');script.src='/control-assets/mission.js';
          script.onload=()=>window.TotetMissionUI?resolve(window.TotetMissionUI):reject(Error('MISSION_MODULE_UNAVAILABLE'));
          script.onerror=()=>{script.remove();modulePromise=null;reject(Error('MISSION_MODULE_UNAVAILABLE'));};document.body.append(script);
        });return modulePromise;
      },
      mount:(module,initial,unavailable)=>{
        const missionApi=async(...args)=>{try{return await api(...args);}catch(error){unavailable();throw error;}};
        missionUI=module.mount({api:missionApi,run,message,selectMode:switchMode,host:document.querySelector('.preview-panel'),
          initial:initial.mission,onUnavailable:unavailable,stop:()=>api('/api/v1/stop',{})});return missionUI;
      },
      show:()=>{if(!$('mapMode').querySelector('[value="mission"]'))$('mapMode').append($('missionModeTemplate').content.firstElementChild.cloneNode(true));},
      hide:()=>{missionUI=null;const option=$('mapMode').querySelector('[value="mission"]');if($('mapMode').value==='mission')switchMode('pan');option?.remove();}
    });
  }
  new ResizeObserver(resize).observe(canvas);resize();renderLocations();requestAnimationFrame(draw);
  if(demo) {$("demoBanner").hidden=false;makeDemoMap();resetDemo();state.wsLatency=0;setInterval(demoTick,100);event("INFO","DEMO","DEMO DATA mặc định tạm dừng — không kết nối ROS hoặc command API thật");}
  else {
    // Simulation entry points cannot be invoked accidentally from the live page.
    for(const id of ["demoPlay","demoPause","demoReset"]) $(id).onclick=null;
    api("/api/v1/status").then(status=>{if(state.lastTelemetry===null)consume({status,visual:{}},"http");}).catch(error=>message(error.message));connect();
  }
  function controlHeartbeat() {
    // Session liveness is independent of rendering and is not drive activity.
    if(state.ws?.readyState===WebSocket.OPEN)state.ws.send(JSON.stringify({type:"ping",client_time_ms:performance.now()}));
  }
  setInterval(controlHeartbeat,1000);
  setInterval(updateStatus,1000);
  setInterval(async()=>{if(demo)return;try {const data=await api("/api/v1/events?limit=150");state.events=[...data.events,...state.events.filter(e=>e.source==="UI")].slice(-200);renderEvents();}catch(_){}},2000);
  setInterval(()=>{if(!demo && connectionState()!=="DISCONNECTED" && (state.expectedMapRevision!==null || state.image))refreshMap();},5000);
})();
